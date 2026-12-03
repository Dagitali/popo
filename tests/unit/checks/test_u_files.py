"""
:mod:`tests.unit.checks.test_u_files` module.

Verify required files and filesystem inspection failures.
"""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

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
        link = headers.root / 'escape.bin'
        symlink(link, headers.root.parent / f'{headers.root.name}-missing-target')
        config = replace(
            headers,
            exceptions=(HeaderException(('*.bin',), 'Binary'),) if preserved else (),
        )
        assert validate_headers(config) == [
            'escape.bin: header source escapes repository',
        ]
        assert link.is_symlink()

    @pytest.mark.parametrize(
        'error_type,message',
        [
            (PermissionError, 'access denied'),
            (ValueError, 'bad path'),
            (UnicodeError, 'bad encoding'),
        ],
    )
    @pytest.mark.parametrize('operation', ['resolve', 'is_file'])
    def test_required_path_failure_does_not_stop_remaining_checks(
        self,
        tmp_path: Path,
        error_type: type[Exception],
        message: str,
        operation: str,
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
                Arguments for the local Git plumbing subcommand.
            **kwargs : object
                Keyword arguments forwarded to the simulated operation.

            Returns
            -------
            object
                No value when the selected inspection failure is injected.
            """
            if path == tmp_path / 'unreadable':
                raise error
            return inspect_path(path, *args, **kwargs)

        config = RequiredFilesConfig(tmp_path, ('unreadable', 'missing'))
        with patch.object(Path, operation, inspect):
            assert validate_required(config) == [
                f'unreadable: {error}',
                'missing: required file does not exist or is not a file',
            ]


class TestRequiredFilePolicies:
    """
    Cover required file policies.

    Verify all checks read synthetic files and preserve consumer contents.
    """

    def test_escaping_required_symlinks(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        symlink: Callable[[Path, Path], None],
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
        """
        outside = write_file('outside', 'preserved')
        root = tmp_path / 'repo'
        root.mkdir()
        symlink(root / 'required', outside)
        before = snapshot_files(tmp_path)
        assert validate_required(RequiredFilesConfig(root, ('required',))) == [
            'required: required file escapes repository',
        ]
        assert snapshot_files(tmp_path) == before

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
        failures = validate_required(
            RequiredFilesConfig(tmp_path, ('present', 'directory', 'absent')),
        )
        assert failures == [
            'directory: required file does not exist or is not a file',
            'absent: required file does not exist or is not a file',
        ]


# !SECTION
