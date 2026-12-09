"""
:mod:`tests.unit.checks.test_u_source_documentation_evaluation` module.

Unit tests for :mod:`popo.checks._source_documentation`.

Notes
-----
Verify shared documentation evaluation, reader contracts, and ordering.
"""

from pathlib import Path
from unittest.mock import Mock

import pytest

from popo.checks import (
    _python_declarations,
    _python_documentation,
    _swift_declarations,
    _swift_documentation,
)
from popo.checks._source_declarations import DeclarationFacts, ResultSection
from popo.checks._source_documentation import (
    CallableDocumentation,
    DocumentationDialect,
    callable_findings,
    contract_findings,
)
from popo.config.source_checks import DOMAINS, SourceCheckConfig
from tests.support.documentation import DocumentationCase

# SECTION: TESTS


class TestDisabledCallableContracts:
    """Keep shared dispatch independent of a consumer's selected rules."""

    @pytest.mark.parametrize(
        'kind,names,enabled',
        (('class', (), True), ('function', None, True), ('function', (), False)),
    )
    def test_inapplicable_contracts_skip_markup(
        self,
        documentation_case: DocumentationCase,
        tmp_path: Path,
        kind: str,
        names: tuple[str, ...] | None,
        enabled: bool,
    ) -> None:
        """
        Avoid evidence readers when no callable contract can be checked.

        Keep skip guards independent of Python or Swift policy defaults.

        Parameters
        ----------
        documentation_case : DocumentationCase
            Native policy domain whose defaults supply remaining settings.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        kind : str
            Shared nominal or callable declaration kind.
        names : tuple[str, ...] | None
            Signature names, or None for an unsupported signature.
        enabled : bool
            Enable parameter, result and exception rules together.
        """
        interpret = Mock(side_effect=AssertionError('unexpected markup read'))
        domain = documentation_case.domain
        config = SourceCheckConfig(
            tmp_path,
            domain,
            (),
            (),
            DOMAINS[domain]
            | dict.fromkeys(('parameter-docs', 'return-docs', 'raises-docs'), enabled),
        )
        findings = callable_findings(
            DeclarationFacts(1, kind, 'Unparsed documentation.', names),
            config,
            'sample',
            ('function',),
            interpret,
        )
        assert findings == []
        interpret.assert_not_called()
        if names is None:
            findings = contract_findings(
                DeclarationFacts(1, kind, '', None),
                config,
                'sample',
                CallableDocumentation(),
            )
            assert findings == []


class TestDocumentationDialectMapping:
    """Map shared result requirements through each native markup dialect."""

    @pytest.mark.parametrize('required', ('', 'Returns', 'Yields'))
    def test_result_section_mapping_preserves_native_semantics(
        self,
        documentation_case: DocumentationCase,
        required: ResultSection,
    ) -> None:
        """
        Keep NumPy result selection and DocC's fixed Returns field distinct.

        Parameters
        ----------
        documentation_case : DocumentationCase
            Native documentation reader and language-specific markup.
        required : ResultSection
            Required evidence or policy setting selected by the scenario.
        """
        doc = (
            'Yields\n------\nint\n    Values.\n'
            if documentation_case.style == 'numpy'
            else '- Returns: A value.'
        )
        evidence = documentation_case.interpret(doc, required)
        assert evidence.parameter_names == frozenset()
        assert not evidence.exception_documented
        assert evidence.result_documented == (
            required == 'Yields'
            if documentation_case.style == 'numpy'
            else bool(required)
        )


class TestDocumentationReaderContract:
    """Accept native name iterables without imposing mutable collections."""

    def test_single_pass_names_retain_case_and_are_frozen(
        self,
    ) -> None:
        """Consume one-shot evidence once and skip unrequested result reads."""
        names = iter(('value', 'value', 'Value'))
        read_names = Mock(return_value=names)
        read_section = Mock(return_value='')
        dialect = DocumentationDialect(read_names, read_section, 'Throws')
        assert dialect.interpret('Native text.', '') == CallableDocumentation(
            frozenset({'value', 'Value'}),
        )
        read_names.assert_called_once_with('Native text.')
        read_section.assert_called_once_with('Native text.', 'Throws')
        assert list(names) == []


class TestDocumentationRunner:
    """Keep overview diagnostics before declarations across both languages."""

    @pytest.mark.parametrize('enabled', (False, True), ids=('disabled', 'enabled'))
    @pytest.mark.parametrize(
        'language,source,lines',
        (
            pytest.param(
                'python',
                'def f(value: int) -> int:\n    raise ValueError()',
                (1,),
                id='python-callable',
            ),
            pytest.param(
                'swift',
                'func f(value: Int) throws -> Int { throw Failure() }',
                (),
                id='swift-callable',
            ),
            pytest.param(
                'python',
                'class PrivateFirst: pass\nclass PrivateSecond: pass',
                (1, 2),
                id='python-nominals',
            ),
            pytest.param(
                'swift',
                'struct PrivateFirst {}\nstruct PrivateSecond {}',
                (1, 2),
                id='swift-nominals',
            ),
        ),
    )
    def test_overview_precedes_declarations(
        self,
        tmp_path: Path,
        language: str,
        source: str,
        lines: tuple[int, ...],
        enabled: bool,
    ) -> None:
        """
        Preserve source order and redact names and bodies in diagnostics.

        Leave absent callable markup valid when all relevant rules are off.
        Enabled overview findings precede declaration findings. Swift's member
        documentation switch stays independent of the nominal-type switch.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        language : str
            Native source language selected by the scenario.
        source : str
            Exact undocumented callable or ordered nominal declarations.
        lines : tuple[int, ...]
            Independent declaration locations affected by the enabled policy.
            Swift functions remain exempt while member-docs is disabled.
        enabled : bool
            Enable overview and nominal declaration policies; callable contract
            rules retain their disabled defaults.
        """
        domain = f'{language}-source'
        config = SourceCheckConfig(
            tmp_path,
            domain,
            ('*',),
            (),
            DOMAINS[domain] | {'file-overviews': enabled, 'declaration-docs': enabled},
        )
        parser = _python_declarations if language == 'python' else _swift_declarations
        interpreter = (
            _python_documentation if language == 'python' else _swift_documentation
        )
        findings = interpreter.documentation_findings(
            parser.parse(source),
            config,
            'source',
        )
        assert findings == (
            [
                'source: missing file overview',
                *(
                    f'source:{line}: missing declaration documentation'
                    for line in lines
                ),
            ]
            if enabled
            else []
        )
        assert 'Private' not in '\n'.join(findings)


# !SECTION
