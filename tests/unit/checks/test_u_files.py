"""
:mod:`tests.unit.checks.test_u_files` module.

Unit tests for :mod:`popo.checks.files`.

Notes
-----
Verify required files and filesystem inspection failures.
"""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Literal
from unittest.mock import call, patch

import pytest

from popo.checks.files import validate_headers, validate_required
from popo.config.files import (
    HeaderException,
    HeadersConfig,
    RequiredFilesConfig,
)
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestFileDiscoveryFailures:
    """
    Cover file discovery failures.

    Keep filesystem failures visible without skipping other policy checks.
    """

    @pytest.mark.parametrize('preserved', (False, True), ids=('checked', 'excepted'))
    def test_dangling_escape_is_not_hidden(
        self,
        headers: HeadersConfig,
        symlink: Callable[[Path, Path], None],
        preserved: bool,
    ) -> None:
        """
        Inspect a dangling symlink before applying preservation exceptions.

        Parameters
        ----------
        headers : HeadersConfig
            Header rules and consumer identity for the scenario.
        symlink : Callable[[Path, Path], None]
            Platform-aware fixture creating a symbolic link or skipping
            support.
        preserved : bool
            Whether the selected input has a preservation exception.
        """
        root = headers.root / 'consumer'
        root.mkdir()
        target = headers.root / 'missing-target'
        link = root / 'escape.bin'
        symlink(link, target)
        config = replace(
            headers,
            root=root,
            exceptions=(HeaderException(('*.bin',), 'Binary'),) if preserved else (),
        )
        before = snapshot_files(headers.root)
        with patch.object(
            Path,
            'open',
            side_effect=AssertionError('must not open file contents'),
        ) as read:
            assert validate_headers(config) == [
                'escape.bin: header source escapes repository',
            ]
        read.assert_not_called()
        assert snapshot_files(headers.root) == before
        assert link.is_symlink()
        assert link.resolve() == target
        assert not target.exists()

    @pytest.mark.parametrize(
        'error_type,message',
        (
            (PermissionError, 'access denied'),
            (ValueError, 'bad path'),
            (UnicodeError, 'bad encoding'),
        ),
    )
    @pytest.mark.parametrize('operation', ('resolve', 'is_file'))
    @pytest.mark.parametrize(
        'required',
        (('unreadable', 'present', 'missing'), ('present', 'unreadable', 'missing')),
    )
    def test_required_path_failure_does_not_stop_remaining_checks(
        self,
        tmp_path: Path,
        error_type: type[Exception],
        message: str,
        operation: str,
        required: tuple[str, ...],
    ) -> None:
        """
        Report unreadable paths and subsequent missing required files together.

        Each inspection operation receives a fresh exception so traceback
        state cannot leak between parameterized scenarios.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        error_type : type[Exception]
            Exception class injected into the inspected operation.
        message : str
            Expected error message or scenario diagnostic.
        operation : str
            Filesystem or adapter operation selected for failure injection.
        required : tuple[str, ...]
            Ordered inputs with a valid file before or after the failed path.
        """
        error = error_type(message)
        inspect_path = getattr(Path, operation)

        def inspect(
            path: Path,
            *args: object,
            **kwargs: object,
        ) -> object:
            """
            Fail one fixture path while retaining normal inspection.

            Parameters
            ----------
            path : Path
                Input path inspected by the operation.
            *args : object
                Positional arguments forwarded to the original path operation.
            **kwargs : object
                Keyword arguments forwarded to the simulated operation.

            Returns
            -------
            object
                Original path-resolution or file-type observation for other
                paths.

            Raises
            ------
            OSError, ValueError, UnicodeError
                The selected path fails, or original inspection cannot proceed.
            """
            if path == tmp_path / 'unreadable':
                raise error
            return inspect_path(path, *args, **kwargs)

        (tmp_path / 'present').write_bytes(b'\xff')
        before = snapshot_files(tmp_path)
        config = RequiredFilesConfig(tmp_path, required)
        with patch.object(
            Path,
            operation,
            autospec=True,
            side_effect=inspect,
        ) as inspected:
            assert validate_required(config) == [
                f'unreadable: {error}',
                'missing: required file does not exist or is not a file',
            ]
        assert inspected.call_args_list == [call(tmp_path / name) for name in required]
        assert snapshot_files(tmp_path) == before


class TestRequiredFilePolicies:
    """
    Cover required file policies.

    Verify checks inspect synthetic files and preserve consumer contents.
    """

    @pytest.mark.parametrize('outside', (False, True), ids=('internal', 'external'))
    @pytest.mark.parametrize('target_kind', ('file', 'directory', 'missing'))
    def test_required_symlinks_preserve_boundaries_and_contents(
        self,
        tmp_path: Path,
        symlink: Callable[[Path, Path], None],
        outside: bool,
        target_kind: Literal['file', 'directory', 'missing'],
    ) -> None:
        """
        Inspect internal targets and reject escapes without opening contents.

        Existing and dangling links outside the configured root remain unsafe,
        including directory targets. Internal regular files pass; directory or
        absent targets fail. Preserve every target byte and the link identity.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated consumer containing the link and its internal/external
            target; both remain inside this test's temporary boundary.
        symlink : collections.abc.Callable[[Path, Path], None]
            Platform-aware creator; unsupported links skip and unexpected I/O
            errors propagate.
        outside : bool
            Place the link in a nested repository, making its target external.
        target_kind : {'file', 'directory', 'missing'}
            Regular file, directory, or absent target selected independently of
            containment. Internal files retain their undecodable bytes.
        """
        root = tmp_path / 'repo' if outside else tmp_path
        root.mkdir(exist_ok=True)
        target = tmp_path / ('outside' if outside else 'target')
        if target_kind == 'file':
            target.write_bytes(b'preserved' if outside else b'\xff')
        elif target_kind == 'directory':
            target.mkdir()
        link = root / 'required'
        symlink(link, target)
        before = snapshot_files(tmp_path)
        config = RequiredFilesConfig(root, ('required',))
        with patch.object(
            Path,
            'open',
            side_effect=AssertionError('must not open file contents'),
        ) as opened:
            assert validate_required(config) == (
                ['required: required file escapes repository']
                if outside
                else []
                if target_kind == 'file'
                else ['required: required file does not exist or is not a file']
            )
        opened.assert_not_called()
        assert snapshot_files(tmp_path) == before
        assert link.is_symlink()
        assert link.resolve() == target
        assert target.exists() is (target_kind != 'missing')

    def test_required_files_report_all_failures(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Verify required files report all failures.

        Distinguish regular files from directories and absent resources.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated temporary consumer root.
        """
        (tmp_path / 'present').write_text('present', encoding='utf-8')
        (tmp_path / 'directory').mkdir()
        before = snapshot_files(tmp_path)
        failures = validate_required(
            RequiredFilesConfig(tmp_path, ('present', 'directory', 'absent')),
        )
        assert failures == [
            'directory: required file does not exist or is not a file',
            'absent: required file does not exist or is not a file',
        ]
        assert snapshot_files(tmp_path) == before


# !SECTION
