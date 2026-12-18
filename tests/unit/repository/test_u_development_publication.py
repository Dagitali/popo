"""
:mod:`tests.unit.repository.test_u_development_publication` module.

Unit tests for Git-derived TestPyPI development versions and artifact guards.

Notes
-----
Run workflow steps in disposable fixtures without contacting an index.
"""

import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import pytest
from packaging.version import Version

from tests.support.inventory import git
from tests.support.workflows import WorkflowLoader

# SECTION: TESTS


class TestDevelopmentPublication:
    """Exercise development version uniqueness and verified upload inputs."""

    @pytest.mark.parametrize('case', ('valid', 'tamper', 'manifest', 'extra-wheel'))
    @pytest.mark.skipif(os.name == 'nt', reason='POSIX upload preparation')
    def test_artifact_preparation(
        self,
        workflow: WorkflowLoader,
        tmp_path: Path,
        case: str,
    ) -> None:
        """
        Reject altered artifacts or manifests before preparing uploads.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader supplying the actual upload preparation step.
        tmp_path : pathlib.Path
            Disposable artifact bundle and executable directory.
        case : str
            Independent valid, tampered, or unexpected artifact scenario.
        """
        step = next(
            step
            for step in workflow('cd.yml')['jobs']['develop-publish']['steps']
            if step.get('name') == 'Verify and prepare development uploads'
        )
        directory = tmp_path / 'dist'
        directory.mkdir()
        payloads = {'sample.whl': b'wheel', 'sample.tar.gz': b'source'}
        for name, data in payloads.items():
            (directory / name).write_bytes(data)
        manifest = directory / 'SHA256SUMS'
        manifest.write_text(
            ''.join(
                f'{hashlib.sha256(data).hexdigest()}  {name}\n'
                for name, data in payloads.items()
            ),
            encoding='utf-8',
        )
        expected = hashlib.sha256(manifest.read_bytes()).hexdigest()
        if case == 'tamper':
            (directory / 'sample.whl').write_bytes(b'changed')
        elif case == 'manifest':
            manifest.write_text('', encoding='utf-8')
        elif case == 'extra-wheel':
            (directory / 'other.whl').write_bytes(b'other')
        environment = os.environ | {'EXPECTED_CHECKSUMS_HASH': expected}
        if shutil.which('sha256sum') is None:
            shasum = shutil.which('shasum')
            if shasum is None:
                pytest.skip('A SHA-256 command is required')
            bin_dir = tmp_path / 'bin'
            bin_dir.mkdir()
            shim = bin_dir / 'sha256sum'
            shim.write_text(
                f'#!/bin/sh\nexec "{shasum}" -a 256 "$@"\n',
                encoding='utf-8',
            )
            shim.chmod(0o755)
            environment['PATH'] = str(bin_dir) + os.pathsep + os.environ['PATH']
        result = subprocess.run(
            ['bash', '-c', step['run']],
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        assert (result.returncode == 0) is (case == 'valid'), result.stderr
        upload = tmp_path / 'packages'
        if case == 'valid':
            assert {p.name: p.read_bytes() for p in upload.iterdir()} == payloads
        else:
            assert not upload.exists()

    @pytest.mark.parametrize(
        'case',
        ('exact', 'ahead', 'newer-main', 'wrong-sha', 'dirty', 'no-tag'),
    )
    def test_development_versions(
        self,
        workflow: WorkflowLoader,
        tmp_path: Path,
        case: str,
    ) -> None:
        """
        Derive unique public versions and reject unverified source states.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader supplying the actual version derivation step.
        tmp_path : pathlib.Path
            Disposable Git repository, output, and environment files.
        case : str
            Exact tag, later source, newer main, or invalid source state.
        """
        step = next(
            step
            for step in workflow('cd.yml')['jobs']['develop-build']['steps']
            if step.get('id') == 'version'
        )
        git(tmp_path, 'init', '--template=', '-b', 'develop')
        file = tmp_path / 'source.txt'
        file.write_text('original', encoding='utf-8')
        git(tmp_path, 'add', 'source.txt')
        git(tmp_path, 'commit', '-m', 'Fixture source')
        if case != 'no-tag':
            git(
                tmp_path,
                '-c',
                'tag.gpgsign=false',
                'tag',
                '-a',
                'v1.2.3',
                '-m',
                'Fixture release',
            )
        git(tmp_path, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
        if case == 'newer-main':
            git(tmp_path, 'checkout', '-b', 'main')
            git(tmp_path, 'commit', '--allow-empty', '-m', 'Newer main release')
            git(
                tmp_path,
                '-c',
                'tag.gpgsign=false',
                'tag',
                '-a',
                'v1.3.0',
                '-m',
                'New release',
            )
            git(tmp_path, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
            git(tmp_path, 'checkout', 'develop')
        if case == 'ahead':
            git(tmp_path, 'commit', '--allow-empty', '-m', 'Later source')
        if case == 'dirty':
            file.write_text('modified', encoding='utf-8')
        commit = git(tmp_path, 'rev-parse', 'HEAD')
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(('GIT_', 'SETUPTOOLS_SCM_'))
        } | {
            'GIT_CONFIG_GLOBAL': os.devnull,
            'GIT_CONFIG_NOSYSTEM': '1',
            'DEFAULT_BRANCH': 'main',
            'GITHUB_EVENT_NAME': 'push',
            'GITHUB_REF': 'refs/heads/develop',
            'GITHUB_SHA': '0' * 40 if case == 'wrong-sha' else commit,
            'GITHUB_RUN_ID': '12345',
            'GITHUB_OUTPUT': str(tmp_path / 'output'),
            'GITHUB_ENV': str(tmp_path / 'environment'),
        }
        versions = []
        for run_id, attempt in (('12345', '1'), ('12345', '2'), ('12346', '1')):
            result = subprocess.run(
                [sys.executable, '-c', step['run']],
                cwd=tmp_path,
                env=environment
                | {'GITHUB_RUN_ID': run_id, 'GITHUB_RUN_ATTEMPT': attempt},
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            assert (result.returncode == 0) is (
                case in {'exact', 'ahead', 'newer-main'}
            ), result.stderr
            if result.returncode:
                assert not (tmp_path / 'output').exists()
                break
            value = (tmp_path / 'output').read_text(encoding='utf-8').splitlines()[-1]
            version = Version(value.removeprefix('version='))
            assert version.release == ((1, 3, 1) if case == 'newer-main' else (1, 2, 4))
            assert version.is_devrelease and version.local is None
            assert version < Version('1.3.1' if case == 'newer-main' else '1.2.4')
            assert f'SETUPTOOLS_SCM_PRETEND_VERSION_FOR_POPO={version}' in (
                tmp_path / 'environment'
            ).read_text(encoding='utf-8')
            versions.append(version)
        assert len(set(versions)) == len(versions)

    @pytest.mark.parametrize(
        'case',
        (
            'valid',
            'wheel-name',
            'wheel-version',
            'source-version',
            'stable',
            'missing-source',
        ),
    )
    def test_distribution_metadata(
        self,
        workflow: WorkflowLoader,
        tmp_path: Path,
        case: str,
    ) -> None:
        """
        Require both distributions to identify the expected development build.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader supplying the actual metadata-verification step.
        tmp_path : pathlib.Path
            Disposable wheel, sdist, and checksum output directory.
        case : str
            Valid pair, mismatched metadata, stable version, or missing source.
        """
        step = next(
            step
            for step in workflow('cd.yml')['jobs']['develop-build']['steps']
            if step.get('id') == 'artifacts'
        )
        directory = tmp_path / 'dist'
        directory.mkdir()
        expected = '1.2.4.dev12345'
        name = 'different' if case == 'wheel-name' else 'popo'
        wheel_version = '1.2.4' if case == 'wheel-version' else expected
        with ZipFile(directory / 'sample.whl', 'w') as wheel:
            wheel.writestr(
                'popo.dist-info/METADATA',
                f'Metadata-Version: 2.4\nName: {name}\nVersion: {wheel_version}\n',
            )
        if case != 'missing-source':
            version = '1.2.4' if case == 'source-version' else expected
            data = f'Metadata-Version: 2.4\nName: popo\nVersion: {version}\n'.encode()
            with tarfile.open(directory / 'sample.tar.gz', 'w:gz') as archive:
                info = tarfile.TarInfo('popo/PKG-INFO')
                info.size = len(data)
                archive.addfile(info, BytesIO(data))
        output = tmp_path / 'output'
        result = subprocess.run(
            [sys.executable, '-c', step['run']],
            cwd=tmp_path,
            env=os.environ
            | {
                'EXPECTED_VERSION': '1.2.4' if case == 'stable' else expected,
                'GITHUB_OUTPUT': str(output),
            },
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        assert (result.returncode == 0) is (case == 'valid'), result.stderr
        manifest = directory / 'SHA256SUMS'
        if case == 'valid':
            assert output.read_text(encoding='utf-8') == (
                f'checksums_hash={hashlib.sha256(manifest.read_bytes()).hexdigest()}\n'
            )
            assert len(manifest.read_text(encoding='utf-8').splitlines()) == 2
        else:
            assert not manifest.exists() and not output.exists()

    @pytest.mark.parametrize(
        'case',
        (
            'valid',
            'retry',
            'unavailable',
            'tampered-wheel',
            'wrong-version',
            'invalid-version',
            'manifest',
        ),
    )
    def test_published_version_verification(
        self,
        workflow: WorkflowLoader,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        case: str,
    ) -> None:
        """
        Verify exact remote wheels and isolate index installation checks.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader supplying the post-publication verification script.
        tmp_path : pathlib.Path
            Disposable expected artifacts and verification environments.
        monkeypatch : pytest.MonkeyPatch
            Fixture restoring the subprocess working directory after execution.
        case : str
            Success, propagation retry, missing package, or integrity failure.
        """
        step = next(
            step
            for step in workflow('cd.yml')['jobs']['develop-verify']['steps']
            if step.get('id') == 'verify'
        )
        version = '1.2.4.dev123'
        directory = tmp_path / 'dist'
        directory.mkdir()
        wheel_name = f'popo-{version}-py3-none-any.whl'
        wheel = directory / wheel_name
        wheel.write_bytes(b'validated wheel')
        digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
        manifest = directory / 'SHA256SUMS'
        manifest.write_text(f'{digest}  {wheel_name}\n', encoding='utf-8')
        expected_hash = hashlib.sha256(manifest.read_bytes()).hexdigest()
        if case == 'manifest':
            manifest.write_text('', encoding='utf-8')
        calls: list[list[str]] = []
        downloads = 0

        def fake_run(
            arguments: list[str],
            **options: object,
        ) -> subprocess.CompletedProcess[str]:
            """
            Simulate installers and CLI commands without external execution.

            Parameters
            ----------
            arguments : list[str]
                Actual command selected by the workflow script.
            **options : object
                Subprocess keyword arguments inspected for isolation.

            Returns
            -------
            subprocess.CompletedProcess[str]
                Successful command output for the selected scenario.

            Raises
            ------
            subprocess.CalledProcessError
                The simulated index has not made the wheel available.
            """
            nonlocal downloads
            calls.append(arguments)
            environment = options['env']
            assert isinstance(environment, dict)
            assert not {'PYTHONPATH', 'PYTHONHOME', 'VIRTUAL_ENV'} & environment.keys()
            assert options['cwd'] != tmp_path
            if 'download' in arguments:
                downloads += 1
                assert arguments[arguments.index('--index-url') + 1] == (
                    'https://test.pypi.org/simple/'
                )
                assert arguments[-1] == f'popo=={version}'
                assert '--no-deps' in arguments and '--no-cache-dir' in arguments
                if case == 'unavailable' or (case == 'retry' and downloads == 1):
                    raise subprocess.CalledProcessError(1, arguments)
                destination = Path(arguments[arguments.index('--dest') + 1])
                (destination / wheel_name).write_bytes(
                    b'changed wheel'
                    if case == 'tampered-wheel'
                    else wheel.read_bytes(),
                )
            stdout = ''
            if 'from importlib.metadata' in arguments[-1]:
                stdout = '0.0.0' if case == 'wrong-version' else version
            return subprocess.CompletedProcess(arguments, 0, stdout=stdout, stderr='')

        monkeypatch.chdir(tmp_path)
        environment = {
            'EXPECTED_VERSION': '1.2.4' if case == 'invalid-version' else version,
            'EXPECTED_CHECKSUMS_HASH': expected_hash,
            'RUNNER_TEMP': str(tmp_path),
            'PYTHONPATH': '/untrusted-source',
            'PYTHONHOME': '/untrusted-python',
            'VIRTUAL_ENV': '/untrusted-environment',
        }
        with (
            patch.dict(os.environ, environment),
            patch('subprocess.run', side_effect=fake_run),
            patch('time.sleep') as pause,
        ):
            if case in {'valid', 'retry'}:
                exec(compile(step['run'], '<TestPyPI verification>', 'exec'), {})
                assert sum(command[-1] == '--help' for command in calls) == 2
                assert sum(command[-1] == '--version' for command in calls) == 2
                assert any('--no-index' in command for command in calls)
                assert pause.call_count == (1 if case == 'retry' else 0)
            else:
                with pytest.raises((SystemExit, subprocess.CalledProcessError)):
                    exec(compile(step['run'], '<TestPyPI verification>', 'exec'), {})
                assert not any(command[-1] == '--help' for command in calls)
            if case == 'unavailable':
                assert downloads == 5 and pause.call_count == 4
            if case in {'tampered-wheel', 'unavailable'}:
                assert not any('--no-index' in command for command in calls)
        assert not any('--extra-index-url' in command for command in calls)

    @pytest.mark.parametrize(
        ('outcome', 'result'),
        (
            ('success', 'Passed'),
            ('failure', 'Failed'),
            ('cancelled', 'Cancelled'),
            ('skipped', 'Skipped'),
        ),
    )
    def test_verification_summary(
        self,
        workflow: WorkflowLoader,
        tmp_path: Path,
        outcome: str,
        result: str,
    ) -> None:
        """
        Report the source, package, and actual verification step outcome.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader supplying the final development summary step.
        tmp_path : pathlib.Path
            Disposable summary file outside the repository.
        outcome : str
            Verification step outcome supplied by GitHub Actions.
        result : str
            Expected human-readable verification result.
        """
        step = workflow('cd.yml')['jobs']['develop-verify']['steps'][-1]
        summary = tmp_path / 'summary.md'
        summary.write_text('Existing summary\n', encoding='utf-8')
        commit = 'a' * 40
        environment = {
            'DEVELOPMENT_VERSION': '1.2.4.dev123',
            'VERIFICATION_OUTCOME': outcome,
            'GITHUB_SHA': commit,
            'GITHUB_REPOSITORY': 'example/project',
            'GITHUB_STEP_SUMMARY': str(summary),
        }
        with patch.dict(os.environ, environment):
            exec(compile(step['run'], '<development summary>', 'exec'), {})
        text = summary.read_text(encoding='utf-8')
        assert text.startswith('Existing summary\n')
        assert f'https://github.com/example/project/commit/{commit}' in text
        assert '`1.2.4.dev123`' in text
        assert 'https://test.pypi.org/project/popo/1.2.4.dev123/' in text
        assert f'| Verification Result | **{result}** |' in text
        assert ('**Passed**' in text) is (outcome == 'success')


# !SECTION
