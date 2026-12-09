"""
:mod:`tests.unit.checks.test_u_files_headers` module.

Unit tests for :mod:`popo.checks.files`.

Notes
-----
Verify header syntax, directives, identity, and preservation rules.
"""

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.checks.files import validate_headers
from popo.config.files import (
    HeaderRule,
    HeadersConfig,
)
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestHeaderPolicies:
    """Check header syntax and rule order with independent consumer inputs."""

    @pytest.mark.parametrize(
        'kind,content,message',
        (
            *(
                (kind, content, None)
                for kind, content in [
                    (
                        'hash',
                        '# sample\n# Sample\n#\n# Copyright Sample\n#\n# Purpose.\n',
                    ),
                    (
                        'slash',
                        '// sample\n// Sample\n//\n'
                        '// Copyright Sample\n//\n// Purpose.\n',
                    ),
                    (
                        'html',
                        '<!--\nsample\nSample\n\nCopyright Sample\n\nPurpose.\n-->',
                    ),
                    (
                        'xml',
                        '<?xml version="1.0"?>\n<!DOCTYPE sample>\n'
                        '<!--\nsample\nSample\n\nCopyright Sample\n\nPurpose.\n-->',
                    ),
                    ('block', '/*\nsample\nSample\n\nCopyright Sample\n\nPurpose.\n*/'),
                    (
                        'python',
                        '"""sample\nSample\n\nCopyright Sample\n\nPurpose."""\n',
                    ),
                    ('raw', 'sample\nSample\n\nCopyright Sample\n\nPurpose.\n'),
                ]
            ),
            (
                'raw',
                'wrong identity',
                'header does not match configured identity/prefix',
            ),
            (
                'raw',
                'sample\nSample\n\nCopyright Sample\n\n',
                'file purpose is missing',
            ),
            ('raw', 'ÿ', 'header does not match configured identity/prefix'),
            *(
                pytest.param(
                    kind,
                    content,
                    'required leading comment is missing',
                    id=label,
                )
                for kind, content, label in (
                    ('html', 'not a leading comment', 'missing-html-comment'),
                    ('block', '/*\nunterminated', 'unterminated-block-comment'),
                    ('html', '<!--\nunterminated', 'unterminated-html-comment'),
                    ('block', 'not a leading comment', 'missing-block-comment'),
                    (
                        'xml',
                        '<?xml version="1.0"?>\n<!DOCTYPE sample>\nnot a comment',
                        'missing-xml-comment',
                    ),
                )
            ),
        ),
    )
    def test_header_formats_and_failures_are_read_only(
        self,
        headers: HeadersConfig,
        kind: str,
        content: str,
        message: str | None,
    ) -> None:
        """
        Accept documented syntax and report precise header-shape failures.

        Accept each documented header syntax without changing file bytes.
        Report missing identity or purpose independently of filename selection;
        reject missing or unterminated leading comment delimiters. Read the
        selected source exactly once on both acceptance and rejection.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic identity, formats and source-discovery policy.
        kind : str
            Comment syntax selected for the parameterized scenario.
        content : str
            Valid header text or malformed identity, purpose, or delimiters.
        message : str or None
            Exact owned failure reason, or None for an accepted header.
        """
        source = headers.root / 'sample'
        source.write_text(content, encoding='utf-8')
        rule = replace(headers.rules[0], format=kind)
        config = replace(headers, rules=(rule,))
        before = snapshot_files(headers.root)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            assert validate_headers(config) == (
                [] if message is None else [f'sample: {message}']
            )
        read.assert_called_once_with(source, encoding='utf-8')
        assert snapshot_files(headers.root) == before

    @pytest.mark.parametrize(
        'style,prefix,directive,separator',
        (
            pytest.param(
                'hash',
                '# yaml-language-server:',
                '# yaml-language-server: schema',
                '#\n',
                id='hash',
            ),
            pytest.param('slash', '// directive', '// directive', '', id='slash'),
        ),
    )
    @pytest.mark.parametrize('preamble', (False, True))
    @pytest.mark.parametrize('notes', ('Maintainer Notes', 'Notes'))
    def test_optional_schema_preamble_and_required_notes(
        self,
        headers: HeadersConfig,
        style: str,
        prefix: str,
        directive: str,
        separator: str,
        preamble: bool,
        notes: str,
    ) -> None:
        """
        Verify optional schema preamble and required notes.

        Keep schema directives above hash headers and require maintainer text.
        Skip matching directives before slash-comment headers independently
        of hash separators.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic identity, formats and source-discovery policy.
        style : str
            Hash or slash-comment header format selected independently.
        prefix : str
            Configured prefix identifying an optional preamble directive.
        directive : str
            Literal schema or slash-comment directive placed before the header.
        separator : str
            Optional hash-comment separator; slash preambles have none.
        preamble : bool
            Include or omit the optional schema directive.
        notes : str
            Correct maintainer heading or an independently invalid heading.
        """
        body = (
            '# sample\n# Sample\n#\n# Copyright Sample\n#\n# Purpose.\n#\n'
            f'# {notes}\n# - Keep checks read-only.\n'
        )
        rule = replace(
            headers.rules[0],
            format=style,
            required_text=('\n\nMaintainer Notes\n- ',),
            preamble_prefixes=(prefix,),
        )
        config = replace(headers, rules=(rule,))
        source = headers.root / 'sample'
        marker = '#' if style == 'hash' else '//'
        before = f'{directive}\n{separator}' if preamble else ''
        source.write_text(before + body.replace('#', marker), encoding='utf-8')
        original = snapshot_files(headers.root)
        assert validate_headers(config) == (
            []
            if notes == 'Maintainer Notes'
            else ['sample: required header text is missing']
        )
        assert snapshot_files(headers.root) == original

    @pytest.mark.parametrize(
        'first,prefix,trim,before',
        (
            ('', '#!', False, '#!/bin/bash\n'),
            ('// !$*UTF8*$!', '', False, '// !$*UTF8*$!\n'),
            ('', '// swift-tools-version:', False, '// swift-tools-version: 6.4\n'),
            ('', '# ', True, '# Article\n\n'),
        ),
    )
    @pytest.mark.parametrize('present', (True, False), ids=('present', 'missing'))
    def test_required_directives(
        self,
        headers: HeadersConfig,
        first: str,
        prefix: str,
        trim: bool,
        before: str,
        present: bool,
    ) -> None:
        """
        Verify required directives.

        Require configured directives and preserve their first-line position.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic identity, formats and source-discovery policy.
        first : str
            Exact required first-line directive, or an empty string.
        prefix : str
            Required first-line prefix when no exact directive is supplied.
        trim : bool
            Whether blank lines after the directive may be removed.
        before : str
            Executable or consumer directive placed before the header.
        present : bool
            Include the required directive, or test its absence independently.
        """
        body = 'sample\nSample\n\nCopyright Sample\n\nPurpose.'
        source = headers.root / 'sample'
        rule = replace(
            headers.rules[0],
            format='raw',
            first_line=first,
            first_line_prefix=prefix,
            trim_after_first_line=trim,
        )
        config = replace(headers, rules=(rule,))
        source.write_text((before if present else '') + body, encoding='utf-8')
        original = snapshot_files(headers.root)
        assert validate_headers(config) == (
            []
            if present
            else ['sample: required first-line directive is missing or malformed']
        )
        assert snapshot_files(headers.root) == original

    @pytest.mark.parametrize('specific_first', (True, False))
    def test_rule_order_and_optional_purpose(
        self,
        headers: HeadersConfig,
        specific_first: bool,
    ) -> None:
        """
        Verify rule order and optional purpose.

        Apply the first matching rule and permit explicit purpose exceptions.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic identity, formats and source-discovery policy.
        specific_first : bool
            Place the purpose-exempt rule before or after the generic rule.
        """
        (headers.root / 'sample').write_text('literal', encoding='utf-8')
        specific = HeaderRule(('sample',), 'raw', 'literal', purpose_required=False)
        rules = (
            (specific, *headers.rules) if specific_first else (*headers.rules, specific)
        )
        original = snapshot_files(headers.root)
        assert validate_headers(replace(headers, rules=rules)) == (
            []
            if specific_first
            else ['sample: header does not match configured identity/prefix']
        )
        assert snapshot_files(headers.root) == original


# !SECTION
