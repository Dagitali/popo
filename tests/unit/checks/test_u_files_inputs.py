"""
:mod:`tests.unit.checks.test_u_files_inputs` module.

Unit tests for :mod:`popo.checks.files`.

Notes
-----
Verify read failures, explicit exceptions, ignored inputs, and containment.
"""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Literal
from unittest.mock import patch

import pytest

from popo.checks.files import validate_headers
from popo.config.files import HeaderException, HeadersConfig
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestHeaderInputs:
    """Keep discovery and source inspection read-only under input failures."""

    @pytest.mark.parametrize('ignored_directory', ('.build', '.venv', '.git'))
    @pytest.mark.parametrize(
        'unclassified,expected',
        (
            (False, ()),
            (
                True,
                (
                    '.hidden: unclassified header format; '
                    'configure a rule or preservation exception',
                ),
            ),
        ),
    )
    def test_binary_exceptions_and_ignored_inputs_are_not_read(
        self,
        headers: HeadersConfig,
        ignored_directory: str,
        unclassified: bool,
        expected: tuple[str, ...],
    ) -> None:
        """
        Preserve exempt source bytes without opening their text contents.

        Preserve binary exceptions while rejecting unknown maintained formats.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic consumer identity, formats, and source-discovery policy.
        ignored_directory : str
            Configured artifact directory whose binary cache stays uninspected.
        unclassified : bool
            Create an unclassified hidden input and select Python-only rules.
        expected : tuple[str, ...]
            Complete ordered diagnostics, empty when every input is exempt.

        Notes
        -----
        Default hash rules and explicit Python rules both preserve binary
        exemptions. Unknown formats produce findings without decoding their
        contents; ignored caches remain outside header inspection entirely.
        """
        (headers.root / 'image.bin').write_bytes(b'\xff')
        cache = headers.root / ignored_directory / 'cache'
        cache.parent.mkdir()
        cache.write_bytes(b'\xff')
        if unclassified:
            (headers.root / '.hidden').write_bytes(b'\xff')
        config = replace(
            headers,
            rules=(replace(headers.rules[0], patterns=('*.py',)),)
            if unclassified
            else headers.rules,
            exceptions=(HeaderException(('*.bin',), 'Binary asset'),),
        )
        before = snapshot_files(headers.root)
        with patch.object(
            Path,
            'read_text',
            side_effect=AssertionError('must not read'),
        ) as read:
            assert validate_headers(config) == list(expected)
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

    @pytest.mark.parametrize(
        'content,header_format,message,error_type',
        (
            pytest.param(
                b'def invalid:',
                'python',
                'invalid Python source',
                None,
                id='invalid-python',
            ),
            pytest.param(b'\xff\xfe', 'python', None, None, id='undecodable-source'),
            pytest.param(
                b'source',
                'hash',
                'unreadable source',
                PermissionError,
                id='read-failure',
            ),
        ),
    )
    def test_invalid_and_unreadable_sources(
        self,
        headers: HeadersConfig,
        content: bytes,
        header_format: Literal['hash', 'python'],
        message: str | None,
        error_type: type[OSError] | None,
    ) -> None:
        """
        Reject malformed, undecodable or unreadable sources without exemptions.

        Fail malformed Python and undecodable source instead of skipping it.
        Keep unreadable source files from passing header validation; preserve
        their bytes and read each selected input exactly once as UTF-8.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic identity, formats and source-discovery policy.
        content : bytes
            Malformed, undecodable or valid bytes for a forced read failure.
        header_format : {'hash', 'python'}
            Header syntax selected independently of the injected I/O failure.
        message : str or None
            Complete owned error, or None to compare the native codec error
            obtained independently from the supplied bytes.
        error_type : type[OSError] or None
            Fresh I/O exception type, or None to use the native text reader.
        """
        source = headers.root / 'sample'
        source.write_bytes(content)
        config = replace(
            headers,
            rules=(replace(headers.rules[0], format=header_format),),
        )
        if message is None:
            with pytest.raises(UnicodeDecodeError) as raised:
                content.decode('utf-8')
            message = str(raised.value)
        before = snapshot_files(headers.root)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=error_type(message)
            if error_type is not None
            else Path.read_text,
        ) as read:
            assert validate_headers(config) == [f'sample: {message}']
        read.assert_called_once_with(source, encoding='utf-8')
        assert source.read_bytes() == content
        assert snapshot_files(headers.root) == before


# !SECTION
