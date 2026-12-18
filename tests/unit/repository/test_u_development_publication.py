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


# !SECTION
