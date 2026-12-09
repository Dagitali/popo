"""
:mod:`tests.unit.checks.test_u_toolchain_policy` module.

Unit tests for :mod:`popo.checks._toolchain_policy`.

Notes
-----
Verify scoped workflow observations without cross-job value borrowing.
"""

import json

import pytest

from popo.checks._toolchain_policy import (
    ObservationKind,
    VersionObservation,
    workflow_observations,
)
from tests.support.files import FileWriter

# SECTION: TESTS


class TestObservationInterpretation:
    """
    Cover observation interpretation.

    Keep observation roles explicit and independent of action input names.
    """

    @pytest.mark.parametrize('kind', ('runtime', 'compiler', 'preferred', 'tools'))
    @pytest.mark.parametrize('key', ('python-version', 'swift-version'))
    def test_caller_selects_role(
        self,
        write_file: FileWriter,
        key: str,
        kind: ObservationKind,
    ) -> None:
        """
        Record caller semantics without guessing from the workflow key.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        key : str
            Policy key whose value is inspected.
        kind : ObservationKind
            Explicit runtime, compiler, preference or package-tools role.
        """
        path = write_file('ci.yml', f'jobs:\n  build:\n    with: {{ {key}: "3.13" }}')
        before = path.read_bytes()
        observations, errors = workflow_observations(path, key, kind=kind)
        assert errors == []
        assert observations == (
            VersionObservation(path, f'jobs.build.with.{key}', '3.13', kind),
        )
        assert path.read_bytes() == before


@pytest.mark.parametrize('key', ('python-version', 'swift-version'))
class TestWorkflowVersions:
    """
    Cover workflow versions.

    Resolve only explicit literals, scoped env values and simple matrices.
    """

    @pytest.mark.parametrize(
        'workflow_env,job_env,step_env,expected',
        (
            ('{TOOL: "3.13"}', '{}', '{}', ('3.13',)),
            ('{TOOL: "3.13"}', '{TOOL: "3.14"}', '{}', ('3.14',)),
            ('{TOOL: "3.13"}', '{TOOL: "3.14"}', '{TOOL: "3.15"}', ('3.15',)),
            ('{TOOL: "3.13"}', '{}', '{TOOL: null}', ()),
            ('{TOOL: "3.13"}', '{}', '{TOOL: ""}', ()),
            ('{TOOL: "3.13"}', '{}', '{TOOL: false}', ()),
            ('[]', '{}', '{TOOL: "3.15"}', ()),
            ('{}', '[]', '{TOOL: "3.15"}', ()),
        ),
    )
    def test_environment_precedence(
        self,
        write_file: FileWriter,
        key: str,
        workflow_env: str,
        job_env: str,
        step_env: str,
        expected: tuple[str, ...],
    ) -> None:
        """
        Validate every scope and preserve invalid higher-scope overrides.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        key : str
            Policy key whose value is inspected.
        workflow_env : str
            Workflow-scoped environment declarations for version resolution.
        job_env : str
            Job-scoped environment declarations used for version resolution.
        step_env : str
            Step-scoped environment declarations used for version resolution.
        expected : tuple[str, ...]
            Expected result for the selected parameterized scenario.
        """
        source = f"""env: {workflow_env}
jobs:
  build:
    env: {job_env}
    steps:
      - env: {step_env}
        with:
          {key}: ${{{{ env.TOOL }}}}
"""
        path = write_file('ci.yml', source)
        before = path.read_bytes()
        observations, errors = workflow_observations(path, key)
        assert observations == tuple(
            VersionObservation(path, f'jobs.build.steps[0].with.{key}', value)
            for value in expected
        )
        assert errors == (
            []
            if expected
            else [
                f'jobs.build.steps[0].with.{key}: '
                'unresolved or unsupported version declaration',
            ]
        )
        assert path.read_bytes() == before

    @pytest.mark.parametrize('expression', ('${{ env.TOOL }}', '${{ matrix.tool }}'))
    def test_job_scopes_do_not_leak(
        self,
        write_file: FileWriter,
        key: str,
        expression: str,
    ) -> None:
        """
        Verify job scopes do not leak.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        key : str
            Policy key whose value is inspected.
        expression : str
            Environment or matrix reference absent from the second job.
        """
        path = write_file(
            'ci.yml',
            f"""jobs:
  first:
    env: {{ TOOL: "6.1.2" }}
    strategy: {{ matrix: {{ tool: ["6.1.2"] }} }}
    with: {{ {key}: "6.1.2" }}
  second:
    with: {{ {key}: "{expression}" }}
""",
        )
        before = path.read_bytes()
        values, errors = workflow_observations(path, key)
        assert values == (VersionObservation(path, f'jobs.first.with.{key}', '6.1.2'),)
        assert errors == [
            f'jobs.second.with.{key}: unresolved or unsupported version declaration',
        ]
        assert path.read_bytes() == before

    @pytest.mark.parametrize('padding', ('', ' ', '\t', '\u00a0', '\u2028'))
    @pytest.mark.parametrize(
        'expression,expected',
        (
            ('6.1.2', ('6.1.2',)),
            ('${{ env.TOOL }}', ('6.1.2',)),
            ('${{ matrix.tool }}', ('6.1.2', '6.2.0')),
        ),
    )
    def test_supported_declarations(
        self,
        write_file: FileWriter,
        key: str,
        expression: str,
        expected: tuple[str, ...],
        padding: str,
    ) -> None:
        """
        Normalize literal, environment and matrix values without source edits.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        key : str
            Policy key whose value is inspected.
        expression : str
            Workflow version expression under test.
        expected : tuple[str, ...]
            Expected result for the selected parameterized scenario.
        padding : str
            Surrounding ASCII or Unicode whitespace in references and values.
        """
        expression = json.dumps(padding + expression + padding)
        first = json.dumps(padding + '6.1.2' + padding)
        second = json.dumps(padding + '6.2.0' + padding)
        path = write_file(
            'ci.yml',
            f"""env: {{ TOOL: "6.0.0" }}
jobs:
  build:
    env: {{ TOOL: "6.1.0" }}
    strategy:
      matrix:
        tool: [{first}, {second}]
    steps:
      - env: {{ TOOL: {first} }}
        with:
          {key}: {expression}
""",
        )
        before = path.read_bytes()
        observations, errors = workflow_observations(path, key)
        assert errors == []
        assert observations == tuple(
            VersionObservation(path, f'jobs.build.steps[0].with.{key}', value)
            for value in expected
        )
        assert path.read_bytes() == before


# !SECTION
