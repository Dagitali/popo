"""
:mod:`tests.e2e.test_e_installers` module.

End-to-end tests for isolated pip, pipx, and uv artifact installations.

Notes
-----
Install real wheel and sdist files without publishing or source-path overrides.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from packaging.utils import parse_sdist_filename, parse_wheel_filename

from tests.support.installation import Installation

# SECTION: FIXTURES


@pytest.fixture(name='installer_tools', scope='module')
def installer_tools_fixture(
    repository_root: Path,
    tmp_path_factory: pytest.TempPathFactory,
) -> Installation:
    """
    Install pinned installer tools into a separate temporary environment.

    Parameters
    ----------
    repository_root : pathlib.Path
        Checkout containing requirements/installers.txt.
    tmp_path_factory : pytest.TempPathFactory
        Factory allocating tool state outside the source checkout.

    Returns
    -------
    Installation
        Tool interpreter with independent caches and no source-path overrides.

    Raises
    ------
    subprocess.CalledProcessError, subprocess.TimeoutExpired
        Tool setup fails or exceeds its bounded execution deadline.
    OSError
        Environment creation or process startup fails.
    """
    directory = tmp_path_factory.mktemp('installer-tools')
    venv = directory / 'venv'
    bin_dir = venv / ('Scripts' if os.name == 'nt' else 'bin')
    python = bin_dir / ('python.exe' if os.name == 'nt' else 'python')
    environment = {
        key: value
        for key, value in os.environ.items()
        if key not in {'PYTHONPATH', 'PYTHONHOME', 'VIRTUAL_ENV'}
        and not key.startswith(('GIT_', 'PIPX_', 'UV_'))
    }
    environment.update(
        PATH=str(bin_dir) + os.pathsep + environment.get('PATH', ''),
        PIP_DISABLE_PIP_VERSION_CHECK='1',
        UV_CACHE_DIR=str(directory / 'uv-cache'),
        UV_PYTHON_DOWNLOADS='never',
    )
    for arguments, timeout in (
        ([sys.executable, '-m', 'venv', str(venv)], 60),
        (
            [
                str(python),
                '-m',
                'pip',
                'install',
                '-r',
                str(repository_root / 'requirements/installers.txt'),
            ],
            300,
        ),
        ([str(python), '-m', 'pip', 'check'], 60),
    ):
        subprocess.run(
            arguments,
            cwd=directory,
            env=environment,
            check=True,
            timeout=timeout,
        )
    return Installation(python, python, directory, environment)


# !SECTION


# SECTION: TESTS


class TestArtifactInstallers:
    """
    Verify actual installer behavior using wheel and source distributions.
    """

    @pytest.mark.parametrize('installer', ('pip', 'pipx', 'uv'))
    def test_public_cli(
        self,
        artifact: Path,
        installer_tools: Installation,
        installer: str,
        tmp_path: Path,
    ) -> None:
        """
        Install a local artifact and exercise its isolated public commands.

        Parameters
        ----------
        artifact : pathlib.Path
            Validated wheel or source distribution built by the shared fixture.
        installer_tools : Installation
            Temporary interpreter containing the pinned pipx and uv tools.
        installer : str
            Installer selected independently for each artifact format.
        tmp_path : pathlib.Path
            Independent application environment and tool homes for this case.
        """
        tool_python = str(installer_tools.python)
        environment = dict(installer_tools.environment)
        tools = Installation(
            installer_tools.python,
            installer_tools.python,
            tmp_path,
            environment,
        )
        bin_name = 'Scripts' if os.name == 'nt' else 'bin'
        python_name = 'python.exe' if os.name == 'nt' else 'python'
        command_name = 'popo.exe' if os.name == 'nt' else 'popo'
        if installer == 'pip':
            venv = tmp_path / 'application'
            result = tools.execute(tool_python, '-m', 'venv', str(venv), timeout=60)
            assert result.returncode == 0, result.stdout + result.stderr
            python = venv / bin_name / python_name
            result = tools.execute(
                str(python),
                '-m',
                'pip',
                'install',
                str(artifact),
                timeout=300,
            )
            command = venv / bin_name / command_name
        elif installer == 'pipx':
            environment.update(
                PIPX_HOME=str(tmp_path / 'pipx'),
                PIPX_BIN_DIR=str(tmp_path / 'bin'),
            )
            result = tools.execute(
                tool_python,
                '-m',
                'pipx',
                'install',
                '--python',
                tool_python,
                str(artifact),
                timeout=300,
            )
            python = tmp_path / 'pipx/venvs/popo' / bin_name / python_name
            command = tmp_path / 'bin' / command_name
        else:
            environment.update(
                UV_TOOL_DIR=str(tmp_path / 'uv-tools'),
                UV_TOOL_BIN_DIR=str(tmp_path / 'bin'),
            )
            arguments = [
                tool_python,
                '-m',
                'uv',
                'tool',
                'install',
                '--python',
                tool_python,
            ]
            if environment.get('PIP_CONSTRAINT'):
                arguments.extend(['--constraint', environment['PIP_CONSTRAINT']])
            result = tools.execute(*arguments, str(artifact), timeout=300)
            python = tmp_path / 'uv-tools/popo' / bin_name / python_name
            command = tmp_path / 'bin' / command_name
        assert result.returncode == 0, result.stdout + result.stderr
        assert python.is_file() and command.is_file()
        consumer = tmp_path / 'consumer'
        consumer.mkdir()
        application = Installation(python, command, consumer, environment)
        if artifact.suffix == '.whl':
            _, expected, _, _ = parse_wheel_filename(artifact.name)
        else:
            _, expected = parse_sdist_filename(artifact.name)
        for module in (False, True):
            result = application.run('--version', module=module)
            assert result.returncode == 0, result.stdout + result.stderr
            assert str(expected) in result.stdout
            result = application.run('--help', module=module)
            assert result.returncode == 0, result.stdout + result.stderr
            assert 'check-docs' in result.stdout
        (consumer / 'popo.toml').write_text('checks=["check-docs"]\n', encoding='utf-8')
        readme = consumer / 'README.md'
        readme.write_text('# Example\n', encoding='utf-8')
        result = application.run('check-all')
        assert result.returncode == 0, result.stdout + result.stderr
        readme.write_text('# Example\n\n[Missing](missing.md)\n', encoding='utf-8')
        result = application.run('check-all')
        assert result.returncode == 1, result.stdout + result.stderr
        assert 'local target does not exist: missing.md' in result.stdout


# !SECTION
