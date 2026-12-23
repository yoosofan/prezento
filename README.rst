======================================
prezento — Modern RST Slide Generator
======================================

**prezento** is an advanced, offline-first slide generator designed to convert standard reStructuredText (RST) documents into semantic, interactive HTML5 presentations and print-ready educational handouts.

Born out of the necessity for robust lecture material generation, `prezento` is a complete architectural rewrite of `prezentprogramo` (a historical fork of Hovercraft). It requires **Python 3.12+**, targets modern standard browsers (recent Firefox, Chrome, and Opera), and uses the W3C `b6plus <https://www.w3.org/Talks/Tools/b6plus/>`_ presentation framework.

.. image:: https://img.shields.io/badge/License-GPLv3-blue.svg
   :target: LICENSE.txt

.. image:: https://readthedocs.org/projects/prezento/badge/?version=latest
   :target: https://prezento.readthedocs.io/en/latest/
   :alt: Documentation Status

Full documentation is available at https://prezento.readthedocs.io/en/latest/.

.. contents:: Table of Contents
   :depth: 2

Features
========

* **Semantic RST Authoring:** Define slides using clean, human-readable structural text without manual HTML/DOM manipulation.
* **Granular Step-by-Step Expansion:** An AST unrolling engine that creates frame-by-frame PDF handouts mirroring your live presentation clicks.
* **Native Graphviz Integration:** Embed vector diagrams directly in your slides using the custom ``grafo`` directive, with in-memory SVG caching, standard CSS ``zoom`` scaling, ARIA ``:alt:`` labels, and ``:target:`` links.
* **Presenter Console Support:** Private speaker notes injected seamlessly into the `b6plus` presenter dashboard via the ``komento`` directive (and optionally stripped from PDF handouts with ``--no-comments``).
* **Offline-First & Portable Folders:** Zero runtime reliance on external CDNs. Build self-contained portable directories with ``-d`` / ``--outdir`` (automatically copying images, CSS, CSS ``url(...)`` fonts/assets, JS, ``.. include::`` files, and ``b6plus.js``, tracked via ``list_of_resources.txt`` with ``--if-changed`` incremental rebuilds).
* **Multi-Format Generation:** Compiles one or more source decks into live presentations, print-ready flat handouts (with built-in ``@media print`` rules), and frame-by-frame step handouts.

Why prezento?
=============

The original `prezentprogramo` relied heavily on `impress.js`. While visually impressive, `impress.js` introduced immense structural DOM complexities that made generating clean, static PDF handouts highly problematic. After years of field-testing in university lecture settings, `prezento` was redesigned from scratch to solve these fundamental limitations:

* **Strict Decoupling:** Complete separation of static HTML5 layout generation from the interactive JavaScript presentation layer.
* **Modernized Docutils Pipeline:** Eradication of deprecated Docutils APIs in favor of clean HTML5 translators and native node visiting.
* **Framework Migration:** Transitioning to **b6plus**, a lightweight, standards-compliant presentation engine maintained by the W3C presentation community.

Sample Slides
=============

Real-world examples of prezento in use are located here:

https://github.com/yoosofan/slide

The following samples show more details for learning and using prezento.

Sample 1
--------
* `rst input source <https://github.com/yoosofan/slide/blob/main/os.paging.rst>`_
    * `download <http://yoosofan.github.io/slide/os.paging.rst>`_
* `presentation output html <https://yoosofan.github.io/slide/os.paging.presentation.html>`_
    * `download <https://github.com/yoosofan/slide/blob/main/os.paging.presentation.html>`_
* `output of concise html for pdf <https://yoosofan.github.io/slide/os.paging.concise4pdf.html>`_
    * `download <https://github.com/yoosofan/slide/blob/main/os.paging.concise4pdf.html>`_
* `output of step html for pdf <https://yoosofan.github.io/slide/os.paging.step4pdf.html>`_
    * `download <https://github.com/yoosofan/slide/blob/main/os.paging.step4pdf.html>`_

Sample 2
--------
* `rst input source <https://github.com/yoosofan/slide/blob/main/db.sql2.rst>`_
    * `download <http://yoosofan.github.io/slide/db.sql2.rst>`_
* `presentation output html <https://yoosofan.github.io/slide/db.sql2.presentation.html>`_
    * `download <https://github.com/yoosofan/slide/blob/main/db.sql2.presentation.html>`_
* `output of concise html for pdf <https://yoosofan.github.io/slide/db.sql2.concise4pdf.html>`_
    * `download <https://github.com/yoosofan/slide/blob/main/db.sql2.concise4pdf.html>`_
* `output of step html for pdf <https://yoosofan.github.io/slide/db.sql2.step4pdf.html>`_
    * `download <https://github.com/yoosofan/slide/blob/main/db.sql2.step4pdf.html>`_

Assets Requirement
==================

The generated presentation HTML requires the following asset (customizable via ``:b6plus:`` or ``--b6plus-url``):

* ``assets/b6plus.js``: b6plus JavaScript library for on-screen presentation

**Important**: After generating HTML files, place an ``assets/`` folder next to them containing this file (or use ``-d`` / ``--outdir`` to copy it automatically into a standalone folder).

These assets are taken from the `b6plus <https://www.w3.org/Talks/Tools/b6plus/slides.zip>`_ project. You can update them whenever a newer version is released, or download them from `my slides <https://github.com/yoosofan/slide/tree/main/assets>`_.

Installation
============

Requires **Python 3.12 or newer**.

.. code:: sh

    pip install prezento

From source (recommended during active development):

.. code-block:: bash

    git clone https://github.com/yoosofan/prezento.git
    cd prezento
    pip install -e .

Usage
=====

Basic usage:

.. code-block:: bash

    prezento your_slides.rst

This generates two output files in the same directory:

* ``your_slides.concise4pdf.html`` — Standard print-friendly version
* ``your_slides.presentation.html`` — b6plus interactive version

Common options:

.. code-block:: bash

    prezento input.rst -o handout.html               # Custom concise HTML output path
    prezento input.rst -s                            # Also generate input.step4pdf.html
    prezento input.rst -np                           # Skip input.presentation.html
    prezento input.rst -d dist/deck --outdir-only    # Self-contained folder only
    prezento input.rst -s -d dist/deck --if-changed  # Incremental standalone build
    prezento input.rst --no-comments                 # Omit komento notes from PDF handouts
    prezento input.rst --b6plus-url vendor/b6plus.js # Custom b6plus.js path or URL
    prezento os.*.rst -d dist --outdir-only          # Batch compile multiple decks

Convert to PDF
--------------

Open ``*.concise4pdf.html`` (or ``*.step4pdf.html``) in a modern browser (Firefox, Chrome, or Opera) and print to PDF. Landscape orientation and background graphics are pre-configured via ``@media print`` CSS.

Output Targets Pipeline
=======================

A single execution of `prezento` generates up to three distinct HTML outputs plus an optional standalone folder:

1. **Concise Handout Mode (``*.concise4pdf.html``)**
   Outputs a flattened, continuous HTML document. All incremental steps are visible immediately. Optimized for quick student reference, screen readers, and single-pass PDF printing.

2. **Step Handout Mode (``*.step4pdf.html``)**
   Powered by an AST deep-cloning engine. Any slide containing progressive steps is cloned once per reveal index, assigning ``step-hidden`` to later items. Printing to PDF produces a flip-book matching your live clicks.

3. **Interactive Presentation Mode (``*.presentation.html``)**
   The dynamic projector mode driven by `b6plus`. Maps ``step`` semantics (including inside ``grafo`` SVGs) to ``incremental`` classes and routes ``komento`` blocks into ``<section class="comment">``.

4. **Standalone Folder Mode (``-d`` / ``--outdir``)**
   Bundles ``index.html``, ``<name>.concise4pdf.html`` (plus ``<name>.step4pdf.html`` when ``-s`` is passed), all local images, CSS, CSS ``url(...)`` fonts/assets, JS, ``.. include::`` files, ``b6plus.js``, and a ``list_of_resources.txt`` manifest for ``--if-changed`` rebuild detection.

Syntax and File Structure
=========================

Presentations are written as standard `.rst` files. Start with the ``prezento`` directive to establish global metadata, followed by indented ``slido`` blocks.

.. code:: rst

    .. prezento:: Advanced Memory Management (By Dr. Turing)
       :css: assets/theme.css
       :js: assets/custom_interactions.js
       :b6plus: assets/b6plus.js

    .. slido:: Introduction to Paging
       :id: slide-paging-intro

       Paging eliminates external fragmentation by dividing physical memory into fixed-sized blocks.

       * Block size is defined by the hardware.
       * Typical sizes range from 4 KB to 8 KB.

    .. slido:: The Translation Look-aside Buffer (TLB)
       :class: custom-slide-bg
       :step:

       The TLB is a specialized hardware cache for page table entries.

       #. CPU generates a logical address.
       #. The page number is sent to the TLB.
       #. If a **TLB Hit** occurs, the frame is returned immediately.
       #. If a **TLB Miss** occurs, a memory access is required.

Custom Directives Reference
===========================

`prezento` extends docutils with presentation-specific domain hooks:

``prezento``
------------
Sets document-level metadata: presentation title (argument), ``:css:``, ``:js:``, ``:b6plus:``, ``:width:``, and ``:height:``.

``slido``
---------
Defines a hard boundary for a new slide. All content belonging to the slide must be indented under the directive.

* **Options:**

  * ``:id:`` Binds an explicit HTML ID to the slide section.
  * ``:class:`` Applies custom CSS classes to the slide container.
  * ``:step:`` A boolean flag instructing the engine to treat child elements (excluding titles and ``komento`` blocks) as progressive incremental steps.

``grafo``
---------
Embeds vector diagrams via Graphviz DOT syntax as inline ``<svg>`` (cached in memory across outputs).

* **Options:** ``:align:`` (``left``/``center``/``right``), ``:scale:`` (positive percentage rendered via standard CSS ``zoom``), ``:width:``, ``:height:``, ``:class:``, ``:alt:`` (ARIA label), ``:name:`` (HTML ``id``), and ``:target:`` (hyperlink wrapper). Internal ``class="step"`` attributes inside the DOT graph are converted to ``incremental`` in presentation mode.

.. code:: rst

    .. grafo::
       :align: center
       :scale: 120%

       digraph G {
           node [shape=box];
           "Logical Address" -> "Page Table" [class="step"];
           "Page Table" -> "Physical Memory" [class="step"];
       }

``komento``
-----------
Establishes a private presenter notes block wrapped in ``<section class="comment">``. The `b6plus` engine hides it from the projector view and displays it on the speaker's control monitor.

.. code:: rst

    .. slido:: Addressing Hardware

       * Page Offset (d)
       * Page Number (p)

       .. komento::

          Make sure to write the formula "m - n" on the whiteboard before switching to the next slide.

Project Structure (Development)
===============================

.. code-block:: text

    prezento/
    ├── .readthedocs.yaml
    ├── pyproject.toml
    ├── README.rst
    ├── LICENSE.txt
    ├── src/
    │   └── prezento/
    │       ├── __init__.py
    │       └── main.py          # Core translation pipeline & CLI entry point
    ├── tests/
    │   ├── test_main.py         # Compiler & CLI unit tests
    │   └── test_slido_ls.py     # LSP server unit tests
    ├── docs/
    │   ├── conf.py              # Sphinx / Read the Docs configuration
    │   ├── index.rst
    │   └── CHANGELOG.rst        # Version history and migration notes
    └── tools/
        ├── readme.rst
        ├── slido_ls.py          # LSP 3.17 Language Server for IDEs and editors
        ├── build.sh             # Packaging and deployment script
        └── clean.sh             # Safe build/cache cleanup utility

Contributing
============

Contributions from the educational and open-source communities are highly encouraged. Run the test suite with:

.. code-block:: bash

    python3 -m unittest discover -s tests -v

You can assist by:

* Opening detailed issues for rendering bugs or feature requests.
* Submitting Pull Requests to enhance the HTML5 translator logic or add new directive capabilities.
* Testing the pipeline against complex academic slide decks to identify edge-case layout breaks.

License
=======

This project is licensed under the **GNU General Public License v3.0 or later** (GPL-3.0-or-later).

See the ``LICENSE.txt`` file in the repository root for the full license text.

Acknowledgments
===============

* Architecture heavily inspired by `Hovercraft <https://github.com/regebro/hovercraft>`_ and the historical framework of `prezentprogramo <https://github.com/yoosofan/prezentprogramo>`_.
* Interactive projector routing powered by the W3C `b6plus <https://www.w3.org/Talks/Tools/b6plus/>`_ framework.
* Structural tree manipulation built on top of the Python `docutils <https://docutils.sourceforge.io/>`_ engine.

Author
======

**Ahmad Yoosofan**

- GitHub: https://github.com/yoosofan
- Slides: https://github.com/yoosofan/slide
