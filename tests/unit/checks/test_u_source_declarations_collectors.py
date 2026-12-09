"""
:mod:`tests.unit.checks.test_u_source_declarations_collectors` module.

Unit tests for :mod:`popo.checks._source_declarations`.

Notes
-----
Verify native collector conventions and intentional language differences.
"""

import ast
from collections.abc import Callable

import pytest

from popo.checks import (
    _python_declarations,
    _python_syntax,
    _swift_declarations,
    _swift_syntax,
)
from popo.checks._python_signatures import CallableSignature
from popo.checks._source_declarations import (
    CallableRequirements,
    DeclarationRecord,
    SourceFacts,
)
from tests.support.source_checks import SourceCase

# SECTION: TESTS


class TestNativeSyntaxContracts:
    """
    Cover native syntax contracts.

    Preserve comparable locations and purposeful parser-failure semantics.
    """

    def test_native_failure_and_recovery_remain_distinct(
        self,
        source_case: SourceCase,
    ) -> None:
        """
        Reject invalid Python but retain explicit unsupported Swift facts.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        """
        if source_case.domain == 'python-source':
            with pytest.raises(SyntaxError):
                source_case.parse('def broken(')
        else:
            parsed = source_case.parse('func broken(')
            assert len(parsed.declarations) == 1
            assert parsed.declarations[0].facts.parameter_names is None

    @pytest.mark.parametrize(
        'parser',
        (_python_syntax.parse, _swift_syntax.parse),
        ids=('python', 'swift'),
    )
    def test_native_parsers_reject_unencodable_text(
        self,
        parser: Callable[[str], object],
    ) -> None:
        """
        Expose the same UTF-8 encoding contract for direct parser callers.

        Parameters
        ----------
        parser : Callable[[str], object]
            Parser implementation or workflow reader mode under test.
        """
        with pytest.raises(UnicodeEncodeError):
            parser('\ud800')

    def test_unicode_declaration_locations(
        self,
        source_case: SourceCase,
    ) -> None:
        """
        Use physical declaration lines regardless of UTF-8 identifier width.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        """
        source = (
            '"""Overview 😀."""\nclass Ω:\n    pass'
            if source_case.domain == 'python-source'
            else '/// Overview 😀.\nstruct Ω {}'
        )
        parsed = source_case.parse(source)
        assert parsed.has_overview is True
        assert parsed.documentation_lines == (1,)
        assert len(parsed.declarations) == 1
        assert parsed.declarations[0].facts.line == 2
        assert parsed.declarations[0].facts.kind == (
            'class' if source_case.domain == 'python-source' else 'struct'
        )


class TestSourceCollectors:
    """
    Verify native documentation and callable observations without execution.
    """

    @pytest.mark.parametrize(
        'python_source,swift_tail,expected',
        (
            pytest.param(
                'def f() -> None: pass',
                '',
                CallableRequirements(),
                id='none',
            ),
            pytest.param(
                'def f() -> int: return 1',
                ' -> Int',
                CallableRequirements('Returns'),
                id='returns',
            ),
            pytest.param(
                'def f() -> None: raise ValueError()',
                ' rethrows -> Void',
                CallableRequirements('', True),
                id='raises',
            ),
            pytest.param(
                'def f() -> int: raise ValueError()',
                ' throws -> Int',
                CallableRequirements('Returns', True),
                id='returns-and-raises',
            ),
        ),
    )
    def test_callable_documentation_requirements(
        self,
        source_case: SourceCase,
        python_source: str,
        swift_tail: str,
        expected: CallableRequirements,
    ) -> None:
        """
        Share requirement vocabulary while retaining each analysis source.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        python_source : str
            Native declaration supplying return and exception observations.
        swift_tail : str
            Native signature suffix, preserving throws/rethrows semantics.
        expected : CallableRequirements
            Independent expected result section and exception requirement.

        Notes
        -----
        Cover absent, result-only, exception-only, and combined requirements
        without executing either language's source.
        """
        if source_case.domain == 'python-source':
            syntax = ast.parse(python_source).body[0]
            assert isinstance(syntax, ast.FunctionDef)
            requirements = _python_declarations._requirements(
                syntax,
                CallableSignature.from_node(syntax),
            )
        else:
            requirements = _swift_declarations._requirements('func', swift_tail)
        assert requirements == expected

    def test_collectors_extract_shared_facts_without_execution(
        self,
        source_case: SourceCase,
    ) -> None:
        """
        Verify collectors extract shared facts without execution.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        """
        parsed = source_case.parse(
            (
                '"""Overview."""\nraise RuntimeError("must not execute")\n'
                'def f(value: int) -> int:\n'
                ' """Return an item."""\n raise ValueError()'
            )
            if source_case.domain == 'python-source'
            else (
                '/// Overview.\nimport Foundation\n\n/// Return an item.\n'
                'func f(value: Int) throws -> Int { value }'
            ),
        )
        assert parsed.has_overview is True
        assert parsed.documentation_lines == (1, 4)
        assert len(parsed.declarations) == 1
        facts = parsed.declarations[0].facts
        assert facts.parameter_names == ('value',)
        assert facts.result_section == 'Returns'
        assert facts.exception_required
        assert facts.documentation.strip() == 'Return an item.'

    def test_collectors_keep_nominal_and_callable_facts(
        self,
        source_case: SourceCase,
    ) -> None:
        """
        Retain documentation, locations and language-specific observations.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        """
        parsed: SourceFacts[DeclarationRecord]
        if source_case.domain == 'python-source':
            parsed = _python_declarations.parse(
                '"""Overview."""\n'
                'class Container:\n'
                '    """Container documentation."""\n'
                '    def method(\n'
                '        self,\n'
                '        value: int,\n'
                '    ) -> int:\n'
                '        """Callable documentation."""\n'
                '        return value\n',
            )
            assert parsed.declarations[0].instance_methods == ('method',)
            assert not parsed.declarations[1].annotated
            assert parsed.documentation_lines == (1, 3, 8)
            expected_locations = (2, 4)
        else:
            parsed = _swift_declarations.parse(
                '/// Overview.\nimport Foundation\n\n'
                '/// Container documentation.\n@MainActor\nstruct Container {\n\n'
                '    /// Callable documentation.\n'
                '    @MainActor\n'
                '    func method(\n'
                '        value: Int\n'
                '    ) -> Int { value }\n}\n',
            )
            assert parsed.declarations[0].documentation_start == 4
            assert parsed.declarations[1].documentation_start == 8
            assert all(item.separated for item in parsed.declarations)
            assert parsed.documentation_lines == (1, 4, 8)
            expected_locations = (6, 10)
        assert parsed.has_overview
        nominal, callable_ = (item.facts for item in parsed.declarations)
        assert (nominal.line, callable_.line) == expected_locations
        assert nominal.documentation.strip() == 'Container documentation.'
        assert nominal.parameter_names == ()
        assert callable_.documentation.strip() == 'Callable documentation.'
        assert callable_.parameter_names == ('value',)
        assert callable_.parameter_lines is True
        assert callable_.result_section == 'Returns'
        assert not callable_.exception_required

    @pytest.mark.parametrize(
        'python_text,swift_text,python_overview,swift_overview',
        (
            pytest.param('', '', False, False, id='empty'),
            pytest.param(
                '"""Overview."""\nvalue = 1',
                '/// Overview.\nlet value = 1',
                True,
                True,
                id='leading',
            ),
            pytest.param(
                'value = 1\n"""Late documentation."""',
                'let value = 1\n/// Late documentation.',
                False,
                False,
                id='after-code',
            ),
            pytest.param(
                'value = """Literal text."""',
                'let value = "/// Literal text."',
                False,
                False,
                id='literal-decoy',
            ),
            pytest.param(
                'class C:\n    """Declaration documentation."""',
                '/// Declaration documentation.\nstruct C {}',
                False,
                True,
                id='declaration-documentation',
            ),
        ),
    )
    def test_file_overview_conventions(
        self,
        source_case: SourceCase,
        python_text: str,
        swift_text: str,
        python_overview: bool,
        swift_overview: bool,
    ) -> None:
        """
        Preserve each language's leading file-documentation convention.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        python_text : str
            Python source supplied to the native parser or checker.
        swift_text : str
            Swift source supplied to the native parser or checker.
        python_overview : bool
            Whether Python module documentation is present.
        swift_overview : bool
            Whether Swift file overview documentation is present.
        """
        source, expected = (
            (python_text, python_overview)
            if source_case.domain == 'python-source'
            else (swift_text, swift_overview)
        )
        assert source_case.parse(source).has_overview is expected

    def test_nested_callable_discovery_remains_language_specific(
        self,
        source_case: SourceCase,
    ) -> None:
        """
        Keep AST nesting and lexical callable-body exclusion distinct.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        """
        parsed: SourceFacts[DeclarationRecord]
        if source_case.domain == 'python-source':
            parsed = _python_declarations.parse(
                'def outer() -> None:\n'
                '    def inner(value: int, *args: int, option: int, **kwargs: int):\n'
                '        yield value\n'
                '        raise ValueError()\n',
            )
            assert len(parsed.declarations) == 2
            inner = parsed.declarations[1].facts
            assert inner.parameter_names == ('value', 'option', 'args', 'kwargs')
            assert inner.result_section == 'Yields'
            assert inner.exception_required
        else:
            parsed = _swift_declarations.parse(
                'func outer() {\n'
                '    func inner(value: Int) throws -> Int { value }\n}\n',
            )
            assert len(parsed.declarations) == 1
        outer = parsed.declarations[0].facts
        assert outer.parameter_names == ()
        assert outer.result_section == ''
        assert not outer.exception_required

    @pytest.mark.parametrize('multiline', (False, True))
    def test_signature_observation_names_and_layout(
        self,
        source_case: SourceCase,
        multiline: bool,
    ) -> None:
        """
        Keep signature record roles aligned across native and lexical input.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        multiline : bool
            Whether the scenario uses multiline source syntax.
        """
        signature: CallableSignature | _swift_declarations._Signature
        if source_case.domain == 'python-source':
            parameters = '\n    value: int,\n' if multiline else 'value: int'
            source = f'def f({parameters}) -> int: return value'
            syntax = ast.parse(source).body[0]
            assert isinstance(syntax, ast.FunctionDef)
            signature = CallableSignature.from_node(syntax)
            assert signature.annotated
            assert signature.returns
        else:
            parameters = '\n    value: Int\n' if multiline else 'value: Int'
            source = f'func f({parameters}) -> Int {{ value }}'
            code, _ = _swift_declarations.lexical_view(source)
            signature = _swift_declarations._signature(code, len('func'))
            assert signature.tail.strip() == '-> Int'
            assert code[signature.end] == '{'
        assert signature.parameter_names == ('value',)
        assert signature.parameter_lines is multiline

    @pytest.mark.parametrize('kind', ('nominal', 'callable'))
    def test_single_declaration_conversion(
        self,
        source_case: SourceCase,
        kind: str,
    ) -> None:
        """
        Convert a single nominal or callable independently of aggregation.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        kind : str
            Native syntax kind or policy variant under test.
        """
        declaration: DeclarationRecord
        if source_case.domain == 'python-source':
            source = (
                'class C:\n    """Details."""\n'
                if kind == 'nominal'
                else 'def f(value: int) -> int:\n    """Details."""\n    return value\n'
            )
            syntax = ast.parse(source).body[0]
            assert isinstance(syntax, (ast.ClassDef, ast.FunctionDef))
            declaration = _python_declarations._declaration(syntax)
            assert declaration.annotated
        else:
            source = '/// Details.\n' + (
                'struct C {}'
                if kind == 'nominal'
                else 'func f(value: Int) -> Int { value }'
            )
            code, documentation = _swift_declarations.lexical_view(source)
            swift_syntax = next(_swift_declarations._declaration_syntax(code))
            declaration = _swift_declarations._declaration(
                swift_syntax,
                source.splitlines(),
                documentation,
            )
            assert declaration.documentation_start == 1
            assert declaration.separated
        facts = declaration.facts
        assert facts.documentation.strip() == 'Details.'
        assert facts.parameter_names == (() if kind == 'nominal' else ('value',))
        assert facts.result_section == ('' if kind == 'nominal' else 'Returns')
        assert not facts.exception_required


# !SECTION
