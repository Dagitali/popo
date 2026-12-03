"""
:mod:`tests.unit.checks.test_u_documentation_parity` module.

Compare native markup evidence and declaration documentation policies.
"""

from pathlib import Path
from typing import cast
from unittest.mock import Mock

import pytest

from popo.checks import (
    _python_declarations,
    _python_documentation,
    _swift_declarations,
    _swift_documentation,
)
from popo.checks._source_declarations import DeclarationFacts
from popo.checks._source_documentation import (
    CallableDocumentation,
    DocumentationPresence,
    contract_findings,
)
from popo.config.source_checks import DOMAINS, SourceCheckConfig
from tests.support.documentation import DocumentationCase

# SECTION: TESTS


class TestCallableDocumentation:
    """Keep comparable evidence separate from declaration requirements."""

    @pytest.mark.parametrize('present', [False, True])
    def test_contract_diagnostics(
        self,
        documentation_case: DocumentationCase,
        tmp_path: Path,
        present: bool,
    ) -> None:
        """
        Compare parsed evidence with the same explicit callable contract.

        Parameters
        ----------
        documentation_case : DocumentationCase
            Native documentation reader and language-specific markup.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        present : bool
            Whether the selected input or evidence field exists.
        """
        doc = {
            'numpy': 'Parameters\n----------\nvalue : int\n    Input.\n\n'
            'Returns\n-------\nint\n    Result.\n\n'
            'Raises\n------\nValueError\n    Invalid input.\n',
            'docc': '- Parameter value: Input.\n- Returns: Result.\n'
            '- Throws: Invalid input.\n',
        }[documentation_case.style]
        facts = DeclarationFacts(7, 'function', '', ('value',), 'Returns', True)
        config = SourceCheckConfig(
            tmp_path,
            'python-source' if documentation_case.style == 'numpy' else 'swift-source',
            (),
            (),
            {'parameter-docs': True, 'return-docs': True, 'raises-docs': True},
        )
        findings = contract_findings(
            facts,
            config,
            'sample',
            documentation_case.interpret(doc if present else '', 'Returns'),
        )
        assert findings == (
            []
            if present
            else [
                'sample:7: parameter documentation incomplete',
                'sample:7: return documentation missing',
                'sample:7: raises documentation missing',
            ]
        )

    @pytest.mark.parametrize('parameter_docs', (False, True))
    @pytest.mark.parametrize('return_docs', (False, True))
    @pytest.mark.parametrize('raises_docs', (False, True))
    @pytest.mark.parametrize('language', ('python', 'swift'))
    def test_disabled_parameter_rules_skip_name_comparison(
        self,
        tmp_path: Path,
        parameter_docs: bool,
        return_docs: bool,
        raises_docs: bool,
        language: str,
    ) -> None:
        """
        Compare parameter names only when their rule is enabled.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer root used only for configuration identity.
        parameter_docs : bool
            Whether parameter coverage must be evaluated.
        return_docs : bool
            Whether missing result evidence must produce a finding.
        raises_docs : bool
            Whether missing exception evidence must produce a finding.
        language : str
            Native source policy whose defaults supply the remaining settings.
        """
        domain = f'{language}-source'
        config = SourceCheckConfig(
            tmp_path,
            domain,
            (),
            (),
            DOMAINS[domain]
            | {
                'parameter-docs': parameter_docs,
                'return-docs': return_docs,
                'raises-docs': raises_docs,
            },
        )
        names = Mock(spec=frozenset)
        names.issuperset.return_value = False
        documentation = CallableDocumentation(
            parameter_names=cast(frozenset[str], names),
        )
        facts = DeclarationFacts(7, 'function', '', ('value',), 'Returns', True)
        expected = []
        if parameter_docs:
            expected.append('sample:7: parameter documentation incomplete')
        if return_docs:
            expected.append('sample:7: return documentation missing')
        if raises_docs:
            expected.append('sample:7: raises documentation missing')
        assert contract_findings(facts, config, 'sample', documentation) == expected
        if parameter_docs:
            names.issuperset.assert_called_once_with(('value',))
        else:
            names.issuperset.assert_not_called()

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

    @pytest.mark.parametrize(
        'required,complete',
        [
            ((), True),
            (('value',), True),
            (('value', 'value'), True),
            (('Value',), False),
            (('value', 'missing'), False),
        ],
    )
    def test_parameter_name_coverage(
        self,
        documentation_case: DocumentationCase,
        tmp_path: Path,
        required: tuple[str, ...],
        complete: bool,
    ) -> None:
        """
        Ignore repeated/extra names while requiring exact-case coverage.

        Parameters
        ----------
        documentation_case : DocumentationCase
            Native documentation reader and language-specific markup.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        required : tuple[str, ...]
            Required evidence or policy setting selected by the scenario.
        complete : bool
            Whether the scenario supplies complete evidence.
        """
        doc = {
            'numpy': 'Parameters\n----------\nvalue, value, extra : int\n    Inputs.\n',
            'docc': '- Parameter value: Input.\n- Parameters:\n'
            '  - value: Repeated input.\n  - extra: Extra input.\n',
        }[documentation_case.style]
        evidence = documentation_case.interpret(doc, '')
        assert evidence.parameter_names == frozenset({'value', 'extra'})
        domain = documentation_case.domain
        config = SourceCheckConfig(
            tmp_path,
            domain,
            (),
            (),
            dict(DOMAINS[domain]) | {'parameter-docs': True},
        )
        assert contract_findings(
            DeclarationFacts(7, 'function', doc, required),
            config,
            'sample',
            evidence,
        ) == ([] if complete else ['sample:7: parameter documentation incomplete'])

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


class TestDeclarationDocumentation:
    """
    Cover declaration documentation.

    Preserve language-specific presence switches at the declaration boundary.
    """

    @pytest.mark.parametrize('nominal', [False, True])
    @pytest.mark.parametrize('required', [False, True])
    @pytest.mark.parametrize('documented', [False, True])
    def test_presence_policy_uses_the_correct_switch(
        self,
        documentation_case: DocumentationCase,
        tmp_path: Path,
        nominal: bool,
        required: bool,
        documented: bool,
    ) -> None:
        """
        Keep nominal/member policies independent with exact diagnostics.

        Parameters
        ----------
        documentation_case : DocumentationCase
            Native documentation reader and language-specific markup.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        nominal : bool
            Whether the declaration represents a nominal type.
        required : bool
            Required evidence or policy setting selected by the scenario.
        documented : bool
            Whether the scenario supplies declaration documentation.
        """
        domain = documentation_case.domain
        settings = {
            key: False if type(value) is bool else value
            for key, value in DOMAINS[domain].items()
        }
        doc = 'Details.' if documented else ''
        if documentation_case.style == 'numpy':
            settings['declaration-docs'] = required
            facts = DeclarationFacts(5, 'class' if nominal else 'function', doc, ())
            declaration = _python_declarations.Declaration(facts)
            presence = _python_documentation._presence
            check = _python_documentation._declaration_findings
        else:
            settings['declaration-docs'] = required if nominal else not required
            settings['member-docs'] = not required if nominal else required
            facts = DeclarationFacts(5, 'struct' if nominal else 'func', doc, ())
            declaration = _swift_declarations.Declaration(facts, 1, True)
            presence = _swift_documentation._presence
            check = _swift_documentation._declaration_findings
        config = SourceCheckConfig(tmp_path, domain, (), (), settings)
        assert presence(declaration, config) == DocumentationPresence(
            required=required,
            present=documented,
        )
        assert check(declaration, config, 'sample') == (
            ['sample:5: missing declaration documentation']
            if required and not documented
            else []
        )


class TestDeclarationDocumentationOrder:
    """Share reporting order while preserving native whitespace and spacing."""

    @pytest.mark.parametrize('doc', ('', '   ', 'PRIVATE overview.'))
    def test_presence_spacing_and_contract_precedence(
        self,
        documentation_case: DocumentationCase,
        tmp_path: Path,
        doc: str,
    ) -> None:
        """
        Retain missing/spacing precedence and still check callable contracts.

        Parameters
        ----------
        documentation_case : DocumentationCase
            Native documentation reader and language-specific markup.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        doc : str
            Documentation text supplied to the native interpreter.
        """
        domain = documentation_case.domain
        settings = dict(DOMAINS[domain]) | {
            'declaration-docs': True,
            'return-docs': True,
        }
        kind = 'function' if documentation_case.style == 'numpy' else 'func'
        facts = DeclarationFacts(7, kind, doc, (), 'Returns')
        if documentation_case.style == 'numpy':
            declaration = _python_declarations.Declaration(facts)
            findings = _python_documentation._declaration_findings(
                declaration,
                SourceCheckConfig(tmp_path, domain, (), (), settings),
                'source',
            )
            expected = [] if doc else ['source:7: missing declaration documentation']
        else:
            settings |= {'member-docs': True, 'declaration-spacing': True}
            declaration = _swift_declarations.Declaration(facts, 6, False)
            findings = _swift_documentation._declaration_findings(
                declaration,
                SourceCheckConfig(tmp_path, domain, (), (), settings),
                'source',
            )
            expected = [
                'source:7: missing declaration documentation'
                if not doc.strip()
                else 'source:6: missing blank line before documentation',
            ]
        assert findings == [*expected, 'source:7: return documentation missing']
        assert 'PRIVATE' not in '\n'.join(findings)


# !SECTION
