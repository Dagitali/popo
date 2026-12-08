"""
:mod:`popo.checks._python_signatures` module.

Interpret native Python signature syntax without inspecting callable bodies.
"""

import ast
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import chain
from typing import Self

from ._source_declarations import ParameterSpan, parameter_lines

# SECTION: TYPE ALIASES


# Native AST nodes already carry parsed declaration and parameter syntax; no
# wrappers are needed.
type CallableSyntax = ast.FunctionDef | ast.AsyncFunctionDef


# !SECTION


# SECTION: CONSTANTS


NONVALUE_RETURN_TYPES = frozenset(
    {
        '',
        'None',
        'NoReturn',
        'Never',
        'typing.NoReturn',
        'typing.Never',
    },
)


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class CallableSignature:
    """
    Store native callable signature observations.

    Attributes
    ----------
    parameter_names : tuple[str, ...]
        Documentable names in established AST grouping, excluding a leading
        positional self or cls receiver.
    parameter_lines : bool
        Whether native parameter/default spans satisfy the layout rule.
    returns : bool
        Whether the return annotation alone requires a Returns section.
        Explicit value returns or yields can add requirements in the
        declaration collector.
    annotated : bool
        Whether every parameter, including receivers, and the return have
        annotations. Annotation contents are observed, not resolved.

    Notes
    -----
    Native AST arguments already provide parsed syntax. This record retains
    derived signature facts, not another syntax tree or body observations.
    Its parameter fields structurally satisfy the shared SignatureRecord.
    """

    parameter_names: tuple[str, ...]
    parameter_lines: bool
    returns: bool
    annotated: bool

    @classmethod
    def from_node(
        cls,
        node: CallableSyntax,
    ) -> Self:
        """
        Extract one callable's native signature observations.

        Parameters
        ----------
        node : CallableSyntax
            Function or async-function node with an already parsed signature.

        Returns
        -------
        CallableSignature
            Documentable names, physical layout, return-annotation requirement,
            and annotation completeness. Receiver annotations remain required
            even though receiver names are omitted from documentation
            requirements.

        Notes
        -----
        Quoted non-value return annotations follow the same rules as unquoted
        forms. Body-derived return/yield/raise requirements come from
        the declaration collector, which excludes nested bodies. No consumer
        code executes.
        """
        parameters = cls.parameters(node)
        names = cls._parameter_names(node, parameters)
        return cls(
            names,
            cls._parameter_lines(node, parameters),
            cls._returns(node.returns),
            node.returns is not None
            and all(arg.annotation is not None for arg in parameters),
        )

    @staticmethod
    def parameters(
        node: CallableSyntax,
    ) -> list[ast.arg]:
        """
        Extract parameter syntax in the front end's established order.

        Parameters
        ----------
        node : CallableSyntax
            Function or async-function AST node with an already parsed
            signature.

        Returns
        -------
        list[ast.arg]
            Native ast.arg nodes for positional-only, positional, keyword-only,
            vararg and kwarg parameters in established grouping order.
            Receiver removal and annotation/layout checks are separate
            operations.
            Native AST locations retain parameter and default-expression spans.
        """
        args = node.args
        return [
            *args.posonlyargs,
            *args.args,
            *args.kwonlyargs,
            *(arg for arg in (args.vararg, args.kwarg) if arg is not None),
        ]

    @staticmethod
    def _parameter_lines(
        node: CallableSyntax,
        parameters: Sequence[ast.arg],
    ) -> bool:
        """
        Check physical parameter/default spans using native AST locations.

        Parameters
        ----------
        node : CallableSyntax
            Function or async-function node identifying the declaration line.
        parameters : collections.abc.Sequence[ast.arg]
            Native ast.arg nodes from ``parameters``; defaults come from
            node.args.

        Returns
        -------
        bool
            Whether parameters occupy distinct lines after the declaration and
            each parameter/default remains on one physical line. Preserve
            Python's
            exception for an empty list or a sole parameter named self.
        """
        if not parameters or (len(parameters) == 1 and parameters[0].arg == 'self'):
            return True
        args = node.args
        positional = [*args.posonlyargs, *args.args]
        defaults = chain(
            zip(
                positional[len(positional) - len(args.defaults) :],
                args.defaults,
                strict=True,
            ),
            (
                (arg, default)
                for arg, default in zip(args.kwonlyargs, args.kw_defaults, strict=True)
                if default is not None
            ),
        )
        return parameter_lines(
            node.lineno,
            (ParameterSpan(arg.lineno, arg.end_lineno) for arg in parameters),
        ) and all(
            arg.lineno == default.lineno == default.end_lineno
            for arg, default in defaults
        )

    @staticmethod
    def _parameter_names(
        node: CallableSyntax,
        parameters: Sequence[ast.arg],
    ) -> tuple[str, ...]:
        """
        Interpret documentable names from native parameter syntax.

        Parameters
        ----------
        node : CallableSyntax
            Callable node identifying positional receiver placement.
        parameters : collections.abc.Sequence[ast.arg]
            Native argument nodes in the established parameters grouping order.
            The sequence is inspected without modification.

        Returns
        -------
        tuple[str, ...]
            Names excluding an initial positional self or cls receiver. An
            empty
            tuple is a supported signature with no documentable parameters.

        Notes
        -----
        Receiver exclusion does not waive annotation requirements. Unlike
        Swift's
        bounded text interpretation, native AST arguments need no
        unsupported-name
        marker. Layout checks remain separate; no defaults are executed.
        """
        positional = node.args.posonlyargs or node.args.args
        names = [arg.arg for arg in parameters]
        if positional and positional[0].arg in {'self', 'cls'}:
            names.remove(positional[0].arg)
        return tuple(names)

    @staticmethod
    def _returns(
        annotation: ast.expr | None,
    ) -> bool:
        """
        Determine whether native result syntax requires documentation.

        Parameters
        ----------
        annotation : ast.expr or None
            Native return annotation, or None when absent.

        Returns
        -------
        bool
            Whether the annotation spelling is outside NONVALUE_RETURN_TYPES.
            Absent annotations do not require result documentation by
            themselves.
            String-literal annotations use their exact contents; other
            expressions
            use ast.unparse. Aliases and whitespace in quoted text are
            unresolved.

        Notes
        -----
        Body returns and yields can add requirements later in the declaration
        collector.
        Python's non-value spellings differ from Swift's Void/Never spellings;
        this classification neither resolves types nor executes annotations.
        """
        text = ast.unparse(annotation) if annotation is not None else ''
        if isinstance(annotation, ast.Constant) and isinstance(annotation.value, str):
            text = annotation.value
        return text not in NONVALUE_RETURN_TYPES


# !SECTION
