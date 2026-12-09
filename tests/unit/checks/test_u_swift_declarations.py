"""
:mod:`tests.unit.checks.test_u_swift_declarations` module.

Unit tests for :mod:`popo.checks._swift_declarations`.

Notes
-----
Verify Swift declaration ownership, lexical masking, and parameter spans.
"""

from pathlib import Path

import pytest

from popo.checks import _swift_declarations, _swift_syntax, swift_source
from popo.checks._swift_declarations import lexical_view
from popo.config.source_checks import load_source_check
from tests.support.files import FileWriter

# SECTION: TESTS


class TestSwiftDeclarationClassification:
    """Distinguish syntax node identities from keywords in other constructs."""

    @pytest.mark.parametrize(
        'kind',
        (
            'struct',
            'class',
            'enum',
            'protocol',
            'typealias',
            'func',
            'let',
            'var',
        ),
    )
    def test_selective_imports_do_not_supply_declarations(
        self,
        kind: str,
    ) -> None:
        """
        Ignore imported declaration keywords while retaining actual types.

        Parameters
        ----------
        kind : str
            Declaration keyword in a selective import from Package.
        """
        source = f'import {kind} Package.Member\nstruct Actual {{}}'
        syntax = _swift_syntax.parse(source)
        assert not syntax.root.has_error
        facts = _swift_declarations.parse(source)
        assert [(d.facts.kind, d.facts.line) for d in facts.declarations] == [
            ('struct', 2),
        ]


class TestSwiftLexicalBoundaries:
    """Keep callable bodies, escaped strings and unsupported input bounded."""

    @pytest.mark.parametrize(
        'source',
        (
            'let s = "escaped \\" quote" // ordinary comment',
            'let s = #"escaped \\#" quote"#',
            'let s = "unterminated',
            'let x = 1 /// trailing documentation is not an overview',
        ),
    )
    def test_masked_strings_and_trailing_comments(
        self,
        source: str,
    ) -> None:
        """
        Verify masked strings and trailing comments.

        Parameters
        ----------
        source : str
            Decoded input text to inspect without executing it.
        """
        _, documentation = lexical_view(source)
        assert documentation == set()

    def test_members_exclude_callable_and_closure_bodies(
        self,
        write_file: FileWriter,
        tmp_path: Path,
    ) -> None:
        """
        Verify members exclude callable and closure bodies.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        """
        write_file(
            'popo.toml',
            '[swift-source]\ninclude=["*.swift"]\nmember-docs=true\nraises-docs=true',
        )
        write_file(
            'sample.swift',
            (
                '/// Overview.\nstruct C {\n'
                '\n /// Method.\n func f() -> () throws -> Void {\n'
                '  let local = 1\n  return { throw Error() }\n }\n'
                '\n /// Property.\n var value = {\n'
                '  let local = 1\n  return local\n }()\n}'
            ),
        )
        assert swift_source.validate(load_source_check(tmp_path, 'swift-source')) == []

    @pytest.mark.parametrize(
        'source',
        (
            '/// Overview.\nfunc f(\n _ _: Int,\n) {}',
            '/// Overview.\nfunc f() ->\n Void\n{}',
            '/// Overview.\nfunc f()\nfunc g() {}',
            '/// Overview.\nfunc f(\n values: Dictionary<String, (Int) -> Int>,\n) {}',
        ),
    )
    def test_parameter_layout_subset(
        self,
        write_file: FileWriter,
        tmp_path: Path,
        source: str,
    ) -> None:
        """
        Verify parameter layout subset.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        source : str
            Decoded input text to inspect without executing it.
        """
        write_file(
            'popo.toml',
            '[swift-source]\ninclude=["*.swift"]\nparameter-lines=true',
        )
        write_file('sample.swift', source)
        assert swift_source.validate(load_source_check(tmp_path, 'swift-source')) == []

    @pytest.mark.parametrize(
        'text,fragments',
        (
            (
                'value: (Int, Int), other: Int',
                ('value: (Int, Int)', ' other: Int'),
            ),
            (
                'value: Dictionary<String, Int> = [:], other: Int',
                ('value: Dictionary<String, Int> = [:]', ' other: Int'),
            ),
            (
                'value: Int = choose(1, 2), other: Int',
                ('value: Int = choose(1, 2)', ' other: Int'),
            ),
            (
                '\n value: Int,\n other: Int,\n',
                ('\n value: Int', '\n other: Int'),
            ),
        ),
    )
    def test_parameter_syntax_retains_offsets_and_delimiters(
        self,
        text: str,
        fragments: tuple[str, ...],
    ) -> None:
        """
        Retain untrimmed spans while splitting only outer parameter commas.

        Parameters
        ----------
        text : str
            Untrimmed Swift parameter text containing nested delimiter groups.
        fragments : tuple[str, ...]
            Expected untrimmed parameter fragments in source order.
        """
        parameters = _swift_declarations._parameters(
            text,
        )  # pylint: disable=protected-access
        assert tuple(parameter.text for parameter in parameters) == fragments
        assert tuple(parameter.offset for parameter in parameters) == tuple(
            text.index(fragment) for fragment in fragments
        )


class TestSwiftSignatureContinuations:
    """Keep physical signature bounds independent of the next declaration."""

    @pytest.mark.parametrize('indent', ('  ', '\t', '\u00a0'))
    @pytest.mark.parametrize(
        'suffix,continues',
        (
            ('async', True),
            ('throws', True),
            ('rethrows', True),
            ('-> Int', True),
            ('where T: P', True),
            ('struct Next', False),
        ),
    )
    def test_multiline_signature_continuation_boundaries(
        self,
        indent: str,
        suffix: str,
        continues: bool,
    ) -> None:
        """
        Retain whitespace and keyword boundaries without copying suffixes.

        Parameters
        ----------
        indent : str
            Whitespace prefixing the physical continuation line.
        suffix : str
            Keyword, result type, constraint, or following declaration.
        continues : bool
            Whether the signature extends into the following source line.
        """
        code = f' f()\n{indent}{suffix} {{}}'
        signature = _swift_declarations._signature(code, 0)
        assert signature.parameter_names == ()
        assert signature.end == (code.index('{') if continues else code.index('\n'))
        assert signature.tail == (f'\n{indent}{suffix} ' if continues else '')


# !SECTION
