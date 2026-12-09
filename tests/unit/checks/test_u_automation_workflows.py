"""
:mod:`tests.unit.checks.test_u_automation_workflows` module.

Unit tests for :mod:`popo.checks.automation`.

Notes
-----
Exercise reusable workflow references and input contracts.
"""

from pathlib import Path
from unittest.mock import call, patch

import pytest

from popo.checks import automation
from popo.checks._yaml import read_mapping
from popo.checks.automation import validate
from popo.config.automation import AutomationConfig
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestWorkflowContracts:
    """Validate reusable workflow targets, aliases, and inputs."""

    #: Independent typed target used by caller-value cases.
    TYPED_WORKFLOW = """on:
  workflow_call:
    inputs:
      text: {required: true, type: string}
      enabled: {type: boolean}
      count: {type: number}
"""

    @pytest.mark.parametrize(
        'reference',
        (
            'example/library/target.yml',
            'example/library/target.yml@',
            'example/library/target.yml@first@second',
        ),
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
        'source,values,message',
        (
            ('on: {push: null}', None, 'target lacks workflow_call: ./target.yml'),
            ('on: {workflow_call: []}', None, 'workflow_call must be a mapping'),
            (
                'on: {workflow_call: {inputs: {x: {type: invalid}}}}',
                None,
                'invalid workflow input type: x',
            ),
            ('on: []', None, 'workflow on must be a mapping'),
            ('on: {workflow_call: {inputs: []}}', None, 'inputs must be a mapping'),
            (
                'on: {workflow_call: {inputs: {x: false}}}',
                None,
                'input x must be a mapping',
            ),
            (None, '{text: false}', 'wrong type for input: text'),
            (None, '{text: yes, count: true}', 'wrong type for input: count'),
            (None, '{text: yes, enabled: yes}', 'wrong type for input: enabled'),
            (None, '[]', 'with must be a mapping'),
            (None, '{text: yes, enabled: true, count: 2}', None),
            (None, '{text: "${{ inputs.text }}", count: "${{ inputs.count }}"}', None),
            (None, '{text: yes, count: "2"}', 'wrong type for input: count'),
            (None, '{text: yes, count: 2.5}', None),
            (None, '{text: yes, enabled: false, count: 0}', None),
            (None, '{text: 2}', 'wrong type for input: text'),
            (None, '{text: null}', 'wrong type for input: text'),
            (None, '{text: yes, enabled: 1}', 'wrong type for input: enabled'),
            (None, '{text: yes, enabled: "${{ inputs.enabled }}"}', None),
        ),
    )
    def test_workflow_target_and_typed_input_contracts(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        source: str | None,
        values: str | None,
        message: str | None,
    ) -> None:
        """
        Validate target schemas and supplied reusable-workflow input types.

        Reject missing or invalid local workflow input contracts. Verify input
        names, required values, and supplied types. Shared action/workflow name
        cases live in the input-contract class suite; these cases retain
        workflow-specific type enforcement. Read each caller/target once and
        preserve every consumer byte on success or failure.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary consumer repository.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        source : str or None
            Invalid root-level target YAML, or None for the shared typed target
            discovered alongside its caller in the workflows directory.
        values : str or None
            Supplied YAML with mapping, or None to omit with for schema cases.
        message : str or None
            Complete diagnostic assigned to the caller, or None for success.
        """
        if source is None:
            assert values is not None
            target = write_file('.github/workflows/target.yml', self.TYPED_WORKFLOW)
            caller = write_file(
                '.github/workflows/caller.yml',
                'jobs:\n  call:\n    uses: ./.github/workflows/target.yml\n'
                f'    with: {values}\n',
            )
        else:
            target = write_file('target.yml', source)
            caller = write_file(
                '.github/workflows/ci.yml',
                'jobs: {call: {uses: ./target.yml}}',
            )
        before = snapshot_files(tmp_path)
        with patch.object(automation, 'read_mapping', wraps=read_mapping) as read:
            assert validate(AutomationConfig(tmp_path)) == (
                [] if message is None else [f'{caller}: {message}']
            )
        assert read.call_args_list == [call(caller), call(target)]
        assert snapshot_files(tmp_path) == before


# !SECTION
