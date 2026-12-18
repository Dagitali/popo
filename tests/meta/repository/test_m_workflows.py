"""
:mod:`tests.meta.repository.test_m_workflows` module.

Meta tests for repository workflow routing and publication safeguards.

Notes
-----
Protect configurable routing and publication boundaries.
"""

from pathlib import Path

from tests.support.workflows import WorkflowLoader

# SECTION: TESTS


class TestWorkflows:
    """Inspect checkout workflow contracts without executing hosted jobs."""

    def test_disposable_installation_is_manual_and_read_only(
        self,
        workflow: WorkflowLoader,
    ) -> None:
        """
        Verify installation automation triggers and read permissions.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader preserving checkout workflow scalars as strings.
        """
        document = workflow('deployment-test.yml')
        assert set(document['on']) == {'workflow_dispatch'}
        assert document['permissions'] == {}
        job = document['jobs']['install-test']
        assert job['permissions'] == {'contents': 'read'}
        assert job['strategy']['matrix']['python-version'] == ['3.13', '3.14']
        assert job['strategy']['matrix']['os'] == [
            'ubuntu-latest',
            'macos-latest',
            'windows-latest',
        ]
        assert job['steps'][-1]['run'] == 'python -m pytest tests/meta tests/e2e'

    def test_gitflow_pushes_receive_source_validation(
        self,
        workflow: WorkflowLoader,
    ) -> None:
        """
        Keep push feedback separate from PR artifact and publication jobs.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader preserving checkout workflow scalars as strings.
        """
        gates = workflow('pr.yml')
        branches = gates['on']['push']['branches']
        assert {'main', 'develop'} <= set(branches)
        for prefix in ('feature', 'bugfix', 'release', 'hotfix', 'chore', 'ci', 'docs'):
            assert f'**/{prefix}/**' in branches
        assert gates['on']['pull_request']['branches'] == ['main', 'develop']
        assert gates['on']['merge_group']['branches'] == ['main', 'develop']
        assert "github.event_name == 'pull_request'" in gates['jobs']['guard']['if']
        source = gates['jobs']['check']
        assert source['permissions'] == {'contents': 'read'}
        assert source['strategy']['matrix']['python-version'] == ['3.13', '3.14']
        commands = '\n'.join(step.get('run', '') for step in source['steps'])
        assert 'make check PYTHON=python' in commands
        assert '--cov' in commands
        assert '--artifact-dir' not in commands
        ci = workflow('ci.yml')
        assert 'push' not in ci['on']
        assert ci['on']['pull_request']['branches'] == ['main', 'develop']
        assert ci['on']['merge_group']['branches'] == ['main', 'develop']
        assert 'test-dependency-boundaries' in ci['jobs']
        assert 'smoke-cross-platform' in ci['jobs']
        assert any(
            '--artifact-dir dist' in step.get('run', '')
            for step in ci['jobs']['build']['steps']
        )

    def test_issue_forms_do_not_override_organization_defaults(
        self,
        repository_root: Path,
    ) -> None:
        """
        Keep local issue templates from suppressing organization inheritance.

        Parameters
        ----------
        repository_root : pathlib.Path
            Read-only Popo checkout under test.

        Notes
        -----
        Checks only local override absence, not hosted chooser behavior or
        the availability of organization defaults.
        """
        directory = repository_root / '.github' / 'ISSUE_TEMPLATE'
        assert not any(path.is_file() for path in directory.rglob('*'))

    def test_publication_requires_explicit_opt_in(
        self,
        workflow: WorkflowLoader,
    ) -> None:
        """
        Verify publication gates and consumption of validated artifacts.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader preserving checkout workflow scalars as strings.
        """
        document = workflow('cd.yml')
        assert (
            document['on']['workflow_dispatch']['inputs']['publish']['default']
            == 'false'
        )
        release = document['jobs']['release']
        for gate in (
            'workflow_dispatch',
            'inputs.publish',
            'ENABLE_RELEASE_PUBLISHING',
            'refs/heads/',
            'default_branch',
        ):
            assert gate in release['if']
        assert release['needs'] == 'build'
        assert release['environment'] == 'release'
        assert release['permissions'] == {'contents': 'write'}
        assert document['jobs']['build']['permissions'] == {'contents': 'read'}
        assert not any('checkout@' in step.get('uses', '') for step in release['steps'])
        command = release['steps'][-1]['run']
        assert '--verify-tag' in command and '--latest=false' in command
        assert 'EXPECTED_TAG_OBJECT' in command and 'sha256sum --check' in command
        assert 'upload --clobber' not in command

    def test_pypi_publication_requires_explicit_opt_in(
        self,
        workflow: WorkflowLoader,
    ) -> None:
        """
        Keep index uploads gated, artifact-only, and separate from tag pushes.

        Parameters
        ----------
        workflow : WorkflowLoader
            Read-only workflow loader preserving scalar values as strings.
        """
        document = workflow('cd.yml')
        inputs = document['on']['workflow_dispatch']['inputs']
        assert inputs['publish_pypi']['default'] == 'false'
        assert inputs['pypi_repository']['default'] == 'testpypi'
        assert inputs['pypi_repository']['options'] == ['testpypi', 'pypi']
        job = document['jobs']['pypi']
        assert job['needs'] == ['build', 'release']
        for gate in (
            '!cancelled()',
            'needs.build.result',
            'workflow_dispatch',
            'inputs.publish_pypi',
            'ENABLE_PYPI_PUBLISHING',
            'refs/heads/',
            'default_branch',
            "inputs.pypi_repository == 'pypi'",
            "needs.release.result == 'success'",
        ):
            assert gate in job['if']
        assert job['environment']['name'] == '${{ inputs.pypi_repository }}'
        assert job['permissions'] == {'contents': 'read', 'id-token': 'write'}
        assert not any('checkout@' in step.get('uses', '') for step in job['steps'])
        prepare = next(step['run'] for step in job['steps'] if 'run' in step)
        assert 'EXPECTED_TAG_OBJECT' in prepare and 'sha256sum --check' in prepare
        assert 'wheels=(dist/*.whl)' in prepare and 'sources=(dist/*.tar.gz)' in prepare
        publishers = [
            step for step in job['steps'] if 'pypi-publish@' in step.get('uses', '')
        ]
        assert len(publishers) == 2
        for step in publishers:
            assert step['with']['packages-dir'] == 'packages/'
            assert 'password' not in step['with']
            assert 'skip-existing' not in step['with']
            assert 'inputs.pypi_repository' in step['if']
        test_index = next(
            step for step in publishers if step['name'] == 'Publish to TestPyPI'
        )
        assert test_index['with']['repository-url'] == 'https://test.pypi.org/legacy/'

    def test_release_records_job_is_read_only(
        self,
        workflow: WorkflowLoader,
    ) -> None:
        """
        Validate release-record triggers and permissions independently of
        cases.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader preserving checkout workflow scalars as strings.
        """
        document = workflow('pr.yml')
        assert set(document['on']) == {'push', 'pull_request', 'merge_group'}
        assert document['permissions'] == {}
        job = document['jobs']['release-records']
        assert job['permissions'] == {'contents': 'read'}
        assert job['name'] == 'Validate release records'
        assert 'if' not in job
        assert job['steps'][0]['with']['persist-credentials'] == 'false'

    def test_shared_actions_preserve_packaging_and_inventory_validation(
        self,
        workflow: WorkflowLoader,
    ) -> None:
        """
        Require released shared actions and keep runtime inventory isolated.

        Parameters
        ----------
        workflow : WorkflowLoader
            Loader preserving checkout workflow scalars as strings.
        """
        for filename in ('ci.yml', 'cd.yml'):
            build = workflow(filename)['jobs']['build']
            lifecycle = next(
                step
                for step in build['steps']
                if 'python-project-lifecycle@' in step.get('uses', '')
            )
            assert lifecycle['with']['phase'] == 'build'
            assert lifecycle['with'].get('twine-check', 'true') == 'true'
        sbom = workflow('sbom.yml')
        assert sbom['on']['push']['branches'] == ['main', 'develop']
        assert sbom['on']['pull_request']['branches'] == ['main', 'develop']
        steps = sbom['jobs']['generate']['steps']
        inventory = next(
            step
            for step in steps
            if 'python-project-lifecycle@' in step.get('uses', '')
        )
        command = inventory['with']['sbom-command']
        assert 'sbom-runtime' in command and 'sbom-tools' in command
        assert '--validate' in command and '--pyproject pyproject.toml' in command
        assert '.[dev]' not in command


# !SECTION
