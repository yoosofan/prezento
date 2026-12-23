"""prezento – Modern reStructuredText (RST) to HTML slide generator.

Requires Python 3.12+ and targets modern web standards (recent Firefox, Chrome,
and Opera browsers). Uses b6plus instead of impress.js.

Outputs:
  * <name>.concise4pdf.html  -- Flat, print-friendly HTML for PDF export
  * <name>.step4pdf.html     -- Optional (-s/--step) frame-by-frame PDF handout
  * <name>.presentation.html -- Interactive b6plus presentation
  * Optional (-d/--outdir)   -- Standalone, self-contained folder with
                                index.html, <name>.concise4pdf.html,
                                copied local resources, and
                                list_of_resources.txt manifest.
"""

import argparse
import copy
import datetime
import functools
import html
import os
import re
import shutil
import sys
import urllib.parse
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version as _pkg_version
from pathlib import Path
from typing import Any, Literal, override

import graphviz
from docutils import nodes
from docutils.core import publish_doctree, publish_from_doctree
from docutils.parsers.rst import Directive, directives
from docutils.utils import Reporter
from docutils.writers.html5_polyglot import HTMLTranslator, Writer as HTML5WriterBase

try:
    __version__ = _pkg_version('prezento')
except PackageNotFoundError:
    __version__ = '1.2.0'

OutputType = Literal['standard', 'step', 'presentation']

_DEFAULT_B6PLUS_JS_URL = 'assets/b6plus.js'
_RESOURCE_MANIFEST_FILENAME = 'list_of_resources.txt'
_EXTERNAL_URL_PREFIXES = ('http://', 'https://', '//', 'data:', 'mailto:', '#')
_CSS_URL_RE = re.compile(r"""url\(\s*(['"]?)([^'")]+)\1\s*\)""", re.IGNORECASE)
_SVG_STEP_CLASS_RE = re.compile(r"""(class=["'][^"']*?\b)step(\b[^"']*["'])""")


# ── Custom nodes ─────────────────────────────────────────────────────────────
class slido_block(nodes.container):
    """Doctree node representing a single slide (``.. slido::``)."""


class graphviz_block(nodes.General, nodes.Element):
    """Doctree node representing an inline Graphviz SVG (``.. grafo::``)."""


class komento_block(nodes.container):
    """Doctree node representing presenter comments (``.. komento::``)."""


# ── Directive Option Validators & Helpers ────────────────────────────────────
def _align_option(argument: str) -> str:
    """Validate horizontal alignment values for ``.. grafo::``."""
    return directives.choice(argument, ('left', 'center', 'right'))


def _scale_option(argument: str) -> float:
    """Parse a positive percentage scale such as ``120``, ``120%``, or ``85.5%``."""
    cleaned = argument.strip().removesuffix('%').strip()
    try:
        value = float(cleaned)
    except ValueError as exc:
        raise ValueError(
            f'invalid scale value {argument!r}; expected a positive number or percentage'
        ) from exc
    if value <= 0:
        raise ValueError(f'scale must be positive, got {argument!r}')
    return value


def _dedent_stringlist(content: Any) -> Any:
    """Dedent a Docutils StringList while preserving per-line (source, offset) metadata."""
    data = getattr(content, 'data', None)
    items = getattr(content, 'items', None)
    if not data:
        return content

    non_empty = [line for line in data if line.strip()]
    if not non_empty:
        return content

    margins = [len(line) - len(line.lstrip(' \t')) for line in non_empty]
    if min(margins) == 0:
        return content

    common = os.path.commonprefix([line[:m] for line, m in zip(non_empty, margins)])
    strip_len = len(common)
    if strip_len == 0:
        return content

    dedented_lines = [line[strip_len:] if line.strip() else '' for line in data]
    if items is not None:
        return content.__class__(dedented_lines, items=list(items))
    return content.__class__(dedented_lines)


def _split_csv_option(raw: str | None) -> list[str]:
    """Split a comma-separated option string into non-empty stripped items."""
    if not raw:
        return []
    return [item.strip() for item in raw.split(',') if item.strip()]


@functools.lru_cache(maxsize=256)
def _render_graphviz_svg(
    dot_code: str,
    width: str | None = None,
    height: str | None = None,
) -> str:
    """Compile Graphviz DOT code into an inline SVG string (cached across outputs)."""
    svg = graphviz.Source(dot_code).pipe(format='svg').decode('utf-8')
    svg_start = svg.find('<svg')
    if svg_start != -1:
        svg = svg[svg_start:]

        if width is not None or height is not None:
            svg = re.sub(r'(<svg[^>]*?)\s+width="[^"]+"', r'\1', svg, count=1)
            svg = re.sub(r'(<svg[^>]*?)\s+height="[^"]+"', r'\1', svg, count=1)

            new_attrs = ''
            if width is not None:
                new_attrs += f' width="{html.escape(width, quote=True)}"'
            if height is not None:
                new_attrs += f' height="{html.escape(height, quote=True)}"'

            svg = svg.replace('<svg', f'<svg{new_attrs}', 1)

    return svg


# ── Directives ───────────────────────────────────────────────────────────────
class PrezentoDirective(Directive):
    has_content = True
    optional_arguments = 10
    final_argument_whitespace = True
    option_spec = {
        'css': directives.unchanged,
        'js': directives.unchanged,
        'width': directives.unchanged,
        'height': directives.unchanged,
        'b6plus': directives.unchanged,
    }

    @override
    def run(self) -> list[nodes.Node]:
        existing = getattr(self.state.document, 'presentation_config', None)
        config: dict[str, Any] = dict(existing) if isinstance(existing, dict) else {}
        config.update(self.options)
        if self.arguments:
            config['title'] = ' '.join(self.arguments)
        self.state.document.presentation_config = config
        return []


class SlidoDirective(Directive):
    optional_arguments = 10
    final_argument_whitespace = True
    has_content = True
    option_spec = {
        'class': directives.class_option,
        'id': directives.unchanged,
        'step': directives.flag,
    }

    @override
    def run(self) -> list[nodes.Node]:
        node = slido_block()
        if self.arguments:
            node['title'] = ' '.join(self.arguments)
        if 'class' in self.options:
            node['classes'] = list(self.options['class'])
        if 'id' in self.options:
            node['ids'] = [self.options['id']]
        if 'step' in self.options:
            classes = list(node.get('classes', []))
            if 'step' not in classes:
                classes.append('step')
            node['classes'] = classes

        content = _dedent_stringlist(self.content)
        self.state.nested_parse(content, self.content_offset, node)
        return [node]


class GraphvizDirective(Directive):
    has_content = True
    option_spec = {
        'align': _align_option,
        'class': directives.class_option,
        'width': directives.unchanged,
        'height': directives.unchanged,
        'scale': _scale_option,
        'alt': directives.unchanged,
        'name': directives.unchanged,
        'target': directives.unchanged,
    }

    @override
    def run(self) -> list[nodes.Node]:
        node = graphviz_block()

        if 'class' in self.options:
            node['classes'] = list(self.options['class'])
        for opt in ('align', 'width', 'height', 'scale', 'alt', 'target'):
            if opt in self.options:
                node[opt] = self.options[opt]

        # Standard Docutils handling for :name: cross-references and element IDs.
        self.add_name(node)

        dot_code = '\n'.join(self.content)
        messages: list[nodes.Node] = []
        try:
            node['svg'] = _render_graphviz_svg(
                dot_code,
                width=self.options.get('width'),
                height=self.options.get('height'),
            )
        except Exception as exc:
            err_text = str(exc).replace('--', '- -')
            node['svg'] = f'<!-- Graphviz rendering error: {html.escape(err_text)} -->'
            warning = self.state_machine.reporter.warning(
                f'Graphviz (grafo) rendering failed: {exc}',
                line=self.lineno,
            )
            messages.append(warning)

        return [node, *messages]


class KomentoDirective(Directive):
    has_content = True
    optional_arguments = 10
    final_argument_whitespace = True
    option_spec = {
        'class': directives.class_option,
        'id': directives.unchanged,
    }

    @override
    def run(self) -> list[nodes.Node]:
        node = komento_block()
        if 'class' in self.options:
            node['classes'] = list(self.options['class'])
        if 'id' in self.options:
            node['ids'] = [self.options['id']]

        content = _dedent_stringlist(self.content)
        self.state.nested_parse(content, self.content_offset, node)
        return [node]


directives.register_directive('prezento', PrezentoDirective)
directives.register_directive('slido', SlidoDirective)
directives.register_directive('grafo', GraphvizDirective)
directives.register_directive('komento', KomentoDirective)


# ── Step Helpers ─────────────────────────────────────────────────────────────
_STEP_CONTAINER_TYPES = (
    slido_block,
    nodes.container,
    nodes.block_quote,
    nodes.bullet_list,
    nodes.enumerated_list,
    nodes.definition_list,
)


def _is_step_container(node: nodes.Node) -> bool:
    return (
        isinstance(node, _STEP_CONTAINER_TYPES)
        and isinstance(node, nodes.Element)
        and not isinstance(node, komento_block)
        and 'step' in node.get('classes', [])
    )


def _is_atomic_step(node: nodes.Node) -> bool:
    return (
        isinstance(node, nodes.Element)
        and not isinstance(node, komento_block)
        and 'step' in node.get('classes', [])
        and not _is_step_container(node)
    )


# ── Step PDF Expansion ──────────────────────────────────────────────────────
def _assign_reveal_indices(root: nodes.Element) -> int:
    counter = 0

    def walk(node: nodes.Node) -> None:
        nonlocal counter
        if isinstance(node, komento_block):
            # Speaker comments are not progressive reveal steps.
            return
        if _is_step_container(node):
            for child in node.children:
                if isinstance(child, (nodes.Text, komento_block)):
                    continue
                counter += 1
                child['_reveal_index'] = counter
                walk(child)
        elif _is_atomic_step(node):
            counter += 1
            node['_reveal_index'] = counter
        else:
            for child in node.children:
                if not isinstance(child, (nodes.Text, komento_block)):
                    walk(child)

    walk(root)
    return counter


def _apply_step_visibility(root: nodes.Element, step: int) -> None:
    for node in root.findall(nodes.Element):
        ri = node.get('_reveal_index', 0)
        if ri == 0:
            continue
        classes = [
            c for c in node.get('classes', [])
            if c not in ('step', 'step-hidden')
        ]
        if ri > step:
            classes.append('step-hidden')
        node['classes'] = classes


def _deep_clone(node: nodes.Element) -> nodes.Element:
    orig_parent = node.parent
    node.parent = None
    try:
        return copy.deepcopy(node)
    finally:
        node.parent = orig_parent


def _expand_slide(slide: slido_block, slide_number: int) -> list[slido_block]:
    template = _deep_clone(slide)
    total = _assign_reveal_indices(template)
    if total == 0:
        slide['_slide_number'] = slide_number
        return [slide]

    sections: list[slido_block] = []
    for step in range(1, total + 1):
        sec = copy.deepcopy(template)
        _apply_step_visibility(sec, step)
        sec['_slide_number'] = slide_number
        sections.append(sec)
    return sections


def _expand_document_for_step_pdf(document: nodes.document) -> None:
    new_children: list[nodes.Node] = []
    slide_num = 0
    for node in list(document.children):
        if isinstance(node, slido_block):
            slide_num += 1
            new_children.extend(_expand_slide(node, slide_num))
        else:
            new_children.append(node)
    document.children = new_children
    for child in document.children:
        child.parent = document


# ── b6plus Transformation ───────────────────────────────────────────────────
def _b6_transform(document: nodes.document) -> None:
    """Convert ``step`` semantics to b6plus ``incremental`` classes."""

    # Phase 1: Handle slido blocks with step
    for slide in document.findall(slido_block):
        classes = slide.get('classes', [])
        if 'step' not in classes:
            continue

        slide['classes'] = [c for c in classes if c != 'step']

        for child in slide.children:
            if not isinstance(child, nodes.Element):
                continue
            if isinstance(child, (nodes.title, nodes.colspec, nodes.thead, komento_block)):
                continue
            child_classes = list(child.get('classes', []))
            if 'incremental' not in child_classes:
                child['classes'] = [*child_classes, 'incremental']

    # Phase 2: Other step containers and atomic elements (skip komento blocks)
    for node in document.findall(nodes.Element):
        if isinstance(node, komento_block):
            continue
        classes = node.get('classes', [])
        if 'step' not in classes:
            continue

        clean = [c for c in classes if c != 'step']
        if 'incremental' not in clean:
            clean.append('incremental')
        node['classes'] = clean

    # Phase 3: Convert internal Graphviz SVG ``step`` classes to ``incremental``
    for gnode in document.findall(graphviz_block):
        svg = gnode.get('svg', '')
        if svg:
            gnode['svg'] = _SVG_STEP_CLASS_RE.sub(r'\1incremental\2', svg)


# ── Modern CSS & Assets (Baseline 2024–2026: Firefox/Chrome/Opera <= 1 yr) ───
_CSS_FULLWIDTH = (
    '<style>'
    ':is(body,footer,header){'
    'max-inline-size:none!important;inline-size:100%;'
    'padding-block:1px;padding-inline:2%;margin-inline:auto;'
    '}'
    '</style>\n'
)

_CSS_PRINT_HANDOUT = (
    '<style>'
    '@media print{'
    '@page{size:landscape;}'
    ':where(body){print-color-adjust:exact;}'
    ':where(section.slide){'
    'break-inside:avoid;break-after:page;'
    '&:last-of-type{break-after:auto;}'
    '}'
    '}'
    '</style>\n'
)

_CSS_STEP_HIDDEN = '<style>.step-hidden{opacity:0;}</style>\n'

_CSS_B6PLUS = (
    '<style>'
    'body.full{'
    '& :is(.next,.incremental>*,.overlay>*):not(.active,.visited){visibility:hidden;}'
    '& section.slide{padding-block-end:1rem;break-after:auto;background-color:#fff;}'
    '}'
    '</style>\n'
)


def _resolve_b6plus_url(
    config: dict[str, Any],
    override_url: str | None = None,
) -> str:
    """Resolve the b6plus.js URL from CLI override, directive option, or default."""
    if override_url:
        return override_url.strip()
    from_cfg = config.get('b6plus')
    if isinstance(from_cfg, str) and from_cfg.strip():
        return from_cfg.strip()
    return _DEFAULT_B6PLUS_JS_URL


# ── Translators ──────────────────────────────────────────────────────────────
class SlidoTranslator(HTMLTranslator):
    def __init__(
        self,
        document: nodes.document,
        output_type: OutputType = 'standard',
        *,
        include_comments: bool = True,
        b6plus_url: str | None = None,
    ) -> None:
        super().__init__(document)
        self.slide_count = 0
        self.config: dict[str, Any] = getattr(document, 'presentation_config', {})
        self.output_type: OutputType = output_type
        self.include_comments = include_comments
        self.b6plus_url = b6plus_url

    def _resolve_document_title(self) -> str:
        """Return explicit prezento title, source filename stem, or safe fallback."""
        title = self.config.get('title')
        if title:
            return str(title)
        source = self.document.get('source')
        if source and source != '<string>':
            return Path(source).stem
        return 'Presentation'

    def _strip_default_titles(self) -> None:
        self.head = [
            tag for tag in self.head
            if not tag.strip().lower().startswith('<title')
        ]

    def _append_title(self) -> None:
        title = self._resolve_document_title()
        self.head.append(f'<title>{html.escape(title)}</title>\n')

    def _append_user_css(self) -> None:
        for css in _split_csv_option(self.config.get('css')):
            href = html.escape(css, quote=True)
            self.head.append(f'<link rel="stylesheet" href="{href}">\n')

    def _append_user_js(self) -> None:
        for js in _split_csv_option(self.config.get('js')):
            src = html.escape(js, quote=True)
            self.head.append(f'<script src="{src}" defer></script>\n')

    @override
    def visit_document(self, node: nodes.document) -> None:
        super().visit_document(node)
        self._strip_default_titles()
        self._append_title()
        self.head.append(_CSS_FULLWIDTH)
        self.head.append(_CSS_PRINT_HANDOUT)
        if self.output_type == 'step':
            self.head.append(_CSS_STEP_HIDDEN)
        self._append_user_css()
        self._append_user_js()

    @override
    def depart_document(self, node: nodes.document) -> None:
        super().depart_document(node)
        self.body_prefix = [x.replace('<main>', '') for x in self.body_prefix]
        self.body_suffix = [
            x.replace('</main>\n', '').replace('</main>', '')
            for x in self.body_suffix
        ]

    def visit_slido_block(self, node: slido_block) -> None:
        if '_slide_number' in node:
            self.slide_count = node['_slide_number']
        else:
            self.slide_count += 1

        extra = [
            c for c in node.get('classes', [])
            if c not in ('step', 'step-hidden')
        ]
        class_str = html.escape(' '.join(['slide', *extra]), quote=True)
        id_attr = (
            f' id="{html.escape(node["ids"][0], quote=True)}"'
            if node.get('ids')
            else ''
        )
        self.body.append(f'<section class="{class_str}"{id_attr}>\n')
        if node.get('title'):
            self.body.append(f'<h2>{html.escape(node["title"])}</h2>\n')

    def depart_slido_block(self, node: slido_block) -> None:
        self.body.append(f'<div class="slide-number">{self.slide_count}</div></section>\n')

    def visit_komento_block(self, node: komento_block) -> None:
        if not self.include_comments:
            raise nodes.SkipNode
        extra = [c for c in node.get('classes', []) if c != 'comment']
        class_str = html.escape(' '.join(['comment', *extra]), quote=True)
        id_attr = (
            f' id="{html.escape(node["ids"][0], quote=True)}"'
            if node.get('ids')
            else ''
        )
        self.body.append(f'<section class="{class_str}"{id_attr}>\n')

    def depart_komento_block(self, node: komento_block) -> None:
        self.body.append('</section>\n')

    def visit_graphviz_block(self, node: graphviz_block) -> None:
        align = node.get('align', 'center')
        extra_classes = [c for c in node.get('classes', []) if c != 'step']
        classes = ['graphviz-container', *extra_classes]

        styles: list[str] = []
        match align:
            case 'left':
                styles.append('margin-inline-end: auto; text-align: start;')
            case 'right':
                styles.append('margin-inline-start: auto; text-align: end;')
            case _:
                styles.append('margin-inline: auto; text-align: center;')

        if 'scale' in node:
            try:
                raw_scale = node['scale']
                scale_pct = (
                    _scale_option(raw_scale)
                    if isinstance(raw_scale, str)
                    else float(raw_scale)
                )
                # Standard CSS `zoom` (Baseline 2024: Firefox 126+, Chrome, Opera)
                # scales both rendering and layout box without overlapping siblings.
                styles.append(f'zoom: {scale_pct:g}%;')
            except ValueError:
                pass

        class_str = html.escape(' '.join(classes), quote=True)
        style_str = html.escape(' '.join(styles), quote=True)
        id_attr = (
            f' id="{html.escape(node["ids"][0], quote=True)}"'
            if node.get('ids')
            else ''
        )
        alt_attr = (
            f' role="img" aria-label="{html.escape(node["alt"], quote=True)}"'
            if node.get('alt')
            else ''
        )

        svg_html = node.get('svg', '')
        target = node.get('target')
        if target:
            href = html.escape(target, quote=True)
            svg_html = f'<a href="{href}">{svg_html}</a>'

        self.body.append(
            f'<div class="{class_str}"{id_attr}{alt_attr} style="{style_str}">\n'
            f'{svg_html}\n'
            f'</div>\n'
        )
        raise nodes.SkipNode


class PresentationSlidoTranslator(SlidoTranslator):
    def __init__(
        self,
        document: nodes.document,
        *,
        b6plus_url: str | None = None,
    ) -> None:
        # Presenter comments are always emitted in presentation mode for b6plus.
        super().__init__(
            document,
            output_type='presentation',
            include_comments=True,
            b6plus_url=b6plus_url,
        )

    @override
    def visit_document(self, node: nodes.document) -> None:
        # Call HTMLTranslator directly (not SlidoTranslator.visit_document) so
        # CSS, JS, and base styles are emitted once in deterministic cascade order.
        HTMLTranslator.visit_document(self, node)
        self._strip_default_titles()
        self._append_title()

        b6plus_js_url = _resolve_b6plus_url(self.config, self.b6plus_url)

        # Base/framework CSS first, then user CSS so user styles override defaults.
        self.head.append(_CSS_FULLWIDTH)
        self.head.append(_CSS_B6PLUS)
        self._append_user_css()

        # Deferred b6plus script first, then deferred user JS (executed in order).
        self.head.append(
            f'<script src="{html.escape(b6plus_js_url, quote=True)}" defer></script>\n'
        )
        self._append_user_js()

        self.body.append(
            '<script>\n'
            'document.addEventListener("DOMContentLoaded", () => {\n'
            '    queueMicrotask(() => {\n'
            '        globalThis.b6plus?.init?.();\n'
            '    });\n'
            '}, { once: true });\n'
            '</script>\n'
        )


# ── Writers ──────────────────────────────────────────────────────────────────
def _make_docutils_overrides(*, strict: bool = False) -> dict[str, Any]:
    """Build Docutils settings_overrides without deprecated OptionParser."""
    return {
        'input_encoding': 'unicode',
        'file_insertion_enabled': True,
        'raw_enabled': True,
        'halt_level': Reporter.WARNING_LEVEL if strict else Reporter.ERROR_LEVEL,
        'report_level': Reporter.WARNING_LEVEL,
        'output_encoding': 'utf-8',
    }


class SlidoWriter(HTML5WriterBase):
    def __init__(
        self,
        output_type: OutputType = 'standard',
        *,
        include_comments: bool = True,
        b6plus_url: str | None = None,
    ) -> None:
        super().__init__()
        self._output_type = output_type
        self.translator_class = lambda doc: SlidoTranslator(
            doc,
            output_type=output_type,
            include_comments=include_comments,
            b6plus_url=b6plus_url,
        )

    @override
    def translate(self) -> None:
        if self._output_type == 'step':
            _expand_document_for_step_pdf(self.document)
        super().translate()


class PresentationSlidoWriter(HTML5WriterBase):
    def __init__(self, *, b6plus_url: str | None = None) -> None:
        super().__init__()
        self.translator_class = lambda doc: PresentationSlidoTranslator(
            doc,
            b6plus_url=b6plus_url,
        )

    @override
    def translate(self) -> None:
        _b6_transform(self.document)
        super().translate()


# ── Public API ───────────────────────────────────────────────────────────────
def _parse_doctree(
    source_rst: str,
    *,
    source_path: str | Path | None = None,
    strict: bool = False,
    silent: bool = False,
) -> nodes.document:
    overrides = _make_docutils_overrides(strict=strict)
    if silent:
        overrides['report_level'] = Reporter.SEVERE_LEVEL
        overrides['halt_level'] = Reporter.SEVERE_LEVEL
    return publish_doctree(
        source_rst,
        source_path=str(source_path) if source_path is not None else None,
        settings_overrides=overrides,
    )


def _render_doctree(
    doctree: nodes.document,
    output_type: OutputType = 'standard',
    *,
    destination_path: str | Path | None = None,
    b6plus_url: str | None = None,
    include_comments: bool = True,
    strict: bool = False,
) -> bytes:
    writer: HTML5WriterBase
    match output_type:
        case 'presentation':
            writer = PresentationSlidoWriter(b6plus_url=b6plus_url)
        case 'standard' | 'step':
            writer = SlidoWriter(
                output_type=output_type,
                include_comments=include_comments,
                b6plus_url=b6plus_url,
            )
        case _:
            raise ValueError(f'Unsupported output_type: {output_type!r}')

    overrides = _make_docutils_overrides(strict=strict)
    overrides.pop('input_encoding', None)
    return publish_from_doctree(
        doctree,
        destination_path=str(destination_path) if destination_path is not None else None,
        writer=writer,
        settings_overrides=overrides,
    )


def publish_to_html(
    source_rst: str,
    output_type: OutputType = 'standard',
    *,
    source_path: str | Path | None = None,
    destination_path: str | Path | None = None,
    b6plus_url: str | None = None,
    include_comments: bool = True,
    strict: bool = False,
) -> bytes:
    """Compile an RST string into HTML bytes for the requested output variant."""
    doctree = _parse_doctree(source_rst, source_path=source_path, strict=strict)
    return _render_doctree(
        doctree,
        output_type=output_type,
        destination_path=destination_path,
        b6plus_url=b6plus_url,
        include_comments=include_comments,
        strict=strict,
    )


# ════════════════════════════════════════════════════════════════════════════
# Standalone-folder ("--outdir") feature & Resource Manifest
# ════════════════════════════════════════════════════════════════════════════
@dataclass(slots=True)
class ResourceEntry:
    kind: str
    rel_path: str
    abs_path: Path | None = None
    external: bool = False
    status: str = 'pending'
    size: int | None = None
    mtime: float | None = None


def _strip_uri_query_fragment(uri: str) -> str:
    """Strip query string / fragment from a local URI path and decode %xx escapes."""
    parsed = urllib.parse.urlsplit(uri)
    return urllib.parse.unquote(parsed.path)


def _is_external_uri(uri: str) -> bool:
    return uri.startswith(_EXTERNAL_URL_PREFIXES)


def _extract_css_assets(css_abs_path: Path, input_dir: Path) -> list[ResourceEntry]:
    """Scan a local CSS file for relative ``url(...)`` references (fonts, icons, images)."""
    found: list[ResourceEntry] = []
    try:
        css_text = css_abs_path.read_text(encoding='utf-8', errors='ignore')
    except OSError:
        return found

    css_dir = css_abs_path.parent
    input_dir_resolved = input_dir.resolve()
    for match in _CSS_URL_RE.finditer(css_text):
        raw_url = match.group(2).strip()
        if not raw_url or _is_external_uri(raw_url):
            continue
        clean_path = _strip_uri_query_fragment(raw_url)
        if not clean_path:
            continue
        asset_abs = (css_dir / clean_path).resolve()
        if not asset_abs.is_file() or not asset_abs.is_relative_to(input_dir_resolved):
            continue
        rel_to_input = asset_abs.relative_to(input_dir_resolved).as_posix()
        found.append(
            ResourceEntry(
                kind='css-asset',
                rel_path=rel_to_input,
                abs_path=asset_abs,
                external=False,
            )
        )
    return found


def _collect_referenced_resources_from_doctree(
    doctree: nodes.document,
    input_dir: Path,
    *,
    b6plus_url: str | None = None,
) -> list[ResourceEntry]:
    """Collect every local/external resource referenced by an already-parsed doctree."""
    raw_entries: list[tuple[str, str]] = []

    # 1. Images (".. image::" and ".. figure::")
    for img in doctree.findall(nodes.image):
        uri = img.get('uri')
        if uri:
            raw_entries.append(('image', uri))

    # 2. CSS / JS declared on ".. prezento::"
    cfg: dict[str, Any] = getattr(doctree, 'presentation_config', {})
    for css in _split_csv_option(cfg.get('css')):
        raw_entries.append(('css', css))
    for js in _split_csv_option(cfg.get('js')):
        raw_entries.append(('js', js))

    # 3. Presentation library (b6plus.js)
    resolved_b6plus = _resolve_b6plus_url(cfg, b6plus_url)
    raw_entries.append(('library', resolved_b6plus))

    # 4. ".. include::" file dependencies recorded by Docutils
    input_dir_resolved = input_dir.resolve()
    record_deps = getattr(doctree.settings, 'record_dependencies', None)
    if record_deps is not None:
        for dep_path in getattr(record_deps, 'list', []):
            dep_p = Path(dep_path)
            if dep_p.is_absolute():
                dep_resolved = dep_p.resolve()
                rel_dep = (
                    dep_resolved.relative_to(input_dir_resolved).as_posix()
                    if dep_resolved.is_relative_to(input_dir_resolved)
                    else dep_p.as_posix()
                )
            else:
                rel_dep = dep_p.as_posix()
            raw_entries.append(('include', rel_dep))

    # Resolve paths & de-duplicate
    seen: set[str] = set()
    entries: list[ResourceEntry] = []
    for kind, rel in raw_entries:
        if _is_external_uri(rel):
            if rel in seen:
                continue
            seen.add(rel)
            entries.append(
                ResourceEntry(kind=kind, rel_path=rel, abs_path=None, external=True)
            )
            continue

        clean_rel = _strip_uri_query_fragment(rel)
        if clean_rel in seen:
            continue
        seen.add(clean_rel)

        candidate = (input_dir_resolved / clean_rel).resolve()
        abs_path = candidate if candidate.is_file() else None
        entry = ResourceEntry(
            kind=kind,
            rel_path=clean_rel,
            abs_path=abs_path,
            external=False,
        )
        entries.append(entry)

        # Also collect relative url(...) assets referenced inside local CSS files
        if kind == 'css' and abs_path is not None:
            for css_asset in _extract_css_assets(abs_path, input_dir_resolved):
                if css_asset.rel_path not in seen:
                    seen.add(css_asset.rel_path)
                    entries.append(css_asset)

    return entries


def _collect_referenced_resources(
    source_rst: str,
    input_dir: str | Path,
    *,
    source_path: str | Path | None = None,
    b6plus_url: str | None = None,
) -> list[ResourceEntry]:
    """Parse ``source_rst`` silently and return all referenced resources."""
    doctree = _parse_doctree(source_rst, source_path=source_path, silent=True)
    return _collect_referenced_resources_from_doctree(
        doctree,
        Path(input_dir),
        b6plus_url=b6plus_url,
    )


def _copy_resource(res: ResourceEntry, outdir: Path) -> ResourceEntry:
    """Copy a single resource into ``outdir`` while guarding against path traversal."""
    res.size = None
    res.mtime = None

    if res.external:
        res.status = 'external (not copied)'
        return res

    if res.abs_path is None or not res.abs_path.is_file():
        res.status = 'missing'
        return res

    outdir_resolved = outdir.resolve()
    dest = (outdir_resolved / res.rel_path).resolve()

    if not dest.is_relative_to(outdir_resolved):
        res.status = 'skipped (outside outdir)'
        return res

    stat = res.abs_path.stat()
    res.size = stat.st_size
    res.mtime = stat.st_mtime

    if dest == res.abs_path.resolve():
        res.status = 'already in place'
        return res

    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(res.abs_path, dest)
    res.status = 'copied'
    return res


def _write_resource_manifest(
    outdir: Path,
    input_file: Path,
    generated_files: list[tuple[str, str]],
    resources: list[ResourceEntry],
) -> Path:
    """Write ``outdir/list_of_resources.txt`` recording sources, sizes, and mtimes."""
    main_stat = input_file.stat()
    timestamp = datetime.datetime.now(datetime.UTC).astimezone().isoformat(
        timespec='seconds'
    )

    lines: list[str] = [
        'List of Resources',
        '=================',
        '',
        (
            'This file is generated automatically by prezento. It records every '
            'source file that the HTML in this folder depends on, so prezento '
            'can detect when this folder needs to be rebuilt (via --if-changed). '
            'Do not edit it by hand -- it is overwritten every time this '
            'standalone folder is regenerated.'
        ),
        '',
        f'generated_at: {timestamp}',
        f'main_source_file: {input_file.name}',
        f'main_source_mtime: {main_stat.st_mtime}',
        f'main_source_size: {main_stat.st_size}',
        '',
        '[Generated files]',
    ]

    for filename, description in generated_files:
        file_path = outdir / filename
        try:
            sz = file_path.stat().st_size
        except OSError:
            sz = 0
        lines.append(f'- {filename} | {sz} bytes | {description}')

    lines.extend(['', '[Tracked resources]'])

    if not resources:
        lines.append('(none found)')
    for res in resources:
        if res.status in ('copied', 'already in place') and res.size is not None:
            lines.append(
                f'- {res.kind} | {res.rel_path} | {res.status} | '
                f'{res.size} bytes | mtime={res.mtime}'
            )
        else:
            lines.append(f'- {res.kind} | {res.rel_path} | {res.status}')
    lines.append('')

    manifest_path = outdir / _RESOURCE_MANIFEST_FILENAME
    manifest_path.write_text('\n'.join(lines), encoding='utf-8')
    return manifest_path


_MANIFEST_TRACKED_RE = re.compile(
    r'^- [^|]+ \| (.+?) \| (?:copied|already in place) \| (\d+) bytes \| mtime=([0-9.eE+-]+)$'
)
_MANIFEST_MISSING_RE = re.compile(r'^- [^|]+ \| (.+?) \| missing$')
_MANIFEST_GENERATED_RE = re.compile(r'^- (.+?) \| \d+ bytes \| ')


def is_standalone_folder_stale(input_file: str | Path, outdir: str | Path) -> bool:
    """Return True if ``outdir`` is missing or any tracked source/resource changed."""
    input_path = Path(input_file).resolve()
    outdir_path = Path(outdir)
    manifest_path = outdir_path / _RESOURCE_MANIFEST_FILENAME
    if not manifest_path.is_file():
        return True

    try:
        text = manifest_path.read_text(encoding='utf-8')
        main_stat = input_path.stat()
    except OSError:
        return True

    recorded_mtime: float | None = None
    recorded_size: int | None = None
    section: str | None = None

    for line in text.splitlines():
        if line.startswith('main_source_mtime:'):
            try:
                recorded_mtime = float(line.split(':', 1)[1].strip())
            except ValueError:
                return True
        elif line.startswith('main_source_size:'):
            try:
                recorded_size = int(line.split(':', 1)[1].strip())
            except ValueError:
                return True
        elif line.strip() == '[Generated files]':
            section = 'generated'
        elif line.strip() == '[Tracked resources]':
            section = 'resources'
        elif section == 'generated':
            gen_match = _MANIFEST_GENERATED_RE.match(line)
            if gen_match and not (outdir_path / gen_match.group(1)).is_file():
                return True
        elif section == 'resources':
            res_match = _MANIFEST_TRACKED_RE.match(line)
            if res_match:
                rel_path = res_match.group(1)
                expected_size = int(res_match.group(2))
                expected_mtime = float(res_match.group(3))
                src_file = input_path.parent / rel_path
                dst_file = outdir_path / rel_path
                if not src_file.is_file() or not dst_file.is_file():
                    return True
                try:
                    st = src_file.stat()
                except OSError:
                    return True
                if st.st_size != expected_size or abs(st.st_mtime - expected_mtime) > 1e-6:
                    return True
                continue

            miss_match = _MANIFEST_MISSING_RE.match(line)
            if miss_match:
                rel_path = miss_match.group(1)
                if (input_path.parent / rel_path).is_file():
                    return True

    if recorded_mtime is None or recorded_size is None:
        return True
    if main_stat.st_size != recorded_size or abs(main_stat.st_mtime - recorded_mtime) > 1e-6:
        return True

    return False


def build_standalone_folder(
    input_file: str | Path,
    source: str,
    outdir: str | Path,
    *,
    presentation_html: str | None = None,
    concise_html: str | None = None,
    step_html: str | None = None,
    include_step: bool = False,
    resources: list[ResourceEntry] | None = None,
    b6plus_url: str | None = None,
    include_comments: bool = True,
    strict: bool = False,
    quiet: bool = False,
) -> Path:
    """Build a self-contained output folder with HTML files, copied assets, and manifest."""
    input_path = Path(input_file).resolve()
    outdir_path = Path(outdir)
    outdir_path.mkdir(parents=True, exist_ok=True)

    input_dir = input_path.parent
    base_name = input_path.stem

    # 1. Generate any HTML variants that were not already rendered by the caller.
    if presentation_html is None:
        pres_doctree = _parse_doctree(source, source_path=input_path, strict=strict)
        if resources is None:
            resources = _collect_referenced_resources_from_doctree(
                pres_doctree, input_dir, b6plus_url=b6plus_url
            )
        presentation_html = _render_doctree(
            pres_doctree,
            'presentation',
            destination_path=outdir_path / 'index.html',
            b6plus_url=b6plus_url,
            strict=strict,
        ).decode('utf-8')

    if concise_html is None:
        concise_doctree = _parse_doctree(source, source_path=input_path, strict=strict)
        if resources is None:
            resources = _collect_referenced_resources_from_doctree(
                concise_doctree, input_dir, b6plus_url=b6plus_url
            )
        concise_html = _render_doctree(
            concise_doctree,
            'standard',
            destination_path=outdir_path / f'{base_name}.concise4pdf.html',
            b6plus_url=b6plus_url,
            include_comments=include_comments,
            strict=strict,
        ).decode('utf-8')

    if include_step and step_html is None:
        step_doctree = _parse_doctree(source, source_path=input_path, strict=strict)
        step_html = _render_doctree(
            step_doctree,
            'step',
            destination_path=outdir_path / f'{base_name}.step4pdf.html',
            b6plus_url=b6plus_url,
            include_comments=include_comments,
            strict=strict,
        ).decode('utf-8')

    index_path = outdir_path / 'index.html'
    index_path.write_text(presentation_html, encoding='utf-8')

    concise_name = f'{base_name}.concise4pdf.html'
    concise_path = outdir_path / concise_name
    concise_path.write_text(concise_html, encoding='utf-8')

    generated_files: list[tuple[str, str]] = [
        ('index.html', f'same content as {base_name}.presentation.html'),
        (
            concise_name,
            'concise / print-friendly HTML (same content as the default '
            '*.concise4pdf.html output)',
        ),
    ]

    step_path: Path | None = None
    if include_step and step_html is not None:
        step_name = f'{base_name}.step4pdf.html'
        step_path = outdir_path / step_name
        step_path.write_text(step_html, encoding='utf-8')
        generated_files.append(
            (step_name, 'step-by-step expanded HTML for PDF handouts')
        )

    # 2. Discover (if not already collected) and copy every local resource.
    if resources is None:
        resources = _collect_referenced_resources(
            source, input_dir, source_path=input_path, b6plus_url=b6plus_url
        )

    copied_entries = [copy.copy(r) for r in resources]
    for res in copied_entries:
        _copy_resource(res, outdir_path)

    # 3. Write the manifest tying it all together.
    manifest_path = _write_resource_manifest(
        outdir_path, input_path, generated_files, copied_entries
    )

    # 4. Console summary.
    if not quiet:
        n_copied = sum(1 for r in copied_entries if r.status in ('copied', 'already in place'))
        n_missing = sum(1 for r in copied_entries if r.status == 'missing')
        n_external = sum(1 for r in copied_entries if r.status == 'external (not copied)')
        n_other = len(copied_entries) - n_copied - n_missing - n_external

        print(f'Standalone folder written: {outdir_path}')
        print(f'  {index_path}')
        print(f'  {concise_path}')
        if step_path is not None:
            print(f'  {step_path}')
        print(f'  {manifest_path}')
        summary = f'  Resources: {n_copied} copied, {n_missing} missing, {n_external} external'
        if n_other:
            summary += f', {n_other} skipped'
        print(summary)

    return outdir_path


# ── CLI ──────────────────────────────────────────────────────────────────────
def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='prezento',
        description='Modern reStructuredText (RST) to HTML/b6plus slide generator.',
    )
    parser.add_argument(
        'input_files',
        nargs='+',
        metavar='input_file',
        help='One or more reStructuredText (.rst) slide source files.',
    )
    parser.add_argument(
        '-o', '--output',
        help='Custom output path for the concise PDF HTML file (single input file only).',
    )
    parser.add_argument(
        '-s', '--step',
        action='store_true',
        help='Also generate <name>.step4pdf.html with expanded step-by-step slides.',
    )
    parser.add_argument(
        '-np', '--no-presentation',
        action='store_true',
        help='Skip generating <name>.presentation.html alongside the source file.',
    )
    parser.add_argument(
        '-d', '--outdir',
        help=(
            'Build a standalone folder containing index.html, '
            '<name>.concise4pdf.html, copies of every local resource they use, '
            f'and a {_RESOURCE_MANIFEST_FILENAME} manifest.'
        ),
    )
    parser.add_argument(
        '--outdir-only',
        action='store_true',
        help='When used with -d/--outdir, write files only inside --outdir.',
    )
    parser.add_argument(
        '--if-changed',
        action='store_true',
        help='With -d/--outdir, skip rebuilding the standalone folder if sources are unchanged.',
    )
    parser.add_argument(
        '--no-comments',
        action='store_true',
        help='Omit .. komento:: presenter notes from concise/step PDF HTML outputs.',
    )
    parser.add_argument(
        '--b6plus-url',
        default=None,
        help=f'Custom path or URL for b6plus.js (default: {_DEFAULT_B6PLUS_JS_URL}).',
    )
    parser.add_argument(
        '--strict',
        action='store_true',
        help='Treat Docutils warnings as fatal errors.',
    )
    parser.add_argument(
        '-q', '--quiet',
        action='store_true',
        help='Suppress informational progress messages.',
    )
    parser.add_argument(
        '-V', '--version',
        action='version',
        version=f'%(prog)s {__version__}',
    )
    return parser


def _process_single_file(input_file: str, args: argparse.Namespace) -> int:
    input_path = Path(input_file)
    if not input_path.is_file():
        print(f'prezento: error: input file not found: {input_file}', file=sys.stderr)
        return 1

    try:
        source = input_path.read_text(encoding='utf-8')
    except OSError as exc:
        print(f'prezento: error: could not read {input_file}: {exc}', file=sys.stderr)
        return 1

    base = input_path.with_suffix('')
    include_comments = not args.no_comments

    target_outdir: Path | None = None
    if args.outdir:
        target_outdir = (
            Path(args.outdir) / input_path.stem
            if len(args.input_files) > 1
            else Path(args.outdir)
        )

    if args.outdir_only and target_outdir is not None and args.if_changed:
        if not is_standalone_folder_stale(input_path, target_outdir):
            if not args.quiet:
                print(f'Up to date (skipped): {target_outdir}')
            return 0

    concise_html: str | None = None
    step_html: str | None = None
    presentation_html: str | None = None
    collected_resources: list[ResourceEntry] | None = None

    if not args.outdir_only:
        # 1. Standard concise PDF HTML
        out_path = Path(args.output) if args.output else Path(f'{base}.concise4pdf.html')
        doctree = _parse_doctree(source, source_path=input_path, strict=args.strict)
        if target_outdir is not None:
            collected_resources = _collect_referenced_resources_from_doctree(
                doctree, input_path.resolve().parent, b6plus_url=args.b6plus_url
            )
        concise_html = _render_doctree(
            doctree,
            'standard',
            destination_path=out_path,
            b6plus_url=args.b6plus_url,
            include_comments=include_comments,
            strict=args.strict,
        ).decode('utf-8')
        out_path.write_text(concise_html, encoding='utf-8')
        if not args.quiet:
            print(f'Written: {out_path}')

        # 2. Optional step-expanded PDF HTML
        if args.step:
            sub_path = Path(f'{base}.step4pdf.html')
            step_doctree = _parse_doctree(source, source_path=input_path, strict=args.strict)
            step_html = _render_doctree(
                step_doctree,
                'step',
                destination_path=sub_path,
                b6plus_url=args.b6plus_url,
                include_comments=include_comments,
                strict=args.strict,
            ).decode('utf-8')
            sub_path.write_text(step_html, encoding='utf-8')
            if not args.quiet:
                print(f'Written: {sub_path}')

        # 3. Interactive b6plus presentation HTML
        if not args.no_presentation:
            pres_path = Path(f'{base}.presentation.html')
            pres_doctree = _parse_doctree(source, source_path=input_path, strict=args.strict)
            presentation_html = _render_doctree(
                pres_doctree,
                'presentation',
                destination_path=pres_path,
                b6plus_url=args.b6plus_url,
                strict=args.strict,
            ).decode('utf-8')
            pres_path.write_text(presentation_html, encoding='utf-8')
            if not args.quiet:
                print(f'Written: {pres_path}')

    # 4. Optional standalone self-contained folder
    if target_outdir is not None:
        if args.if_changed and not is_standalone_folder_stale(input_path, target_outdir):
            if not args.quiet:
                print(f'Up to date (skipped): {target_outdir}')
        else:
            build_standalone_folder(
                input_path,
                source,
                target_outdir,
                presentation_html=presentation_html,
                concise_html=concise_html,
                step_html=step_html,
                include_step=args.step,
                resources=collected_resources,
                b6plus_url=args.b6plus_url,
                include_comments=include_comments,
                strict=args.strict,
                quiet=args.quiet,
            )

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    if args.output and len(args.input_files) > 1:
        parser.error('-o/--output cannot be used with multiple input files')
    if args.outdir_only and not args.outdir:
        parser.error('--outdir-only requires -d/--outdir')

    exit_code = 0
    for input_file in args.input_files:
        rc = _process_single_file(input_file, args)
        if rc != 0:
            exit_code = rc
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
