"""
:mod:`tests.unit.checks.test_u_source_documentation_markup` module.

Compare native NumPy and DocC evidence and intentional markup differences.
"""

from popo.checks._source_documentation import CallableDocumentation
from tests.support.documentation import DocumentationCase

# SECTION: TESTS


class TestDocumentationMarkup:
    """Interpret native syntax independently of callable requirements."""

    def test_empty_sections_have_no_evidence(
        self,
        documentation_case: DocumentationCase,
    ) -> None:
        """
        Require field content independently of heading or label presence.

        Parameters
        ----------
        documentation_case : DocumentationCase
            Native documentation reader and language-specific markup.
        """
        doc = {
            'numpy': 'Parameters\n----------\n\nReturns\n-------\n\nRaises\n------\n',
            'docc': '- Parameters:\n- Returns:\n- Throws:\n',
        }[documentation_case.style]
        assert documentation_case.interpret(doc, 'Returns') == CallableDocumentation()

    def test_grouped_parameter_notation(
        self,
        documentation_case: DocumentationCase,
    ) -> None:
        """
        Normalize grouped NumPy names and nested DocC entries equivalently.

        Parameters
        ----------
        documentation_case : DocumentationCase
            Native documentation reader and language-specific markup.
        """
        doc = {
            'numpy': 'Parameters\n----------\nvalue, options : int\n    Inputs.\n',
            'docc': '- Parameters:\n  - value: Input.\n  - options: Options.\n',
        }[documentation_case.style]
        assert documentation_case.interpret(doc, '') == CallableDocumentation(
            frozenset({'value', 'options'}),
        )

    def test_parameter_name_case_is_preserved(
        self,
        documentation_case: DocumentationCase,
    ) -> None:
        """
        Keep parameter spelling separate from markup-label case rules.

        Parameters
        ----------
        documentation_case : DocumentationCase
            Native documentation reader and language-specific markup.
        """
        doc = {
            'numpy': 'Parameters\n----------\nValue : int\n    Input.\n',
            'docc': '- Parameter Value: Input.\n',
        }[documentation_case.style]
        assert documentation_case.interpret(doc, '').parameter_names == frozenset(
            {'Value'},
        )

    def test_section_label_case_remains_language_specific(
        self,
        documentation_case: DocumentationCase,
    ) -> None:
        """
        Preserve case-sensitive NumPy headings and case-insensitive DocC.

        Parameters
        ----------
        documentation_case : DocumentationCase
            Native documentation reader and language-specific markup.
        """
        doc = {
            'numpy': 'returns\n-------\nint\n    Result.\n',
            'docc': '- rEtUrNs: Result.\n',
        }[documentation_case.style]
        assert documentation_case.interpret(doc, 'Returns').result_documented is (
            documentation_case.style == 'docc'
        )

    def test_variadic_and_singular_parameter_notation(
        self,
        documentation_case: DocumentationCase,
    ) -> None:
        """
        Preserve NumPy stars and DocC singular/backticked name support.

        Parameters
        ----------
        documentation_case : DocumentationCase
            Native documentation reader and language-specific markup.
        """
        doc = {
            'numpy': 'Parameters\n----------\n*args : int\n    Inputs.\n'
            '**kwargs : int\n    Named inputs.\n',
            'docc': '- Parameter `args`: Inputs.\n- Parameter kwargs: Named inputs.',
        }[documentation_case.style]
        assert documentation_case.interpret(doc, '') == CallableDocumentation(
            frozenset({'args', 'kwargs'}),
        )


# !SECTION
