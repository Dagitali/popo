"""
:mod:`tests.unit.checks.test_u_python_signatures` module.

Unit tests for :mod:`popo.checks._python_signatures`.

Notes
-----
Verify native signature contracts independently from callable body inspection.
"""

import ast

import pytest

from popo.checks._python_signatures import CallableSignature

# SECTION: TESTS


class TestCallableSignature:
    """Keep receiver, annotation, and layout observations read-only."""

    @pytest.mark.parametrize('prefix', ('', 'async '))
    @pytest.mark.parametrize(
        'parameters,names,annotated,layout',
        (
            ('', (), True, True),
            ('self: object', (), True, True),
            ('cls: type, /', (), True, False),
            ('*, self: object', ('self',), True, True),
            ('*self: object', ('self',), True, True),
            ('**cls: object', ('cls',), True, False),
            ('self, value: int', ('value',), False, False),
            (
                'self: object, /, value: int, *args: str, '
                'option: bool = False, **kwargs: float',
                ('value', 'option', 'args', 'kwargs'),
                True,
                False,
            ),
        ),
    )
    def test_receiver_and_parameter_groups_preserve_native_syntax(
        self,
        prefix: str,
        parameters: str,
        names: tuple[str, ...],
        annotated: bool,
        layout: bool,
    ) -> None:
        """
        Exclude only positional receivers and retain annotation requirements.

        Parameters
        ----------
        prefix : str
            Select ordinary or asynchronous native function syntax.
        parameters : str
            Native parameter syntax, including receiver and argument groups.
        names : tuple[str, ...]
            Expected documentable names in the established grouping order.
        annotated : bool
            Whether all native parameter and result annotations are present.
        layout : bool
            Expected physical layout, retaining the sole-self-name exception
            independently of positional receiver exclusion.
        """
        syntax = ast.parse(f'{prefix}def f({parameters}) -> None: return 42').body[0]
        assert isinstance(syntax, (ast.FunctionDef, ast.AsyncFunctionDef))
        before = ast.dump(syntax, include_attributes=True)
        first = CallableSignature.from_node(syntax)
        second = CallableSignature.from_node(syntax)
        assert first == second
        assert first.parameter_names == names
        assert first.annotated is annotated
        assert not first.returns
        assert first.parameter_lines is layout
        assert ast.dump(syntax, include_attributes=True) == before


# !SECTION
