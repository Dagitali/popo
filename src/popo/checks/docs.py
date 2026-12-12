"""
:mod:`popo.checks.docs` module.

Validate repository-local Markdown links and heading anchors.
"""

import re
from collections.abc import Iterator
from itertools import chain
from pathlib import Path
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt
from markdown_it.token import Token
from markdown_it.utils import EnvType

# SECTION: CONSTANTS


FENCE_PATTERN = re.compile(r'^ {0,3}(?P<marker>`{3,}|~{3,})')
EXPLICIT_ANCHOR_PATTERN = re.compile(
    r'<a\s+(?:name|id)=["\']([^"\']+)["\']',
    re.IGNORECASE,
)
HEADING_PATTERN = re.compile(r'^#{1,6}\s+(?P<heading>.+?)\s*#*\s*$')
LINK_PATTERN = re.compile(r'(?P<image>!?)\[[^\]]*\]\((?P<target>[^)]+)\)')
REFERENCE_PATTERN = re.compile(
    r'^ {0,3}\[(?P<label>[^]\n]+)\]:[ \t]*(?P<target><[^>]*>|\S+)',
)
REFERENCE_USE_PATTERN = re.compile(r'\[([^]\n]+)\][ \t]*\[([^]\n]*)\]')
INLINE_CODE_PATTERN = re.compile(r'(?<!`)(`+)(?!`)(.*?)\1(?!`)')

IGNORED_PARTS = {
    '.git',
    '.mypy_cache',
    '.pytest_cache',
    '.ruff_cache',
    '.venv',
    '__pycache__',
    'build',
    'dist',
    'htmlcov',
    'node_modules',
}


# !SECTION


# SECTION: CLASSES


class _HeadingParser:
    """
    Reuse document reference definitions and one parser for heading labels.


    Attributes
    ----------
    _parser : markdown_it.MarkdownIt
        One CommonMark parser reused for this document's inline heading labels.
    _environment : markdown_it.utils.EnvType
        Document-local reference definitions collected before heading parsing.

    Notes
    -----
    State belongs to one inspected document, never a process-global cache.
    Entity decoding remains disabled for inline heading labels; collecting
    reference definitions retains the complete CommonMark document parse.
    """

    def __init__(
        self,
        lines: list[tuple[int, str]],
    ) -> None:
        """
        Collect document references before interpreting any heading labels.

        Parameters
        ----------
        lines : list[tuple[int, str]]
            Visible Markdown lines retaining their original source positions.
            Document reference definitions collected by the CommonMark parser
            remain local to this instance.
        """
        self._parser = MarkdownIt('commonmark')
        self._environment: EnvType = {}
        self._parser.parse('\n'.join(line for _, line in lines), self._environment)
        self._parser.disable('entity')

    @staticmethod
    def _inline_text(
        tokens: list[Token],
    ) -> str:
        """
        Collect visible text from heading tokens, including image labels.

        Parameters
        ----------
        tokens : list[markdown_it.token.Token]
            Inline tokens with nesting bounded by the parser's configured
            limit.

        Returns
        -------
        str
            Label/code text without link destinations or formatting delimiters.
        """
        parts = []
        for token in tokens:
            if token.type == 'image':
                parts.append(_HeadingParser._inline_text(token.children or []))
            elif token.type in ('text', 'code_inline'):
                parts.append(token.content)
            elif token.type in ('softbreak', 'hardbreak'):
                parts.append(' ')
        return ''.join(parts)

    def slugify(
        self,
        heading: str,
    ) -> str:
        """
        Convert heading text to the checker's simplified lowercase anchor slug.

        Parameters
        ----------
        heading : str
            Heading text after removal of the Markdown heading markers.

        Returns
        -------
        str
            Normalized anchor base, possibly empty, without a duplicate suffix.

        Notes
        -----
        Use visible inline/link labels instead of their destinations, then
        strip
        HTML tags and surrounding whitespace and retain word characters,
        hyphens, and spaces, then replace each surviving space with a hyphen.
        Preserve repeated spaces, including those left by removed punctuation,
        so generated IDs agree with GitHub rather than collapsing boundaries.
        Underscores are retained. Duplicate suffixes are added by
        :func:`~popo.checks.docs._anchors`, not here; full Markdown rendering
        and
        entity decoding are not performed.
        """
        inline = self._parser.parseInline(heading, self._environment)
        heading = self._inline_text(inline[0].children or [])
        heading = re.sub(r'<[^>]+>', '', heading).strip().lower()
        heading = re.sub(r'[^\w\- ]', '', heading)
        return heading.replace(' ', '-')


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _anchors(
    path: Path,
) -> set[str]:
    """
    Collect supported heading and explicit HTML anchors outside fenced code.

    Parameters
    ----------
    path : pathlib.Path
        UTF-8 Markdown target to inspect.

    Returns
    -------
    set[str]
        Lowercase heading slugs and lowercased HTML anchor names or IDs.
        Repeated heading slugs receive ``-1``, ``-2``, and later suffixes,
        skipping names already allocated to any heading. Naturally suffixed
        headings participate in collision checks; explicit HTML anchors do
        not increment or reserve heading-duplicate counters.

    Raises
    ------
    OSError
        If the Markdown file cannot be read.
    UnicodeError
        If the file cannot be decoded as UTF-8.

    Notes
    -----
    Only the supported ATX headings and HTML anchor patterns are recognized.
    This is not a complete renderer-specific Markdown anchor implementation.
    """
    anchors: set[str] = set()
    counts: dict[str, int] = {}
    lines = list(_content_lines(path))
    headings = _HeadingParser(lines)
    for _, line in lines:
        anchors.update(
            match[1].lower() for match in EXPLICIT_ANCHOR_PATTERN.finditer(line)
        )
        match = HEADING_PATTERN.match(line)
        if match is None:
            continue
        base = headings.slugify(match.group('heading'))
        slug = base
        while slug in counts:
            counts[base] += 1
            slug = f'{base}-{counts[base]}'
        counts[slug] = 0
        anchors.add(slug)
    return anchors


def _content_lines(
    path: Path,
) -> Iterator[tuple[int, str]]:
    """
    Yield source lines outside recognized backtick or tilde code fences.

    Parameters
    ----------
    path : pathlib.Path
        UTF-8 Markdown file; the complete file is read when iteration begins.

    Yields
    ------
    tuple[int, str]
        Original one-based line number and visible text without its newline
        or HTML comment spans. Text on either side of a comment is joined.

    Raises
    ------
    OSError
        If the file cannot be read when iteration begins.
    UnicodeError
        If the file cannot be decoded as UTF-8 when iteration begins.

    Notes
    -----
    Fences start with at least three matching markers after at most three
    spaces. Closing fences must use the same marker, be at least as long,
    and have only whitespace after the markers. Fence lines are excluded;
    an unclosed fence suppresses all remaining lines. HTML comments are masked
    without changing line numbers. Inline code and indented code blocks are
    not filtered here; link scanning separately masks inline code.
    """
    fence: str | None = None
    in_comment = False
    for line_number, line in enumerate(
        path.read_text(encoding='utf-8').splitlines(),
        start=1,
    ):
        marker = None if in_comment else FENCE_PATTERN.match(line)
        if marker is not None:
            candidate = marker.group('marker')
            if fence is None:
                fence = candidate
                continue
            if (
                candidate[0] == fence[0]
                and len(candidate) >= len(fence)
                and not line.removeprefix(marker.group()).strip()
            ):
                fence = None
                continue
        if fence is not None:
            continue
        # Comment delimiters inside inline code are literal Markdown examples.
        visible = INLINE_CODE_PATTERN.sub(lambda match: ' ' * len(match.group()), line)
        parts: list[str] = []
        position = 0
        while True:
            delimiter = '-->' if in_comment else '<!--'
            index = (line if in_comment else visible).find(delimiter, position)
            if index < 0:
                if not in_comment:
                    parts.append(line[position:])
                break
            if not in_comment:
                parts.append(line[position:index])
            position = index + len(delimiter)
            in_comment = not in_comment
        yield line_number, ''.join(parts)


def _markdown_paths(
    root: Path,
) -> list[Path]:
    """
    Return sorted paths matching ``*.md`` beneath the repository root.

    Parameters
    ----------
    root : pathlib.Path
        Directory from which recursive source discovery begins.

    Returns
    -------
    list[pathlib.Path]
        Sorted glob matches outside ignored root-relative path components.
        Matches are not separately filtered to regular files.

    Notes
    -----
    Ignore a path when any root-relative component exactly matches a name in
    :data:`~popo.checks.docs.IGNORED_PARTS`; substring matches such as
    docs/building.md remain. Prune ignored directories before descending into
    them. Filtering applies to discovered sources, not explicitly linked
    targets. Glob matching follows the host filesystem's case
    rules. Discovery does not enforce the resolved-target boundary used during
    link validation.
    """
    paths: list[Path] = []
    for directory, directories, filenames in root.walk():
        directories[:] = [name for name in directories if name not in IGNORED_PARTS]
        paths.extend(
            directory / name
            for name in chain(directories, filenames)
            if name not in IGNORED_PARTS and Path(name).match('*.md')
        )
    return sorted(paths)


def _target_findings(
    source: Path,
    line_number: int,
    target: str,
    image: bool,
    resolved_root: Path,
    anchor_cache: dict[Path, set[str]],
) -> list[str]:
    """
    Check one URL's local destination and optional Markdown anchor.

    Parameters
    ----------
    source : pathlib.Path
        Markdown source used for relative target resolution and diagnostics.
    line_number : int
        Original one-based source line containing the link or definition.
    target : str
        Parsed destination text, possibly angle-wrapped or followed by a title.
    image : bool
        Whether the destination is an inline image rather than a regular link.
    resolved_root : pathlib.Path
        Resolved repository boundary for local targets.
    anchor_cache : dict[pathlib.Path, set[str]]
        Per-invocation cache updated only for inspected Markdown targets.

    Returns
    -------
    list[str]
        Malformed URL, missing target, escape or anchor findings. External URLs
        are skipped without fetching; no finding proves remote validity.

    Raises
    ------
    OSError, UnicodeError
        Target resolution, inspection, reading or UTF-8 decoding fails.

    Notes
    -----
    Malformed URLs and invalid local paths become diagnostics so later links
    are checked; filesystem I/O and decoding errors still propagate.
    Existing directory links need no README unless they include a fragment.
    """
    raw_target = target.strip().split(' "', maxsplit=1)[0].strip('<>')
    try:
        parsed = urlsplit(raw_target)
        if parsed.scheme or parsed.netloc:
            return []
        target_path = (
            source if not parsed.path else source.parent / unquote(parsed.path)
        )
        directory = target_path.is_dir()
        if directory and parsed.fragment:
            target_path = target_path / 'README.md'
        resolved_target = target_path.resolve()
    except ValueError:
        return [f'{source}:{line_number}: invalid link target: {raw_target}']
    if not resolved_target.is_relative_to(resolved_root):
        return [f'{source}:{line_number}: link escapes repository: {raw_target}']
    if directory and not parsed.fragment and not image:
        return []
    if not target_path.is_file():
        return [f'{source}:{line_number}: local target does not exist: {raw_target}']
    if parsed.fragment and target_path.suffix.lower() == '.md':
        anchor_path = resolved_target
        anchors = anchor_cache.get(anchor_path)
        if anchors is None:
            anchors = anchor_cache[anchor_path] = _anchors(anchor_path)
        if unquote(parsed.fragment).lower() not in anchors:
            return [f'{source}:{line_number}: anchor does not exist: {raw_target}']
    return []


# !SECTION


# SECTION: FUNCTIONS


def validate(
    root: Path,
) -> list[str]:
    """
    Return Markdown URL-syntax and repository-local target findings.

    Parameters
    ----------
    root : pathlib.Path
        Repository tree to inspect, excluding known generated directories.

    Returns
    -------
    list[str]
        Missing-root, missing-target, missing-anchor, repository-escape,
        invalid-reference and malformed-URL/local-path findings. Diagnostics
        retain the source path and original line number.

    Raises
    ------
    OSError
        If a discovered source or inspected Markdown target cannot be read.
    UnicodeError
        If inspected Markdown cannot be decoded as UTF-8.

    Notes
    -----
    Inspect inline links/images and single-line reference definitions outside
    fenced code, HTML comments, and inline code. Accept heading and explicit
    HTML anchors; headings do not require explicit HTML tags. Normalize
    reference labels with whitespace folding and case folding; reject
    conflicting destinations and undefined full or collapsed reference uses.
    Shortcut reference syntax and nested/escaped link syntax are not fully
    supported. Malformed URLs and invalid decoded local paths become findings
    without stopping later links.
    External URLs are skipped without network requests. Fragments are validated
    only for Markdown targets; other local targets are checked for existence.
    Files are never modified.
    Check reference definitions even when unused. Accept existing directory
    links without fragments; resolve directory fragments through README.md.
    Decode local URL paths and reject destinations whose resolved paths fall
    outside the resolved root, including symlinked targets. This boundary is
    a link-target policy, not a filesystem sandbox for source discovery.
    Cache Markdown anchors only within this invocation, keyed by resolved path.
    """
    if not root.is_dir():
        return [f'repository root does not exist: {root}']
    resolved_root = root.resolve()
    failures: list[str] = []
    anchor_cache: dict[Path, set[str]] = {}
    for source in _markdown_paths(root):
        lines = list(_content_lines(source))
        references: dict[str, str] = {}
        for line_number, line in lines:
            reference = REFERENCE_PATTERN.match(line)
            if reference is None:
                continue
            label = ' '.join(reference.group('label').split()).casefold()
            target = reference.group('target').strip('<>')
            if label in references and references[label] != target:
                failures.append(
                    f'{source}:{line_number}: conflicting reference: '
                    f'{reference.group('label')}',
                )
            references.setdefault(label, target)
        for line_number, line in lines:
            reference = REFERENCE_PATTERN.match(line)
            targets: Iterator[tuple[str, bool]]
            if reference is not None:
                targets = iter(((reference.group('target'), False),))
            else:
                line = INLINE_CODE_PATTERN.sub('', line)
                for match in REFERENCE_USE_PATTERN.finditer(line):
                    text, label = match.groups()
                    label = label or text
                    if ' '.join(label.split()).casefold() not in references:
                        failures.append(
                            f'{source}:{line_number}: undefined reference: {label}',
                        )
                targets = (
                    (match.group('target'), bool(match.group('image')))
                    for match in LINK_PATTERN.finditer(line)
                )
            for target, image in targets:
                failures.extend(
                    _target_findings(
                        source,
                        line_number,
                        target,
                        image,
                        resolved_root,
                        anchor_cache,
                    ),
                )
    return failures


# !SECTION
