"""Unit tests for tools/slido_ls.py (Python 3.12+ stdlib unittest)."""

import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import slido_ls


def _frame(msg: dict) -> bytes:
    body = json.dumps(msg, ensure_ascii=False).encode('utf-8')
    return (
        f'Content-Type: application/vscode-jsonrpc; charset=utf-8\r\n'
        f'Content-Length: {len(body)}\r\n\r\n'.encode('ascii')
        + body
    )


def _decode_all(raw: bytes) -> list[dict]:
    buf = io.BytesIO(raw)
    transport = slido_ls.LSPTransport(reader=buf, writer=io.BytesIO())
    out = []
    while (msg := transport.read_message()) is not None:
        out.append(msg)
    return out


class TestSlidoLS(unittest.TestCase):
    def test_presentation_symbols_ranges_and_children(self) -> None:
        lines = [
            '.. prezento:: OS Paging',
            '   :css: assets/style.css',
            '',
            '.. slido:: Intro 👋',
            '   :id: s1',
            '',
            '   .. grafo::',
            '      :align: center',
            '',
            '      digraph { A -> B; }',
            '',
            '   .. komento::',
            '      Speaker note.',
            '',
            '.. slido::',
            '   Second slide body.',
        ]
        syms = slido_ls.extract_slido_symbols(lines)
        self.assertEqual(len(syms), 3)
        self.assertEqual(syms[0]['name'], 'OS Paging')
        self.assertEqual(syms[1]['name'], '(1) Intro 👋')
        # Full slide range spans from line 3 through line 12 (before next slide)
        self.assertEqual(syms[1]['range']['start']['line'], 3)
        self.assertEqual(syms[1]['range']['end']['line'], 12)
        # UTF-16 length accounts for surrogate pair emoji 👋 (len 1 in Py, 2 in UTF-16)
        self.assertEqual(syms[1]['selectionRange']['end']['character'], len('.. slido:: Intro ') + 2)
        # Nested grafo and komento child symbols
        self.assertEqual(len(syms[1]['children']), 2)
        self.assertEqual(syms[1]['children'][0]['detail'], 'grafo directive')
        self.assertEqual(syms[1]['children'][1]['detail'], 'komento directive')
        self.assertEqual(syms[2]['name'], '(2) [Untitled Slide]')

    def test_normal_rst_overline_and_underline_hierarchy(self) -> None:
        lines = [
            '=================',
            'Document Title',
            '=================',
            '',
            'Intro text.',
            '',
            'Section One',
            '===========',
            '',
            'Subsection A',
            '------------',
            'Details.',
            '',
            'Section Two',
            '===========',
            'More text.',
        ]
        syms = slido_ls.extract_normal_rst_symbols(lines)
        self.assertEqual(len(syms), 1)
        self.assertEqual(syms[0]['name'], 'Document Title')
        self.assertEqual(len(syms[0]['children']), 2)
        self.assertEqual(syms[0]['children'][0]['name'], 'Section One')
        self.assertEqual(syms[0]['children'][0]['children'][0]['name'], 'Subsection A')
        self.assertEqual(syms[0]['children'][1]['name'], 'Section Two')

    def test_diagnostics_completion_hover_and_folding(self) -> None:
        lines = [
            '.. prezento:: Deck',
            '   :unknown: foo',
            '',
            '.. slido:: S1',
            '   :id: dup',
            '',
            '   .. grafo::',
            '      :align: middle',
            '      :scale: -5%',
            '',
            '      digraph { A -> B; }',
            '',
            '.. slido:: S2',
            '   :id: dup',
            '',
            '   .. yographviz::',
            '      digraph { X -> Y; }',
        ]
        diags = slido_ls.compute_diagnostics(lines)
        messages = [d['message'] for d in diags]
        self.assertTrue(any('Unknown option' in m for m in messages))
        self.assertTrue(any('Invalid :align:' in m for m in messages))
        self.assertTrue(any('Invalid :scale:' in m for m in messages))
        self.assertTrue(any('Duplicate slide id' in m for m in messages))
        self.assertTrue(any('yographviz' in m for m in messages))

        folds = slido_ls.extract_folding_ranges(lines)
        self.assertTrue(len(folds) >= 3)

        # Completion for grafo option
        comp_lines = ['.. grafo::', '   :']
        comps = slido_ls.compute_completions(comp_lines, 1, 4)
        labels = {c['label'] for c in comps}
        self.assertIn(':scale:', labels)
        self.assertIn(':align:', labels)

        # Hover on directive and option
        h1 = slido_ls.compute_hover(['.. grafo::', '   :scale: 120%'], 0, 4)
        self.assertIsNotNone(h1)
        self.assertIn('Graphviz', h1['contents']['value'])
        h2 = slido_ls.compute_hover(['.. grafo::', '   :scale: 120%'], 1, 5)
        self.assertIsNotNone(h2)
        self.assertIn('zoom', h2['contents']['value'])

    def test_lsp_framing_with_content_type_and_lifecycle(self) -> None:
        doc_text = '.. prezento:: فارسی\n\n.. slido:: اسلاید اول\n   متن.\n'
        incoming = b''.join([
            _frame({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {}}),
            _frame({'jsonrpc': '2.0', 'method': 'initialized', 'params': {}}),
            _frame({
                'jsonrpc': '2.0',
                'method': 'textDocument/didOpen',
                'params': {'textDocument': {'uri': 'file:///tmp/a.rst', 'text': doc_text}},
            }),
            _frame({
                'jsonrpc': '2.0',
                'id': 2,
                'method': 'textDocument/documentSymbol',
                'params': {'textDocument': {'uri': 'file:///tmp/a.rst'}},
            }),
            _frame({'jsonrpc': '2.0', 'id': 3, 'method': 'shutdown'}),
            _frame({'jsonrpc': '2.0', 'method': 'exit'}),
        ])
        out_buf = io.BytesIO()
        server = slido_ls.SlidoLanguageServer(
            slido_ls.LSPTransport(reader=io.BytesIO(incoming), writer=out_buf)
        )
        exit_code = server.serve_forever()
        self.assertEqual(exit_code, 0)

        responses = _decode_all(out_buf.getvalue())
        self.assertEqual(responses[0]['jsonrpc'], '2.0')
        self.assertEqual(responses[0]['id'], 1)
        self.assertIn('foldingRangeProvider', responses[0]['result']['capabilities'])
        # Notification: publishDiagnostics
        self.assertEqual(responses[1]['method'], 'textDocument/publishDiagnostics')
        # documentSymbol response with Unicode preserved
        self.assertEqual(responses[2]['id'], 2)
        self.assertEqual(responses[2]['result'][1]['name'], '(1) اسلاید اول')
        # shutdown response
        self.assertEqual(responses[3]['id'], 3)
        self.assertIsNone(responses[3]['result'])


if __name__ == '__main__':
    unittest.main()
