"""
:mod:`tests.unit.checks.test_u_source_documentation_presence` module.

Unit tests for :mod:`popo.checks._source_documentation`.

Notes
-----
Compare native presence switches, whitespace rules, and diagnostic order.
"""

from copy import deepcopy
from pathlib import Path

import pytest

from popo.checks import (
    _python_declarations,
    _python_documentation,
    _swift_declarations,
    _swift_documentation,
)
from popo.checks._source_declarations import DeclarationFacts
from popo.checks._source_documentation import DocumentationPresence
from popo.config.source_checks import DOMAINS, SourceCheckConfig
from tests.support.documentation import DocumentationCase

# SECTION: TESTS


class TestDeclarationDocumentation:
    """
    Cover declaration documentation.

    Preserve language-specific presence switches at the declaration boundary.
    """

    @pytest.mark.parametrize('nominal', (False, True))
    @pytest.mark.parametrize('required', (False, True))
    @pytest.mark.parametrize('documented', (False, True))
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
            Whether the policy for this declaration kind requires docs.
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
        else:
            settings['declaration-docs'] = required if nominal else not required
            settings['member-docs'] = not required if nominal else required
        config = SourceCheckConfig(tmp_path, domain, (), (), settings)
        if documentation_case.style == 'numpy':
            facts = DeclarationFacts(5, 'class' if nominal else 'function', doc, ())
            python_declaration = _python_declarations.Declaration(facts)
            presence = _python_documentation._presence(python_declaration, config)
            findings = _python_documentation._declaration_findings(
                python_declaration,
                config,
                'sample',
            )
        else:
            facts = DeclarationFacts(5, 'struct' if nominal else 'func', doc, ())
            swift_declaration = _swift_declarations.Declaration(facts, 1, True)
            presence = _swift_documentation._presence(swift_declaration, config)
            findings = _swift_documentation._declaration_findings(
                swift_declaration,
                config,
                'sample',
            )
        assert presence == DocumentationPresence(
            required=required,
            present=documented,
        )
        assert findings == (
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
        settings = DOMAINS[domain] | {
            'declaration-docs': True,
            'return-docs': True,
        }
        kind = 'function' if documentation_case.style == 'numpy' else 'func'
        facts = DeclarationFacts(7, kind, doc, (), 'Returns')
        if documentation_case.style == 'numpy':
            findings = _python_documentation._declaration_findings(
                _python_declarations.Declaration(facts),
                SourceCheckConfig(tmp_path, domain, (), (), settings),
                'source',
            )
            expected = [] if doc else ['source:7: missing declaration documentation']
        else:
            settings |= {'member-docs': True, 'declaration-spacing': True}
            findings = _swift_documentation._declaration_findings(
                _swift_declarations.Declaration(facts, 6, False),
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


class TestSwiftDocumentationSpacing:
    """Keep optional docs, whitespace, and spacing switches independent."""

    @pytest.mark.parametrize('separated', (False, True))
    @pytest.mark.parametrize('enabled', (False, True))
    @pytest.mark.parametrize(
        'doc,required,present,candidate_line',
        (
            ('', False, False, None),
            ('', True, False, None),
            ('   ', True, False, None),
            ('   ', False, False, 6),
            ('Details.', True, True, 6),
            ('Details.', False, True, 6),
            ('\t\n', True, False, None),
            ('\t\n', False, False, 6),
        ),
    )
    def test_native_spacing_observations(
        self,
        tmp_path: Path,
        doc: str,
        required: bool,
        separated: bool,
        enabled: bool,
        present: bool,
        candidate_line: int | None,
    ) -> None:
        """
        Report spacing only for eligible unseparated documentation.

        Cross both blank-line and spacing-policy states with independent
        presence expectations; preserve configuration and declaration graphs.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer root used only for configuration identity.
        doc : str
            Attached text, including empty and whitespace-only cases.
        required : bool
            Whether the member-docs policy requires documentation.
        separated : bool
            Whether a blank line precedes the attached text.
        enabled : bool
            Whether the declaration-spacing policy is enabled.
        present : bool
            Independent native presence expectation for the attached text.
        candidate_line : int or None
            Expected physical location for enabled, unseparated documentation,
            absent when presence rules make spacing inapplicable.

        Notes
        -----
        Required whitespace-only docs are missing and suppress spacing.
        Optional whitespace-only docs may still require a preceding blank
        line. Empty text never produces a spacing observation. Spaces, tabs,
        and newlines remain absent documentation under Swift's native rules.
        """
        config = SourceCheckConfig(
            tmp_path,
            'swift-source',
            (),
            (),
            DOMAINS['swift-source']
            | {'member-docs': required, 'declaration-spacing': enabled},
        )
        declaration = _swift_declarations.Declaration(
            DeclarationFacts(7, 'func', doc, ()),
            6,
            separated,
        )
        before = deepcopy((config, declaration))
        expected_line = None if separated or not enabled else candidate_line
        assert _swift_documentation._presence(declaration, config) == (
            DocumentationPresence(required, present, expected_line)
        )
        assert (config, declaration) == before


# !SECTION
