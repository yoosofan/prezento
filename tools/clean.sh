#!/usr/bin/env bash
# Script: Clean transient build, cache, and editor swap artifacts safely.
# Usage:  bash ./tools/clean.sh   (run from the repository root)
#
# NOTE: Preserves tracked dotfiles such as .git/, .gitignore, .github/,
#       and .readthedocs.yaml.

set -euo pipefail

echo "Removing Python build, cache, and temporary artifacts..."

# Transient root directories and files
for target in \
    build \
    dist \
    htmlcov \
    .pytest_cache \
    .mypy_cache \
    .ruff_cache \
    .coverage \
    docs/_build; do
    if [[ -e "$target" ]]; then
        rm -rf "$target"
        echo "  Removed: $target"
    fi
done

# Recursive cache/build directories (never descend into .git)
find . -path './.git' -prune -o \
    -type d \( \
        -name '__pycache__' -o \
        -name '*.egg-info' -o \
        -name '*.eggs' -o \
        -name '.pytest_cache' -o \
        -name '.mypy_cache' -o \
        -name '.ruff_cache' \
    \) -exec rm -rf {} + 2>/dev/null || true

# Recursive compiled bytecode, eggs, and editor swap files (never touch .git)
find . -path './.git' -prune -o \
    -type f \( \
        -name '*.pyc' -o \
        -name '*.pyo' -o \
        -name '*.pyd' -o \
        -name '*.egg' -o \
        -name '*.kate-swp' -o \
        -name '*.swp' -o \
        -name '*~' -o \
        -name '.DS_Store' \
    \) -exec rm -f {} + 2>/dev/null || true

echo "Cleanup complete."
