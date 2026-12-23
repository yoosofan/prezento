Frequently asked questions
==========================

Why does ``rst2html`` work without Pillow, but prezento needs it?
-----------------------------------------------------------------

``rst2html`` (and ``rst2html5``) construct a full docutils settings
object. Image ``:scale:``, ``:width:``, and ``:height:`` then either
work (if Pillow is installed) or emit a warning.

prezento uses a **custom HTML5 writer**. Until v1.0.3 the writer did not
pass complete settings, so scaled images crashed with
``AttributeError: Values has no attribute file_insertion_enabled``.
That is fixed. Pillow is a **hard dependency** so ``:scale:`` succeeds
instead of warning.

The warning *“Cannot scale image!  Requires Python Imaging Library.”* is a
docutils **WARNING** (level 2). prezento defaults ``halt_level`` to
``ERROR`` (unless ``--strict`` is passed) and installs Pillow so the
warning does not appear in a normal install.

Why does Esbonio fail on my lecture ``.rst`` files?
---------------------------------------------------

`Esbonio <https://github.com/swyddfa/esbonio>`_ is an LSP for **Sphinx
projects**. It expects a ``conf.py``, a Sphinx application, and a
configured Python environment. Standalone lecture files that start with
``.. prezento::`` / ``.. slido::`` are not Sphinx documents, so Esbonio
often never finishes initialising.

Use :doc:`tools` — ``tools/slido_ls.py`` — instead. It only needs the
RST text and Python 3.12+ stdlib.

Why is the Geany symbols sidebar empty?
---------------------------------------

Geany’s built-in **Symbols** sidebar is ctags-based and does not
understand ``slido``. A dedicated ``rst2tags4geany.py`` helper existed
briefly and was **removed in v1.0.3**. Enable the **LSP Client** plugin,
configure ``slido_ls.py`` under the **case-sensitive** INI section
``[reStructuredText]`` (see :doc:`tools`), click **Restart All Servers**,
and open the **LSP Symbols** sidebar tab.

Note that **LSP is disabled by default outside projects**: unless you
explicitly enable LSP per project or set ``enable_by_default=true`` and
``use_without_project=true`` (along with ``document_symbols_enable=true``)
under ``[all]``, Geany never starts any server for standalone ``.rst``
files.

The presentation HTML is blank / keys do nothing
------------------------------------------------

The projector file loads ``assets/b6plus.js`` with a **relative** path
(unless overridden via ``:b6plus:`` or ``--b6plus-url``). If that file
is missing, the HTML still opens but slide mode never starts.

* Copy ``b6plus.js`` next to the HTML (see :doc:`installation`).
* Or rebuild with ``-d outdir`` so prezento copies local assets,
  including ``b6plus.js`` when it can find it.
* Press ``A`` to enter slide mode (b6plus does not start in fullscreen
  by default). Add ``?full`` to the URL to start in slide mode.

``.. yographviz::`` does nothing
--------------------------------

The directive was renamed to ``grafo`` in **v1.1.0**. Update existing
decks. There is no compatibility alias (``slido_ls.py`` flags it with a
warning diagnostic).

What happened to ``substep``?
-----------------------------

v1.1.0 renamed the reveal concept from *substep* to **step**. Mark
incremental content with ``:class: step`` or put ``:step:`` on the
``slido``. Output of ``-s`` is ``*.step4pdf.html`` (not
``*.substep4pdf.html``).

How do I get a PDF?
-------------------

prezento does not embed a PDF engine. Open ``*.concise4pdf.html`` or
``*.step4pdf.html`` in a modern browser (Firefox, Chrome, or Opera),
print, and save as PDF. Landscape orientation and background graphics
are hinted automatically via ``@media print`` CSS. See :doc:`usage`.

Which Python and browser versions are supported?
------------------------------------------------

* **Python:** 3.12 and newer (3.12–3.15).
* **Browsers:** Modern standard browsers (Firefox, Chrome, and Opera
  within the past 1–2 years). Legacy browsers older than 2 years are not
  targeted.

Can I still use Hovercraft positioning (``:data-x:``, SVG paths)?
-----------------------------------------------------------------

No. b6plus is a **linear** slide engine. prezento does not implement
impress.js pan/rotate/zoom. If you need a 3-D canvas of slides, keep
using Hovercraft. If you need printable lecture slides with incremental
reveals, prezento is the successor.

How does ``--outdir`` interact with ``-s``, ``-np``, ``--outdir-only``, and ``--if-changed``?
---------------------------------------------------------------------------------------------

* ``-d`` / ``--outdir`` always writes ``index.html`` (presentation),
  ``<name>.concise4pdf.html``, copied local resources (including CSS
  ``url(...)`` assets), and ``list_of_resources.txt``.
* Passing ``-s`` / ``--step`` also writes ``<name>.step4pdf.html`` into
  the standalone folder.
* Passing ``--outdir-only`` skips writing loose HTML files next to the
  source ``.rst`` file.
* Passing ``--if-changed`` skips rebuilding the folder when
  ``list_of_resources.txt`` shows no tracked files have changed.
