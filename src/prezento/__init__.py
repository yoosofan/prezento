"""prezento — Modern reStructuredText (RST) to HTML/b6plus slide generator."""

from .main import (
    __version__,
    build_standalone_folder,
    is_standalone_folder_stale,
    main,
    publish_to_html,
)

__all__ = [
    '__version__',
    'build_standalone_folder',
    'is_standalone_folder_stale',
    'main',
    'publish_to_html',
]
