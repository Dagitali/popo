"""
:mod:`tests.unit.checks.test_u_header_inputs` module.

Verify read failures, explicit exceptions, ignored inputs, and containment.
"""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.checks.files import validate_headers
from popo.config.files import HeaderException, HeadersConfig
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestHeaderInputs:
    """Keep discovery and source inspection read-only under input failures."""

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
        before = snapshot_files(headers.root)
        with patch.object(Path, 'read_text', side_effect=error) as read:
            assert validate_headers(config) == []
        read.assert_not_called()
        assert snapshot_files(headers.root) == before

    @pytest.mark.parametrize('target_exists', (False, True))
    def test_escaping_header_symlink_even_with_exception(
        self,
        headers: HeadersConfig,
        symlink: Callable[[Path, Path], None],
        target_exists: bool,
    ) -> None:
        """
        Reject escapes before reading or exempting the linked contents.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic identity, formats and source-discovery policy.
        symlink : collections.abc.Callable
            Platform-aware creator for synthetic symbolic links.
        target_exists : bool
            Exercise dangling and existing links outside the consumer root.
        """
        root = headers.root / 'checkout'
        root.mkdir()
        outside = headers.root / 'outside.bin'
        if target_exists:
            outside.write_bytes(b'\xff')
        link = root / 'sample'
        symlink(link, outside)
        config = replace(
            headers,
            root=root,
            exceptions=(HeaderException(('*',), 'Test exception'),),
        )
        before = snapshot_files(headers.root)
        with patch.object(
            Path,
            'read_text',
            side_effect=AssertionError('must not read'),
        ) as read:
            assert validate_headers(config) == [
                'sample: header source escapes repository',
            ]
        read.assert_not_called()
        assert snapshot_files(headers.root) == before
        assert link.is_symlink()
        assert link.resolve() == outside
        assert outside.exists() is target_exists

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
        before = snapshot_files(headers.root)
        with patch.object(
            Path,
            'read_text',
            side_effect=AssertionError('must not read'),
        ) as read:
            assert validate_headers(config) == [
                '.hidden: unclassified header format; '
                'configure a rule or preservation exception',
            ]
        read.assert_not_called()
        assert snapshot_files(headers.root) == before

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
        before = snapshot_files(headers.root)
        failures = validate_headers(config)
        assert len(failures) == 1
        assert message in failures[0]
        assert source.read_bytes() == content
        assert snapshot_files(headers.root) == before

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


# !SECTION
