"""
:mod:`tests.unit.checks.test_u_swift_declarations` module.

Verify Swift declaration ownership, lexical masking, and parameter spans.
"""

from pathlib import Path
from typing import Self

import pytest

from popo.checks import _swift_declarations, swift_source
from popo.checks._swift_declarations import lexical_view
from popo.config.source_checks import load_source_check
from tests.support.files import FileWriter

# SECTION: TESTS


class TestSwiftLexicalBoundaries:
    """Keep callable bodies, escaped strings and unsupported input bounded."""

    @pytest.mark.parametrize(
        'source',
        [
            'let s = "escaped \\" quote" // ordinary comment',
            'let s = #"escaped \\#" quote"#',
            'let s = "unterminated',
            'let x = 1 /// trailing documentation is not an overview',
        ],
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
        self: Self,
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
        [
            '/// Overview.\nfunc f(\n _ _: Int,\n) {}',
            '/// Overview.\nfunc f() ->\n Void\n{}',
            '/// Overview.\nfunc f()\nfunc g() {}',
            '/// Overview.\nfunc f(\n values: Dictionary<String, (Int) -> Int>,\n) {}',
        ],
    )
    def test_parameter_layout_subset(
        self: Self,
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
        [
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
        ],
    )
    def test_parameter_syntax_retains_offsets_and_delimiters(
        self: Self,
        text: str,
        fragments: tuple[str, ...],
    ) -> None:
        """
        Retain untrimmed spans while splitting only outer parameter commas.

        Parameters
        ----------
        text : str
            Text or subprocess text-mode flag supplied to the operation.
        fragments : tuple[str, ...]
            Expected diagnostic fragments in observation order.
        """
        parameters = _swift_declarations._parameters(
            text,
        )  # pylint: disable=protected-access
        assert tuple(parameter.text for parameter in parameters) == fragments
        assert tuple(parameter.offset for parameter in parameters) == tuple(
            text.index(fragment) for fragment in fragments
        )


# !SECTION
