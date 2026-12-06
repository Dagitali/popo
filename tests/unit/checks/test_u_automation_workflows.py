"""
:mod:`tests.unit.checks.test_u_automation_workflows` module.

Exercise reusable workflow references and input contracts.
"""

from pathlib import Path

import pytest

from popo.checks.automation import validate
from popo.config.automation import AutomationConfig
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestWorkflowContracts:
    """Validate reusable workflow targets, aliases, and inputs."""

    @pytest.mark.parametrize(
        'reference',
        [
            'example/library/target.yml',
            'example/library/target.yml@',
            'example/library/target.yml@first@second',
        ],
    )
    def test_invalid_self_alias(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        reference: str,
    ) -> None:
        """
        Reject self-alias references without one nonempty revision.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary consumer repository.
        write_file : FileWriter
            UTF-8 fixture writer.
        reference : str
            Invalid local repository alias reference.
        """
        caller = write_file('.github/workflows/ci.yml', f'uses: {reference}')
        config = AutomationConfig(tmp_path, local_repositories=('example/library',))
        before = snapshot_files(tmp_path)
        assert validate(config) == [f'{caller}: invalid aliased reference: {reference}']
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'source,message',
        [
            ('on: {push: null}', 'target lacks workflow_call: ./target.yml'),
            ('on: {workflow_call: []}', 'workflow_call must be a mapping'),
            (
                'on: {workflow_call: {inputs: {x: {type: invalid}}}}',
                'invalid workflow input type: x',
            ),
            ('on: []', 'workflow on must be a mapping'),
            ('on: {workflow_call: {inputs: []}}', 'inputs must be a mapping'),
            ('on: {workflow_call: {inputs: {x: false}}}', 'input x must be a mapping'),
        ],
    )
    def test_invalid_workflow_target(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        source: str,
        message: str,
    ) -> None:
        """
        Verify local workflow calls reject missing or invalid input contracts.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        source : str
            YAML document text selected for the validation scenario.
        message : str
            Exact target-contract diagnostic assigned to the caller.
        """
        write_file('target.yml', source)
        caller = write_file(
            '.github/workflows/ci.yml',
            'jobs: {call: {uses: ./target.yml}}',
        )
        before = snapshot_files(tmp_path)
        assert validate(AutomationConfig(tmp_path)) == [f'{caller}: {message}']
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        ('values', 'message'),
        [
            ('{text: false}', 'wrong type for input: text'),
            ('{text: yes, count: true}', 'wrong type for input: count'),
            ('{text: yes, enabled: yes}', 'wrong type for input: enabled'),
            ('[]', 'with must be a mapping'),
            ('{text: yes, enabled: true, count: 2}', None),
            ('{text: "${{ inputs.text }}", count: "${{ inputs.count }}"}', None),
        ],
    )
    def test_workflow_inputs(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        values: str,
        message: str | None,
    ) -> None:
        """
        Verify workflow inputs.

        Verify reusable workflow input names, required values, and supplied
        types. Shared action/workflow name cases live in the input-contract
        class suite; these cases retain workflow-specific type enforcement.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        values : str
            YAML with mapping supplied to the local action or reusable workflow
            call.
        message : str or None
            Complete diagnostic; None selects a successful case.
        """
        write_file(
            '.github/workflows/target.yml',
            """on:
  workflow_call:
    inputs:
      text: {required: true, type: string}
      enabled: {type: boolean}
      count: {type: number}
""",
        )
        caller = write_file(
            '.github/workflows/caller.yml',
            'jobs:\n  call:\n    uses: ./.github/workflows/target.yml\n'
            f'    with: {values}\n',
        )
        before = snapshot_files(tmp_path)
        assert validate(AutomationConfig(tmp_path)) == (
            [] if message is None else [f'{caller}: {message}']
        )
        assert snapshot_files(tmp_path) == before


# !SECTION
