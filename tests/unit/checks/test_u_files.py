"""
:mod:`tests.unit.checks.test_u_files` module.

Verify required files and filesystem inspection failures.
"""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from unittest.mock import call, patch

import pytest

from popo.checks.files import validate_headers, validate_required
from popo.config.files import (
    HeaderException,
    HeadersConfig,
    RequiredFilesConfig,
)
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestFileDiscoveryFailures:
    """
    Cover file discovery failures.

    Keep filesystem failures visible without skipping other policy checks.
    """

    @pytest.mark.parametrize('preserved', [False, True], ids=['checked', 'excepted'])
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
            'read_text',
            side_effect=AssertionError('must not read'),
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
        [
            (PermissionError, 'access denied'),
            (ValueError, 'bad path'),
            (UnicodeError, 'bad encoding'),
        ],
    )
    @pytest.mark.parametrize('operation', ['resolve', 'is_file'])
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

    Verify all checks read synthetic files and preserve consumer contents.
    """

    @pytest.mark.parametrize('target_exists', (False, True))
    def test_escaping_required_symlinks(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        symlink: Callable[[Path, Path], None],
        target_exists: bool,
    ) -> None:
        """
        Reject existing symlink targets outside the configured root.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated temporary consumer root.
        write_file : FileWriter
            UTF-8 writer creating synthetic policy inputs.
        symlink : collections.abc.Callable
            Platform-aware creator for synthetic symbolic links.
        target_exists : bool
            Existing target or dangling link outside the consumer boundary.
        """
        outside = tmp_path / 'outside'
        if target_exists:
            write_file('outside', 'preserved')
        root = tmp_path / 'repo'
        root.mkdir()
        link = root / 'required'
        symlink(link, outside)
        before = snapshot_files(tmp_path)
        assert validate_required(RequiredFilesConfig(root, ('required',))) == [
            'required: required file escapes repository',
        ]
        assert snapshot_files(tmp_path) == before
        assert link.is_symlink()
        assert link.resolve() == outside
        assert outside.exists() is target_exists

    @pytest.mark.parametrize('target_kind', ('file', 'directory', 'missing'))
    def test_internal_required_links(
        self,
        tmp_path: Path,
        symlink: Callable[[Path, Path], None],
        target_kind: str,
    ) -> None:
        """
        Inspect internal link targets without reading their file contents.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated consumer containing the link and its target path.
        symlink : collections.abc.Callable[[Path, Path], None]
            Link creator; unsupported links skip.
            Unexpected I/O errors propagate.
        target_kind : str
            Regular file, directory, or missing target within the consumer.
        """
        target = tmp_path / 'target'
        if target_kind == 'file':
            target.write_bytes(b'\xff')
        elif target_kind == 'directory':
            target.mkdir()
        link = tmp_path / 'required'
        symlink(link, target)
        before = snapshot_files(tmp_path)
        config = RequiredFilesConfig(tmp_path, ('required',))
        with patch.object(
            Path,
            'read_text',
            side_effect=AssertionError('must not read'),
        ) as read:
            assert validate_required(config) == (
                []
                if target_kind == 'file'
                else ['required: required file does not exist or is not a file']
            )
        read.assert_not_called()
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
