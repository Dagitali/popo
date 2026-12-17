"""
:mod:`popo.checks.docs_style` module.

Check Markdown heading capitalization without touching code examples.
"""

import re
import subprocess
from pathlib import Path

from markdown_it import MarkdownIt
from markdown_it.utils import EnvType

from ..config._common import ConfigurationError, read_popo, require_table
from .file_manifest import confined

# SECTION: CONSTANTS


MINOR = {
    'a',
    'an',
    'and',
    'as',
    'at',
    'but',
    'by',
    'for',
    'from',
    'in',
    'nor',
    'of',
    'on',
    'or',
    'per',
    'the',
    'to',
    'via',
    'vs',
    'with',
}

BRANDS: set[str] = set()


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _body(
    text: str,
) -> str:
    """
    Mask bounded metadata without changing source line numbers.

    Parameters
    ----------
    text : str
        CommonMark document with optional bounded YAML metadata.

    Returns
    -------
    str
        Document with recognized metadata replaced by blank lines.
    """
    lines = text.splitlines(keepends=True)
    # Only skip a bounded, key-value metadata header; an opening horizontal
    # rule or unterminated header must not hide the rest of the document.
    if lines and lines[0].strip() == '---':
        closing = next(
            (i for i in range(1, len(lines)) if lines[i].strip() in ('---', '...')),
            None,
        )
        if closing is not None and any(
            re.match(r'^[A-Za-z_][\w-]*\s*:', line) for line in lines[1:closing]
        ):
            text = '\n' * (closing + 1) + ''.join(lines[closing + 1 :])
    return text


# !SECTION


# SECTION: FUNCTIONS


def heading_errors(
    text: str,
    *,
    brands: set[str] | None = None,
) -> list[int]:
    """
    Locate headings that violate the repository Title Case convention.

    Parameters
    ----------
    text : str
        CommonMark text, with optional bounded key-value YAML frontmatter.
    brands : set[str] or None, optional
        Consumer-selected case-sensitive exceptions to Title Case.

    Returns
    -------
    list[int]
        One-based invalid heading lines; inline code and product names are
        exempt.
    """
    text = _body(text)
    tokens = MarkdownIt('commonmark').parse(text)
    errors = []
    for index, token in enumerate(tokens):
        if token.type != 'heading_open' or token.map is None:
            continue
        inline = tokens[index + 1]
        # Keep code as a position placeholder, without inspecting identifiers.
        # Link destinations never become text tokens, unlike regex extraction.
        visible = ''.join(
            '0'
            if child.type == 'code_inline'
            else child.content
            if child.type in ('text', 'image')
            else ''
            for child in (inline.children or [])
        )
        words = re.findall(r'[A-Za-z0-9]+', visible)
        for position, word in enumerate(words):
            if (
                word.isdigit()
                or word in (BRANDS if brands is None else brands)
                or word.isupper()
            ):
                continue
            if word in MINOR and position not in (0, len(words) - 1):
                continue
            if not word[0].isupper():
                errors.append(token.map[0] + 1)
                break
    return errors


def validate(
    root: Path,
) -> list[str]:
    """
    Apply opt-in Markdown style to tracked consumer documents.

    Parameters
    ----------
    root : pathlib.Path
        Consumer containing optional docs-style configuration.

    Returns
    -------
    list[str]
        Heading/reference findings with original source line numbers.

    Raises
    ------
    ConfigurationError
        Style settings contain unknown keys or invalid types.
    OSError, UnicodeError, subprocess.CalledProcessError
        Policy, Git file enumeration or selected source cannot be read.
    """
    settings = read_popo(root)
    if 'docs-style' not in settings:
        return []
    table = require_table(settings['docs-style'], name='docs-style')
    if table.keys() - {'title-case', 'brands', 'reference-order', 'reference-footer'}:
        raise ConfigurationError('Unknown docs-style setting')
    brands = table.get('brands', [])
    if not isinstance(brands, list) or not all(isinstance(x, str) for x in brands):
        raise ConfigurationError('docs-style.brands must be a string array')
    for key in ('title-case', 'reference-order', 'reference-footer'):
        if type(table.get(key, False)) is not bool:
            raise ConfigurationError(f'docs-style.{key} must be boolean')
    files = (
        subprocess.check_output(
            ['git', '-C', str(root), 'ls-files', '-z', '--', '*.md'],
        )
        .decode()
        .split('\0')
    )
    failures: list[str] = []
    for name in filter(None, files):
        path = confined(root, name)
        text = path.read_text()
        if table.get('title-case', False):
            failures.extend(
                f'{path}:{line}: heading must use Title Case'
                for line in heading_errors(text, brands=set(brands))
            )
        lines = text.splitlines()
        environment: EnvType = {}
        MarkdownIt('commonmark').parse(_body(text), environment)
        definitions = list(environment.get('references', {}).values())
        definitions.extend(environment.get('duplicate_refs', []))
        references = []
        for definition in definitions:
            start, end = definition['map']
            # The convention concerns single-line reference definitions only.
            if end - start != 1:
                continue
            match = re.match(r'^ {0,3}\[([^]\n]+)\]:[ \t]*(.+)$', lines[start])
            if match:
                references.append((start, match[1], match[2]))
        references.sort()
        if not references:
            continue
        labels = [label.casefold() for _, label, _ in references]
        if len(labels) != len(set(labels)):
            failures.append(f'{path}: duplicate reference labels')
        keys = [(target, label) for _, label, target in references]
        if table.get('reference-order', False) and keys != sorted(keys):
            failures.append(
                f'{path}: references must be sorted by destination/label',
            )
        if table.get('reference-footer', False):
            selected = {line for line, _, _ in references}
            if any(
                line.strip() and index not in selected
                for index, line in enumerate(lines)
                if index >= references[0][0]
            ):
                failures.append(
                    f'{path}: reference definitions must form a footer',
                )
    return failures


# !SECTION
