Using prezento
==============

Basic invocation
----------------

.. code-block:: bash

   prezento your_slides.rst

By default this writes two files in the same directory as the source:

* ``your_slides.concise4pdf.html`` — all content visible (print / PDF)
* ``your_slides.presentation.html`` — b6plus interactive deck

You can also pass multiple ``.rst`` files in a single command:

.. code-block:: bash

   prezento os.mem.rst os.paging.rst

Command line
------------

.. code-block:: text

   prezento [-h] [-o OUTPUT] [-s] [-np] [-d OUTDIR] [--outdir-only]
            [--if-changed] [--no-comments] [--b6plus-url B6PLUS_URL]
            [--strict] [-q] [-V] input_file [input_file ...]

Positional arguments
~~~~~~~~~~~~~~~~~~~~

``input_file``
    One or more paths to reStructuredText presentation source files.

Optional arguments
~~~~~~~~~~~~~~~~~~

``-h``, ``--help``
    Show help and exit.

``-o OUTPUT``, ``--output OUTPUT``
    Custom output path for the concise PDF HTML file (single input file
    only). Defaults to ``<basename>.concise4pdf.html``.

``-s``, ``--step``
    Also write ``<basename>.step4pdf.html``: each incremental reveal
    becomes its own cloned slide for flip-book PDF printing. When used
    with ``-d`` / ``--outdir``, the step handout is also written into the
    standalone folder.

``-np``, ``--no-presentation``
    Skip writing ``<basename>.presentation.html`` next to the source file.

``-d DIR``, ``--outdir DIR``
    Build a self-contained directory holding ``index.html`` (same content
    as the presentation HTML), ``<name>.concise4pdf.html`` (plus
    ``<name>.step4pdf.html`` when ``-s`` is passed), copies of local
    images, CSS, CSS ``url(...)`` assets, JS, ``.. include::`` files, and
    ``b6plus.js``, plus a ``list_of_resources.txt`` manifest.

    When multiple input files are passed with ``-d``, each deck is written
    into its own ``DIR/<stem>/`` subdirectory. Pre-existing unrelated
    files in ``DIR`` are not deleted.

``--outdir-only``
    Must be used with ``-d`` / ``--outdir``. Writes outputs only inside
    the standalone folder without creating loose HTML files next to the
    source ``.rst`` file.

``--if-changed``
    Used with ``-d`` / ``--outdir``. Compares ``list_of_resources.txt``
    against the current source file and tracked local resources, skipping
    rebuilds when nothing has changed.

``--no-comments``
    Omit ``.. komento::`` presenter notes from concise and step PDF
    handout HTML outputs (notes are always kept in ``*.presentation.html``
    for b6plus).

``--b6plus-url URL``
    Override the ``b6plus.js`` path or URL (defaults to
    ``assets/b6plus.js``, or the ``:b6plus:`` option on ``.. prezento::``).

``--strict``
    Treat Docutils warnings as fatal errors.

``-q``, ``--quiet``
    Suppress informational progress messages.

``-V``, ``--version``
    Print the installed ``prezento`` version and exit.

Examples
--------

Generate everything including the step handout::

    prezento os.paging.rst -s

Custom concise filename, no projector file, omitting speaker notes::

    prezento os.paging.rst -o handout.html --no-presentation --no-comments

Pack a portable folder only (skipping rebuild if unchanged)::

    prezento os.paging.rst -s -d dist/os-paging --outdir-only --if-changed

Compile multiple lecture decks into per-deck standalone folders::

    prezento os.*.rst -d dist --outdir-only --if-changed

Convert to PDF
--------------

prezento does not embed a PDF engine. Open the concise (or step) HTML in
a modern browser and print:

1. Open ``*.concise4pdf.html`` (or ``*.step4pdf.html``).
2. Print → Save as PDF.
3. Verify **landscape** orientation (pre-configured via ``@page``) and
   **background graphics** (pre-hinted via ``print-color-adjust: exact``).

The step HTML is a long sequence of pages: one printed page per reveal
state, matching what the audience saw after each click.

Python API
----------

.. code-block:: python

   from prezento import (
       build_standalone_folder,
       is_standalone_folder_stale,
       publish_to_html,
   )

   html_bytes = publish_to_html(
       source_rst,
       output_type="standard",  # "standard" | "step" | "presentation"
       source_path="lecture.rst",
       include_comments=True,
       b6plus_url=None,
       strict=False,
   )

``publish_to_html`` returns UTF-8 encoded HTML (``bytes``).

Typical lecture workflow
------------------------

1. Author ``course.topic.rst`` with ``.. prezento::`` and ``.. slido::``.
2. Run ``prezento course.topic.rst -s``.
3. Rehearse ``course.topic.presentation.html`` in a browser (press
   ``A`` to enter slide mode — see :doc:`outputs`).
4. Print ``course.topic.concise4pdf.html`` for students, or the step
   file if you want a click-accurate handout.
