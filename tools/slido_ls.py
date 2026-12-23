#!/usr/bin/env python3
"""slido_ls — Lightweight LSP 3.17 Language Server for prezento & reStructuredText.

Requires Python 3.12+ (standard library only, zero external dependencies).
Make executable: ``chmod a+x tools/slido_ls.py``

Supported editors / IDEs (LSP 3.17 over stdio):
  * Kate: Settings -> Configure Kate -> Plugins -> Enable "LSP Client" ->
    LSP Client -> "User Server Settings":
      {
          "servers": {
              "rst": {
                  "command": ["/absolute/path/to/prezento/tools/slido_ls.py"],
                  "rootIndicationFileNames": [],
                  "highlightingModeRegex": "^reStructuredText$"
              }
          }
      }
  * Geany (via geany-lsp): Tools -> LSP Client -> User Configuration:
      [all]
      enable_by_default=true
      use_without_project=true
      use_outside_project_dir=true
      document_symbols_enable=true

      [reStructuredText]
      cmd=/absolute/path/to/prezento/tools/slido_ls.py --stdio
    (Note: ``[reStructuredText]`` is case-sensitive, and LSP is disabled by
    default outside Geany projects unless ``enable_by_default=true`` and
    ``use_without_project=true`` are set under ``[all]``.)
  * Neovim / Helix / Zed / Emacs (eglot/lsp-mode) / VS Code:
    Launch ``/absolute/path/to/prezento/tools/slido_ls.py`` (or ``--stdio``)
    for ``rst`` / ``restructuredtext`` filetypes.

Capabilities:
  * Hierarchical Document Symbols (numbered slides + nested grafo/komento,
    or full overline/underline RST section outlines with full-body ranges)
  * Code Folding (slides, grafo/komento blocks, and RST sections)
  * Autocompletion for prezento directives and their valid options
  * Hover documentation for prezento directives and options
  * Real-time diagnostics (unknown options, invalid grafo :align:/:scale:,
    duplicate slide :id:, deprecated .. yographviz:: directive)
"""

import argparse
import json
import re
import sys
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO

SERVER_NAME = 'slido-ls'
SERVER_VERSION = '1.2.0'

# Full Docutils ASCII section adornment characters
_RST_ADORNMENT_CHARS = frozenset(r"""!"#$%&'()*+,-./:;<=>?@[\]^_`{|}~""")

_DIRECTIVE_RE = re.compile(r'^([ \t]*)\.\.\s+([A-Za-z0-9_-]+)::(?:\s*(.*))?$')
_OPTION_RE = re.compile(r'^([ \t]+):([A-Za-z0-9_-]+):(?:\s*(.*))?$')
_PREZENTO_PRESENTATION_RE = re.compile(r'^\.\.\s+(?:prezento|slido)::')

# Directive schema used for completion, hover, and diagnostics
DIRECTIVE_DOCS: dict[str, dict[str, Any]] = {
    'prezento': {
        'summary': 'Global presentation configuration (title, CSS, JS, b6plus.js path).',
        'snippet': 'prezento:: ',
        'options': {
            'css': 'Comma-separated stylesheet paths/URLs.',
            'js': 'Comma-separated JavaScript file paths/URLs.',
            'width': 'Optional presentation width metadata.',
            'height': 'Optional presentation height metadata.',
            'b6plus': 'Custom path or URL to b6plus.js (default: assets/b6plus.js).',
        },
    },
    'slido': {
        'summary': 'Defines a single presentation slide. Indent slide body underneath.',
        'snippet': 'slido:: ',
        'options': {
            'class': 'Space-separated CSS classes applied to the <section class="slide">.',
            'id': 'Explicit HTML id attribute for this slide.',
            'step': 'Flag: treat child elements as progressive incremental reveal steps.',
        },
    },
    'grafo': {
        'summary': 'Embeds an inline SVG diagram compiled from Graphviz DOT syntax.',
        'snippet': 'grafo::',
        'options': {
            'align': 'Horizontal alignment: left, center, or right (default: center).',
            'class': 'Space-separated CSS classes on the graphviz container.',
            'width': 'Explicit SVG width attribute (e.g. 600px, 80%).',
            'height': 'Explicit SVG height attribute (e.g. 400px).',
            'scale': 'Positive zoom percentage (e.g. 120 or 120%).',
            'alt': 'Accessible ARIA label (role="img" aria-label="...").',
            'name': 'Docutils reference name / HTML id.',
            'target': 'Wraps the SVG diagram in a hyperlink (<a href="...">).',
        },
    },
    'komento': {
        'summary': 'Presenter speaker notes (<section class="comment"> for b6plus).',
        'snippet': 'komento::',
        'options': {
            'class': 'Additional space-separated CSS classes.',
            'id': 'Explicit HTML id attribute.',
        },
    },
}

_VALID_ALIGN_VALUES = ('left', 'center', 'right')


def _utf16_len(text: str) -> int:
    """Return LSP character offset (UTF-16 code units) for a line of text."""
    return len(text.encode('utf-16-le')) // 2


def _make_range(
    start_line: int,
    start_char: int,
    end_line: int,
    end_char: int,
) -> dict[str, dict[str, int]]:
    return {
        'start': {'line': start_line, 'character': start_char},
        'end': {'line': end_line, 'character': end_char},
    }


def _line_indent(line: str) -> int:
    """Return leading whitespace column count (tabs expanded to 4 spaces)."""
    expanded = line.expandtabs(4)
    return len(expanded) - len(expanded.lstrip(' '))


def _block_end_line(lines: list[str], start_line: int, base_indent: int) -> int:
    """Find the last non-empty line belonging to an indented RST block."""
    last_content = start_line
    for idx in range(start_line + 1, len(lines)):
        line = lines[idx]
        if not line.strip():
            continue
        if _line_indent(line) <= base_indent:
            break
        last_content = idx
    return last_content


def _is_presentation_file(lines: list[str]) -> bool:
    return any(_PREZENTO_PRESENTATION_RE.match(line) for line in lines)


# ── Symbol Extraction ────────────────────────────────────────────────────────
def extract_slido_symbols(lines: list[str]) -> list[dict[str, Any]]:
    """Parse presentation mode: numbered slides with full-body ranges & nested directives."""
    symbols: list[dict[str, Any]] = []
    slide_entries: list[tuple[int, dict[str, Any]]] = []
    slide_counter = 1
    total = len(lines)

    # Optional top-level .. prezento:: symbol
    for idx, line in enumerate(lines):
        m = _DIRECTIVE_RE.match(line)
        if not m or m.group(1):
            continue
        name = m.group(2)
        arg = (m.group(3) or '').strip()

        if name == 'prezento':
            end_line = _block_end_line(lines, idx, 0)
            sel = _make_range(idx, 0, idx, _utf16_len(line))
            full = _make_range(idx, 0, end_line, _utf16_len(lines[end_line]))
            symbols.append({
                'name': arg or '[Presentation Config]',
                'detail': 'prezento directive',
                'kind': 2,  # Module
                'range': full,
                'selectionRange': sel,
            })
        elif name == 'slido':
            display_name = (
                f'({slide_counter}) {arg}'
                if arg
                else f'({slide_counter}) [Untitled Slide]'
            )
            slide_counter += 1
            sel = _make_range(idx, 0, idx, _utf16_len(line))
            sym: dict[str, Any] = {
                'name': display_name,
                'detail': 'slido directive',
                'kind': 5,  # Class
                'range': sel,
                'selectionRange': sel,
                'children': [],
            }
            slide_entries.append((idx, sym))

    # Compute full slide ranges (spanning to line before next slide or EOF)
    # and attach nested .. grafo:: and .. komento:: child symbols.
    for pos, (start_idx, sym) in enumerate(slide_entries):
        next_start = slide_entries[pos + 1][0] if pos + 1 < len(slide_entries) else total
        end_idx = next_start - 1
        while end_idx > start_idx and not lines[end_idx].strip():
            end_idx -= 1

        sym['range'] = _make_range(
            start_idx, 0, end_idx, _utf16_len(lines[end_idx]) if end_idx < total else 0
        )

        children: list[dict[str, Any]] = []
        grafo_count = 0
        komento_count = 0
        for sub_idx in range(start_idx + 1, end_idx + 1):
            sub_line = lines[sub_idx]
            sm = _DIRECTIVE_RE.match(sub_line)
            if not sm:
                continue
            sub_name = sm.group(2)
            sub_arg = (sm.group(3) or '').strip()
            indent = _line_indent(sub_line)
            sub_end = min(_block_end_line(lines, sub_idx, indent), end_idx)
            sel = _make_range(
                sub_idx,
                _utf16_len(sm.group(1)),
                sub_idx,
                _utf16_len(sub_line),
            )
            full = _make_range(
                sub_idx,
                _utf16_len(sm.group(1)),
                sub_end,
                _utf16_len(lines[sub_end]),
            )

            if sub_name == 'grafo':
                grafo_count += 1
                label = sub_arg or f'grafo #{grafo_count}'
                children.append({
                    'name': label,
                    'detail': 'grafo directive',
                    'kind': 12,  # Function
                    'range': full,
                    'selectionRange': sel,
                })
            elif sub_name == 'komento':
                komento_count += 1
                label = sub_arg or f'komento #{komento_count}'
                children.append({
                    'name': label,
                    'detail': 'komento directive',
                    'kind': 15,  # String / comment note
                    'range': full,
                    'selectionRange': sel,
                })

        if children:
            sym['children'] = children
        else:
            sym.pop('children', None)

        symbols.append(sym)

    return symbols


def _is_adornment_line(line: str) -> bool:
    """Return True if a column-0 line is a valid RST section adornment."""
    if not line or line[0].isspace():
        return False
    stripped = line.rstrip()
    if len(stripped) < 3:
        return False
    ch = stripped[0]
    if ch not in _RST_ADORNMENT_CHARS:
        return False
    if stripped.startswith('..'):
        return False
    return len(set(stripped)) == 1


def extract_normal_rst_symbols(lines: list[str]) -> list[dict[str, Any]]:
    """Parse normal RST document mode: overline/underline headers as a hierarchical tree."""
    flat_headers: list[dict[str, Any]] = []
    total_lines = len(lines)
    levels_seen: list[tuple[str, bool]] = []
    # 2=Module, 3=Namespace, 5=Class, 6=Method, 12=Function, 13=Variable
    kind_map = (2, 3, 5, 6, 12, 13)

    index = 0
    while index < total_lines:
        line = lines[index]

        # Case 1: Overline + Title + Underline
        if _is_adornment_line(line) and index + 2 < total_lines:
            title_line = lines[index + 1]
            under_line = lines[index + 2]
            char = line.rstrip()[0]
            if (
                title_line.strip()
                and _is_adornment_line(under_line)
                and under_line.rstrip()[0] == char
                and len(line.rstrip()) >= len(title_line.strip())
                and len(under_line.rstrip()) >= len(title_line.strip())
            ):
                key = (char, True)
                if key not in levels_seen:
                    levels_seen.append(key)
                depth = levels_seen.index(key)
                sel = _make_range(index, 0, index + 2, _utf16_len(under_line))
                flat_headers.append({
                    'name': title_line.strip(),
                    'detail': f'Level {depth + 1} Section',
                    'kind': kind_map[depth] if depth < len(kind_map) else 13,
                    'range': sel,
                    'selectionRange': sel,
                    'children': [],
                    '_depth': depth,
                    '_start': index,
                })
                index += 3
                continue

        # Case 2: Title + Underline (column 0)
        if line and not line[0].isspace() and not line.startswith('.. ') and index + 1 < total_lines:
            next_line = lines[index + 1]
            title_stripped = line.strip()
            if _is_adornment_line(next_line) and len(next_line.rstrip()) >= len(title_stripped):
                char = next_line.rstrip()[0]
                key = (char, False)
                if key not in levels_seen:
                    levels_seen.append(key)
                depth = levels_seen.index(key)
                sel = _make_range(index, 0, index + 1, _utf16_len(next_line))
                flat_headers.append({
                    'name': title_stripped,
                    'detail': f'Level {depth + 1} Section',
                    'kind': kind_map[depth] if depth < len(kind_map) else 13,
                    'range': sel,
                    'selectionRange': sel,
                    'children': [],
                    '_depth': depth,
                    '_start': index,
                })
                index += 2
                continue

        index += 1

    # Compute full section body ranges up to next section of same or higher level.
    for i, header in enumerate(flat_headers):
        end_line = total_lines - 1
        for j in range(i + 1, len(flat_headers)):
            if flat_headers[j]['_depth'] <= header['_depth']:
                end_line = flat_headers[j]['_start'] - 1
                break
        while end_line > header['_start'] and not lines[end_line].strip():
            end_line -= 1
        header['range'] = _make_range(
            header['_start'],
            0,
            end_line,
            _utf16_len(lines[end_line]) if 0 <= end_line < total_lines else 0,
        )

    # Reconstruct hierarchical tree.
    root_symbols: list[dict[str, Any]] = []
    stack: list[tuple[int, dict[str, Any]]] = []

    for header in flat_headers:
        depth = header['_depth']
        while stack and stack[-1][0] >= depth:
            stack.pop()

        clean_node = {k: v for k, v in header.items() if not k.startswith('_')}
        if not stack:
            root_symbols.append(clean_node)
        else:
            stack[-1][1]['children'].append(clean_node)
        stack.append((depth, clean_node))

    # Remove empty children lists for cleaner client display.
    def _prune_empty_children(nodes_list: list[dict[str, Any]]) -> None:
        for item in nodes_list:
            kids = item.get('children')
            if kids:
                _prune_empty_children(kids)
            else:
                item.pop('children', None)

    _prune_empty_children(root_symbols)
    return root_symbols


# ── Code Folding ─────────────────────────────────────────────────────────────
def extract_folding_ranges(lines: list[str]) -> list[dict[str, Any]]:
    """Return LSP FoldingRanges for prezento directives or RST sections."""
    folds: list[dict[str, Any]] = []
    if _is_presentation_file(lines):
        for idx, line in enumerate(lines):
            m = _DIRECTIVE_RE.match(line)
            if not m:
                continue
            name = m.group(2)
            indent = _line_indent(line)
            end_idx = _block_end_line(lines, idx, indent)
            if end_idx > idx:
                kind = 'comment' if name == 'komento' else 'region'
                folds.append({
                    'startLine': idx,
                    'endLine': end_idx,
                    'kind': kind,
                })
        return folds

    # Normal RST document: fold each section symbol range.
    def _collect_folds(syms: list[dict[str, Any]]) -> None:
        for sym in syms:
            s = sym['range']['start']['line']
            e = sym['range']['end']['line']
            if e > s:
                folds.append({'startLine': s, 'endLine': e, 'kind': 'region'})
            if 'children' in sym:
                _collect_folds(sym['children'])

    _collect_folds(extract_normal_rst_symbols(lines))
    return folds


# ── Diagnostics ──────────────────────────────────────────────────────────────
def compute_diagnostics(lines: list[str]) -> list[dict[str, Any]]:
    """Run lightweight, zero-dependency diagnostics on prezento directives."""
    diagnostics: list[dict[str, Any]] = []
    seen_slide_ids: dict[str, int] = {}

    idx = 0
    total = len(lines)
    while idx < total:
        line = lines[idx]
        m = _DIRECTIVE_RE.match(line)
        if not m:
            idx += 1
            continue

        indent_str, name, _arg = m.group(1), m.group(2), m.group(3)
        base_indent = _line_indent(line)

        if name == 'yographviz':
            diagnostics.append({
                'range': _make_range(idx, _utf16_len(indent_str), idx, _utf16_len(line)),
                'severity': 2,  # Warning
                'source': SERVER_NAME,
                'message': "Directive 'yographviz' was renamed to 'grafo'.",
            })
            idx += 1
            continue

        if name not in DIRECTIVE_DOCS:
            idx += 1
            continue

        valid_opts = DIRECTIVE_DOCS[name]['options']

        # Inspect contiguous option lines immediately following the directive header
        opt_idx = idx + 1
        while opt_idx < total:
            opt_line = lines[opt_idx]
            if not opt_line.strip():
                break
            if _line_indent(opt_line) <= base_indent:
                break
            om = _OPTION_RE.match(opt_line)
            if not om:
                break

            opt_indent, opt_name, opt_val = om.group(1), om.group(2), (om.group(3) or '').strip()
            opt_range = _make_range(
                opt_idx, _utf16_len(opt_indent), opt_idx, _utf16_len(opt_line)
            )

            if opt_name not in valid_opts:
                diagnostics.append({
                    'range': opt_range,
                    'severity': 2,  # Warning
                    'source': SERVER_NAME,
                    'message': (
                        f"Unknown option ':{opt_name}:' for '.. {name}::'. "
                        f"Valid options: {', '.join(f':{k}:' for k in valid_opts)}."
                    ),
                })
            elif name == 'grafo' and opt_name == 'align':
                if opt_val.lower() not in _VALID_ALIGN_VALUES:
                    diagnostics.append({
                        'range': opt_range,
                        'severity': 1,  # Error
                        'source': SERVER_NAME,
                        'message': (
                            f"Invalid :align: value {opt_val!r}; "
                            f"expected one of: {', '.join(_VALID_ALIGN_VALUES)}."
                        ),
                    })
            elif name == 'grafo' and opt_name == 'scale':
                cleaned = opt_val.removesuffix('%').strip()
                try:
                    val = float(cleaned)
                    if val <= 0:
                        raise ValueError('must be positive')
                except ValueError:
                    diagnostics.append({
                        'range': opt_range,
                        'severity': 1,  # Error
                        'source': SERVER_NAME,
                        'message': (
                            f"Invalid :scale: value {opt_val!r}; "
                            'expected a positive number or percentage (e.g. 120 or 120%).'
                        ),
                    })
            elif name == 'slido' and opt_name == 'id' and opt_val:
                if opt_val in seen_slide_ids:
                    diagnostics.append({
                        'range': opt_range,
                        'severity': 2,  # Warning
                        'source': SERVER_NAME,
                        'message': (
                            f"Duplicate slide id {opt_val!r} "
                            f"(first defined on line {seen_slide_ids[opt_val] + 1})."
                        ),
                    })
                else:
                    seen_slide_ids[opt_val] = opt_idx

            opt_idx += 1

        idx = opt_idx

    return diagnostics


# ── Completion & Hover ───────────────────────────────────────────────────────
def _find_enclosing_directive_for_option(lines: list[str], line_idx: int) -> str | None:
    """If ``line_idx`` is inside a prezento directive's option header, return its name."""
    cur_line = lines[line_idx] if 0 <= line_idx < len(lines) else ''
    cur_indent = _line_indent(cur_line)

    for prev in range(line_idx - 1, -1, -1):
        pline = lines[prev]
        if not pline.strip():
            return None
        pindent = _line_indent(pline)
        if pindent < cur_indent:
            m = _DIRECTIVE_RE.match(pline)
            if m and m.group(2) in DIRECTIVE_DOCS:
                return m.group(2)
            return None
        if not _OPTION_RE.match(pline):
            return None
    return None


def compute_completions(lines: list[str], line_idx: int, character: int) -> list[dict[str, Any]]:
    """Provide context-aware completions for prezento directives and options."""
    if not (0 <= line_idx < len(lines)):
        return []
    prefix = lines[line_idx][:character]
    stripped = prefix.lstrip(' \t')

    # 1. Directive completion after ".."
    if stripped.startswith('..'):
        items: list[dict[str, Any]] = []
        for name, meta in DIRECTIVE_DOCS.items():
            items.append({
                'label': f'.. {name}::',
                'kind': 14,  # Keyword
                'detail': 'prezento directive',
                'documentation': meta['summary'],
                'insertText': meta['snippet'] if stripped.startswith('.. ') else f' {meta["snippet"]}',
            })
        return items

    # 2. Option value completion for :align:
    if re.match(r'^[ \t]+:align:\s*[a-zA-Z]*$', prefix):
        enclosing = _find_enclosing_directive_for_option(lines, line_idx)
        if enclosing == 'grafo':
            return [
                {'label': val, 'kind': 12, 'detail': 'grafo :align: value'}
                for val in _VALID_ALIGN_VALUES
            ]

    # 3. Option name completion after ":"
    if re.match(r'^[ \t]+:[A-Za-z0-9_-]*$', prefix):
        enclosing = _find_enclosing_directive_for_option(lines, line_idx)
        if enclosing and enclosing in DIRECTIVE_DOCS:
            return [
                {
                    'label': f':{opt}:',
                    'kind': 10,  # Property
                    'detail': f'{enclosing} option',
                    'documentation': doc,
                    'insertText': f'{opt}: ',
                }
                for opt, doc in DIRECTIVE_DOCS[enclosing]['options'].items()
            ]

    return []


def compute_hover(lines: list[str], line_idx: int, character: int) -> dict[str, Any] | None:
    """Return Markdown hover help for prezento directives and their options."""
    if not (0 <= line_idx < len(lines)):
        return None
    line = lines[line_idx]

    m = _DIRECTIVE_RE.match(line)
    if m and m.group(2) in DIRECTIVE_DOCS:
        name = m.group(2)
        meta = DIRECTIVE_DOCS[name]
        opts_md = '\n'.join(f'- `:{k}:` — {v}' for k, v in meta['options'].items())
        return {
            'contents': {
                'kind': 'markdown',
                'value': f'**`.. {name}::`**\n\n{meta["summary"]}\n\n**Options:**\n{opts_md}',
            }
        }

    om = _OPTION_RE.match(line)
    if om:
        opt_name = om.group(2)
        enclosing = _find_enclosing_directive_for_option(lines, line_idx)
        if enclosing and opt_name in DIRECTIVE_DOCS[enclosing]['options']:
            doc = DIRECTIVE_DOCS[enclosing]['options'][opt_name]
            return {
                'contents': {
                    'kind': 'markdown',
                    'value': f'**`:{opt_name}:`** (`.. {enclosing}::`)\n\n{doc}',
                }
            }

    return None


# ── JSON-RPC 2.0 / LSP Transport ─────────────────────────────────────────────
@dataclass(slots=True)
class LSPTransport:
    reader: BinaryIO
    writer: BinaryIO

    def read_message(self) -> dict[str, Any] | None:
        """Read one JSON-RPC message framed by HTTP-style headers (LSP 3.17)."""
        headers: dict[str, str] = {}
        while True:
            raw_line = self.reader.readline()
            if not raw_line:
                return None
            if raw_line in (b'\r\n', b'\n'):
                if headers:
                    break
                continue
            decoded = raw_line.decode('ascii', errors='replace').strip()
            if ':' in decoded:
                key, value = decoded.split(':', 1)
                headers[key.strip().lower()] = value.strip()

        length_str = headers.get('content-length')
        if not length_str:
            return None
        content_length = int(length_str)

        chunks: list[bytes] = []
        remaining = content_length
        while remaining > 0:
            chunk = self.reader.read(remaining)
            if not chunk:
                return None
            chunks.append(chunk)
            remaining -= len(chunk)

        return json.loads(b''.join(chunks).decode('utf-8'))

    def send_message(self, payload: dict[str, Any]) -> None:
        """Encode and flush a JSON-RPC 2.0 message with exact UTF-8 byte length."""
        msg = {'jsonrpc': '2.0', **payload}
        body = json.dumps(msg, ensure_ascii=False).encode('utf-8')
        header = f'Content-Length: {len(body)}\r\n\r\n'.encode('ascii')
        self.writer.write(header + body)
        self.writer.flush()


class SlidoLanguageServer:
    """Stateful LSP 3.17 server handler."""

    def __init__(self, transport: LSPTransport) -> None:
        self.transport = transport
        self.documents: dict[str, str] = {}
        self.shutting_down = False

    def _get_document_text(self, uri: str | None) -> str:
        if not uri:
            return ''
        if uri in self.documents:
            return self.documents[uri]
        parsed = urllib.parse.urlparse(uri)
        if parsed.scheme == 'file':
            try:
                path = Path(urllib.parse.unquote(parsed.path))
                return path.read_text(encoding='utf-8')
            except OSError:
                return ''
        return ''

    def _publish_diagnostics(self, uri: str, text: str) -> None:
        lines = text.splitlines()
        diags = compute_diagnostics(lines) if _is_presentation_file(lines) else []
        self.transport.send_message({
            'method': 'textDocument/publishDiagnostics',
            'params': {'uri': uri, 'diagnostics': diags},
        })

    def handle_message(self, request: dict[str, Any]) -> int | None:
        """Process one JSON-RPC message; return an exit code on ``exit``."""
        method = request.get('method', '')
        req_id = request.get('id')
        params = request.get('params') or {}

        match method:
            case 'initialize':
                self.transport.send_message({
                    'id': req_id,
                    'result': {
                        'serverInfo': {
                            'name': SERVER_NAME,
                            'version': SERVER_VERSION,
                        },
                        'capabilities': {
                            'textDocumentSync': {
                                'openClose': True,
                                'change': 1,  # Full document sync
                                'save': {'includeText': True},
                            },
                            'documentSymbolProvider': True,
                            'foldingRangeProvider': True,
                            'hoverProvider': True,
                            'completionProvider': {
                                'triggerCharacters': ['.', ':', ' '],
                            },
                        },
                    },
                })

            case 'initialized' | '$/cancelRequest' | '$/setTrace' | 'workspace/didChangeConfiguration':
                pass

            case 'shutdown':
                self.shutting_down = True
                self.transport.send_message({'id': req_id, 'result': None})

            case 'exit':
                return 0 if self.shutting_down else 1

            case 'textDocument/didOpen':
                doc = params.get('textDocument', {})
                uri = doc.get('uri')
                if uri:
                    text = doc.get('text', '')
                    self.documents[uri] = text
                    self._publish_diagnostics(uri, text)

            case 'textDocument/didChange':
                uri = params.get('textDocument', {}).get('uri')
                changes = params.get('contentChanges', [])
                if uri and changes:
                    text = changes[-1].get('text', '')
                    self.documents[uri] = text
                    self._publish_diagnostics(uri, text)

            case 'textDocument/didSave':
                uri = params.get('textDocument', {}).get('uri')
                if uri:
                    text = params.get('text', self.documents.get(uri, ''))
                    self.documents[uri] = text
                    self._publish_diagnostics(uri, text)

            case 'textDocument/didClose':
                uri = params.get('textDocument', {}).get('uri')
                if uri:
                    self.documents.pop(uri, None)
                    self.transport.send_message({
                        'method': 'textDocument/publishDiagnostics',
                        'params': {'uri': uri, 'diagnostics': []},
                    })

            case 'textDocument/documentSymbol':
                uri = params.get('textDocument', {}).get('uri')
                lines = self._get_document_text(uri).splitlines()
                symbols = (
                    extract_slido_symbols(lines)
                    if _is_presentation_file(lines)
                    else extract_normal_rst_symbols(lines)
                )
                self.transport.send_message({'id': req_id, 'result': symbols})

            case 'textDocument/foldingRange':
                uri = params.get('textDocument', {}).get('uri')
                lines = self._get_document_text(uri).splitlines()
                self.transport.send_message({
                    'id': req_id,
                    'result': extract_folding_ranges(lines),
                })

            case 'textDocument/completion':
                uri = params.get('textDocument', {}).get('uri')
                pos = params.get('position', {})
                lines = self._get_document_text(uri).splitlines()
                items = compute_completions(
                    lines,
                    int(pos.get('line', 0)),
                    int(pos.get('character', 0)),
                )
                self.transport.send_message({'id': req_id, 'result': items})

            case 'textDocument/hover':
                uri = params.get('textDocument', {}).get('uri')
                pos = params.get('position', {})
                lines = self._get_document_text(uri).splitlines()
                hover = compute_hover(
                    lines,
                    int(pos.get('line', 0)),
                    int(pos.get('character', 0)),
                )
                self.transport.send_message({'id': req_id, 'result': hover})

            case _:
                if req_id is not None:
                    self.transport.send_message({
                        'id': req_id,
                        'error': {
                            'code': -32601,
                            'message': f'Method not found: {method}',
                        },
                    })

        return None

    def serve_forever(self) -> int:
        while True:
            try:
                message = self.transport.read_message()
                if message is None:
                    return 0 if self.shutting_down else 0
                exit_code = self.handle_message(message)
                if exit_code is not None:
                    return exit_code
            except Exception as exc:
                sys.stderr.write(f'[{SERVER_NAME} error] {exc}\n')
                sys.stderr.flush()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog=SERVER_NAME,
        description='LSP 3.17 Language Server for prezento & reStructuredText.',
    )
    parser.add_argument(
        '--stdio',
        action='store_true',
        help='Communicate over standard input/output (default; accepted for IDE compatibility).',
    )
    parser.add_argument(
        '-V', '--version',
        action='version',
        version=f'%(prog)s {SERVER_VERSION}',
    )
    parser.parse_args(argv)

    transport = LSPTransport(reader=sys.stdin.buffer, writer=sys.stdout.buffer)
    server = SlidoLanguageServer(transport)
    return server.serve_forever()


if __name__ == '__main__':
    sys.exit(main())
