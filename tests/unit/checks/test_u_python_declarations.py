"""
:mod:`tests.unit.checks.test_u_python_declarations` module.

Exercise Python source policy and language-specific findings.
"""

import ast
from pathlib import Path
from textwrap import dedent, indent
from typing import Self

import pytest

from popo.checks import _python_declarations, python_source
from popo.checks._python_signatures import CallableSignature
from popo.config.source_checks import load_source_check
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestPythonDocumentation:
    """Match NumPy sections to each callable's own AST contract."""

    def test_complete_contracts_and_nested_scope(
        self: Self,
        write_file: FileWriter,
        tmp_path: Path,
    ) -> None:
        """
        Verify complete contracts and nested scope.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        """
        write_file(
            'popo.toml',
            (
                '[python-source]\n'
                'include=["*.py"]\n'
                'parameter-docs=true\n'
                'return-docs=true\n'
                'raises-docs=true'
            ),
        )
        write_file(
            'sample.py',
            dedent('''\
            class C:
                def method(self, a, /, *args, b=None, **kwargs) -> int:
                    """Return an item.

                    Parameters
                    ----------
                    a, b : int
                        Inputs.
                    *args : int
                        Extra inputs.
                    **kwargs : int
                        Named inputs.

                    Returns
                    -------
                    int
                        Result.

                    Raises
                    ------
                    ValueError
                        Invalid input.
                    """
                    raise ValueError()

            def outer():
                def inner():
                    """
                    Yield an item.

                    Yields
                    ------
                    int
                        Item.
                    """
                    yield 1
                class Nested:
                    pass
                supplier = lambda: (yield 1)
                return None
            '''),
        )
        assert (
            python_source.validate(load_source_check(tmp_path, 'python-source')) == []
        )

    @pytest.mark.parametrize('prefix', ('', 'async '))
    @pytest.mark.parametrize(
        'body,expected',
        [
            ('def inner(value=(yield 1)): pass', 'Yields'),
            ('def inner(*, required, value=(yield 1)): pass', 'Yields'),
            ('async def inner(value=(yield 1)): pass', 'Yields'),
            ('supplier = lambda value=(yield 1): value', 'Yields'),
            ('supplier = lambda *, required, value=(yield 1): value', 'Yields'),
            ('@(yield decorator)\ndef inner(): pass', 'Yields'),
            ('@(yield decorator)\nasync def inner(): pass', 'Yields'),
            ('class Inner((yield Base)): pass', 'Yields'),
            ('class Inner(metaclass=(yield Meta)): pass', 'Yields'),
            ('class Inner(**(yield keywords)): pass', 'Yields'),
            ('@(yield decorator)\nclass Inner: pass', 'Yields'),
            ('def inner(value=lambda: (yield 1)): pass', ''),
            ('supplier = lambda: (yield 1)', ''),
            ('def inner(): yield 1; raise ValueError()', ''),
            ('async def inner(): yield 1; raise ValueError()', ''),
            ('class Inner:\n    def method(self): yield 1; raise ValueError()', ''),
            ('class Inner(lambda: (yield 1)): pass', ''),
            ('@(lambda: (yield 1))\ndef inner(): pass', ''),
            ('def inner(value=(lambda other=(yield 1): other)): pass', 'Yields'),
        ],
    )
    def test_definition_expressions_use_the_enclosing_callable_scope(
        self: Self,
        prefix: str,
        body: str,
        expected: str,
    ) -> None:
        """
        Attribute yields in definition-time expressions to their real scope.

        Parameters
        ----------
        prefix : str
            Synchronous or asynchronous outer-function prefix.
        body : str
            Nested declaration or lambda with unresolved synthetic names.
        expected : str
            Required result section for the enclosing callable alone.
        """
        source = f'{prefix}def outer():\n' + indent(body, '    ') + '\n'
        syntax = ast.parse(source).body[0]
        assert isinstance(syntax, (ast.FunctionDef, ast.AsyncFunctionDef))
        before = ast.dump(syntax, include_attributes=True)
        facts = _python_declarations._declaration(  # pylint: disable=protected-access
            syntax,
        ).facts
        assert facts.result_section == expected
        assert not facts.exception_required
        assert ast.dump(syntax, include_attributes=True) == before

    @pytest.mark.parametrize('section', ('Returns', 'Yields'))
    def test_definition_time_yields_require_generator_documentation(
        self: Self,
        tmp_path: Path,
        write_file: FileWriter,
        section: str,
    ) -> None:
        """
        Require Yields rather than Returns for a nested default's outer yield.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer root containing the source and explicit policy.
        write_file : FileWriter
            Writer creating isolated consumer inputs.
        section : str
            NumPy result section documented on the enclosing generator.
        """
        write_file(
            'popo.toml',
            '[python-source]\ninclude=["sample.py"]\nreturn-docs=true',
        )
        write_file(
            'sample.py',
            'def outer():\n'
            f'    """Overview.\n\n    {section}\n    -------\n'
            '    int\n        Item.\n    """\n'
            '    def inner(value=(yield must_not_execute())): pass\n',
        )
        before = snapshot_files(tmp_path)
        assert python_source.validate(load_source_check(tmp_path, 'python-source')) == (
            [] if section == 'Yields' else ['sample.py:1: return documentation missing']
        )
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'source,option,expected',
        [
            pytest.param(source, option, diagnostic, id=f'{source}-{option}-{label}')
            for source, option, label, diagnostic in (
                (
                    'class C: pass',
                    'declaration-docs',
                    'missing declaration',
                    'sample.py:1: missing declaration documentation',
                ),
                (
                    'def f(value): pass',
                    'parameter-docs',
                    'parameter documentation',
                    'sample.py:1: parameter documentation incomplete',
                ),
                (
                    'def f() -> int: return 1',
                    'return-docs',
                    'return documentation',
                    'sample.py:1: return documentation missing',
                ),
                (
                    'def f(): yield 1',
                    'return-docs',
                    'return documentation',
                    'sample.py:1: return documentation missing',
                ),
                (
                    'def f(): raise ValueError()',
                    'raises-docs',
                    'raises documentation',
                    'sample.py:1: raises documentation missing',
                ),
                (
                    'def f():\n try: pass\n except Exception: raise',
                    'raises-docs',
                    'raises documentation',
                    'sample.py:1: raises documentation missing',
                ),
            )
        ],
    )
    def test_missing_contracts(
        self: Self,
        write_file: FileWriter,
        tmp_path: Path,
        source: str,
        option: str,
        expected: str,
    ) -> None:
        """
        Verify missing contracts.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        source : str
            Decoded input text to inspect without executing it.
        option : str
            Configuration option selected for the scenario.
        expected : str
            Expected result for the selected parameterized scenario.
        """
        write_file('popo.toml', f'[python-source]\ninclude=["*.py"]\n{option}=true')
        write_file('sample.py', source)
        before = snapshot_files(tmp_path)
        findings = python_source.validate(load_source_check(tmp_path, 'python-source'))
        assert findings == [expected]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'annotation',
        ['None', 'NoReturn', 'Never', 'typing.NoReturn', 'typing.Never'],
    )
    @pytest.mark.parametrize('quoted', [False, True])
    @pytest.mark.parametrize('body', ['pass', 'return 1'])
    def test_nonvalue_return_annotations(
        self: Self,
        write_file: FileWriter,
        tmp_path: Path,
        annotation: str,
        quoted: bool,
        body: str,
    ) -> None:
        """
        Treat forward references equally while retaining explicit returns.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        annotation : str
            Return annotation used in the documentation scenario.
        quoted : bool
            Whether the annotation or workflow value is quoted.
        body : str
            Source or workflow body inserted into the scenario input.
        """
        write_file(
            'popo.toml',
            '[python-source]\ninclude=["*.py"]\nreturn-docs=true',
        )
        result_type = repr(annotation) if quoted else annotation
        write_file('sample.py', f'def f() -> {result_type}: {body}')
        findings = python_source.validate(load_source_check(tmp_path, 'python-source'))
        assert findings == (
            ['sample.py:1: return documentation missing'] if body == 'return 1' else []
        )

    @pytest.mark.parametrize('prefix', ('', 'async '))
    @pytest.mark.parametrize(
        'body,result_section,raises',
        [
            ('return 1', 'Returns', False),
            ('yield 1', 'Yields', False),
            ('raise ValueError()', '', True),
            ('return 1; yield 1; raise ValueError()', 'Yields', True),
            ('raise ValueError(); yield 1; return 1', 'Yields', True),
            ('yield 1; return None', 'Yields', False),
            ('return None; raise ValueError()', '', True),
            ('def nested(): yield 1; raise ValueError()', '', False),
        ],
    )
    def test_signature_facts_exclude_body_requirements(
        self: Self,
        prefix: str,
        body: str,
        result_section: str,
        raises: bool,
    ) -> None:
        """
        Keep native signature annotations separate from explicit body facts.

        Parameters
        ----------
        prefix : str
            Prefix inserted into the source or configuration input.
        body : str
            Source or workflow body inserted into the scenario input.
        result_section : str
            Native result-documentation section used by the scenario.
        raises : bool
            Whether the callable contains explicit exception evidence.
        """
        source = f'{prefix}def f(value: int) -> None:\n    {body}\n'
        syntax = ast.parse(source).body[0]
        assert isinstance(syntax, (ast.FunctionDef, ast.AsyncFunctionDef))
        signature = CallableSignature.from_node(syntax)
        assert signature.parameter_names == ('value',)
        assert signature.annotated
        assert not signature.returns
        facts = _python_declarations._declaration(syntax).facts
        assert facts.result_section == result_section
        assert facts.exception_required is raises


# !SECTION
