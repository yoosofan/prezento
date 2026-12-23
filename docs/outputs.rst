Output targets
==============

One source file can produce up to three HTML documents plus an optional
standalone folder.

Concise handout (``*.concise4pdf.html``)
----------------------------------------

Flattened document: every incremental item is visible. Optimised for:

* student printouts
* screen readers
* a single-pass PDF

Slides are ``<section class="slide">`` with a slide-number footer.
Full-width layout CSS and zero-specificity ``@media print`` rules
(landscape ``@page``, ``print-color-adjust: exact``, page breaks between
slides) are injected automatically.

This is the default ``-o`` target. Use ``--no-comments`` to strip
``komento`` speaker notes from the handout.

Step handout (``*.step4pdf.html``)
----------------------------------

Enabled with ``-s`` / ``--step``.

The engine walks each ``slido`` that contains ``step`` nodes (ignoring
``komento`` blocks), assigns a reveal index, and **deep-clones** the
slide once per index. Nodes with a higher index receive ``step-hidden``
(``opacity: 0``). Printing this file yields a flip-book: page *k* of a
slide matches the projector after *k* clicks.

Slides without steps are emitted once.

Interactive presentation (``*.presentation.html``)
--------------------------------------------------

b6plus projector mode.

* Base full-width and b6plus visibility CSS are emitted **first**,
  followed by user ``:css:`` stylesheets so user rules win the CSS
  cascade cleanly.
* ``b6plus.js`` (default ``assets/b6plus.js``, customizable via
  ``:b6plus:`` or ``--b6plus-url``) and user ``:js:`` scripts are loaded
  with ``defer``.
* A lightweight ES2023+ boot snippet invokes
  ``globalThis.b6plus?.init?.()`` via ``queueMicrotask`` on
  ``DOMContentLoaded``.
* ``step`` classes (including inside ``grafo`` SVGs) are rewritten to
  ``incremental``.
* ``komento`` blocks become ``<section class="comment">`` and are never
  marked ``incremental``.

Keyboard (b6plus)
~~~~~~~~~~~~~~~~~

======= ===========================================================
Key     Action
======= ===========================================================
``A``   Enter / leave slide (projection) mode
``Esc`` Leave slide mode
``→``   Next slide or next incremental (also Space)
``←``   Previous
Home    First slide (End = last)
``F``   Fullscreen (also F1)
``2``   Open second window (notes / preview)
``C``   Table of contents (slide mode) or notes (index mode)
``D``   Dark mode (if the stylesheet supports it)
``W``   Draw on the current slide
``?``   List commands
======= ===========================================================

Start in slide mode with ``?full`` on the URL. Jump to a slide with
``#id`` or ``#N``.

These keys come from b6plus, not from prezento. See the
`b6plus documentation <https://www.w3.org/Talks/Tools/b6plus/>`_.

Standalone folder (``-d`` / ``--outdir``)
-----------------------------------------

Creates a self-contained directory containing:

* ``index.html`` — same content as ``*.presentation.html``
* ``<name>.concise4pdf.html`` — concise print handout
* ``<name>.step4pdf.html`` — included when ``-s`` / ``--step`` is passed
* copies of local images, CSS, CSS ``url(...)`` assets (fonts, icons,
  background images), JS, ``.. include::`` files, and ``b6plus.js``
* ``list_of_resources.txt`` — plain-text manifest recording source
  modification times and file sizes

Combine with ``--outdir-only`` to avoid writing loose HTML files next to
the source, and ``--if-changed`` to skip rebuilding when
``list_of_resources.txt`` confirms no tracked file has changed. Existing
unrelated files in the directory are not deleted.

Use this to copy a lecture onto a USB drive or an air-gapped machine.

HTML structure (presentation)
-----------------------------

A compiled slide looks conceptually like::

    <section class="slide t2c" id="paging-hw">
      <h2>Paging Hardware</h2>
      ...
      <div class="slide-number">3</div>
    </section>
    <section class="comment">
      Speaker notes...
    </section>

b6plus treats ``class="slide"`` as a slide boundary and
``class="comment"`` as notes.

CSS injected by prezento
------------------------

* Full-width ``body`` / ``header`` / ``footer`` using CSS logical
  properties (all targets).
* Zero-specificity ``@media print`` handout rules (concise and step
  targets).
* ``.step-hidden { opacity: 0; }`` (step target).
* Nested b6plus rules hiding inactive ``.next``, ``.incremental > *``,
  and ``.overlay > *`` while ``body.full`` (presentation target).
