"""
:mod:`tests.unit.checks.test_u_files_discovery` module.

Unit tests for :mod:`popo.checks.files`.

Notes
-----
Verify header discovery, Git filenames, and filesystem boundaries.
"""

import errno
import os
import subprocess
import sys
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path
from unittest.mock import call, patch

import pytest

from popo.checks.files import validate_headers
from popo.config.files import (
    HeaderRule,
    HeadersConfig,
)
from tests.support.files import snapshot_files

# SECTION: CONSTANTS


GIT_SOURCE_ARGUMENTS = ('ls-files', '--cached', '--others', '--exclude-standard', '-z')


# !SECTION


# SECTION: TESTS


class TestGitSourceFilenames:
    """Preserve Git filename bytes independently of the installed Git tool."""

    @pytest.mark.parametrize(
        'filename',
        (
            'carriage\rreturn',
            'pair\r\nname',
            'unicode-ü',
            'line\nfeed',
            'tab\tname',
            'two words',
            '--option-like',
            'unicode-🚀',
        ),
    )
    def test_filename_is_not_translated(
        self,
        tmp_path: Path,
        filename: str,
    ) -> None:
        """
        Inspect every selected path without newline translation.

        Skip unsupported filename forms without hiding unexpected I/O errors.
        Obtain controlled raw filename bytes through a real isolated Python
        process. Assert Git's invocation separately so text decoding or newline
        translation cannot be enabled by the validator.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        filename : str
            Input filename used in the scenario.
        """
        try:
            (tmp_path / filename).write_text('wrong header', encoding='utf-8')
        except OSError as error:
            if error.errno not in {
                errno.EINVAL,
                errno.ENAMETOOLONG,
                errno.EILSEQ,
                errno.ENOTSUP,
            }:
                raise
            pytest.skip(f'Filename unavailable on this platform: {error}')
        config = HeadersConfig(
            tmp_path,
            'Sample',
            'Notice',
            (HeaderRule(('*',), 'raw', 'expected', purpose_required=False),),
            (),
            (),
        )
        payload = os.fsencode(filename + '\0')
        inventory = subprocess.run(
            [
                sys.executable,
                '-c',
                f'import sys; sys.stdout.buffer.write({payload!r})',
            ],
            capture_output=True,
            timeout=30,
        )
        assert inventory.returncode == 0
        assert inventory.stdout == payload

        before = snapshot_files(tmp_path)
        with patch(
            'popo.checks.files.subprocess.run',
            return_value=inventory,
        ) as invoked:
            assert validate_headers(config) == [
                f'{filename}: header does not match configured identity/prefix',
            ]
        invoked.assert_called_once_with(
            ['git', '-C', str(tmp_path), *GIT_SOURCE_ARGUMENTS],
            capture_output=True,
            timeout=30,
        )
        assert snapshot_files(tmp_path) == before


class TestHeaderDirectoryLinks:
    """Keep existing directory-link discovery behavior unchanged."""

    def test_directory_link_is_not_a_source(
        self,
        headers: HeadersConfig,
        symlink: Callable[[Path, Path], None],
    ) -> None:
        """
        Verify directory link is not a source.

        Inspect file links without treating a linked directory as a source
        file.

        Parameters
        ----------
        headers : HeadersConfig
            Header rules and consumer identity for the scenario.
        symlink : Callable[[Path, Path], None]
            Platform-aware fixture creating a symbolic link or skipping
            support.
        """
        target = headers.root / 'directory'
        target.mkdir()
        source = target / 'sample'
        source.write_text(
            '# sample\n# Sample\n#\n# Copyright Sample\n#\n# Purpose.',
            encoding='utf-8',
        )
        link = headers.root / 'directory-link'
        symlink(link, target)
        before = snapshot_files(headers.root)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            assert validate_headers(headers) == []
        read.assert_called_once_with(source, encoding='utf-8')
        assert link.is_symlink()
        assert link.resolve() == target
        assert snapshot_files(headers.root) == before


class TestHeaderDiscoveryBoundaries:
    """
    Cover header discovery boundaries.

    Cover directive and filesystem failures without touching real sources.
    """

    HEADER = '# sample\n# Sample\n#\n# Copyright Sample\n#\n# Purpose.\n'
    DIRECTIVE_ERROR = 'required first-line directive is missing or malformed'

    @pytest.mark.parametrize(
        'text,required,message',
        (
            ('#!', True, DIRECTIVE_ERROR),
            ('#!/bin/sh\n' + HEADER, False, None),
            ('#!/bin/sh\n' + HEADER, True, None),
            (HEADER, False, None),
            (HEADER, True, DIRECTIVE_ERROR),
            ('#!/bin/sh', True, DIRECTIVE_ERROR),
            ('#!/bin/sh\n', True, 'header does not match configured identity/prefix'),
        ),
    )
    def test_directive_and_header_requirements(
        self,
        headers: HeadersConfig,
        text: str,
        required: bool,
        message: str | None,
    ) -> None:
        """
        Distinguish directive failures from missing hash-header content.

        Report a file containing only its configured first-line prefix. Allow
        a shebang before a hash header without requiring a directive; requiring
        the directive still requires a newline and the configured header.

        Parameters
        ----------
        headers : HeadersConfig
            Header rules and consumer identity for the scenario.
        text : str
            Complete input with a present, absent or truncated shebang and
            optional identity/purpose header.
        required : bool
            Require a first-line directive beginning with the shebang prefix.
        message : str or None
            Complete rule diagnostic, or None when both requirements pass.
        """
        source = headers.root / 'sample'
        source.write_text(text, encoding='utf-8')
        rule = (
            replace(headers.rules[0], first_line_prefix='#!')
            if required
            else headers.rules[0]
        )
        before = snapshot_files(headers.root)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            assert validate_headers(replace(headers, rules=(rule,))) == (
                [] if message is None else [f'sample: {message}']
            )
        read.assert_called_once_with(source, encoding='utf-8')
        assert snapshot_files(headers.root) == before

    def test_walk_failure_is_reported(
        self,
        headers: HeadersConfig,
    ) -> None:
        """
        Keep recursive fallback permission failures visible to consumers.

        Parameters
        ----------
        headers : HeadersConfig
            Header rules and consumer identity for the scenario.
        """

        def walk(
            path: Path,
            *,
            on_error: Callable[[OSError], None],
        ) -> Iterator[tuple[Path, list[str], list[str]]]:
            """
            Simulate a traversal failure through the supplied callback.

            Parameters
            ----------
            path : Path
                Input path inspected by the operation.
            on_error : Callable[[OSError], None]
                Directory-walk error callback supplied by the caller.

            Returns
            -------
            collections.abc.Iterator[tuple[pathlib.Path, list[str], list[str]]]
                Empty walk results after the supplied error callback returns.
                Callback exceptions propagate instead of returning an iterator.

            Raises
            ------
            OSError
                The caller's error callback propagates the traversal failure.
            """
            on_error(PermissionError('cannot traverse source'))
            return iter(())

        before = snapshot_files(headers.root)
        with patch.object(Path, 'walk', walk):
            assert validate_headers(headers) == [
                'header source discovery failed: cannot traverse source',
            ]
        assert snapshot_files(headers.root) == before


class TestHeaderSourceDiscovery:
    """Keep Git inventory and filesystem fallback scenarios independent."""

    @pytest.mark.parametrize('git_marker', ('directory', 'file'))
    def test_broken_git_inventory_fails(
        self,
        headers: HeadersConfig,
        git_marker: str,
    ) -> None:
        """
        Report a broken repository rather than silently changing discovery.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic consumer root and header policy.
        git_marker : str
            Repository metadata directory or worktree-style metadata file.
        """
        marker = headers.root / '.git'
        if git_marker == 'directory':
            marker.mkdir()
        else:
            marker.write_text('gitdir: PRIVATE metadata location', encoding='utf-8')
        before = snapshot_files(headers.root)
        with (
            patch.object(
                Path,
                'walk',
                side_effect=AssertionError('must not fall back'),
            ),
            patch(
                'popo.checks.files.subprocess.run',
                return_value=subprocess.CompletedProcess(
                    [],
                    128,
                    b'',
                    b'PRIVATE broken repository',
                ),
            ),
        ):
            assert validate_headers(headers) == [
                'header source discovery failed: Git source inventory failed',
            ]
        assert snapshot_files(headers.root) == before

    def test_discovery_timeout_is_failure(
        self,
        headers: HeadersConfig,
    ) -> None:
        """
        Bound Git discovery and retain timeout failures as diagnostics.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic identity, formats and source-discovery policy.
        """
        error = subprocess.TimeoutExpired('git', 30)
        before = snapshot_files(headers.root)
        with patch('popo.checks.files.subprocess.run', side_effect=error):
            assert validate_headers(headers) == [
                f'header source discovery failed: {error}',
            ]
        assert snapshot_files(headers.root) == before

    @pytest.mark.parametrize(
        'error',
        (None, FileNotFoundError('Git executable unavailable')),
        ids=('not-a-repository', 'git-unavailable'),
    )
    def test_unavailable_git_inventory_uses_local_discovery(
        self,
        headers: HeadersConfig,
        error: FileNotFoundError | None,
    ) -> None:
        """
        Support non-Git consumers with or without an available Git executable.

        A rejected Git inventory and a missing executable both select local
        discovery. Keep the scenarios independent of the installed Git tool.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic consumer root and header policy.
        error : FileNotFoundError or None
            Missing-executable failure, or None to return a non-repository
            process result instead.
        """
        (headers.root / 'sample').write_text('missing header', encoding='utf-8')
        before = snapshot_files(headers.root)
        with (
            patch(
                'popo.checks.files.subprocess.run',
                side_effect=error,
                return_value=subprocess.CompletedProcess(
                    [],
                    128,
                    b'',
                    b'PRIVATE not a repository',
                ),
            ) as run,
            patch.object(Path, 'walk', autospec=True, side_effect=Path.walk) as walk,
        ):
            assert validate_headers(headers) == [
                'sample: header does not match configured identity/prefix',
            ]
        run.assert_called_once_with(
            ['git', '-C', str(headers.root), *GIT_SOURCE_ARGUMENTS],
            capture_output=True,
            timeout=30,
        )
        walk.assert_called_once()
        assert walk.call_args.args == (headers.root,)
        assert snapshot_files(headers.root) == before

    @pytest.mark.parametrize(
        'payload',
        (
            b'tracked\0untracked\0deleted\0',
            b'untracked\0tracked\0tracked\0deleted\0\0',
        ),
    )
    def test_tracked_untracked_deleted_and_ignored_sources(
        self,
        headers: HeadersConfig,
        payload: bytes,
    ) -> None:
        """
        Use Git inventory without inspecting deleted or ignored files.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic identity, formats and source-discovery policy.
        payload : bytes
            NUL-delimited selected names, including order and duplicate traps.
        """
        sources = [headers.root / name for name in ('tracked', 'untracked')]
        for source in sources:
            source.write_text(
                f'# {source.name}\n# Sample\n#\n# Copyright Sample\n#\n# Purpose.',
                encoding='utf-8',
            )
        (headers.root / 'ignored.bin').write_bytes(b'\xff')
        before = snapshot_files(headers.root)
        with (
            patch(
                'popo.checks.files.subprocess.run',
                return_value=subprocess.CompletedProcess([], 0, payload, b''),
            ) as run,
            patch.object(
                Path,
                'walk',
                side_effect=AssertionError('must not fall back'),
            ),
            patch.object(
                Path,
                'read_text',
                autospec=True,
                side_effect=Path.read_text,
            ) as read,
        ):
            assert validate_headers(headers) == []
        run.assert_called_once_with(
            ['git', '-C', str(headers.root), *GIT_SOURCE_ARGUMENTS],
            capture_output=True,
            timeout=30,
        )
        assert read.call_args_list == [
            call(source, encoding='utf-8') for source in sources
        ]
        assert snapshot_files(headers.root) == before


# !SECTION
