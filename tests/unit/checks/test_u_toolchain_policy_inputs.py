"""
:mod:`tests.unit.checks.test_u_toolchain_policy_inputs` module.

Reject malformed workflows and unresolved toolchain version declarations.
"""

import pytest

from popo.checks._toolchain_policy import workflow_observations
from tests.support.files import FileWriter

# SECTION: TESTS


@pytest.mark.parametrize('key', ('python-version', 'swift-version'))
class TestWorkflowVersionInputs:
    """Keep input rejection scoped, redacted and read-only."""

    @pytest.mark.parametrize(
        'source',
        [
            '',
            '[]',
            'jobs: []',
            'jobs: { bad: [] }',
            'jobs: { bad: {steps: false} }',
            'jobs: { bad: {steps: [false]} }',
            'jobs: { "bad id": {} }',
            'jobs: { bad: {with: []} }',
            'jobs: {}\njobs: {}',
        ],
    )
    def test_malformed_documents(
        self,
        write_file: FileWriter,
        key: str,
        source: str,
    ) -> None:
        """
        Verify malformed documents.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        key : str
            Policy key whose value is inspected.
        source : str
            Decoded input text to inspect without executing it.
        """
        path = write_file('ci.yml', source)
        before = path.read_bytes()
        values, errors = workflow_observations(path, key)
        assert values == ()
        assert errors == ['cannot read a valid workflow version declaration']
        assert path.read_bytes() == before

    @pytest.mark.parametrize(
        'source',
        ('{}', 'jobs: {}', 'jobs: {build: {steps: [{run: "echo PRIVATE"}]}}'),
    )
    def test_missing_declarations_are_reported(
        self,
        write_file: FileWriter,
        key: str,
        source: str,
    ) -> None:
        """
        Distinguish a valid workflow without selected inputs from bad YAML.

        Parameters
        ----------
        write_file : FileWriter
            UTF-8 writer creating only the workflow under observation.
        key : str
            Explicit input name required by the caller.
        source : str
            Valid mapping without any selected version declaration.
        """
        path = write_file('ci.yml', source)
        before = path.read_bytes()
        assert workflow_observations(path, key) == (
            (),
            [f'no explicit {key} declarations'],
        )
        assert path.read_bytes() == before

    @pytest.mark.parametrize(
        'matrix',
        [
            'include: [{tool: "6.1.2"}]',
            'exclude: [{tool: "6.1.2"}]',
            'tool: []',
            'tool: "6.1.2"',
            'tool: [6.1]',
        ],
    )
    def test_unsupported_matrix_forms(
        self,
        write_file: FileWriter,
        key: str,
        matrix: str,
    ) -> None:
        """
        Verify unsupported matrix forms.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        key : str
            Policy key whose value is inspected.
        matrix : str
            Workflow matrix declarations used for version resolution.
        """
        path = write_file(
            'ci.yml',
            f"""jobs:
  build:
    strategy:
      matrix:
        {matrix}
    with:
      {key}: ${{{{ matrix.tool }}}}
""",
        )
        before = path.read_bytes()
        observations, errors = workflow_observations(path, key)
        assert observations == ()
        assert errors == [
            f'jobs.build.with.{key}: unresolved or unsupported version declaration',
        ]
        assert path.read_bytes() == before

    @pytest.mark.parametrize(
        'value',
        [
            '6.1',
            '""',
            '"${{ inputs.tool }}"',
            '"${{ env.MISSING }}"',
            '"${{ matrix.missing }}"',
        ],
    )
    def test_unsupported_or_unresolved_values(
        self,
        write_file: FileWriter,
        key: str,
        value: str,
    ) -> None:
        """
        Verify unsupported or unresolved values.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        key : str
            Policy key whose value is inspected.
        value : str
            Unvalidated value supplied to the operation.
        """
        path = write_file(
            'ci.yml',
            f'jobs: {{ build: {{ with: {{ {key}: {value} }} }} }}',
        )
        before = path.read_bytes()
        observations, errors = workflow_observations(path, key)
        assert observations == ()
        assert errors == [
            f'jobs.build.with.{key}: unresolved or unsupported version declaration',
        ]
        assert path.read_bytes() == before


# !SECTION
