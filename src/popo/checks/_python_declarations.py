"""
:mod:`popo.checks._python_declarations` module.

Collect Python declaration facts through the standard-library AST.
"""

import ast
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from itertools import chain

from ._python_signatures import CallableSignature, CallableSyntax
from ._python_syntax import DocstringOwner, documentation_lines, nodes
from ._python_syntax import parse as parse_syntax
from ._source_declarations import (
    CallableRequirements,
    DeclarationFacts,
    SourceFacts,
)

# SECTION: TYPE ALIASES


type _DeclarationSyntax = ast.ClassDef | CallableSyntax


# !SECTION


# SECTION: CONSTANTS


CALLABLE_KINDS = frozenset({'function'})
NOMINAL_KINDS = frozenset({'class'})

# Native Python AST classes identify declarations before facts are derived.
DECLARATION_NODE_TYPES = (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class Declaration:
    """
    Store shared declaration facts and Python-specific observations.

    Attributes
    ----------
    facts : DeclarationFacts
        Documentation and signature requirements from the AST front end.
    annotated : bool
        Whether all callable parameters and the return have annotations.
        True for classes, where this observation is not used.
    instance_methods : tuple[str, ...]
        Direct class methods with an initial positional parameter named self,
        in declaration order; empty for functions and classes without them.
    """

    # Structurally satisfies DeclarationRecord; native observations stay here.
    facts: DeclarationFacts
    annotated: bool = True
    instance_methods: tuple[str, ...] = ()


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _body(
    node: CallableSyntax,
) -> Iterator[ast.AST]:
    """
    Walk a callable body without attributing nested callables' contracts.

    Parameters
    ----------
    node : CallableSyntax
        Function or async-function node whose own body supplies requirements.

    Yields
    ------
    ast.AST
        Body nodes outside nested function, async-function, class and lambda
        bodies. Defaults, decorators, class bases and class keyword values
        belong to the enclosing callable and remain visible. Traversal collects
        facts; it does not model execution order.

    Notes
    -----
    Python has native body nodes to inspect. Swift's bounded front end instead
    derives callable contracts from signatures and tracks lexical scope while
    discovering declarations; it does not infer exceptions from body text.
    Inspect definition-time expressions without evaluating them. Do not treat
    nested bodies or annotation/type-parameter expressions as body facts.
    """
    pending: list[ast.AST] = list(node.body)
    while pending:
        current = pending.pop()
        if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            pending.extend(
                default
                for default in chain(current.args.defaults, current.args.kw_defaults)
                if default is not None
            )
            if not isinstance(current, ast.Lambda):
                pending.extend(current.decorator_list)
            continue
        if isinstance(current, ast.ClassDef):
            pending.extend(
                chain(
                    current.bases,
                    current.decorator_list,
                    (keyword.value for keyword in current.keywords),
                ),
            )
            continue
        yield current
        pending.extend(ast.iter_child_nodes(current))


def _declaration(
    syntax: _DeclarationSyntax,
) -> Declaration:
    """
    Convert one declaration's syntax into facts and observations.

    Parameters
    ----------
    syntax : _DeclarationSyntax
        Class, function or async-function node from _declaration_syntax.

    Returns
    -------
    Declaration
        Shared documentation/signature facts and Python annotation/order facts.
        Classes retain their direct self-receiver methods. Callables retain
        signature annotations and explicit return/yield/raise requirements.

    Notes
    -----
    Signature observations come from CallableSignature using native AST
    arguments.
    _requirements combines them with body facts while excluding nested bodies;
    explicit raises include locally caught ones. Type annotations are observed,
    not resolved or validated.
    """
    if isinstance(syntax, ast.ClassDef):
        methods = tuple(
            member.name
            for member in syntax.body
            if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef))
            and (parameters := member.args.posonlyargs or member.args.args)
            and parameters[0].arg == 'self'
        )
        return Declaration(
            DeclarationFacts(
                syntax.lineno,
                'class',
                _documentation(syntax),
                (),
            ),
            instance_methods=methods,
        )
    signature = CallableSignature.from_node(syntax)
    requirements = _requirements(syntax, signature)
    return Declaration(
        DeclarationFacts.from_requirements(
            line=syntax.lineno,
            kind='function',
            documentation=_documentation(syntax),
            signature=signature,
            requirements=requirements,
        ),
        signature.annotated,
    )


def _declaration_syntax(
    tree: ast.Module,
) -> Iterator[_DeclarationSyntax]:
    """
    Discover declaration syntax through native node-type classification.

    Parameters
    ----------
    tree : ast.Module
        Parsed Python module; no consumer code is imported or executed.

    Yields
    ------
    _DeclarationSyntax
        Native class, function and async-function nodes, including nested
        declarations, in breadth-first AST order. Python retains complete
        native nodes; Swift normalizes native/recovered signature observations.
    """
    for node in nodes(tree):
        if isinstance(node, DECLARATION_NODE_TYPES):
            yield node


def _declarations(
    syntax: Iterable[_DeclarationSyntax],
) -> Iterator[Declaration]:
    """
    Convert declaration syntax into shared facts and Python observations.

    Parameters
    ----------
    syntax : collections.abc.Iterable[_DeclarationSyntax]
        Native declaration nodes in discovery order.

    Yields
    ------
    Declaration
        Shared documentation/signature facts and Python annotation/order facts.
        Callable requirements exclude nested bodies; classes retain only their
        directly declared self-receiver methods for ordering checks.
    """
    for item in syntax:
        yield _declaration(item)


def _documentation(
    syntax: DocstringOwner,
) -> str:
    """
    Extract attached documentation using native syntax conventions.

    Parameters
    ----------
    syntax : DocstringOwner
        Native module, class or callable node that can own a docstring.

    Returns
    -------
    str
        Cleaned leading docstring, or an empty string when absent. Native AST
        ownership supplies attachment; unrelated string expressions do not.

    Notes
    -----
    Python needs no separate attachment/spacing observations, unlike Swift's
    triple-slash convention. Cleaning preserves ast.get_docstring behavior.
    Documentation-line spans are collected separately without cleaning.
    No markup contracts are interpreted and no source is executed.
    """
    return ast.get_docstring(syntax) or ''


def _file_overview(
    tree: ast.Module,
) -> bool:
    """
    Identify a file overview using the front end's documentation convention.

    Parameters
    ----------
    tree : ast.Module
        Parsed Python module; comments and literals are already classified.

    Returns
    -------
    bool
        Whether the module has a nonempty, cleaned leading docstring. Class
        and callable docstrings do not establish a file overview.

    Notes
    -----
    Python's parser supplies module-docstring identity. Swift instead uses
    concrete-syntax comment locations before the first code line. Neither
    front end executes code or validates the overview's prose quality.
    """
    return bool(_documentation(tree))


def _requirements(
    node: CallableSyntax,
    signature: CallableSignature,
) -> CallableRequirements:
    """
    Derive callable result and exception documentation requirements.

    Parameters
    ----------
    node : CallableSyntax
        Function or async-function node supplying explicit body observations.
    signature : CallableSignature
        Previously collected native-AST signature observations.

    Returns
    -------
    CallableRequirements
        Yields for generators, otherwise Returns for a value-bearing annotation
        or explicit value return, plus exception documentation for explicit
        raise statements. None-valued returns alone do not require a section.
        Nested bodies do not contribute; definition-time expressions evaluated
        in the enclosing callable do. Locally caught raises still require
        documentation.

    Notes
    -----
    Python combines annotations with AST body observations. Swift instead
    derives these requirements from bounded signatures; neither approach
    resolves types, executes code or proves exception escape behavior. Shared
    normalization selects the result section after native observations.
    Stop scanning once yield and raise observations fully determine the
    contract; later return observations cannot override a generator section.
    """
    returns = signature.returns
    yields = raises = False
    for item in _body(node):
        if isinstance(item, (ast.Yield, ast.YieldFrom)):
            yields = True
        elif isinstance(item, ast.Raise):
            raises = True
        elif isinstance(item, ast.Return):
            returns |= item.value is not None and not (
                isinstance(item.value, ast.Constant) and item.value.value is None
            )
        if yields and raises:
            break
    return CallableRequirements.from_observations(
        returns=returns,
        yields=yields,
        exceptions=raises,
    )


# !SECTION


# SECTION: FUNCTIONS


def parse(
    source: str,
) -> SourceFacts[Declaration]:
    """
    Collect immutable Python source and declaration facts.

    Parameters
    ----------
    source : str
        Decoded source text; consumer modules and defaults are not executed.
        No consumer files are read or written.

    Returns
    -------
    SourceFacts[Declaration]
        Module overview, documentation line numbers and declaration records.
        Syntax discovery and fact construction are separate stages. The AST
        front end owns parameter extraction and body analysis.

    Raises
    ------
    SyntaxError
        If the standard-library parser rejects the source. The file validator
        converts this into a location-only diagnostic.
    UnicodeEncodeError
        Direct text contains code points that cannot be encoded as UTF-8.

    Notes
    -----
    Positional-only, keyword-only, async and variadic signatures are included.
    Discovery retains breadth-first AST order, rather than Swift's source
    order. Nested functions and classes receive their own records. Their
    bodies do not contribute return/yield/raise requirements to the enclosing
    function.
    Quoted non-value return annotations use the same rules as unquoted ones.
    Explicit raises include locally caught ones; indirect exceptions and escape
    analysis are not inferred. Type annotations are observed, not validated.
    """
    tree = parse_syntax(source)
    syntax = tuple(_declaration_syntax(tree))
    return SourceFacts(
        _file_overview(tree),
        documentation_lines((tree, *syntax)),
        tuple(_declarations(syntax)),
    )


# !SECTION
