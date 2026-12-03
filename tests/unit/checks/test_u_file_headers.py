"""
:mod:`tests.unit.checks.test_u_file_headers` module.

Verify header syntax, directives, identity, and preservation rules.
"""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.checks.files import validate_headers
from popo.config.files import (
    HeaderException,
    HeaderRule,
    HeadersConfig,
)
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestHeaderPolicies:
    """Check header syntax and rule order with independent consumer inputs."""

    def test_binary_exception_is_not_decoded(
        self,
        headers: HeadersConfig,
    ) -> None:
        """
        Preserve exempt source bytes without opening their text contents.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic consumer root and header policy.
        """
        (headers.root / 'image.bin').write_bytes(b'\xff')
        config = replace(headers, exceptions=(HeaderException(('*.bin',), 'Artwork'),))
        error = AssertionError('must not decode')
        with patch.object(Path, 'read_text', side_effect=error):
            assert validate_headers(config) == []

    @pytest.mark.parametrize(
        ('kind', 'content'),
        [
            ('hash', '# sample\n# Sample\n#\n# Copyright Sample\n#\n# Purpose.\n'),
            (
                'slash',
                '// sample\n// Sample\n//\n// Copyright Sample\n//\n// Purpose.\n',
            ),
            ('html', '<!--\nsample\nSample\n\nCopyright Sample\n\nPurpose.\n-->'),
            (
                'xml',
                '<?xml version="1.0"?>\n<!DOCTYPE sample>\n'
                '<!--\nsample\nSample\n\nCopyright Sample\n\nPurpose.\n-->',
            ),
            ('block', '/*\nsample\nSample\n\nCopyright Sample\n\nPurpose.\n*/'),
            ('python', '"""sample\nSample\n\nCopyright Sample\n\nPurpose."""\n'),
            ('raw', 'sample\nSample\n\nCopyright Sample\n\nPurpose.\n'),
        ],
    )
    def test_comment_formats(
        self,
        headers: HeadersConfig,
        kind: str,
        content: str,
    ) -> None:
        """
        Verify comment formats.

        Accept each documented header syntax without changing file bytes.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic identity, formats and source-discovery policy.
        kind : str
            Comment syntax selected for this parameterized scenario.
        content : str
            Synthetic source contents whose observable result is checked.
        """
        source = headers.root / 'sample'
        source.write_text(content, encoding='utf-8')
        rule = replace(headers.rules[0], format=kind)
        original = snapshot_files(headers.root)
        assert validate_headers(replace(headers, rules=(rule,))) == []
        assert snapshot_files(headers.root) == original

    def test_escaping_header_symlink_even_with_exception(
        self,
        headers: HeadersConfig,
        symlink: Callable[[Path, Path], None],
    ) -> None:
        """
        Reject escapes before reading or exempting the linked contents.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic identity, formats and source-discovery policy.
        symlink : collections.abc.Callable
            Platform-aware creator for synthetic symbolic links.
        """
        outside = headers.root.parent / (headers.root.name + '-outside')
        outside.write_bytes(b'\xff')
        symlink(headers.root / 'sample', outside)
        config = replace(
            headers,
            exceptions=(HeaderException(('*',), 'Test exception'),),
        )
        before = snapshot_files(headers.root)
        assert validate_headers(config) == ['sample: header source escapes repository']
        assert snapshot_files(headers.root) == before
        assert outside.read_bytes() == b'\xff'

    def test_exception_unknown_format_and_ignored_artifacts(
        self,
        headers: HeadersConfig,
    ) -> None:
        """
        Verify exception unknown format and ignored artifacts.

        Preserve binary exceptions while rejecting unknown maintained formats.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic identity, formats and source-discovery policy.
        """
        (headers.root / '.hidden').write_bytes(b'\xff')
        (headers.root / 'image.bin').write_bytes(b'\xff')
        (headers.root / '.build').mkdir()
        (headers.root / '.build/cache').write_bytes(b'\xff')
        config = replace(
            headers,
            rules=(replace(headers.rules[0], patterns=('*.py',)),),
            exceptions=(HeaderException(('*.bin',), 'Binary asset'),),
        )
        failures = validate_headers(config)
        assert len(failures) == 1
        assert '.hidden: unclassified' in failures[0]

    @pytest.mark.parametrize(
        ('content', 'message'),
        [
            pytest.param(b'def invalid:', 'invalid Python', id='invalid-python'),
            pytest.param(b'\xff\xfe', 'decode', id='undecodable-source'),
        ],
    )
    def test_invalid_python_and_binary_without_exception(
        self,
        headers: HeadersConfig,
        content: bytes,
        message: str,
    ) -> None:
        """
        Verify invalid python and binary without exception.

        Fail malformed Python and undecodable source instead of skipping it.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic identity, formats and source-discovery policy.
        content : bytes
            Malformed or undecodable source written independently per case.
        message : str
            Expected diagnostic for the rejected source.
        """
        source = headers.root / 'sample'
        source.write_bytes(content)
        config = replace(headers, rules=(replace(headers.rules[0], format='python'),))
        failures = validate_headers(config)
        assert len(failures) == 1
        assert message in failures[0]
        assert source.read_bytes() == content

    @pytest.mark.parametrize(
        ('content', 'message'),
        [
            ('wrong identity', 'identity'),
            ('sample\nSample\n\nCopyright Sample\n\n', 'purpose'),
            ('\xff', 'identity'),
        ],
    )
    def test_malformed_headers(
        self,
        headers: HeadersConfig,
        content: str,
        message: str,
    ) -> None:
        """
        Verify malformed headers.

        Report missing identity or purpose independently of filename selection.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic identity, formats and source-discovery policy.
        content : str
            Synthetic source contents whose observable result is checked.
        message : str
            Expected diagnostic identifying the failed policy boundary.
        """
        (headers.root / 'sample').write_text(content, encoding='utf-8')
        config = replace(headers, rules=(replace(headers.rules[0], format='raw'),))
        assert message in validate_headers(config)[0]

    @pytest.mark.parametrize(
        ('kind', 'content'),
        [
            ('html', 'not a leading comment'),
            ('block', '/*\nunterminated'),
        ],
    )
    def test_missing_comment_delimiters(
        self,
        headers: HeadersConfig,
        kind: str,
        content: str,
    ) -> None:
        """
        Reject missing or unterminated leading comment delimiters.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic consumer root and header policy.
        kind : str
            Comment syntax selected for the scenario.
        content : str
            Invalid leading-comment source contents.
        """
        (headers.root / 'sample').write_text(content, encoding='utf-8')
        rule = replace(headers.rules[0], format=kind)
        assert 'leading comment' in validate_headers(replace(headers, rules=(rule,)))[0]

    @pytest.mark.parametrize(
        ('style', 'prefix', 'directive', 'separator'),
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
    @pytest.mark.parametrize('preamble', [False, True])
    @pytest.mark.parametrize('notes', ['Maintainer Notes', 'Notes'])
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

    def test_read_failures_are_reported(
        self,
        headers: HeadersConfig,
    ) -> None:
        """
        Keep unreadable source files from passing header validation.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic consumer root and header policy.
        """
        (headers.root / 'sample').write_text('source', encoding='utf-8')
        error = PermissionError('unreadable source')
        before = snapshot_files(headers.root)
        with patch.object(Path, 'read_text', side_effect=error):
            assert validate_headers(headers) == ['sample: unreadable source']
        assert snapshot_files(headers.root) == before

    @pytest.mark.parametrize(
        ('first', 'prefix', 'trim', 'before'),
        [
            ('', '#!', False, '#!/bin/bash\n'),
            ('// !$*UTF8*$!', '', False, '// !$*UTF8*$!\n'),
            ('', '// swift-tools-version:', False, '// swift-tools-version: 6.4\n'),
            ('', '# ', True, '# Article\n\n'),
        ],
    )
    @pytest.mark.parametrize('present', [True, False], ids=['present', 'missing'])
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

    @pytest.mark.parametrize('specific_first', [True, False])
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
