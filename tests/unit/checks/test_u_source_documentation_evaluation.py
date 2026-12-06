"""
:mod:`tests.unit.checks.test_u_source_documentation_evaluation` module.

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

    @pytest.mark.parametrize('language', ('python', 'swift'))
    def test_disabled_rules_do_not_require_sections(
        self,
        tmp_path: Path,
        language: str,
    ) -> None:
        """
        Leave absent callable markup valid when all relevant rules are off.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        language : str
            Native source language selected by the scenario.
        """
        domain = f'{language}-source'
        settings = dict(DOMAINS[domain]) | {
            'file-overviews': False,
            'declaration-docs': False,
        }
        config = SourceCheckConfig(tmp_path, domain, ('*',), (), settings)
        parser = _python_declarations if language == 'python' else _swift_declarations
        interpreter = (
            _python_documentation if language == 'python' else _swift_documentation
        )
        source = (
            'def f(value: int) -> int:\n    raise ValueError()'
            if language == 'python'
            else 'func f(value: Int) throws -> Int { throw Failure() }'
        )
        assert (
            interpreter.documentation_findings(
                parser.parse(source),
                config,
                'source',
            )
            == []
        )

    @pytest.mark.parametrize(
        'kind,names,enabled',
        [('class', (), True), ('function', None, True), ('function', (), False)],
    )
    def test_inapplicable_contracts_skip_markup(
        self,
        tmp_path: Path,
        kind: str,
        names: tuple[str, ...] | None,
        enabled: bool,
    ) -> None:
        """
        Avoid evidence readers when no callable contract can be checked.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        kind : str
            Native syntax kind or policy variant under test.
        names : tuple[str, ...] | None
            Names checked against the selected matching rule.
        enabled : bool
            Whether the optional rule is enabled.
        """
        interpret = Mock(side_effect=AssertionError('unexpected markup read'))
        config = SourceCheckConfig(
            tmp_path,
            'python-source',
            (),
            (),
            dict(DOMAINS['python-source'])
            | dict.fromkeys(('parameter-docs', 'return-docs', 'raises-docs'), enabled),
        )
        assert (
            callable_findings(
                DeclarationFacts(1, kind, 'Unparsed documentation.', names),
                config,
                'sample',
                ('function',),
                interpret,
            )
            == []
        )
        interpret.assert_not_called()
        if names is None:
            assert (
                contract_findings(
                    DeclarationFacts(1, kind, '', None),
                    config,
                    'sample',
                    CallableDocumentation(),
                )
                == []
            )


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

    @pytest.mark.parametrize('language', ('python', 'swift'))
    def test_overview_precedes_declarations(
        self,
        tmp_path: Path,
        language: str,
    ) -> None:
        """
        Preserve source order and redact names and bodies in diagnostics.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        language : str
            Native source language selected by the scenario.
        """
        domain = f'{language}-source'
        config = SourceCheckConfig(
            tmp_path,
            domain,
            ('*',),
            (),
            dict(DOMAINS[domain])
            | {
                'file-overviews': True,
                'declaration-docs': True,
            },
        )
        parser = _python_declarations if language == 'python' else _swift_declarations
        interpreter = (
            _python_documentation if language == 'python' else _swift_documentation
        )
        text = (
            'class PrivateFirst: pass\nclass PrivateSecond: pass'
            if language == 'python'
            else 'struct PrivateFirst {}\nstruct PrivateSecond {}'
        )
        findings = interpreter.documentation_findings(
            parser.parse(text),
            config,
            'source',
        )
        assert findings == [
            'source: missing file overview',
            'source:1: missing declaration documentation',
            'source:2: missing declaration documentation',
        ]
        assert 'Private' not in '\n'.join(findings)


# !SECTION
