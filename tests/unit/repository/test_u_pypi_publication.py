"""
:mod:`tests.unit.repository.test_u_pypi_publication` module.

Unit tests for package-index selection and upload preparation guards.

Notes
-----
Execute trusted workflow scripts with fake GitHub responses; never upload.
"""

import hashlib
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.support.workflows import WorkflowLoader

# SECTION: MARKS


pytestmark = pytest.mark.skipif(
    os.name == 'nt',
    reason='POSIX publication scripts',
)


# !SECTION


# SECTION: TESTS


class TestPyPIPublication:
    """Verify fail-closed selection and copying of validated package files."""

    @pytest.mark.parametrize(
        'overrides,success',
        (
            ({'PUBLISH_PYPI': 'false', 'GITHUB_EVENT_NAME': 'push'}, True),
            ({}, True),
            ({'ENABLE_PYPI': 'false'}, False),
            ({'GITHUB_REF': 'refs/heads/develop'}, False),
            ({'PACKAGE_INDEX': 'pypi', 'PUBLISH_RELEASE': 'false'}, False),
            ({'PACKAGE_INDEX': 'pypi', 'ENABLE_RELEASE': 'false'}, False),
            ({'PACKAGE_INDEX': 'pypi'}, True),
        ),
    )
    def test_index_selection(
        self,
        workflow: WorkflowLoader,
        tmp_path: Path,
        overrides: dict[str, str],
        success: bool,
    ) -> None:
        """
        Reject unsupported publication selections before any remote changes.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader supplying the actual checked-in publication guard.
        tmp_path : pathlib.Path
            Disposable subprocess working directory.
        overrides : dict[str, str]
            One independent change to the otherwise valid manual selection.
        success : bool
            Expected exit outcome of the selection guard.
        """
        step = next(
            s
            for s in workflow('cd.yml')['jobs']['build']['steps']
            if s['name'] == 'Validate publication selection'
        )
        environment = (
            os.environ
            | {
                'PUBLISH_PYPI': 'true',
                'PUBLISH_RELEASE': 'true',
                'PACKAGE_INDEX': 'testpypi',
                'ENABLE_PYPI': 'true',
                'ENABLE_RELEASE': 'true',
                'GITHUB_EVENT_NAME': 'workflow_dispatch',
                'GITHUB_REF': 'refs/heads/main',
                'DEFAULT_BRANCH': 'main',
            }
            | overrides
        )
        result = subprocess.run(
            ['bash', '-c', step['run']],
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        assert (result.returncode == 0) is success, result.stdout + result.stderr
        assert not list(tmp_path.iterdir())

    @pytest.mark.parametrize('case', ('valid', 'moved-tag', 'tamper', 'extra-wheel'))
    def test_upload_preparation(
        self,
        workflow: WorkflowLoader,
        tmp_path: Path,
        case: str,
    ) -> None:
        """
        Reject changed tags or bytes and keep sidecars out of PyPI uploads.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader supplying the actual upload-preparation shell step.
        tmp_path : pathlib.Path
            Disposable artifact bundle and fake command directory.
        case : str
            Independently selected valid or damaged publication input.
        """
        step = next(
            s
            for s in workflow('cd.yml')['jobs']['pypi']['steps']
            if s.get('name') == 'Verify tag and prepare package uploads'
        )
        bin_dir = tmp_path / 'bin'
        bin_dir.mkdir()
        gh = bin_dir / 'gh'
        gh.write_text(
            '#!/bin/sh\nprintf "%s\\n" "$TEST_REMOTE_TAG"\n',
            encoding='utf-8',
        )
        gh.chmod(0o755)
        if shutil.which('sha256sum') is None:
            shasum = shutil.which('shasum')
            if shasum is None:
                pytest.skip('A SHA-256 command is required')
            shim = bin_dir / 'sha256sum'
            shim.write_text(
                f'#!/bin/sh\nexec "{shasum}" -a 256 "$@"\n',
                encoding='utf-8',
            )
            shim.chmod(0o755)
        dist = tmp_path / 'dist'
        dist.mkdir()
        payloads = {
            'sample.whl': b'wheel',
            'sample.tar.gz': b'source',
            'python-sbom.json': b'{}',
        }
        if case == 'extra-wheel':
            payloads['extra.whl'] = b'unexpected'
        for name, content in payloads.items():
            (dist / name).write_bytes(content)
        (dist / 'SHA256SUMS').write_text(
            ''.join(
                f'{hashlib.sha256(content).hexdigest()}  ./{name}\n'
                for name, content in payloads.items()
            ),
            encoding='utf-8',
        )
        if case == 'tamper':
            (dist / 'sample.whl').write_bytes(b'changed')
        environment = os.environ | {
            'PATH': str(bin_dir) + os.pathsep + os.environ['PATH'],
            'GH_REPO': 'example/project',
            'RELEASE_TAG': 'v0.25.1',
            'EXPECTED_TAG_OBJECT': 'a' * 40,
            'TEST_REMOTE_TAG': ('b' if case == 'moved-tag' else 'a') * 40,
        }
        result = subprocess.run(
            ['bash', '-c', step['run']],
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        assert (result.returncode == 0) is (case == 'valid'), (
            result.stdout + result.stderr
        )
        upload = tmp_path / 'packages'
        if case == 'valid':
            assert {p.name: p.read_bytes() for p in upload.iterdir()} == {
                'sample.whl': b'wheel',
                'sample.tar.gz': b'source',
            }
        else:
            assert not upload.exists()


# !SECTION
