"""
:mod:`tests.unit.checks.test_u_automation_actions` module.

Unit tests for :mod:`popo.checks.automation`.

Notes
-----
Exercise action contracts and shared target snapshots.

Share input-name contracts with workflows while retaining native type rules.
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


class TestActionContracts:
    """Validate action metadata, composite steps, and directory targets."""

    @pytest.mark.parametrize('extension', ('yml', 'yaml'))
    @pytest.mark.parametrize(
        'source,message',
        (
            ('name: ""\ndescription: Test\nruns: {}', 'action needs name'),
            ('name: Test\ndescription: false\nruns: {}', 'action needs description'),
            ('name: Test\ndescription: Test\nruns: {using: node24}', None),
            ('name: Test\ndescription: Test\nruns: []', 'runs must be a mapping'),
            (
                'name: Test\ndescription: Test\nruns: {using: composite, steps: []}',
                'composite steps must be a nonempty list',
            ),
            (
                'name: Test\ndescription: Test\n'
                'runs: {using: composite, steps: [false]}',
                'step must be a mapping',
            ),
            *(
                (
                    'name: Test\ndescription: Test\nruns:\n'
                    f'  using: composite\n  steps: [{step}]',
                    message,
                )
                for step, message in [
                    ('{run: echo ok, shell: bash}', None),
                    ('{run: echo ok}', 'composite run step needs shell'),
                    ('{run: echo ok, shell: ""}', 'composite run step needs shell'),
                    ('{run: echo ok, shell: false}', 'composite run step needs shell'),
                    (
                        '{run: echo ok, uses: ./local, shell: bash}',
                        'composite step needs exactly one of run/uses',
                    ),
                    ('{name: missing}', 'composite step needs exactly one of run/uses'),
                    ('false', 'step must be a mapping'),
                ]
            ),
        ),
    )
    def test_action_and_composite_contracts(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        source: str,
        message: str | None,
        extension: str,
    ) -> None:
        """
        Validate action metadata and composite steps under either YAML suffix.

        Leave other runtimes out of scope. Composite candidates must satisfy
        step structure and shell requirements. Read each action once and
        preserve the complete consumer fixture for successes and failures.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary consumer repository.
        write_file : FileWriter
            UTF-8 fixture writer.
        source : str
            Metadata or composite-step document for structural validation.
        message : str or None
            Complete diagnostic, or None for a valid runtime or composite step.
        extension : str
            Supported action metadata suffix, yml or yaml.
        """
        target = write_file(f'actions/test/action.{extension}', source)
        config = AutomationConfig(
            tmp_path,
            workflow_globs=(),
            action_globs=(f'actions/*/action.{extension}',),
        )
        before = snapshot_files(tmp_path)
        with patch.object(automation, 'read_mapping', wraps=read_mapping) as read:
            assert validate(config) == (
                [] if message is None else [f'{target}: {message}']
            )
        read.assert_called_once_with(target)
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'names',
        ((), ('action.yml', 'action.yaml')),
        ids=('missing', 'ambiguous'),
    )
    def test_local_action_directory_requires_one_file(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        names: tuple[str, ...],
    ) -> None:
        """
        Reject missing or ambiguous action metadata in a local directory.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary consumer repository.
        write_file : FileWriter
            UTF-8 fixture writer.
        names : tuple[str, ...]
            Metadata filenames created inside the referenced directory.
        """
        (tmp_path / 'action').mkdir()
        for name in names:
            write_file(f'action/{name}', 'name: Test')
        caller = write_file('.github/workflows/ci.yml', 'uses: ./action')
        before = snapshot_files(tmp_path)
        assert validate(AutomationConfig(tmp_path)) == [
            f'{caller}: expected one action.yml/action.yaml: ./action',
        ]
        assert snapshot_files(tmp_path) == before


class TestLocalInputContracts:
    """Share name requirements without imposing workflow types on actions."""

    @pytest.mark.parametrize('workflow', (False, True), ids=('action', 'workflow'))
    @pytest.mark.parametrize(
        'values,message',
        (
            ('{}', 'missing required input: path'),
            ('{extra: x}', "unknown inputs: ['extra']"),
            ('{path: src}', None),
            ('{path: src, extra: x}', "unknown inputs: ['extra']"),
            ('{path: src, z: x, a: x}', "unknown inputs: ['a', 'z']"),
        ),
    )
    def test_local_input_names(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        values: str,
        workflow: bool,
        message: str | None,
    ) -> None:
        """
        Verify action and workflow calls enforce required and declared names.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        values : str
            YAML with mapping supplied to the local action or reusable workflow
            call.
        workflow : bool
            Whether the target declares a typed reusable workflow contract.
        message : str or None
            Complete name diagnostic, or None for an accepted call.
        """
        kind = ', type: string' if workflow else ''
        inputs = f'inputs: {{path: {{required: true{kind}}}}}'
        target = 'target.yml' if workflow else 'action.yml'
        write_file(
            target,
            f'on: {{workflow_call: {{{inputs}}}}}' if workflow else inputs,
        )
        caller = write_file(
            '.github/workflows/ci.yml',
            f'jobs: {{call: {{uses: ./{target}, with: {values}}}}}'
            if workflow
            else f'jobs: {{call: {{steps: [{{uses: ./{target}, with: {values}}}]}}}}',
        )
        before = snapshot_files(tmp_path)
        assert validate(AutomationConfig(tmp_path)) == (
            [] if message is None else [f'{caller}: {message}']
        )
        assert snapshot_files(tmp_path) == before


class TestSharedTargetSnapshots:
    """Reuse parsed contracts without merging independent caller findings."""

    @pytest.mark.parametrize('workflow', (False, True), ids=('action', 'workflow'))
    @pytest.mark.parametrize('invalid_input', (False, True))
    def test_shared_targets_read_once_and_refresh_between_runs(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        workflow: bool,
        invalid_input: bool,
    ) -> None:
        """
        Read each successful document once and retain per-caller checks.

        Use a fresh read spy for each validation run. Editing the shared target
        must refresh its contract and retain independent caller diagnostics;
        both runs preserve every consumer byte.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        workflow : bool
            Whether callers use a reusable workflow instead of a local action.
        invalid_input : bool
            Whether each caller supplies an undeclared input name.
        """
        target_name = 'shared.yml' if workflow else 'action.yml'
        inputs = 'inputs: {flag: {type: string}}'
        target_text = (
            f'on: {{workflow_call: {{{inputs}}}}}'
            if workflow
            else f'name: Local\ndescription: Test\nruns: {{using: node24}}\n{inputs}'
        )
        target = write_file(target_name, target_text)
        supplied = 'unknown' if invalid_input else 'flag'
        use = f'uses: ./{target_name}\n'
        source = (
            f'jobs:\n  call:\n    {use}    with: {{{supplied}: value}}'
            if workflow
            else f'jobs:\n  call:\n    steps:\n      - {use}'
            f'        with: {{{supplied}: value}}'
        )
        callers = [write_file(name, source) for name in ('one.yml', 'two.yml')]
        paths = ('one.yml', 'two.yml') + ((target_name,) if workflow else ())
        config = AutomationConfig(
            tmp_path,
            workflow_globs=paths,
            action_globs=() if workflow else (target_name,),
        )
        for content, expected in (
            (
                target_text,
                [f"{path}: unknown inputs: ['unknown']" for path in callers]
                if invalid_input
                else [],
            ),
            (
                target_text.replace(inputs, 'inputs: []'),
                [f'{path}: inputs must be a mapping' for path in callers],
            ),
        ):
            target.write_text(content, encoding='utf-8')
            before = snapshot_files(tmp_path)
            with patch.object(automation, 'read_mapping', wraps=read_mapping) as read:
                assert validate(config) == expected
            assert sorted(read.call_args_list, key=lambda item: item.args[0]) == [
                call(path) for path in sorted((*callers, target))
            ]
            assert snapshot_files(tmp_path) == before


# !SECTION
