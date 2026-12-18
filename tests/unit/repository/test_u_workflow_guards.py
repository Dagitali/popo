"""
:mod:`tests.unit.repository.test_u_workflow_guards` module.

Unit tests for isolated workflow guard execution.

Notes
-----
Exercise extracted workflow guards in isolated local fixtures.
"""

import json
import os
import shutil
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import pytest

from tests.support.files import snapshot_files
from tests.support.inventory import git
from tests.support.workflows import WorkflowLoader

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class WorkflowGuard:
    """
    Retain a workflow loader and temporary root for bounded Python guards.

    Attributes
    ----------
    workflow : WorkflowLoader
        Loader preserving checkout workflow scalars as strings.
    root : pathlib.Path
        Disposable working directory; each call checks its bytes are unchanged.
    """

    workflow: WorkflowLoader
    root: Path

    def __call__(
        self,
        job: str,
        environment: Mapping[str, str],
    ) -> subprocess.CompletedProcess[str]:
        """
        Execute exactly one extracted Python step in an isolated local fixture.

        Parameters
        ----------
        job : str
            Trusted job identifier in the checkout's pr.yml workflow.
        environment : Mapping[str, str]
            Explicit scenario variables overlaid on the current environment.

        Returns
        -------
        subprocess.CompletedProcess[str]
            Exit status and captured UTF-8 text, including rejected scenarios.

        Raises
        ------
        AssertionError
            The job lacks one Python step or execution changes fixture bytes.
        OSError, UnicodeError, subprocess.TimeoutExpired
            Startup, decoding, or the ten-second execution deadline fails.
        KeyError, yaml.YAMLError
            Workflow structure or YAML is invalid.
        """
        steps = [
            step
            for step in self.workflow('pr.yml')['jobs'][job]['steps']
            if 'run' in step
        ]
        assert len(steps) == 1, f'{job}: expected one Python guard'
        step = steps[0]
        assert step.get('shell') == 'python', f'{job}: expected a Python shell'
        before = snapshot_files(self.root)
        try:
            return subprocess.run(
                [sys.executable, '-c', step['run']],
                cwd=self.root,
                env=os.environ | dict(environment),
                capture_output=True,
                encoding='utf-8',
                timeout=10,
            )
        finally:
            assert snapshot_files(self.root) == before


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='guard')
def guard_fixture(
    workflow: WorkflowLoader,
    tmp_path: Path,
) -> WorkflowGuard:
    """
    Bind fresh workflow reads to the requesting test's temporary repository.

    Parameters
    ----------
    workflow : WorkflowLoader
        Loader preserving checkout workflow scalars as strings.
    tmp_path : pathlib.Path
        Disposable root for read-only Python guard execution.

    Returns
    -------
    WorkflowGuard
        Callable running local scripts without hosted jobs or publication.
    """
    return WorkflowGuard(workflow, tmp_path)


# !SECTION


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
        'rules,head,repository,event,success',
        (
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
            (None, 'topic', 'owner/project', 'pull_request', False),
            (
                {'': {'head_pattern': '.*'}},
                'topic',
                'owner/project',
                'pull_request',
                False,
            ),
            ({'main': []}, 'topic', 'owner/project', 'pull_request', False),
            ({'main': {}}, 'topic', 'owner/project', 'pull_request', False),
            (
                {'main': {'head_pattern': 1}},
                'topic',
                'owner/project',
                'pull_request',
                False,
            ),
            (
                {'main': {'head_pattern': 'release/.*'}},
                'release/1.0.0',
                'fork/project',
                'pull_request',
                True,
            ),
            (
                {'main': {'head_pattern': 'release/.*', 'same_repository': False}},
                'release/1.0.0',
                'fork/project',
                'pull_request',
                True,
            ),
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
        ),
    )
    def test_pr_routing(
        self,
        guard: WorkflowGuard,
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
        guard : WorkflowGuard
            Bounded runner with a string-valued workflow loader and disposable
            working directory for the extracted routing script.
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
        environment = {
            'RULES': json.dumps(rules),
            'BASE_REF': 'main',
            'HEAD_REF': head,
            'HEAD_REPOSITORY': repository,
            'REPOSITORY': 'owner/project',
            'EVENT_NAME': event,
        }
        result = guard('guard', environment)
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

    @pytest.mark.parametrize(
        'case,event,head,success',
        (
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
        ),
    )
    def test_release_records(
        self,
        guard: WorkflowGuard,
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
        guard : WorkflowGuard
            Bounded runner loading workflow scalars as strings and preserving
            all consumer fixture bytes after execution.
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
        result = guard(
            'release-records',
            {'EVENT_NAME': event, 'HEAD_REF': head},
        )
        assert result.returncode == (0 if success else 1), result.stderr
        if success:
            assert result.stderr == ''
            assert result.stdout == 'Release records match dated changelog sections.\n'
        else:
            assert result.stdout == ''
            assert result.stderr

    @pytest.mark.skipif(
        shutil.which('bash') is None or shutil.which('git') is None,
        reason='Tag gate requires Bash and Git',
    )
    @pytest.mark.parametrize(
        'case',
        ('valid', 'lightweight', 'missing', 'invalid', 'off-branch', 'moved'),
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
        scripts = [
            step['run']
            for step in workflow('cd.yml')['jobs']['build']['steps']
            if step.get('id') == 'tag'
        ]
        assert len(scripts) == 1, 'build: expected one tag guard'
        result = subprocess.run(
            ['bash', '-c', scripts[0]],
            timeout=30,
            cwd=tmp_path,
            capture_output=True,
            text=True,
            env=environment
            | {
                'RELEASE_TAG': 'bad/tag' if case == 'invalid' else 'v1.2.3',
                'DEFAULT_BRANCH': 'main',
                'EXPECTED_TAG_OBJECT': (
                    '0' * 40
                    if case in {'missing', 'moved'}
                    else git(tmp_path, 'rev-parse', 'refs/tags/v1.2.3')
                ),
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
