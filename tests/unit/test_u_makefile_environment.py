"""
:mod:`tests.unit.test_u_makefile_environment` module.

Test Make interpreter selection and safe temporary environment management.
"""

import sys
from pathlib import Path

import pytest

from tests.support.files import snapshot_files
from tests.support.make import MakeRunner

# SECTION: TESTS


class TestMakeEnvironment:
    """Verify interpreter selection and non-destructive environment setup."""

    @pytest.mark.parametrize(
        ('managed', 'overrides', 'expected'),
        [
            (False, (), 'python3'),
            (True, (), '".venv/bin/python"'),
            (True, ('VIRTUAL_ENV=active-env',), 'python3'),
            (True, ('PYTHON=custom-python',), 'custom-python'),
            (True, ('VENV_DIR=custom env',), '"custom env/bin/python"'),
            (True, ('OS=Windows_NT',), '".venv/Scripts/python.exe"'),
        ],
        ids=['path', 'managed', 'active', 'explicit', 'spaces', 'windows'],
    )
    def test_interpreter_selection(
        self,
        make: MakeRunner,
        tmp_path: Path,
        managed: bool,
        overrides: tuple[str, ...],
        expected: str,
    ) -> None:
        """
        Verify Make selects managed, active, or explicitly overridden Python.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        managed : bool
            Whether the temporary checkout includes a managed interpreter stub.
        overrides : tuple[str, ...]
            Make variable assignments controlling interpreter selection.
        expected : str
            Exact interpreter command expected in Make dry-run output.
        """
        if managed:
            interpreter = tmp_path / 'checkout' / expected.strip('"')
            if expected in {'python3', 'custom-python'}:
                interpreter = tmp_path / 'checkout/.venv/bin/python'
            interpreter.parent.mkdir(parents=True)
            interpreter.write_text('', encoding='utf-8')
            interpreter.chmod(0o755)
        result = make('-n', 'test', *overrides)
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == f'{expected} -m pytest'

    @pytest.mark.parametrize(
        'target',
        ['install', 'dev', 'setup'],
    )
    def test_setup_targets_install_only_in_managed_environment(
        self,
        make: MakeRunner,
        target: str,
    ) -> None:
        """
        Verify setup uses managed Python and selects development extras.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        target : str
            Installation target selecting runtime-only or development
            dependencies.
        """
        result = make('-n', target, 'VENV_DIR=custom env', 'PYTHON=must-not-install')
        assert result.returncode == 0, result.stderr
        assert 'custom env/' in result.stdout
        assert '-m pip install --disable-pip-version-check -e' in result.stdout
        assert ('[dev]' in result.stdout) is (target != 'install')
        assert 'must-not-install' not in result.stdout

    def test_unsupported_bootstrap_is_rejected_before_creation(
        self,
        make: MakeRunner,
        tmp_path: Path,
    ) -> None:
        """
        Verify unsupported bootstrap is rejected before creation.

        Verify unsupported bootstrap Python fails before creating an
        environment.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        """
        environment = tmp_path / 'not-created'
        result = make(
            'venv',
            f'PY={sys.executable}',
            f'VENV_DIR={environment}',
            'MINIMUM_PYTHON_VERSION=99.0',
            'MAXIMUM_PYTHON_VERSION=100.0',
        )
        assert result.returncode != 0
        assert 'is required' in result.stderr
        assert not environment.exists()

    def test_venv_creation_and_safe_reuse(
        self,
        make: MakeRunner,
        tmp_path: Path,
    ) -> None:
        """
        Verify venv creation and safe reuse.

        Verify managed environment creation and compatible reuse preserve its
        metadata.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        """
        environment = tmp_path / 'managed env'
        args = ('venv', f'PY={sys.executable}', f'VENV_DIR={environment}')
        first = make(*args)
        assert first.returncode == 0, first.stderr
        config = environment / 'pyvenv.cfg'
        before = config.read_bytes()
        second = make(*args)
        assert second.returncode == 0, second.stderr
        assert 'Using existing environment' in second.stdout
        assert config.read_bytes() == before

    @pytest.mark.skipif(
        sys.platform == 'win32',
        reason='Uses a POSIX interpreter stub',
    )
    def test_venv_preserves_mismatched_environment(
        self,
        make: MakeRunner,
        tmp_path: Path,
    ) -> None:
        """
        Verify an incompatible existing environment fails without replacement.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        """
        environment = tmp_path / 'mismatched'
        executable = environment / 'bin/python'
        executable.parent.mkdir(parents=True)
        (environment / 'pyvenv.cfg').write_text('test fixture', encoding='utf-8')
        executable.write_text('#!/bin/sh\nprintf "0.0\\n"\n', encoding='utf-8')
        executable.chmod(0o755)
        before = snapshot_files(environment)
        result = make('venv', f'PY={sys.executable}', f'VENV_DIR={environment}')
        assert result.returncode != 0
        assert 'nothing was replaced' in result.stderr
        assert (environment / 'pyvenv.cfg').read_text() == 'test fixture'
        assert snapshot_files(environment) == before

    def test_venv_preserves_unusable_existing_directory(
        self,
        make: MakeRunner,
        tmp_path: Path,
    ) -> None:
        """
        Verify venv preserves unusable existing directory.

        Verify an unusable existing environment directory is preserved on
        failure.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        """
        marker = tmp_path / 'keep.txt'
        marker.write_text('user data', encoding='utf-8')
        before = snapshot_files(tmp_path)
        result = make('venv', f'PY={sys.executable}', f'VENV_DIR={tmp_path}')
        assert result.returncode != 0
        assert 'not a usable virtual environment' in result.stderr
        assert marker.read_text() == 'user data'
        assert snapshot_files(tmp_path) == before

    def test_windows_environment_paths(
        self,
        make: MakeRunner,
    ) -> None:
        """
        Verify Windows setup commands select Scripts and python.exe paths.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        """
        result = make('show-venv', 'OS=Windows_NT', 'VENV_DIR=custom env')
        assert result.returncode == 0, result.stderr
        assert 'custom env/Scripts/python.exe' in result.stdout


# !SECTION
