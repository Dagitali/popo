"""
:mod:`tests.unit.checks.test_u_python_source` module.

Exercise Python source policy and language-specific findings.
"""

import ast
from collections.abc import Callable
from pathlib import Path
from typing import Self

import pytest

from popo.checks import _python_declarations, python_source
from popo.checks._python_signatures import CallableSignature
from popo.config.source_checks import load_source_check
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestPythonSource:
    """Use fresh synthetic policies; never inspect host financial inputs."""

    def test_annotated_multiline_signatures_and_self_exception(
        self: Self,
        tmp_path: Path,
    ) -> None:
        """
        Verify annotated multiline signatures and self exception.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        """
        (tmp_path / 'popo.toml').write_text(
            '[python-source]\ninclude = ["*.py"]\nannotations = true\n'
            'parameter-lines = true\nalphabetical-methods = true',
            encoding='utf-8',
        )
        (tmp_path / 'sample.py').write_text(
            'from typing import Self\nclass C:\n'
            ' def a(self: Self) -> None: pass\n'
            ' async def b(\n  self: Self,\n  x: int = 1,\n'
            '  /,\n  *args: int,\n  y: int = 2,\n  **kwargs: int,\n'
            ' ) -> None: pass\n',
            encoding='utf-8',
        )
        assert (
            python_source.validate(load_source_check(tmp_path, 'python-source')) == []
        )

    @pytest.mark.parametrize('kind', ('missing', 'escaped', 'excluded', 'undecodable'))
    def test_inputs_fail_closed(
        self: Self,
        tmp_path: Path,
        symlink: Callable[[Path, Path], None],
        kind: str,
    ) -> None:
        """
        Verify inputs fail closed.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        symlink : Callable[[Path, Path], None]
            Platform-aware fixture creating a symbolic link or skipping
            support.
        kind : str
            Native syntax kind or policy variant under test.
        """
        (tmp_path / 'popo.toml').write_text(
            '[python-source]\ninclude = ["*.py"]\nexclude = ["ignored.py"]',
            encoding='utf-8',
        )
        if kind == 'escaped':
            outside = tmp_path.parent / 'outside.py'
            outside.write_bytes(b'\xffPRIVATE source')
            symlink(tmp_path / 'sample.py', outside)
        elif kind == 'excluded':
            (tmp_path / 'ignored.py').write_text('x = 1', encoding='utf-8')
        elif kind == 'undecodable':
            (tmp_path / 'sample.py').write_bytes(b'\xff')
        expected = {
            'missing': ['no inputs match: *.py'],
            'excluded': ['no inputs match: *.py'],
            'undecodable': ['sample.py: cannot read UTF-8 input'],
            'escaped': [
                'sample.py: input escapes selected root',
                'no inputs match: *.py',
            ],
        }
        before = snapshot_files(tmp_path)
        assert (
            python_source.validate(
                load_source_check(tmp_path, 'python-source'),
            )
            == expected[kind]
        )
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'names,ordered',
        [
            ((), True),
            (('a',), True),
            (('a', 'b'), True),
            (('b', 'a'), False),
            (('a', 'a'), True),
            (('B', 'a'), True),
            (('a', 'B'), False),
            (('_private', 'public'), True),
            (('public', '_private'), False),
            (('é', 'z'), False),
        ],
    )
    def test_instance_method_order_uses_native_name_order(
        self,
        write_file: FileWriter,
        tmp_path: Path,
        names: tuple[str, ...],
        ordered: bool,
    ) -> None:
        """
        Retain duplicate, case, underscore and Unicode ordering semantics.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        names : tuple[str, ...]
            Names checked against the selected matching rule.
        ordered : bool
            Whether declarations are already alphabetically ordered.
        """
        write_file(
            'popo.toml',
            '[python-source]\ninclude=["sample.py"]\nalphabetical-methods=true\n',
        )
        write_file(
            'sample.py',
            'class C:\n    pass\n'
            + ''.join(f'    def {name}(self): pass\n' for name in names),
        )
        assert python_source.validate(load_source_check(tmp_path, 'python-source')) == (
            [] if ordered else ['sample.py:1: instance methods not alphabetical']
        )

    def test_parameter_syntax_retains_native_nodes_and_grouping(
        self: Self,
    ) -> None:
        """
        Retain native parameter nodes and grouping order.

        Keep native parameter locations and the documented grouping order.
        """
        syntax = ast.parse(
            'def f(value: int, /, *args: int, option: int = 0, '
            '**kwargs: int) -> None: pass',
        ).body[0]
        assert isinstance(syntax, ast.FunctionDef)
        before = ast.dump(syntax, include_attributes=True)
        parameters = CallableSignature.parameters(syntax)
        assert tuple(parameter.arg for parameter in parameters) == (
            'value',
            'option',
            'args',
            'kwargs',
        )
        assert all(
            actual is original
            for actual, original in zip(
                parameters,
                (
                    syntax.args.posonlyargs[0],
                    syntax.args.kwonlyargs[0],
                    syntax.args.vararg,
                    syntax.args.kwarg,
                ),
                strict=True,
            )
        )
        assert all(isinstance(parameter, ast.arg) for parameter in parameters)
        assert all(parameter.lineno == 1 for parameter in parameters)
        assert ast.dump(syntax, include_attributes=True) == before

    @pytest.mark.parametrize(
        'source,option,diagnostic',
        [
            pytest.param(source, option, diagnostic, id=f'{source}-{option}-{label}')
            for source, option, label, diagnostic in (
                (
                    'def f(x): pass',
                    'annotations = true',
                    'missing signature',
                    'sample.py:1: missing signature annotations',
                ),
                (
                    'def f(x: int) -> None: pass',
                    'parameter-lines = true',
                    'separate lines',
                    'sample.py:1: parameters require separate lines',
                ),
                (
                    'class C:\n def z(self): pass\n def a(self): pass',
                    'alphabetical-methods = true',
                    'not alphabetical',
                    'sample.py:1: instance methods not alphabetical',
                ),
                (
                    '"""Long documentation"""',
                    'documentation-width = 10',
                    'documentation line',
                    'sample.py:1: documentation line too long',
                ),
                (
                    'x = 1\ny = 2',
                    'max-file-lines = 1',
                    'file exceeds',
                    'sample.py: file exceeds configured line limit',
                ),
                (
                    'def broken(',
                    '',
                    'invalid Python',
                    'sample.py:1: invalid Python source',
                ),
                (
                    'async def f(x): pass',
                    'annotations = true',
                    'missing signature',
                    'sample.py:1: missing signature annotations',
                ),
                (
                    'def f(\n x: int = (\n  1\n ),\n) -> None: pass',
                    'parameter-lines = true',
                    'separate lines',
                    'sample.py:1: parameters require separate lines',
                ),
            )
        ],
    )
    def test_python_rules(
        self: Self,
        tmp_path: Path,
        source: str,
        option: str,
        diagnostic: str,
    ) -> None:
        """
        Verify python rules.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        source : str
            Decoded input text to inspect without executing it.
        option : str
            Configuration option selected for the scenario.
        diagnostic : str
            Complete expected diagnostic text and relative source location.
        """
        (tmp_path / 'popo.toml').write_text(
            '[python-source]\ninclude = ["*.py"]\n' + option,
            encoding='utf-8',
        )
        (tmp_path / 'sample.py').write_text(source, encoding='utf-8')
        before = snapshot_files(tmp_path)
        findings = python_source.validate(load_source_check(tmp_path, 'python-source'))
        assert findings == [diagnostic]
        assert snapshot_files(tmp_path) == before
        assert all(source not in finding for finding in findings)

    @pytest.mark.parametrize(
        'parameters,names,instance',
        [
            ('self, value', ('value',), True),
            ('self, /, value', ('value',), True),
            ('cls, /, value', ('value',), False),
            ('value, /, self', ('value', 'self'), False),
            ('*, self', ('self',), False),
            ('', (), False),
        ],
    )
    def test_receiver_placement(
        self,
        parameters: str,
        names: tuple[str, ...],
        instance: bool,
    ) -> None:
        """
        Only the first positional name establishes a receiver contract.

        Parameters
        ----------
        parameters : str
            Callable parameter syntax supplied to the parser.
        names : tuple[str, ...]
            Names checked against the selected matching rule.
        instance : bool
            Whether the callable is an instance method.
        """
        source = f'class C:\n    def method({parameters}): pass\n'
        nominal, method = _python_declarations.parse(source).declarations
        assert nominal.instance_methods == (('method',) if instance else ())
        assert method.facts.parameter_names == names


# !SECTION
