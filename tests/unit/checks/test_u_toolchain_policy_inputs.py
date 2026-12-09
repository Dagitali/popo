"""
:mod:`tests.unit.checks.test_u_toolchain_policy_inputs` module.

Unit tests for :mod:`popo.checks._toolchain_policy`.

Notes
-----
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
        'source,message',
        (
            *(
                (source, 'cannot read a valid workflow version declaration')
                for source in (
                    '',
                    '[]',
                    'jobs: []',
                    'jobs: { bad: [] }',
                    'jobs: { bad: {steps: false} }',
                    'jobs: { bad: {steps: [false]} }',
                    'jobs: { "bad id": {} }',
                    'jobs: { bad: {with: []} }',
                    'jobs: {}\njobs: {}',
                )
            ),
            *(
                (source, 'no explicit {key} declarations')
                for source in (
                    '{}',
                    'jobs: {}',
                    'jobs: {build: {steps: [{run: "echo PRIVATE"}]}}',
                )
            ),
        ),
    )
    def test_document_rejections(
        self,
        write_file: FileWriter,
        key: str,
        source: str,
        message: str,
    ) -> None:
        """
        Distinguish malformed documents from missing version declarations.

        Parameters
        ----------
        write_file : FileWriter
            UTF-8 fixture writer creating only the workflow under observation.
        key : str
            Explicit version input required by the caller.
        source : str
            Malformed YAML/structure, or a valid mapping without the input.
        message : str
            Complete diagnostic template with an optional key placeholder.

        Notes
        -----
        Invalid jobs, steps, identifiers, input tables, and duplicate keys
        remain malformed even when no version is present. Valid mappings that
        omit the selected input retain a distinct finding. No source is
        executed, and inspected bytes remain unchanged.
        """
        path = write_file('ci.yml', source)
        before = path.read_bytes()
        assert workflow_observations(path, key) == (
            (),
            [message.format(key=key)],
        )
        assert path.read_bytes() == before

    @pytest.mark.parametrize(
        'matrix,value',
        (
            *(
                (matrix, '"${{ matrix.tool }}"')
                for matrix in (
                    'include: [{tool: "6.1.2"}]',
                    'exclude: [{tool: "6.1.2"}]',
                    'tool: []',
                    'tool: "6.1.2"',
                    'tool: [6.1]',
                    'tool: ["6.1.2", false]',
                    'tool: ["6.1.2", ""]',
                )
            ),
            *(
                (None, value)
                for value in (
                    '6.1',
                    '""',
                    '"${{ inputs.tool }}"',
                    '"${{ env.MISSING }}"',
                    '"${{ matrix.missing }}"',
                )
            ),
        ),
    )
    def test_unresolved_declarations(
        self,
        write_file: FileWriter,
        key: str,
        matrix: str | None,
        value: str,
    ) -> None:
        """
        Reject unsupported matrix forms and unresolved or invalid values.

        Parameters
        ----------
        write_file : FileWriter
            UTF-8 fixture writer within the temporary consumer root.
        key : str
            Policy key whose value is inspected.
        matrix : str or None
            Job matrix declarations, or None to omit the strategy entirely.
        value : str
            Literal or expression supplied to the selected version input.

        Notes
        -----
        Include/exclude expansion, empty/non-list matrices, numeric entries,
        unsupported expressions, and missing references remain unresolved.
        A valid matrix member cannot leak a partial observation when another
        member is invalid. Findings retain the exact field selector without
        disclosing raw declaration details or modifying the input file.
        """
        strategy = '' if matrix is None else f'strategy: {{matrix: {{{matrix}}}}}, '
        path = write_file(
            'ci.yml',
            f'jobs: {{build: {{{strategy}with: {{{key}: {value}}}}}}}',
        )
        before = path.read_bytes()
        assert workflow_observations(path, key) == (
            (),
            [f'jobs.build.with.{key}: unresolved or unsupported version declaration'],
        )
        assert path.read_bytes() == before


# !SECTION
