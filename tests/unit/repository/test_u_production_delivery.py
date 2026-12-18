"""
:mod:`tests.unit.repository.test_u_production_delivery` module.

Unit tests for automatic production routing and GitFlow event ordering.

Notes
-----
Exercise the workflow selector with local Git and a fake GitHub CLI.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.inventory import git
from tests.support.workflows import WorkflowLoader

# SECTION: MARKS


pytestmark = pytest.mark.skipif(
    os.name == 'nt',
    reason='Linux production selector',
)


# !SECTION


# SECTION: TESTS


class TestProductionDelivery:
    """Verify main/tag routing without creating releases or uploading files."""

    @pytest.mark.parametrize(
        'case,ready',
        (
            ('main-tagged', True),
            ('tag-event', True),
            ('main-untagged', False),
            ('tag-before-main', False),
            ('main-after-tag', True),
            ('existing-release', False),
            ('lookup-error', None),
            ('ambiguous', None),
            ('lightweight', None),
            ('invalid-tag', None),
            ('missing-tag', None),
            ('develop', None),
        ),
    )
    def test_automatic_routing(
        self,
        workflow: WorkflowLoader,
        tmp_path: Path,
        case: str,
        ready: bool | None,
    ) -> None:
        """
        Select integrated releases and defer either GitFlow push ordering.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader supplying the actual release-selector script.
        tmp_path : pathlib.Path
            Disposable Git repository and fake command directory.
        case : str
            Automatic route, tag validity, duplication, or lookup scenario.
        ready : bool or None
            Expected readiness, or None when selection must fail closed.
        """
        git(tmp_path, 'init', '--template=', '-b', 'main')
        git(tmp_path, 'commit', '--allow-empty', '-m', 'Fixture root')
        git(tmp_path, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
        if case in {'tag-before-main', 'main-after-tag'}:
            git(tmp_path, 'commit', '--allow-empty', '-m', 'Release commit')
        tag = 'vprepare-1.2.3' if case == 'invalid-tag' else 'v1.2.3'
        if case == 'lightweight':
            git(tmp_path, '-c', 'tag.gpgsign=false', 'tag', tag)
        elif case != 'missing-tag':
            git(
                tmp_path,
                '-c',
                'tag.gpgsign=false',
                'tag',
                '-a',
                tag,
                '-m',
                'Fixture release',
            )
        if case == 'ambiguous':
            git(
                tmp_path,
                '-c',
                'tag.gpgsign=false',
                'tag',
                '-a',
                'v1.2.4',
                '-m',
                'Ambiguous release',
            )
        if case == 'main-untagged':
            git(tmp_path, 'commit', '--allow-empty', '-m', 'Untagged main')
        if case in {'main-after-tag', 'main-untagged'}:
            git(tmp_path, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
        tag_event = case in {
            'tag-event',
            'tag-before-main',
            'lightweight',
            'invalid-tag',
            'missing-tag',
        }
        ref = f'refs/tags/{tag}' if tag_event else 'refs/heads/main'
        if case == 'develop':
            ref = 'refs/heads/develop'
        bin_dir = tmp_path / 'bin'
        bin_dir.mkdir()
        gh = bin_dir / 'gh'
        if case == 'existing-release':
            response = 'printf "{}\n"\nexit 0'
        else:
            status = '500' if case == 'lookup-error' else '404'
            response = f'printf "HTTP {status}\n" >&2\nexit 1'
        gh.write_text('#!/bin/sh\n' + response + '\n', encoding='utf-8')
        gh.chmod(0o755)
        step = next(
            step
            for step in workflow('cd.yml')['jobs']['select-release']['steps']
            if step.get('id') == 'select'
        )
        before = git(tmp_path, 'show-ref')
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith('GIT_')
        } | {
            'GIT_CONFIG_GLOBAL': os.devnull,
            'GIT_CONFIG_NOSYSTEM': '1',
            'PATH': str(bin_dir) + os.pathsep + os.environ['PATH'],
            'GITHUB_EVENT_NAME': 'push',
            'GITHUB_REF': ref,
            'GITHUB_SHA': git(tmp_path, 'rev-parse', 'HEAD'),
            'DEFAULT_BRANCH': 'main',
            'GH_REPO': 'example/project',
            'GITHUB_OUTPUT': str(tmp_path / 'output'),
        }
        result = subprocess.run(
            [sys.executable, '-c', step['run']],
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        assert (result.returncode == 0) is (ready is not None), result.stderr
        assert git(tmp_path, 'show-ref') == before
        output = tmp_path / 'output'
        if ready is None:
            assert not output.exists()
        elif not ready:
            assert output.read_text(encoding='utf-8') == 'ready=false\n'
        else:
            selected = dict(
                line.split('=', 1) for line in output.read_text().splitlines()
            )
            assert selected == {
                'ready': 'true',
                'tag': 'v1.2.3',
                'tag_object': git(tmp_path, 'rev-parse', 'refs/tags/v1.2.3'),
                'publish_release': 'true',
                'publish_index': 'true',
                'index': 'pypi',
            }

    @pytest.mark.parametrize(
        'index,release,upload,ref,success',
        (
            ('testpypi', 'false', 'true', 'main', True),
            ('pypi', 'true', 'true', 'main', True),
            ('pypi', 'false', 'true', 'main', False),
            ('testpypi', 'true', 'false', 'main', True),
            ('testpypi', 'false', 'false', 'feature/validate', True),
            ('testpypi', 'false', 'true', 'develop', False),
            ('other', 'false', 'true', 'main', False),
        ),
    )
    def test_manual_routing(
        self,
        workflow: WorkflowLoader,
        tmp_path: Path,
        index: str,
        release: str,
        upload: str,
        ref: str,
        success: bool,
    ) -> None:
        """
        Preserve explicit manual rehearsal and production selection rules.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader supplying the release-selector script.
        tmp_path : pathlib.Path
            Disposable repository and selector output.
        index : str
            Requested package-index destination.
        release : str
            GitHub Release publication selection.
        upload : str
            Package-index publication selection.
        ref : str
            Dispatch branch name.
        success : bool
            Expected route-validation result.
        """
        git(tmp_path, 'init', '--template=', '-b', 'main')
        git(tmp_path, 'commit', '--allow-empty', '-m', 'Fixture source')
        git(
            tmp_path,
            '-c',
            'tag.gpgsign=false',
            'tag',
            '-a',
            'v1.2.3',
            '-m',
            'Fixture tag',
        )
        git(tmp_path, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
        step = next(
            step
            for step in workflow('cd.yml')['jobs']['select-release']['steps']
            if step.get('id') == 'select'
        )
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith('GIT_')
        } | {
            'GIT_CONFIG_GLOBAL': os.devnull,
            'GIT_CONFIG_NOSYSTEM': '1',
            'GITHUB_EVENT_NAME': 'workflow_dispatch',
            'GITHUB_REF': f'refs/heads/{ref}',
            'DEFAULT_BRANCH': 'main',
            'REQUESTED_TAG': 'v1.2.3',
            'PACKAGE_INDEX': index,
            'PUBLISH_RELEASE': release,
            'PUBLISH_INDEX': upload,
            'GITHUB_OUTPUT': str(tmp_path / 'output'),
        }
        result = subprocess.run(
            [sys.executable, '-c', step['run']],
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        assert (result.returncode == 0) is success, result.stderr
        output = tmp_path / 'output'
        if success:
            selected = dict(
                line.split('=', 1) for line in output.read_text().splitlines()
            )
            assert selected['publish_release'] == release
            assert selected['publish_index'] == upload
            assert selected['index'] == index
        else:
            assert not output.exists()


# !SECTION
