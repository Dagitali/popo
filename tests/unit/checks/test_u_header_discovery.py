"""
:mod:`tests.unit.checks.test_u_header_discovery` module.

Verify header discovery, Git filenames, and filesystem boundaries.
"""

import errno
import subprocess
import sys
from collections.abc import Callable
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


class TestGitSourceFilenames:
    """Preserve Git filename bytes independently of the installed Git tool."""

    @pytest.mark.parametrize(
        'filename',
        ['carriage\rreturn', 'pair\r\nname', 'unicode-ü'],
    )
    def test_filename_is_not_translated(
        self,
        tmp_path: Path,
        filename: str,
    ) -> None:
        """
        Inspect every selected path without newline translation.

        Skip unsupported filename forms without hiding unexpected I/O errors.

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
        run_process = subprocess.run
        payload = (filename + '\0').encode()

        def run(
            command: list[str],
            *,
            capture_output: bool,
            timeout: int,
            text: bool = False,
        ) -> subprocess.CompletedProcess[bytes] | subprocess.CompletedProcess[str]:
            """
            Return controlled output from an isolated Python process.

            Return controlled subprocess output through a real isolated Python
            process.

            Parameters
            ----------
            command : list[str]
                Command selected for invocation in the scenario.
            capture_output : bool
                Whether the delegated process captures its output streams.
            timeout : int
                Maximum subprocess duration in seconds.
            text : bool
                Whether subprocess output is decoded as text instead of bytes.

            Returns
            -------
            subprocess.CompletedProcess
                Completed process carrying the controlled raw filename bytes or
                decoded text.
            """
            return run_process(
                [
                    sys.executable,
                    '-c',
                    f'import sys; sys.stdout.buffer.write({payload!r})',
                ],
                capture_output=capture_output,
                timeout=timeout,
                text=text,
            )

        before = snapshot_files(tmp_path)
        with patch('popo.checks.files.subprocess.run', side_effect=run):
            assert validate_headers(config) == [
                f'{filename}: header does not match configured identity/prefix',
            ]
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
        symlink(headers.root / 'directory-link', target)
        assert validate_headers(headers) == []


class TestHeaderDiscoveryBoundaries:
    """
    Cover header discovery boundaries.

    Cover directive and filesystem failures without touching real sources.
    """

    def test_directive_requires_following_content(
        self,
        headers: HeadersConfig,
    ) -> None:
        """
        Report a file containing only its configured first-line prefix.

        Parameters
        ----------
        headers : HeadersConfig
            Header rules and consumer identity for the scenario.
        """
        (headers.root / 'sample').write_text('#!', encoding='utf-8')
        rule = replace(headers.rules[0], first_line_prefix='#!')
        before = snapshot_files(headers.root)
        assert validate_headers(replace(headers, rules=(rule,))) == [
            'sample: required first-line directive is missing or malformed',
        ]
        assert snapshot_files(headers.root) == before

    def test_optional_shebang(
        self,
        headers: HeadersConfig,
    ) -> None:
        """
        Allow a shebang before a hash header without requiring a directive.

        Parameters
        ----------
        headers : HeadersConfig
            Header rules and consumer identity for the scenario.
        """
        (headers.root / 'sample').write_text(
            '#!/bin/sh\n# sample\n# Sample\n#\n# Copyright Sample\n#\n# Purpose.\n',
            encoding='utf-8',
        )
        assert validate_headers(headers) == []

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
        ) -> object:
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
            object
                No value when the selected directory-walk error is injected.
            """
            on_error(PermissionError('cannot traverse source'))
            return iter(())

        with patch.object(Path, 'walk', walk):
            assert validate_headers(headers) == [
                'header source discovery failed: cannot traverse source',
            ]


class TestHeaderSourceDiscovery:
    """Keep Git inventory and filesystem fallback scenarios independent."""

    def test_broken_git_inventory_fails(
        self,
        headers: HeadersConfig,
    ) -> None:
        """
        Report a broken repository rather than silently changing discovery.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic consumer root and header policy.
        """
        (headers.root / '.git').mkdir()
        with patch(
            'popo.checks.files.subprocess.run',
            return_value=subprocess.CompletedProcess(
                [],
                128,
                b'',
                b'broken repository',
            ),
        ):
            assert validate_headers(headers) == [
                'header source discovery failed: Git source inventory failed',
            ]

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

    def test_missing_git_uses_local_discovery(
        self,
        headers: HeadersConfig,
    ) -> None:
        """
        Support a non-Git consumer without requiring a Git installation.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic consumer root and header policy.
        """
        (headers.root / 'sample').write_text('missing header', encoding='utf-8')
        assert validate_headers(headers) == [
            'sample: header does not match configured identity/prefix',
        ]

    def test_tracked_untracked_deleted_and_ignored_sources(
        self,
        headers: HeadersConfig,
    ) -> None:
        """
        Use Git inventory without inspecting deleted or ignored files.

        Parameters
        ----------
        headers : HeadersConfig
            Synthetic identity, formats and source-discovery policy.
        """
        source = headers.root / 'sample'
        source.write_text(
            '# sample\n# Sample\n#\n# Copyright Sample\n#\n# Purpose.',
            encoding='utf-8',
        )
        with patch(
            'popo.checks.files.subprocess.run',
            return_value=subprocess.CompletedProcess([], 0, b'sample\0deleted\0', b''),
        ) as run:
            assert validate_headers(headers) == []
            assert '--others' in run.call_args.args[0]
            assert '--exclude-standard' in run.call_args.args[0]
            assert run.call_args.kwargs['timeout'] == 30


# !SECTION
