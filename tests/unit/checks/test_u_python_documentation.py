"""
:mod:`tests.unit.checks.test_u_python_documentation` module.

Unit tests for :mod:`popo.checks._python_documentation`.

Notes
-----
Verify NumPy result sections and original markup offsets.
"""

import pytest

from popo.checks import _python_documentation
from popo.checks._source_declarations import ResultSection
from popo.checks._source_documentation import CallableDocumentation

# SECTION: TESTS


class TestNumPyDocumentation:
    """Retain the distinction between value returns and generator yields."""

    @pytest.mark.parametrize('section', ('Returns', 'Yields'))
    @pytest.mark.parametrize('required', ('', 'Returns', 'Yields'))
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
            Result heading present in the input markup.
        required : ResultSection
            Requested result section, or empty to leave results unrequested.
        """
        doc = f'{section}\n-------\nint\n    Result.\n'
        evidence = _python_documentation._documentation(doc, required)
        assert evidence.result_documented is (section == required)
        assert evidence == CallableDocumentation(result_documented=section == required)

    @pytest.mark.parametrize('section', ('Returns', 'Yields'))
    @pytest.mark.parametrize(
        'doc,expected',
        (
            ('Returns\n-------\nint\n    Result.', 'int\n    Result.'),
            (
                'Overview.\n\nReturns\n-------\n\nint\n    Result.\n\n'
                'Notes\n-----\nPrivate notes.',
                'int\n    Result.',
            ),
            ('Returns\n-------\n\nNotes\n-----\nPrivate notes.', ''),
            ('Returns\n-------\nFirst.\nReturns\n-------\nSecond.', 'First.'),
        ),
    )
    def test_section_boundaries_use_original_offsets(
        self,
        doc: str,
        expected: str,
        section: ResultSection,
    ) -> None:
        """
        Stop at any underlined heading and preserve first-section content.

        Share canonical fixtures across Returns and Yields without changing
        their content or indentation; both use offsets in the original markup.

        Parameters
        ----------
        doc : str
            Canonical Returns fixture translated to the selected heading.
        expected : str
            Exact first-section content, including retained indentation.
        section : ResultSection
            Native result section whose boundaries must be inspected.
        """
        source = doc.replace('Returns\n-------', f'{section}\n-------')
        assert _python_documentation._section(source, section) == expected


# !SECTION
