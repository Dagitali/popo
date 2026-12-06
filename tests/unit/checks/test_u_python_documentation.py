"""
:mod:`tests.unit.checks.test_u_python_documentation` module.

Verify NumPy result sections and original markup offsets.
"""

import pytest

from popo.checks import (
    _python_documentation,
)
from popo.checks._source_declarations import ResultSection

# SECTION: TESTS


class TestNumPyDocumentation:
    """Retain the distinction between value returns and generator yields."""

    @pytest.mark.parametrize('section', ['Returns', 'Yields'])
    @pytest.mark.parametrize('required', ['Returns', 'Yields'])
    def test_result_section_selection(
        self,
        section: str,
        required: ResultSection,
    ) -> None:
        """
        Require the section selected by the declaration's own facts.

        Parameters
        ----------
        section : str
            Documentation section or required result kind under test.
        required : ResultSection
            Required evidence or policy setting selected by the scenario.
        """
        doc = f'{section}\n-------\nint\n    Result.\n'
        evidence = _python_documentation._documentation(doc, required)
        assert evidence.result_documented is (section == required)

    @pytest.mark.parametrize(
        'doc,expected',
        [
            ('Returns\n-------\nint\n    Result.', 'int\n    Result.'),
            (
                'Overview.\n\nReturns\n-------\n\nint\n    Result.\n\n'
                'Notes\n-----\nPrivate notes.',
                'int\n    Result.',
            ),
            ('Returns\n-------\n\nNotes\n-----\nPrivate notes.', ''),
            ('Returns\n-------\nFirst.\nReturns\n-------\nSecond.', 'First.'),
        ],
    )
    def test_section_boundaries_use_original_offsets(
        self,
        doc: str,
        expected: str,
    ) -> None:
        """
        Stop at any underlined heading and preserve first-section content.

        Parameters
        ----------
        doc : str
            Documentation text supplied to the native interpreter.
        expected : str
            Expected result for the selected parameterized scenario.
        """
        assert _python_documentation._section(doc, 'Returns') == expected


# !SECTION
