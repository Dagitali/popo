"""
:mod:`tests.unit.checks.test_u_source_documentation` module.

Unit tests for :mod:`popo.checks._source_documentation`.

Notes
-----
Compare native markup evidence and declaration documentation policies.

Keep callable requirements separate from parsed NumPy and DocC evidence.
"""

from pathlib import Path
from typing import cast
from unittest.mock import Mock

import pytest

from popo.checks._source_declarations import DeclarationFacts
from popo.checks._source_documentation import CallableDocumentation, contract_findings
from popo.config.source_checks import DOMAINS, SourceCheckConfig
from tests.support.documentation import DocumentationCase

# SECTION: TESTS


class TestCallableDocumentation:
    """Keep comparable evidence separate from declaration requirements."""

    @pytest.mark.parametrize('present', (False, True))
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
            Whether the native markup supplies all callable evidence.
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
            documentation_case.domain,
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
    def test_disabled_parameter_rules_skip_name_comparison(
        self,
        tmp_path: Path,
        parameter_docs: bool,
        return_docs: bool,
        raises_docs: bool,
        documentation_case: DocumentationCase,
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
        documentation_case : DocumentationCase
            Shared language case selecting the native policy defaults.
        """
        domain = documentation_case.domain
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
        expected = [
            f'sample:7: {message}'
            for enabled, message in (
                (parameter_docs, 'parameter documentation incomplete'),
                (return_docs, 'return documentation missing'),
                (raises_docs, 'raises documentation missing'),
            )
            if enabled
        ]
        assert contract_findings(facts, config, 'sample', documentation) == expected
        if parameter_docs:
            names.issuperset.assert_called_once_with(('value',))
        else:
            names.issuperset.assert_not_called()

    @pytest.mark.parametrize(
        'required,complete',
        (
            ((), True),
            (('value',), True),
            (('value', 'value'), True),
            (('Value',), False),
            (('value', 'missing'), False),
        ),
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
            Case-sensitive signature names that must all be documented.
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
            DOMAINS[domain] | {'parameter-docs': True},
        )
        assert contract_findings(
            DeclarationFacts(7, 'function', doc, required),
            config,
            'sample',
            evidence,
        ) == ([] if complete else ['sample:7: parameter documentation incomplete'])


# !SECTION
