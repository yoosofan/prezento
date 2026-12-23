Custom directives
=================

prezento registers four RST directives on import of ``prezento.main``.

``prezento``
------------

Document-level configuration. Place it near the top of the file (if
multiple ``.. prezento::`` blocks appear — for example via
``.. include::`` — their options are merged in order). It produces no
visible node; options are stored on ``document.presentation_config``.

.. code-block:: rst

   .. prezento:: Operating Systems - Paging (By Ahmad Yoosofan)
      :css: ./assets/style.css, ./assets/print.css
      :js: ./assets/custom.js
      :b6plus: ./assets/b6plus.js
      :width: 1280
      :height: 720

**Arguments**
    Optional title. Becomes the HTML ``<title>`` (escaped safely). If
    omitted, prezento falls back to the input filename stem.

**Options**

============= ========================================================
Option        Meaning
============= ========================================================
``:css:``     Comma-separated stylesheet paths/URLs, injected as
              ``<link rel="stylesheet" href="...">``.
``:js:``      Comma-separated script paths/URLs, injected as
              ``<script src="..." defer></script>``.
``:b6plus:``  Custom path or URL for ``b6plus.js`` (defaults to
              ``assets/b6plus.js``; overridden by ``--b6plus-url``).
``:width:``   Optional slide geometry metadata.
``:height:``  Optional slide geometry metadata.
============= ========================================================

``slido``
---------

Hard boundary for one slide. Content **must** be indented.

.. code-block:: rst

   .. slido:: Paging Hardware
      :id: paging-hw
      :class: t2c step

      .. image:: os/img/memory/paging_hardware.png
         :align: center
         :height: 320px

**Arguments**
    Optional slide title, rendered as ``<h2>`` inside
    ``<section class="slide">``.

**Options**

============= ========================================================
Option        Meaning
============= ========================================================
``:id:``      HTML id on the ``<section>``. Stable CSS/JS hooks.
``:class:``   Extra classes on the section (layout helpers such as
              ``t2c``, ``n2c``, plus ``step`` for incremental children).
``:step:``    Flag. Treat children of the slide (except titles and
              ``komento`` notes) as successive incrementals.
============= ========================================================

Empty title
~~~~~~~~~~~

``.. slido::`` with no argument is valid (title-less figure slides).
``slido_ls.py`` lists them as numbered untitled slides.

``grafo``
---------

Embed Graphviz DOT as inline SVG. Replaces the old name
``yographviz`` (v1.1.0). Update existing decks; there is no alias.
Identical diagrams are cached in memory across output targets so
Graphviz only compiles each unique graph once per run.

.. code-block:: rst

   .. grafo::
      :align: center
      :scale: 110%
      :alt: Virtual to physical address translation
      :name: paging-hw-graph
      :class: diagram

      digraph PagingHW {
          rankdir=LR;
          CPU -> Logical [label="Generates"];
          Logical -> PageTable [label="Index"];
          PageTable -> Physical [label="Frame"];
      }

**Options**

============= ========================================================
Option        Meaning
============= ========================================================
``:align:``   ``left``, ``center`` (default), or ``right`` (validated).
``:class:``   Extra classes on the wrapping ``div.graphviz-container``.
``:width:``   Written onto the ``<svg>`` (Graphviz ``pt`` size is
              stripped first so your value takes effect).
``:height:``  Same for height.
``:scale:``   Positive zoom percentage (e.g. ``120`` or ``120%``),
              rendered via standard CSS ``zoom``.
``:alt:``     Accessible ARIA label
              (``role="img" aria-label="..."``).
``:name:``    Docutils reference name and HTML ``id``.
``:target:``  Wraps the inline SVG in ``<a href="...">``.
============= ========================================================

DOT edges or nodes may carry ``class="step"`` so parts of the diagram
appear incrementally in b6plus (rewritten to ``incremental`` in
presentation mode only).

The Graphviz ``dot`` CLI must be installed. Rendering errors emit a
Docutils warning with the exact source line number and embed an escaped
HTML error comment (aborting only under ``--strict``).

``komento``
-----------

Speaker-only notes (v1.1.0).

.. code-block:: rst

   .. komento::
      :class: aside
      :id: note-tlb

      Remind them that TLB is *not* a data cache.

Rendered as ``<section class="comment">``. In presentation HTML, b6plus
shows this in the notes / second window, not on the projector. Pass
``--no-comments`` to omit ``komento`` blocks from concise and step PDF
handouts.

**Options:** ``:class:``, ``:id:``.

Standard docutils directives
----------------------------

Everything else is ordinary docutils: ``image``, ``figure``, ``math``,
``code``, ``csv-table``, ``container``, ``class``, ``raw``, ``include``,
``role``, etc.

Image scaling requires Pillow. Without it, docutils warns
“Cannot scale image! Requires Python Imaging Library.” prezento lists
Pillow as a hard dependency so ``:scale:`` works.

Migration notes
---------------

* ``.. yographviz::`` → ``.. grafo::``
* class ``substep`` → ``step`` (``_b6_transform`` looks for ``step``)
* Hovercraft ``----`` slide separators are **not** used. Use
  ``.. slido::``.
* Hovercraft ``.. note::`` presenter notes → ``.. komento::``
  (``note`` remains the standard admonition).
* Hovercraft ``:data-x:`` / SVG path positioning has no equivalent.
