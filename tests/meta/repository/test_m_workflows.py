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
        assert set(document['on']) == {'pull_request', 'merge_group'}
        assert document['permissions'] == {}
        job = document['jobs']['release-records']
        assert job['permissions'] == {'contents': 'read'}
        assert job['name'] == 'Validate release records'
        assert 'if' not in job
        assert job['steps'][0]['with']['persist-credentials'] == 'false'


# !SECTION
