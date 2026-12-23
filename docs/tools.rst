Editor tools
============

Language server (``slido_ls.py``)
---------------------------------

``tools/slido_ls.py`` is a lightweight **LSP 3.17** Language Server
tailored for ``prezento`` presentations and standalone reStructuredText
files.

The script requires Python 3.12+, uses **only the Python standard
library** (zero external dependencies), and is kept under ``tools/`` so
the core package stays minimal. Clone the repository or copy the file.

Capabilities
~~~~~~~~~~~~

* **Document Symbols** (``textDocument/documentSymbol``):

  * In **presentation mode** (files containing ``.. prezento::`` or
    ``.. slido::``), emits a top-level ``prezento`` header symbol and
    sequentially numbered ``(n) Title`` / ``(n) [Untitled Slide]``
    symbols with full-body ranges (supporting editor breadcrumbs and
    sticky scroll) and nested ``grafo`` and ``komento`` child symbols.
  * In **standard RST mode**, extracts hierarchical section trees for
    both underline and overline+underline headings across all standard
    Docutils adornment characters.

* **Code Folding** (``textDocument/foldingRange``): folds slides,
  ``grafo`` / ``komento`` blocks, and RST sections.
* **Autocompletion** (``textDocument/completion``): suggests
  ``prezento`` directives after ``..``, valid options after ``:``, and
  ``left`` / ``center`` / ``right`` for ``grafo :align:``.
* **Hover Documentation** (``textDocument/hover``): inline Markdown
  documentation for ``prezento``, ``slido``, ``grafo``, ``komento``, and
  their options.
* **Real-time Diagnostics** (``textDocument/publishDiagnostics``): flags
  deprecated ``.. yographviz::``, unknown directive options, invalid
  ``grafo :align:`` / ``:scale:`` values, and duplicate slide ``:id:``
  attributes.
* **Strict LSP 3.17 Transport**: full JSON-RPC 2.0 multi-header framing,
  exact UTF-8 byte lengths, UTF-16 character offsets (safe for Farsi,
  Esperanto, and emoji), ``--stdio`` flag, and clean ``shutdown`` /
  ``exit`` lifecycle handling.

Why not Esbonio?
~~~~~~~~~~~~~~~~

`Esbonio <https://github.com/swyddfa/esbonio>`_ is an excellent LSP for
**Sphinx projects**. Standalone lecture files (no ``conf.py``, custom
``slido`` / ``grafo`` / ``komento``) often fail to initialise it.
``slido_ls.py`` only needs the RST text and Python 3.12+.

Kate
~~~~

1. Make the script executable::

       chmod a+x tools/slido_ls.py

2. Settings → Configure Kate → Plugins → enable **LSP Client**.
3. LSP Client → **User Server Settings**::

       {
           "servers": {
               "rst": {
                   "command": ["/absolute/path/to/prezento/tools/slido_ls.py"],
                   "rootIndicationFileNames": [],
                   "highlightingModeRegex": "^reStructuredText$"
               }
           }
       }

Neovim
~~~~~~

In ``init.lua`` or ``ftplugin/rst.lua``::

    vim.api.nvim_create_autocmd("FileType", {
        pattern = "rst",
        callback = function()
            vim.lsp.start({
                name = "slido-ls",
                cmd = { "/absolute/path/to/prezento/tools/slido_ls.py", "--stdio" },
                root_dir = vim.fs.root(0, { ".git", "pyproject.toml" }),
            })
        end,
    })

Geany
~~~~~

Geany’s built-in ctags sidebar does not understand ``slido``. Use the
`geany-lsp <https://github.com/techee/geany-lsp/>`_ plugin.

1. Tools → Plugin Manager → enable **LSP Client**.
2. Tools → LSP Client → **User Configuration**.
3. Add or merge (``[reStructuredText]`` is **case-sensitive** and must
   match ``geany --ft-names``)::

       [all]
       enable_by_default=true
       use_without_project=true
       use_outside_project_dir=true
       document_symbols_enable=true

       [reStructuredText]
       cmd=/absolute/path/to/prezento/tools/slido_ls.py --stdio

4. Tools → LSP Client → **Restart All Servers**.

The **LSP Symbols** sidebar tab (separate from Geany’s built-in ctags
**Symbols** tab) then lists numbered slides, nested diagrams, and
speaker notes.

.. note::

   **LSP is disabled by default outside projects:** Unless you explicitly
   enable LSP per project or set ``enable_by_default=true`` and
   ``use_without_project=true`` under ``[all]``, Geany never starts any
   server for standalone ``.rst`` files.

Visual Studio Code
~~~~~~~~~~~~~~~~~~

VS Code has no built-in way to run an arbitrary LSP binary. One option
is the `LSP Config <https://marketplace.visualstudio.com/items?itemName=pepebecker.vscode-lsp-config>`_
extension::

    {
        "lsp-config.servers": {
            "prezento-slido": {
                "command": ["/absolute/path/to/prezento/tools/slido_ls.py", "--stdio"],
                "filetypes": ["restructuredtext"]
            }
        }
    }

Helper scripts
--------------

``tools/build.sh``
    Packaging / deployment helper for maintainers.

``tools/clean.sh``
    Safe cleanup script for Python caches, build artifacts, and editor
    swap files (preserves ``.git`` and tracked dotfiles).

``tools/readme.rst``
    Longer notes for the tools directory, including a ``prz`` bash
    alias that tab-completes only ``*.rst`` files::

        alias prz="prezento"
        complete -f -X '!*.rst' -o default prz
