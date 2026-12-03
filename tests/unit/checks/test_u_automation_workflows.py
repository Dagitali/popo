"""
:mod:`tests.unit.checks.test_u_automation_workflows` module.

Exercise reusable workflow references and input contracts.
"""

from pathlib import Path

import pytest

from popo.checks.automation import validate
from popo.config.automation import AutomationConfig
from tests.support.files import FileWriter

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
        write_file('.github/workflows/ci.yml', f'uses: {reference}')
        config = AutomationConfig(tmp_path, local_repositories=('example/library',))
        assert 'invalid aliased reference' in validate(config)[0]

    @pytest.mark.parametrize(
        'source',
        [
            'on: {push: null}',
            'on: {workflow_call: []}',
            'on: {workflow_call: {inputs: {x: {type: invalid}}}}',
        ],
    )
    def test_invalid_workflow_target(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        source: str,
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
        """
        write_file('target.yml', source)
        write_file('.github/workflows/ci.yml', 'jobs: {call: {uses: ./target.yml}}')
        assert validate(AutomationConfig(tmp_path))

    @pytest.mark.parametrize(
        ('values', 'message'),
        [
            ('{}', 'missing required input'),
            ('{extra: x}', 'unknown inputs'),
            ('{text: false}', 'wrong type'),
            ('{text: yes, count: true}', 'wrong type'),
            ('{text: yes, enabled: yes}', 'wrong type'),
            ('[]', 'with must be a mapping'),
            ('{text: yes, enabled: true, count: 2}', ''),
            ('{text: "${{ inputs.text }}", count: "${{ inputs.count }}"}', ''),
        ],
    )
    def test_workflow_inputs(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        values: str,
        message: str,
    ) -> None:
        """
        Verify workflow inputs.

        Verify reusable workflow input names, required values, and supplied
        types.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        values : str
            YAML with mapping supplied to the local action or reusable workflow
            call.
        message : str
            Expected diagnostic substring; an empty string selects a successful
            case.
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
        write_file(
            '.github/workflows/caller.yml',
            'jobs:\n  call:\n    uses: ./.github/workflows/target.yml\n'
            f'    with: {values}\n',
        )
        failures = validate(AutomationConfig(tmp_path))
        assert bool(failures) == bool(message)
        if message:
            assert message in failures[0]


# !SECTION
