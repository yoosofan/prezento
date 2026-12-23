"""Unit tests for prezento.main (Python 3.12+ stdlib unittest + docutils)."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_SRC = str(Path(__file__).resolve().parents[1] / 'src')
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from prezento import main as prezento


SAMPLE_RST = """\
.. prezento:: C++ & OS <Paging>
   :css: assets/style.css, , assets/extra.css
   :js: assets/app.js,

.. slido:: Slide <1> & Overview
   :id: intro-slide
   :step:

   * First point
   * Second point

   .. komento::
      :class: speaker-only

      Internal presenter reminder.
"""


class TestPrezento(unittest.TestCase):
    def test_no_duplicate_head_assets_and_modern_html5(self) -> None:
        html_out = prezento.publish_to_html(SAMPLE_RST, 'presentation').decode('utf-8')
        self.assertEqual(html_out.count('assets/style.css'), 1)
        self.assertEqual(html_out.count('assets/extra.css'), 1)
        self.assertEqual(html_out.count('assets/app.js'), 1)
        self.assertEqual(html_out.count('max-inline-size:none!important'), 1)
        self.assertNotIn('type="text/css"', html_out)
        self.assertIn('<script src="assets/b6plus.js" defer></script>', html_out)
        self.assertIn('globalThis.b6plus?.init?.()', html_out)
        self.assertNotIn('href=""', html_out)
        self.assertNotIn('src=""', html_out)

    def test_html_escaping_and_single_title(self) -> None:
        html_out = prezento.publish_to_html(SAMPLE_RST, 'presentation').decode('utf-8')
        self.assertEqual(html_out.count('<title>'), 1)
        self.assertIn('<title>C++ &amp; OS &lt;Paging&gt;</title>', html_out)
        self.assertIn('<h2>Slide &lt;1&gt; &amp; Overview</h2>', html_out)

    def test_slide_number_not_hidden_in_b6plus(self) -> None:
        html_out = prezento.publish_to_html(SAMPLE_RST, 'presentation').decode('utf-8')
        self.assertNotIn('body.full .slide-number{display:none}', html_out)

    def test_modern_print_handout_css(self) -> None:
        concise = prezento.publish_to_html(SAMPLE_RST, 'standard').decode('utf-8')
        self.assertIn('@media print', concise)
        self.assertIn('print-color-adjust:exact', concise)
        self.assertIn('break-after:page', concise)

    def test_filename_title_fallback(self) -> None:
        rst = '.. slido:: Hello\n\n   Body text.\n'
        html_out = prezento.publish_to_html(
            rst, 'standard', source_path='lectures/os.paging.rst'
        ).decode('utf-8')
        self.assertIn('<title>os.paging</title>', html_out)

    def test_komento_excluded_from_steps_and_optional_in_pdf(self) -> None:
        pres = prezento.publish_to_html(SAMPLE_RST, 'presentation').decode('utf-8')
        self.assertIn('<section class="comment speaker-only">', pres)
        self.assertNotIn('comment speaker-only incremental', pres)

        concise_no_comments = prezento.publish_to_html(
            SAMPLE_RST, 'standard', include_comments=False
        ).decode('utf-8')
        self.assertNotIn('class="comment', concise_no_comments)

        step_html = prezento.publish_to_html(SAMPLE_RST, 'step').decode('utf-8')
        self.assertEqual(step_html.count('<section class="slide"'), 3)

    def test_scale_option_validator(self) -> None:
        self.assertEqual(prezento._scale_option('120%'), 120.0)
        self.assertEqual(prezento._scale_option('85.5%'), 85.5)
        self.assertEqual(prezento._scale_option('100'), 100.0)
        for bad in ('0', '-10%', 'invalid'):
            with self.assertRaises(ValueError):
                prezento._scale_option(bad)

    def test_graphviz_caching_css_zoom_and_attributes(self) -> None:
        prezento._render_graphviz_svg.cache_clear()
        fake_svg = (
            b'<?xml version="1.0"?>'
            b'<svg width="100pt" height="80pt" viewBox="0 0 100 80">'
            b'<g class="node step"></g></svg>'
        )
        rst = """\
.. prezento:: Graph Demo

.. slido:: Graph Slide

   .. grafo::
      :align: center
      :scale: 120%
      :width: 600px
      :alt: Memory diagram
      :name: mem-graph
      :target: https://example.com/mem

      digraph G { A -> B; }
"""
        with mock.patch.object(prezento.graphviz, 'Source') as mock_src:
            mock_src.return_value.pipe.return_value = fake_svg
            concise = prezento.publish_to_html(rst, 'standard').decode('utf-8')
            pres = prezento.publish_to_html(rst, 'presentation').decode('utf-8')
            self.assertEqual(mock_src.return_value.pipe.call_count, 1)

        self.assertIn('width="600px"', concise)
        self.assertIn('zoom: 120%;', concise)
        self.assertIn('margin-inline: auto; text-align: center;', concise)
        self.assertIn('role="img" aria-label="Memory diagram"', concise)
        self.assertIn('id="mem-graph"', concise)
        self.assertIn('<a href="https://example.com/mem">', concise)
        self.assertIn('class="node step"', concise)
        self.assertIn('class="node incremental"', pres)

    def test_standalone_folder_txt_manifest_and_if_changed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'assets').mkdir()
            (root / 'assets' / 'b6plus.js').write_text('// b6plus', encoding='utf-8')
            (root / 'assets' / 'font.woff2').write_text('FONT', encoding='utf-8')
            (root / 'assets' / 'style.css').write_text(
                'body { background: url("font.woff2"); }', encoding='utf-8'
            )
            rst_file = root / 'lecture.rst'
            rst_file.write_text(
                '.. prezento:: Lecture\n'
                '   :css: assets/style.css\n\n'
                '.. slido:: Slide 1\n\n'
                '   Hello world.\n',
                encoding='utf-8',
            )

            outdir = root / 'dist'
            rc = prezento.main([str(rst_file), '-s', '-d', str(outdir), '--outdir-only', '-q'])
            self.assertEqual(rc, 0)
            self.assertTrue((outdir / 'index.html').is_file())
            self.assertTrue((outdir / 'lecture.concise4pdf.html').is_file())
            self.assertTrue((outdir / 'lecture.step4pdf.html').is_file())
            self.assertTrue((outdir / 'list_of_resources.txt').is_file())
            self.assertFalse((outdir / 'list_of_resources.rst').exists())
            self.assertTrue((outdir / 'assets' / 'font.woff2').is_file())
            self.assertFalse(prezento.is_standalone_folder_stale(rst_file, outdir))

            # Modify CSS-referenced asset -> stale
            (root / 'assets' / 'font.woff2').write_text('FONT-v2', encoding='utf-8')
            self.assertTrue(prezento.is_standalone_folder_stale(rst_file, outdir))

            # Outputting directly into input folder must not crash with SameFileError
            rc_same = prezento.main([str(rst_file), '-d', str(root), '--outdir-only', '-q'])
            self.assertEqual(rc_same, 0)
            manifest = (root / 'list_of_resources.txt').read_text(encoding='utf-8')
            self.assertIn('| already in place |', manifest)


    def test_package_public_exports(self) -> None:
        import prezento as pkg

        self.assertTrue(hasattr(pkg, '__version__'))
        self.assertIs(pkg.publish_to_html, prezento.publish_to_html)
        self.assertIs(pkg.build_standalone_folder, prezento.build_standalone_folder)
        self.assertIs(pkg.is_standalone_folder_stale, prezento.is_standalone_folder_stale)
        self.assertIs(pkg.main, prezento.main)

if __name__ == '__main__':
    unittest.main()
