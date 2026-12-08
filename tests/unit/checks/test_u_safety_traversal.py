# test_u_safety_traversal.py
# Deterministic static safety regressions; never install npm dependencies.
"""
:mod:`tests.unit.checks.test_u_safety_traversal` module.

Exercise cycle-safe traversal and independent discovery/pair failures.
"""

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.checks._yaml import mapping_nodes
from popo.checks.safety import validate
from popo.config.safety import SafetyConfig
from tests.support.discovery import DiscoveryFault
from tests.support.files import FileWriter, snapshot_files

# SECTION: FIXTURES


@pytest.fixture(
    params=(
        pytest.param('&workflow\non: EVENT\nloop: *workflow\n', id='mapping-cycle'),
        pytest.param('on: EVENT\nloop: &loop [*loop]\n', id='sequence-cycle'),
    ),
)
def cyclic_workflow(
    request: pytest.FixtureRequest,
) -> str:
    """
    Supply recursive YAML aliases independent of workflow policy values.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Pytest request carrying the selected fixture parameter.

    Returns
    -------
    str
        Workflow YAML containing a recursive alias for traversal regression
        tests.
    """
    return str(request.param)


# !SECTION


# SECTION: TESTS


class TestSafetyFailureIsolation:
    """Keep independent findings when discovery or one npm pair fails."""

    @pytest.mark.parametrize('error', (PermissionError, ValueError))
    @pytest.mark.parametrize('partial', (False, True), ids=('empty', 'partial'))
    @pytest.mark.parametrize('workflow', ('ci.yml', 'other/broken-input.yml'))
    def test_discovery_errors_do_not_skip_other_checks(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        error: type[OSError | ValueError],
        partial: bool,
        workflow: str,
    ) -> None:
        """
        Retain later findings after errors during glob iteration.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        error : type[OSError] or type[ValueError]
            Error value or exception class injected by the scenario.
        partial : bool
            Yield a real matching candidate before the discovery error.
        workflow : str
            Independent workflow, including a same-basename collision trap.

        Notes
        -----
        Shared DiscoveryFault preserves native directory/pattern selection and
        raises with private details before yielding any matches or after real
        matches. Safety discards the failed pattern's partial inventory while
        inspecting later workflows and npm pairs. Scoped patches restore
        filesystem methods, and all fixture bytes remain unchanged.
        """
        write_file(workflow, 'on: pull_request_target')
        if partial:
            write_file('broken-input.yml', 'on: workflow_run')
        write_file('package.json', '{"name":"consumer"}')
        write_file(
            'package-lock.json',
            '{"lockfileVersion":3,"packages":{"":{"name":"other"}}}',
        )
        config = SafetyConfig(
            tmp_path,
            workflows=('broken*.yml', workflow),
            npm_pairs=(('package.json', 'package-lock.json'),),
        )
        fault = DiscoveryFault('glob', tmp_path, error, 'broken*.yml')
        before = snapshot_files(tmp_path)
        with fault.patched():
            findings = validate(config)
        assert findings == [
            'cannot discover safety workflows: broken*.yml',
            f'{workflow}: privileged trigger pull_request_target needs exception',
            'package.json -> package-lock.json: root name differs',
        ]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'dependencies,message',
        (
            ([], 'dependencies must be an object'),
            ({'lib': 1}, 'dependencies specifications must be strings'),
            ({'lib': ''}, 'dependencies specifications must be strings'),
        ),
    )
    def test_npm_errors_retain_partial_and_later_pair_findings(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        dependencies: object,
        message: str,
    ) -> None:
        """
        Keep partial drift findings and inspect the next npm pair.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        dependencies : object
            Dependency declaration shape supplied to the scenario.
        message : str
            Expected error message or scenario diagnostic.
        """
        write_file('package.json', json.dumps({'dependencies': dependencies}))
        write_file('package-lock.json', '{"lockfileVersion":3,"packages":{"":{}}}')
        write_file('later.json', '{"name":"consumer"}')
        write_file(
            'later-lock.json',
            '{"lockfileVersion":3,"packages":{"":{"name":"other"}}}',
        )
        before = snapshot_files(tmp_path)
        assert validate(
            SafetyConfig(
                tmp_path,
                npm_pairs=(
                    ('package.json', 'package-lock.json'),
                    ('later.json', 'later-lock.json'),
                ),
            ),
        ) == [
            'package.json -> package-lock.json: root dependencies differs',
            f'package.json -> package-lock.json: {message}',
            'later.json -> later-lock.json: root name differs',
        ]
        assert snapshot_files(tmp_path) == before


class TestWorkflowAliases:
    """Inspect cyclic and shared YAML safely without losing policy findings."""

    @pytest.mark.parametrize('event', ('push', 'pull_request_target'))
    @pytest.mark.parametrize(
        'unsafe',
        (False, True),
        ids=('safe-script', 'unsafe-script'),
    )
    def test_recursive_aliases(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        cyclic_workflow: str,
        event: str,
        unsafe: bool,
    ) -> None:
        """
        Verify recursive aliases.

        Terminate on aliases and still inspect subsequent scripts and
        checkouts.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        cyclic_workflow : str
            Workflow YAML containing a recursive alias.
        event : str
            Workflow event used in the safety scenario.
        unsafe : bool
            Whether the selected path or workflow contains a violation.
        """
        script = 'echo ${{ github.event.issue.title }}' if unsafe else 'echo ok'
        source = cyclic_workflow.replace('EVENT', event) + (
            'jobs:\n  check:\n    steps:\n'
            '      - uses: actions/checkout@revision\n'
            '        with: {ref: "${{ github.event.pull_request.head.sha }}"}\n'
            f'      - run: "{script}"\n'
        )
        write_file('ci.yml', source)
        expected = []
        if event == 'pull_request_target':
            expected.extend(
                [
                    'ci.yml: privileged trigger pull_request_target needs exception',
                    'ci.yml: privileged checkout of pull-request head',
                ],
            )
        if unsafe:
            expected.append('ci.yml: event data interpolated directly into run')
        before = snapshot_files(tmp_path)
        with patch('popo.checks.safety.mapping_nodes', wraps=mapping_nodes) as walk:
            assert validate(SafetyConfig(tmp_path, workflows=('ci.yml',))) == expected
        walk.assert_called_once()
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('shared', (False, True))
    def test_repeated_alias_is_inspected_once(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        shared: bool,
    ) -> None:
        """
        Deduplicate shared mappings while retaining separate identical scripts.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        shared : bool
            Whether multiple scopes refer to the same YAML object.
        """
        step = '{run: "echo ${{ github.event.issue.title }}"}'
        steps = f'&step {step}, *step' if shared else f'{step}, {step}'
        write_file('ci.yml', f'on: push\njobs: {{check: {{steps: [{steps}]}}}}')
        before = snapshot_files(tmp_path)
        assert validate(SafetyConfig(tmp_path, workflows=('ci.yml',))) == [
            'ci.yml: event data interpolated directly into run',
        ] * (1 if shared else 2)
        assert snapshot_files(tmp_path) == before


# !SECTION
