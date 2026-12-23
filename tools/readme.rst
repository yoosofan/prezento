=============================
Prezento Developer Utilities
=============================

This directory contains complementary tools designed to enhance productivity when developing or working with `prezento`. To keep the core package lightweight and minimize external dependencies, these optional scripts are maintained separately here rather than being bundled into the main distribution.

.. contents:: Table of Contents
   :depth: 4

Scripts and Files
=================

slido_ls.py
-----------

A standalone, zero-dependency **LSP 3.17** Language Server (Python 3.12+ stdlib only) for `prezento` slide decks and standard reStructuredText files.

* **Presentation Mode** (files containing ``.. prezento::`` or ``.. slido::``):

  * Numbered slide outline with full-body ranges (breadcrumbs & sticky scroll) plus nested ``.. grafo::`` and ``.. komento::`` child symbols.
  * Code folding for slides, ``grafo``, and ``komento`` blocks.
  * Context-aware autocompletion for ``prezento`` directives, options, and ``grafo :align:`` values.
  * Hover Markdown documentation for directives and options.
  * Real-time diagnostics flagging deprecated ``.. yographviz::``, unknown options, invalid ``:align:`` / ``:scale:`` values, and duplicate slide ``:id:`` attributes.

* **Standard reStructuredText Mode**:

  * Hierarchical document outlines supporting both underline and overline+underline headings across all Docutils ASCII adornment characters, plus section code folding.

* **Strict LSP 3.17 Protocol Support**:

  * Full JSON-RPC 2.0 multi-header framing, exact UTF-8 byte lengths, UTF-16 character offsets (Unicode/Farsi/emoji safe), ``--stdio`` CLI flag, and clean ``shutdown`` / ``exit`` lifecycle handling.

Deployment and Editor Integration
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

1. Make the script executable on Unix-based systems:

   .. code:: sh

       chmod a+x slido_ls.py

2. Configure your editor or IDE to invoke this script as an LSP server for the ``rst`` file type. Below are setup examples for popular editors.

.. important::
   In the configuration examples below, ``/home/absolute/path/to/here/prezento/tools/slido_ls.py`` is a placeholder. Replace it with the actual absolute path to ``slido_ls.py`` on your machine.

Kate Editor
```````````

1. Navigate to **Settings** > **Configure Kate**.
2. Select **Plugins** from the left sidebar, enable **LSP Client**, and click **Apply**.
3. Open the **LSP Client** settings section, switch to **User Server Settings**, and add:

   .. code:: json

       {
           "servers": {
               "rst": {
                   "command": ["/home/absolute/path/to/here/prezento/tools/slido_ls.py"],
                   "rootIndicationFileNames": [],
                   "highlightingModeRegex": "^reStructuredText$"
               }
           }
       }

Neovim (Built-in LSP client)
````````````````````````````

Add the following snippet to ``init.lua`` or ``ftplugin/rst.lua``:

.. code:: lua

    vim.api.nvim_create_autocmd("FileType", {
        pattern = "rst",
        callback = function()
            vim.lsp.start({
                name = "slido-ls",
                cmd = { "/home/absolute/path/to/here/prezento/tools/slido_ls.py", "--stdio" },
                root_dir = vim.fs.root(0, { ".git", "pyproject.toml" }),
            })
        end,
    })

Geany IDE (via geany-lsp)
`````````````````````````

Geany supports LSP through the official `Geany Plugins <https://plugins.geany.org/lsp.html>`_ ecosystem (`geany-lsp <https://github.com/techee/geany-lsp/>`_):

1. Open **Tools** > **Plugin Manager**, enable **LSP Client**, and click **OK**.
2. Open **Tools** > **LSP Client** > **User Configuration**.
3. Add or merge the following configuration (the section header ``[reStructuredText]`` is **case-sensitive** and must match ``geany --ft-names``):

   .. code-block:: ini

       [all]
       enable_by_default=true
       use_without_project=true
       use_outside_project_dir=true
       document_symbols_enable=true

       [reStructuredText]
       cmd=/home/absolute/path/to/here/prezento/tools/slido_ls.py --stdio

4. Save and select **Tools** > **LSP Client** > **Restart All Servers**.
5. Open a ``.rst`` slide deck and view the **LSP Symbols** sidebar tab (distinct from Geany's built-in ctags **Symbols** tab).

.. note::
   **LSP is disabled by default outside projects:** Unless you explicitly enable LSP per project or set ``enable_by_default=true`` and ``use_without_project=true`` under ``[all]``, Geany never starts any server for standalone ``.rst`` files.

Visual Studio Code (via LSP Config)
```````````````````````````````````

Install the `LSP Config <https://marketplace.visualstudio.com/items?itemName=pepebecker.vscode-lsp-config>`_ extension:

.. code:: sh

    code --install-extension pepebecker.vscode-lsp-config

Then add to your global ``settings.json``:

.. code:: json

    {
        "lsp-config.servers": {
            "prezento-slido": {
                "command": ["/home/absolute/path/to/here/prezento/tools/slido_ls.py", "--stdio"],
                "filetypes": ["restructuredtext"]
            }
        }
    }

clean.sh
--------

A safe cleanup script that removes Python build/cache artifacts (``__pycache__``, ``*.pyc``, ``build/``, ``dist/``, ``*.egg-info``, ``docs/_build``) and editor swap files (``*.kate-swp``, ``*.swp``) while preserving ``.git`` and tracked dotfiles such as ``.readthedocs.yaml`` and ``.gitignore``.

build.sh
--------

A localized build verification script used to test code changes safely in an isolated temporary directory, with commented reference commands for linting, building, and publishing via ``uv`` and ``twine``.

Shell Customization Utilities
=============================

Optimized Tab-Completion Alias (``prz``)
----------------------------------------

To substitute the standard ``prezento`` command with a faster ``prz`` shorthand—while restricting shell tab-completion strictly to ``.rst`` files—append the following lines to ``~/.bashrc``:

.. code-block:: sh

    # 1. Create your abbreviated shortcut
    alias prz="prezento"

    # 2. Enforce .rst filtering AND allow directory navigation
    complete -f -X '!*.rst' -o default prz

This configuration uses native Bash built-ins without requiring external completion frameworks or root-level changes to ``/etc/bash_completion.d/``.
