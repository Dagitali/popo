"""
:mod:`tests.unit.repository.test_u_makefile_environment` module.

Unit tests for Make interpreter and temporary-environment handling.

Notes
-----
Test Make interpreter selection and safe temporary environment management.
"""

import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from tests.support.files import snapshot_files
from tests.support.make import MakeRunner

# SECTION: TESTS


class TestMakeEnvironment:
    """Verify interpreter selection and non-destructive environment setup."""

    @pytest.mark.parametrize(
        'interpreter,overrides,expected',
        (
            (None, (), 'python3'),
            ('.venv/bin/python', (), '".venv/bin/python"'),
            ('.venv/bin/python', ('VIRTUAL_ENV=active-env',), 'python3'),
            ('.venv/bin/python', ('PYTHON=custom-python',), 'custom-python'),
            (
                'custom env/bin/python',
                ('VENV_DIR=custom env',),
                '"custom env/bin/python"',
            ),
            (
                '.venv/Scripts/python.exe',
                ('OS=Windows_NT',),
                '".venv/Scripts/python.exe"',
            ),
            (None, ('PYTHON=custom-python',), 'custom-python'),
            (None, ('VENV_DIR=missing env',), 'python3'),
        ),
        ids=(
            'path',
            'managed',
            'active',
            'explicit',
            'spaces',
            'windows',
            'explicit-without-managed',
            'missing-custom-environment',
        ),
    )
    def test_interpreter_selection(
        self,
        make: MakeRunner,
        interpreter: str | None,
        overrides: tuple[str, ...],
        expected: str,
    ) -> None:
        """
        Verify Make selects managed, active, or explicitly overridden Python.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        interpreter : str or None
            Independent managed interpreter stub path beneath the temporary
            checkout, or None to leave the managed environment absent.
        overrides : tuple[str, ...]
            Make variable assignments controlling interpreter selection.
        expected : str
            Exact interpreter command expected in Make dry-run output.
        """
        if interpreter is not None:
            executable = make.checkout / interpreter
            executable.parent.mkdir(parents=True)
            executable.write_text('', encoding='utf-8')
            executable.chmod(0o755)
        before = snapshot_files(make.checkout)
        result = make('-n', 'test', *overrides)
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == f'{expected} -m pytest'
        assert result.stderr == ''
        assert snapshot_files(make.checkout) == before

    @pytest.mark.parametrize(
        'os_name,interpreter',
        (('fixture-posix', 'bin/python'), ('Windows_NT', 'Scripts/python.exe')),
    )
    @pytest.mark.parametrize(
        'target',
        ('install', 'dev', 'setup'),
    )
    def test_setup_targets_install_only_in_managed_environment(
        self,
        make: MakeRunner,
        target: str,
        os_name: str,
        interpreter: str,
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
        os_name : str
            Explicit Make platform selector, independent of the current host.
        interpreter : str
            Expected platform-relative managed interpreter executable.
        """
        before = snapshot_files(make.checkout)
        result = make(
            '-n',
            target,
            'VENV_DIR=custom env',
            'PYTHON=must-not-install',
            f'OS={os_name}',
        )
        assert result.returncode == 0, result.stderr
        extras = '' if target == 'install' else '[dev]'
        expected_commands = [
            f'"custom env/{interpreter}" -m pip install '
            f'--disable-pip-version-check -e "{make.checkout}{extras}"',
        ]
        if target != 'install':
            expected_commands.append(f'"custom env/{interpreter}" -m pip check')
        assert [
            line for line in result.stdout.splitlines() if ' -m pip ' in line
        ] == expected_commands
        assert result.stderr == ''
        assert 'must-not-install' not in result.stdout
        assert snapshot_files(make.checkout) == before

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
        assert (environment / 'pyvenv.cfg').read_text(
            encoding='utf-8',
        ) == 'test fixture'
        assert snapshot_files(environment) == before

    @pytest.mark.parametrize('layout', ('directory', 'file', 'symlink'))
    def test_venv_preserves_unusable_existing_directory(
        self,
        make: MakeRunner,
        tmp_path: Path,
        symlink: Callable[[Path, Path], None],
        layout: str,
    ) -> None:
        """
        Verify venv preserves unusable existing directory.

        Verify an unusable existing environment directory is preserved on
        failure. Existing files and symlink targets remain intact as well.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        symlink : collections.abc.Callable[[Path, Path], None]
            Skip only unsupported or permission-restricted link operations.
        layout : str
            Existing directory, file, or link to a populated directory.
        """
        environment = tmp_path / 'existing env'
        if layout == 'file':
            marker = environment
        else:
            directory = tmp_path / 'kept target' if layout == 'symlink' else environment
            directory.mkdir()
            marker = directory / 'keep.txt'
            if layout == 'symlink':
                symlink(environment, directory)
        marker.write_text('user data', encoding='utf-8')
        before = snapshot_files(tmp_path)
        resolved = environment.resolve()
        result = make('venv', f'PY={sys.executable}', f'VENV_DIR={environment}')
        assert result.returncode != 0
        assert result.stderr.startswith(
            'Existing VENV_DIR is not a usable virtual environment; '
            'choose another directory\n',
        )
        assert marker.read_text(encoding='utf-8') == 'user data'
        assert environment.is_symlink() is (layout == 'symlink')
        assert environment.resolve() == resolved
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
