"""
:mod:`tests.unit.checks.test_u_swift_syntax` module.

Unit tests for :mod:`popo.checks._swift_syntax`.

Notes
-----
Verify concrete Swift syntax, UTF-8 positions and bounded recovery contracts.
"""

import pytest

from popo.checks import _swift_declarations, _swift_syntax, swift_boundaries

# SECTION: TESTS


class TestSwiftSyntax:
    """
    Cover Swift syntax.

    Keep native syntax inspection offline and preserve original locations.
    """

    def test_comment_locations_and_unicode_offsets(
        self,
    ) -> None:
        """Map UTF-8 node columns to character spans after non-ASCII text."""
        source = (
            '/// Overview\r\n/* outer /* inner */ comment */\nlet é = "😀"; struct Ω {}'
        )
        syntax = _swift_syntax.parse(source)
        assert not syntax.root.has_error
        nominal = next(
            n for n in _swift_syntax.nodes(syntax.root) if n.type == 'class_declaration'
        )
        assert syntax.offset(nominal) == source.index('struct')
        assert syntax.documentation == frozenset({1})
        assert 'outer' not in syntax.code
        assert '😀' not in syntax.code
        assert len(source) == len(syntax.code)

    @pytest.mark.parametrize(
        'source,expected',
        (
            ('', (0, 1)),
            ('abc', (0, 4)),
            ('\n', (0, 1, 2)),
            ('\n\n', (0, 1, 2, 3)),
            ('é😀\r\nabc', (0, 4, 8)),
            ('é😀\r\n', (0, 4, 5)),
            ('a\rb\u2028c', (0, 6)),
        ),
    )
    def test_line_offsets_preserve_original_character_positions(
        self,
        source: str,
        expected: tuple[int, ...],
    ) -> None:
        """
        Count LF boundaries without changing Unicode or the end sentinel.

        Parameters
        ----------
        source : str
            Decoded input text to inspect without executing it.
        expected : tuple[int, ...]
            Expected result for the selected parameterized scenario.
        """
        assert _swift_syntax.parse(source).line_offsets == expected

    @pytest.mark.parametrize(
        'literal',
        (
            '"struct Ghost {}"',
            '"""\nstruct Ghost {}\n"""',
            '#"struct Ghost {}"#',
            '/struct Ghost {}/',
            '#/struct Ghost {}/#',
            '"é😀 \\(Ghost())"',
        ),
    )
    def test_literals_do_not_supply_declarations(
        self,
        literal: str,
    ) -> None:
        """
        Mask ordinary/raw/regex literals and their interpolation contents.

        Parameters
        ----------
        literal : str
            Swift string or regex literal with declaration/interpolation
            decoys.
        """
        source = f'let text = {literal}\nstruct Real {{}}'
        syntax = _swift_syntax.parse(source)
        assert len(syntax.code) == len(source)
        assert [i for i, c in enumerate(source) if c == '\n'] == [
            i for i, c in enumerate(syntax.code) if c == '\n'
        ]
        assert 'Ghost' not in syntax.code
        assert syntax.documentation == frozenset()
        assert [
            d.facts.kind for d in _swift_declarations.parse(source).declarations
        ] == [
            'let',
            'struct',
        ]

    @pytest.mark.parametrize(
        'text,expected',
        (
            pytest.param('', '', id='empty'),
            pytest.param('abc', '   ', id='ascii'),
            pytest.param('\n', '\n', id='lf'),
            pytest.param('\n\n', '\n\n', id='only-lf'),
            pytest.param('\r\n', ' \n', id='crlf'),
            pytest.param('\né😀\r\n', '\n   \n', id='unicode-and-crlf'),
            pytest.param(
                '\r\v\f\x1c\x1d\x1e\x85\u2028\u2029',
                '         ',
                id='non-lf-separators',
            ),
            pytest.param('\x00\tvalue', '       ', id='nul-and-tab'),
            pytest.param('a\ud800b', '   ', id='unencodable-characters'),
        ),
    )
    def test_mask_preserves_only_lf_and_character_positions(
        self,
        text: str,
        expected: str,
    ) -> None:
        """
        Shield noncode by character count without normalizing line endings.

        Parameters
        ----------
        text : str
            Noncode fragment, including Unicode and non-LF line separators.
        expected : str
            Exact spaces and retained LF characters required by source offsets.
        """
        assert _swift_syntax._mask(text) == expected

    def test_recovery_retains_unsupported_callable_diagnostics(
        self,
    ) -> None:
        """
        Retain callable diagnostics after grammar recovery.

        Preserve bounded contracts when the grammar recovers malformed code.
        """
        source = (
            '/// Overview\n@MainActor\nstruct C {\n let value: Int\n'
            ' func +(x: Int) -> Int { x }\n}\n???'
        )
        assert _swift_syntax.parse(source).root.has_error
        declarations = _swift_declarations.parse(source).declarations
        assert [d.facts.kind for d in declarations] == ['struct', 'let', 'func']
        assert declarations[0].facts.documentation == ' Overview'
        assert declarations[-1].facts.parameter_names is None

    def test_same_line_members_do_not_borrow_parent_documentation(
        self,
    ) -> None:
        """
        Attach same-line declaration docs only to their owner.

        Discover same-line types/members but attach docs only to their owner.
        """
        facts = _swift_declarations.parse(
            '/// Overview\nstruct A { func f(x: Int) {} }; struct B {}',
        )
        assert [d.facts.kind for d in facts.declarations] == [
            'struct',
            'func',
            'struct',
        ]
        assert [d.facts.documentation for d in facts.declarations] == [
            ' Overview',
            '',
            '',
        ]
        assert facts.declarations[1].facts.parameter_names == ('x',)

    @pytest.mark.parametrize('opening', ('/* unfinished', '/* outer /* inner */'))
    def test_unterminated_comments_cannot_supply_facts(
        self,
        opening: str,
    ) -> None:
        """
        Do not let grammar recovery turn an open block comment into code.

        Parameters
        ----------
        opening : str
            Opening delimiter used by the source or markup scenario.
        """
        source = (
            f'let prefix = 1\n{opening}\n/// Fake\nimport Blocked\nstruct Ghost {{}}'
        )
        syntax = _swift_syntax.parse(source)
        assert syntax.documentation == frozenset()
        assert 'Ghost' not in syntax.code
        assert swift_boundaries._imports(syntax) == []
        assert [
            d.facts.kind for d in _swift_declarations.parse(source).declarations
        ] == [
            'let',
        ]
        assert len(source) == len(syntax.code)


class TestSwiftDocumentationLocations:
    """Keep native documentation selection independent of traversal order."""

    @pytest.mark.parametrize('reverse', (False, True))
    def test_documentation_lines_are_sorted_unique_and_standalone(
        self,
        reverse: bool,
    ) -> None:
        """
        Ignore literal text and trailing comments while retaining real docs.

        Parameters
        ----------
        reverse : bool
            Whether duplicated syntax nodes are traversed in reverse order.
        """
        syntax = _swift_syntax.parse(
            '/// Overview 😀.\nlet text = "/// not documentation"\n'
            '  /// Details.\nstruct Ω {}\nlet value = 1 /// trailing\n'
            '/* /// block comments do not supply DocC lines */',
        )
        owners = tuple(_swift_syntax.nodes(syntax.root)) * 2
        assert _swift_syntax.documentation_lines(
            reversed(owners) if reverse else owners,
            syntax.source,
        ) == (1, 3)
        assert syntax.documentation == frozenset({1, 3})


# !SECTION
