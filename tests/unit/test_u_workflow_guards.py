"""
:mod:`tests.unit.test_u_workflow_guards` module.

Exercise extracted workflow guards in isolated local fixtures.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.files import snapshot_files
from tests.support.inventory import git
from tests.support.workflows import WorkflowLoader

# SECTION: TESTS


class TestWorkflowGuards:
    """
    Verify workflows contracts.

    Notes
    -----
    Inspect checkout workflow documents and execute only extracted routing/tag
    guards in controlled local fixtures. Do not dispatch hosted workflows or
    publish releases; tag-gate Git operations stay in a temporary repository.
    """

    @pytest.mark.parametrize(
        ('rules', 'head', 'repository', 'event', 'success'),
        [
            ({}, 'topic/change', 'fork/project', 'pull_request', True),
            (
                {'main': {'head_pattern': 'release/.*', 'same_repository': True}},
                'release/1.0.0',
                'owner/project',
                'pull_request',
                True,
            ),
            (
                {'main': {'head_pattern': 'release/.*', 'same_repository': True}},
                'release/1.0.0',
                'fork/project',
                'pull_request',
                False,
            ),
            (
                {'main': {'head_pattern': 'release/.*'}},
                'feature/change',
                'owner/project',
                'pull_request',
                False,
            ),
            ({'main': {'head_pattern': 'release/.*'}}, '', '', 'merge_group', True),
            ([], 'topic', 'owner/project', 'pull_request', False),
            (
                {'main': {'head_pattern': '['}},
                'topic',
                'owner/project',
                'pull_request',
                False,
            ),
            (
                {'main': {'head_pattern': '.*', 'same_repository': 'false'}},
                'topic',
                'owner/project',
                'pull_request',
                False,
            ),
            (
                {'main': {'head_pattern': '.*', 'typo': True}},
                'topic',
                'owner/project',
                'pull_request',
                False,
            ),
        ],
    )
    def test_pr_routing(
        self,
        workflow: WorkflowLoader,
        tmp_path: Path,
        rules: object,
        head: str,
        repository: str,
        event: str,
        success: bool,
    ) -> None:
        """
        Verify routing accepts or rejects each configured event and branch.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader preserving checkout workflow scalars as strings.
        tmp_path : pathlib.Path
            Disposable working directory for the extracted routing script.
        rules : object
            Routing-policy object serialized into the workflow script
            environment.
        head : str
            Source branch name supplied to the routing guard.
        repository : str
            Source repository name used to evaluate same-repository
            restrictions.
        event : str
            GitHub event name determining pull-request or merge-group routing
            behavior.
        success : bool
            Whether the routing guard should exit successfully.
        """
        script = workflow('pr.yml')['jobs']['guard']['steps'][0]['run']
        environment = os.environ | {
            'RULES': json.dumps(rules),
            'BASE_REF': 'main',
            'HEAD_REF': head,
            'HEAD_REPOSITORY': repository,
            'REPOSITORY': 'owner/project',
            'EVENT_NAME': event,
        }
        before = snapshot_files(tmp_path)
        result = subprocess.run(
            [sys.executable, '-c', script],
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert result.returncode == (0 if success else 1), result.stderr
        if success:
            assert result.stderr == ''
            assert result.stdout == (
                'Merge group inherits routing validation from queued PRs.\n'
                if event == 'merge_group'
                else 'Pull request target policy passed.\n'
            )
        else:
            assert result.stdout == ''
            assert result.stderr
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        ('case', 'event', 'head', 'success'),
        [
            ('valid', 'pull_request', 'release/1.2.3', True),
            ('valid', 'pull_request', 'release/prepare-1.2.3', True),
            ('valid', 'pull_request', 'release/prepare-v1.2.3', True),
            ('valid', 'pull_request', 'release/prepare-1.2.4', False),
            ('valid', 'pull_request', 'release/prepare-invalid', False),
            ('valid', 'pull_request', 'hotfix/v1.2.3', True),
            ('valid', 'pull_request', 'feature/change', True),
            ('valid', 'merge_group', '', True),
            ('missing', 'pull_request', 'release/1.2.3', False),
            ('missing', 'merge_group', '', False),
            ('wrong-heading', 'pull_request', 'release/1.2.3', False),
            ('empty-changelog', 'pull_request', 'release/1.2.3', False),
            ('invalid-date', 'pull_request', 'release/1.2.3', False),
            ('duplicate', 'pull_request', 'release/1.2.3', False),
            ('valid', 'pull_request', 'release/1.2.4', False),
            ('valid', 'pull_request', 'hotfix/not-a-version', False),
        ],
    )
    def test_release_records(
        self,
        workflow: WorkflowLoader,
        tmp_path: Path,
        case: str,
        event: str,
        head: str,
        success: bool,
    ) -> None:
        """
        Require candidate records and recheck merged release history.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader preserving checkout workflow scalars as strings.
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        case : str
            Record or changelog defect selected for the scenario.
        event : str
            Pull-request or merge-group event under test.
        head : str
            Source branch identifying an optional release candidate.
        success : bool
            Expected gate success for the supplied fixture.
        """
        job = workflow('pr.yml')['jobs']['release-records']
        date = '2026-02-30' if case == 'invalid-date' else '2026-10-01'
        changelog = f'## Unreleased\n\n## [1.2.3] - {date}\n'
        if case == 'empty-changelog':
            changelog = '## Unreleased\n'
        elif case == 'duplicate':
            changelog += f'## [1.2.3] - {date}\n'
        (tmp_path / 'CHANGELOG.md').write_text(changelog, encoding='utf-8')
        directory = tmp_path / 'docs' / 'releases'
        directory.mkdir(parents=True)
        if case != 'missing':
            heading = 'other' if case == 'wrong-heading' else 'Popo v1.2.3'
            (directory / 'v1.2.3.md').write_text(f'# {heading}\n', encoding='utf-8')
        before = snapshot_files(tmp_path)
        result = subprocess.run(
            [sys.executable, '-c', job['steps'][1]['run']],
            cwd=tmp_path,
            env=os.environ | {'EVENT_NAME': event, 'HEAD_REF': head},
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert result.returncode == (0 if success else 1), result.stderr
        if success:
            assert result.stderr == ''
            assert result.stdout == 'Release records match dated changelog sections.\n'
        else:
            assert result.stdout == ''
            assert result.stderr
        assert snapshot_files(tmp_path) == before

    @pytest.mark.skipif(
        shutil.which('bash') is None or shutil.which('git') is None,
        reason='Tag gate requires Bash and Git',
    )
    @pytest.mark.parametrize(
        'case',
        ['valid', 'lightweight', 'missing', 'invalid', 'off-branch'],
    )
    def test_release_tag_gate(
        self,
        workflow: WorkflowLoader,
        tmp_path: Path,
        case: str,
    ) -> None:
        """
        Verify the tag gate requires an annotated, integrated release.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader preserving checkout workflow scalars as strings.
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        case : str
            Tag fixture variant: valid, lightweight, missing, invalid, or off-
            branch.

        Notes
        -----
        Bounded Git fixture commands operate only in ``tmp_path``. The shared
        runner excludes inherited GIT_ variables and global/system Git config,
        supplies fixture identity, disables hooks/commit signing, and returns
        captured UTF-8 stdout. Tag signing is disabled explicitly. Git command
        arguments prepare local fixtures rather than modifying the checkout.
        Git failures raise CalledProcessError; commands exceeding 30 seconds
        raise TimeoutExpired. Startup/decoding errors propagate as OSError or
        UnicodeError. The tag gate itself runs in the same isolated repository.
        """
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith('GIT_')
        } | {'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}

        git(tmp_path, 'init', '--template=', '-b', 'main')
        git(tmp_path, 'commit', '--allow-empty', '-m', 'Fixture root')
        git(tmp_path, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
        if case == 'off-branch':
            git(tmp_path, 'commit', '--allow-empty', '-m', 'Not integrated')
        if case == 'lightweight':
            git(tmp_path, '-c', 'tag.gpgsign=false', 'tag', 'v1.2.3')
        elif case != 'missing':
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
        before_refs = git(tmp_path, 'show-ref')
        before_commit = git(tmp_path, 'rev-parse', 'HEAD')
        script = next(
            step['run']
            for step in workflow('cd.yml')['jobs']['build']['steps']
            if step.get('id') == 'tag'
        )
        result = subprocess.run(
            ['bash', '-c', script],
            timeout=30,
            cwd=tmp_path,
            capture_output=True,
            text=True,
            env=environment
            | {
                'RELEASE_TAG': 'bad/tag' if case == 'invalid' else 'v1.2.3',
                'DEFAULT_BRANCH': 'main',
                'GITHUB_OUTPUT': str(tmp_path / 'output'),
            },
        )
        assert (result.returncode == 0) is (case == 'valid'), result.stderr
        output = tmp_path / 'output'
        if case == 'valid':
            tag_object = git(tmp_path, 'rev-parse', 'refs/tags/v1.2.3')
            assert output.read_text(encoding='utf-8') == f'tag_object={tag_object}\n'
            assert git(tmp_path, 'rev-parse', '--abbrev-ref', 'HEAD') == 'HEAD'
        else:
            assert not output.exists()
            assert git(tmp_path, 'rev-parse', '--abbrev-ref', 'HEAD') == 'main'
        assert git(tmp_path, 'rev-parse', 'HEAD') == before_commit
        assert git(tmp_path, 'show-ref') == before_refs


# !SECTION
