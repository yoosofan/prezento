Changelog
=========

All notable changes to this project are documented here.

The format follows `Keep a Changelog <https://keepachangelog.com/en/1.1.0/>`_.
The project adheres to `Semantic Versioning <https://semver.org/spec/v2.0.0.html>`_.

The canonical file in the GitHub repository is ``docs/CHANGELOG.rst``.

Unreleased
----------

**Fixed**

* **Geany ``geany-lsp`` documentation (``tools/readme.rst``, ``tools/slido_ls.py``,
  ``docs/tools.rst``, ``docs/faq.rst``):** Corrected the case-sensitive INI section header from
  ``[restructuredtext]`` to ``[reStructuredText]``, documented the required
  ``[all]`` flags (``enable_by_default``, ``use_without_project``,
  ``use_outside_project_dir``, ``document_symbols_enable``), explicitly noted
  that LSP is disabled by default outside Geany projects for standalone
  ``.rst`` files, added ``--stdio`` to the command example, and clarified that
  outlines appear in the **LSP Symbols** sidebar tab.

v1.2.0 (2026-12-22)
-------------------

**Added**

* **Graphviz SVG LRU caching & zero redundant parses in ``--outdir``:**
  Cached ``_render_graphviz_svg()`` with ``@functools.lru_cache(maxsize=256)``
  and reused already-generated HTML strings and resource lists inside
  ``build_standalone_folder()``, eliminating redundant Graphviz subprocess
  calls and duplicate Docutils parses.
* **Incremental rebuild check (``--if-changed``):**
  Implemented ``is_standalone_folder_stale()`` backed by
  ``list_of_resources.txt`` to detect modified, deleted, or newly created
  resources and skip rebuilding unchanged standalone folders.
* **CSS ``url(...)`` asset discovery for ``--outdir``:**
  Local stylesheets declared via ``:css:`` are scanned for relative
  ``url(...)`` references (fonts, icons, background images) and copied
  automatically into the standalone folder.
* **``step4pdf.html`` support inside ``--outdir``:**
  Passing ``-s`` together with ``-d`` / ``--outdir`` now also writes
  ``<name>.step4pdf.html`` into the standalone folder and records it in
  ``list_of_resources.txt``.
* **New CLI options & directive option:**

  * Multiple input files in a single command (e.g. ``prezento os.*.rst``).
  * ``--outdir-only``: write outputs only inside ``--outdir`` without
    creating loose HTML files next to the source.
  * ``--no-comments``: omit ``.. komento::`` presenter notes from concise
    and step PDF handout outputs.
  * ``--b6plus-url`` CLI flag and ``:b6plus:`` option on ``.. prezento::``
    to customize the ``b6plus.js`` path or URL.
  * ``--strict``, ``-q`` / ``--quiet``, and ``-V`` / ``--version`` flags.
  * Clean ``stderr`` error messages and non-zero exit codes for missing or
    unreadable files.

* **Built-in ``@media print`` CSS for PDF handouts:**
  Injected zero-specificity ``:where()`` print rules
  (``@page { size: landscape; }``, ``print-color-adjust: exact``,
  ``break-inside: avoid``, ``break-after: page``) into concise and step
  outputs so browser PDF printing works cleanly out of the box while
  remaining trivial for user CSS to override.
* **Major upgrade of ``tools/slido_ls.py`` to LSP 3.17:**
  Added full-body slide ranges with nested ``grafo`` and ``komento`` child
  symbols, overline + underline RST section support, code folding
  (``textDocument/foldingRange``), context-aware autocompletion
  (``textDocument/completion``), hover documentation
  (``textDocument/hover``), real-time diagnostics
  (``textDocument/publishDiagnostics``), and ``--stdio`` CLI flag while
  remaining zero-dependency Python stdlib.
* **Unit test suite:**
  Added ``tests/test_main.py`` and ``tests/test_slido_ls.py`` using the
  standard-library ``unittest`` framework.

**Changed**

* **Raised minimum Python version to 3.12+:**
  Updated ``requires-python = ">=3.12"`` and PyPI classifiers (3.12–3.15)
  in ``pyproject.toml``, raised ``setuptools >= 77.0.3`` for PEP 639
  license metadata, and adopted native Python 3.12+ idioms (PEP 698
  ``@typing.override``, native runtime type annotations, ``datetime.UTC``,
  ``@dataclass(slots=True)``, ``Path.is_relative_to()``, ``match`` /
  ``case``, and dynamic ``__version__`` via ``importlib.metadata``).
* **Renamed standalone manifest to ``list_of_resources.txt``:**
  Replaced ``list_of_resources.rst`` with plain-text
  ``list_of_resources.txt`` using timezone-aware ISO-8601 timestamps and
  pipe-delimited entries (safely handling filenames with spaces).
* **Modernized HTML5, CSS, and JavaScript output (Baseline 2024–2026):**
  Targeted recent Firefox, Chrome, and Opera releases: removed obsolete
  ``type="text/css"`` and XHTML self-closing slashes on ``<link>``, added
  ``defer`` to scripts, modernized the b6plus boot snippet
  (``queueMicrotask`` + ``globalThis.b6plus?.init?.()``), adopted CSS
  nesting, ``:is()``, ``:where()``, Selectors Level 4 ``:not(a, b)``, and
  logical properties, and switched ``.. grafo:: :scale:`` from
  ``transform: scale(...)`` to standard CSS ``zoom`` so scaled diagrams
  reflow layout cleanly without overlapping surrounding content.
* **Removed deprecated ``docutils.frontend.OptionParser``:**
  Replaced ``OptionParser(components=...).get_default_values()`` with
  ``settings_overrides`` passed directly to ``publish_doctree()`` and
  ``publish_from_doctree()``.
* **Cleaned up ``src/prezento/__init__.py``:**
  Replaced legacy ``entry_points`` boilerplate with clean public API
  exports (``__version__``, ``publish_to_html``,
  ``build_standalone_folder``, ``is_standalone_folder_stale``, ``main``).
* **Updated Read the Docs configuration & Sphinx documentation:**
  Updated ``.readthedocs.yaml`` (Ubuntu 24.04, Python 3.12), ``docs/conf.py``
  (dynamic version from ``pyproject.toml``), ``README.rst``, and all
  ``docs/*.rst`` pages to match v1.2.0.

**Fixed**

* **Eliminated duplicate assets in ``*.presentation.html``:**
  ``PresentationSlidoTranslator.visit_document()`` previously called
  ``SlidoTranslator.visit_document()`` and then re-appended
  ``_CSS_FULLWIDTH``, every user ``:css:`` ``<link>``, and every user
  ``:js:`` ``<script>`` a second time. Tags are now emitted once in
  deterministic cascade order (base CSS → b6plus CSS → user CSS;
  ``b6plus.js`` → user JS).
* **Restored non-fatal warning handling (``halt_level``):**
  Changed the default Docutils ``halt_level`` from
  ``Reporter.WARNING_LEVEL`` to ``Reporter.ERROR_LEVEL`` so non-fatal
  warnings do not abort compilation (use ``--strict`` for strict mode).
* **Passed ``source_path`` and ``destination_path`` to Docutils:**
  Fixes ``<string>:line`` warning messages, relative ``.. include::``
  resolution from outside the source directory, and filename-based
  ``<title>`` fallback.
* **Escaped dynamic HTML text and attributes:**
  Escaped ``<title>``, ``<h2>``, ``id``, ``class``, ``href``, ``src``,
  ``alt``, ``width``, and ``height`` values with
  ``html.escape(..., quote=True)``.
* **Filtered empty ``:css:`` / ``:js:`` entries:**
  Trailing or repeated commas no longer emit empty ``href=""`` or
  ``src=""`` tags.
* **Fixed ``.. grafo::`` option handling and error reporting:**

  * ``:scale:`` accepts both numeric values (``120``) and percentages
    (``120%``, ``85.5%``) with validation.
  * ``:alt:``, ``:name:``, and ``:target:`` are now honored
    (``role="img" aria-label="..."``, element ``id`` via ``add_name()``,
    and ``<a href="...">`` wrapping).
  * ``:align:`` is validated via ``directives.choice``
    (``left``, ``center``, ``right``).
  * Graphviz rendering failures emit a Docutils warning with exact line
    number and an escaped HTML error comment instead of failing silently.
  * SVG ``step`` → ``incremental`` class conversion moved into
    ``_b6_transform()`` so it applies only to presentation mode.

* **Excluded ``.. komento::`` from step expansion and ``incremental``:**
  Presenter notes inside a ``:step:`` slide no longer become interactive
  steps in ``presentation.html`` or generate extra pages in
  ``step4pdf.html``.
* **Preserved source/line metadata when dedenting directives:**
  Replaced ``textwrap.dedent`` + ``StringList`` reconstruction in
  ``SlidoDirective`` and ``KomentoDirective`` with
  ``_dedent_stringlist()``.
* **Fixed edge cases in ``--outdir`` resource handling:**
  Prevented ``shutil.SameFileError`` when ``--outdir`` equals the source
  directory, normalized absolute ``record_dependencies`` paths relative to
  ``input_dir``, and stripped query strings/fragments when resolving local
  URIs on disk.
* **Fixed LSP framing & Unicode bugs in ``tools/slido_ls.py``:**
  Added mandatory ``"jsonrpc": "2.0"``, full multi-header framing
  (supporting ``Content-Type`` alongside ``Content-Length``), exact UTF-8
  byte lengths, UTF-16 character offsets, and proper ``shutdown`` /
  ``exit`` lifecycle handling.
* **Fixed destructive dotfile deletion in ``tools/clean.sh``:**
  Restricted cleanup to build/cache/swap artifacts so tracked dotfiles such
  as ``.readthedocs.yaml`` and ``.gitignore`` are never deleted.

**Removed**

* Python 3.10 and 3.11 support.
* Obsolete ``src/prezento/test_main.py`` duplicate test file inside the
  package directory (superseded by ``tests/test_main.py``).

v1.1.1 (2026-06-30)
-------------------

* New CLI flag: ``-d`` / ``--outdir DIR`` for a self-contained output
  folder (copied resources, ``index.html``, resource manifest).

v1.1.0 (2026-06-10)
-------------------

**Added**

* ``komento`` directive — private presenter notes for the b6plus
  console (``section.comment``).
* ``step`` class on ``grafo`` SVG so parts of a diagram can appear
  incrementally.

**Changed**

* Renamed the Graphviz directive from ``yographviz`` to ``grafo``.
  Existing slides using ``.. yographviz::`` **must** be updated.
* Improved HTML ``<title>`` handling from the ``prezento`` directive.
* Pillow is a required dependency so image ``:scale:`` / ``:width:`` /
  ``:height:`` work.
* Renamed the reveal concept from *substep* to *step*.

**Fixed**

* docutils settings crashes when scaling images.
* Step expansion for PDF handouts.
* Minor CSS / HTML structure.

**Removed**

* Legacy CSS transforms that existed only as an image-scaling
  workaround.

v1.0.4 (2026-06-08)
-------------------

**Fixed**

* Slide numbering on by default for b6plus presentations. Thanks to
  Bert Bos (W3C), author of b6plus, for the suggestion.

v1.0.3 (2026-06-04)
-------------------

**Added**

* Reference ``assets`` folder under ``tools/``.
* ``slido_ls.py`` LSP server so Kate/Geany can list ``slido`` symbols.

**Fixed**

* ``:scale:`` on the standard ``image`` directive.
* Pillow added to package dependencies.

**Removed**

* ``tools/rst2tags4geany.py``

v1.0.1 (2026-05-31)
-------------------

**Changed**

* Output filenames were renamed in this intermediate release
  (``*.html``, ``*.substep.pdf.html``). Current code (v1.1.x+) uses
  ``*.concise4pdf.html``, ``*.step4pdf.html``, and
  ``*.presentation.html``.
* README and documentation improvements.

**Added**

* Better CLI error handling.

v1.0.0 (2026-05-30)
-------------------

First official release of **prezento**, a rewrite of
``prezentprogramo``.

**Major features**

* Modern docutils (no deprecated APIs)
* ``.. slido::`` (replacing old ``.. slide::``)
* Reveal system via ``:class: substep`` (now ``step``)
* Three output modes: concise HTML, step-expanded HTML, b6plus
  presentation
* ``yographviz`` (now ``grafo``) for Graphviz
* ``src/`` packaging layout
* Custom CSS and JavaScript

**Technical**

* impress.js → **b6plus**
* GPLv3
