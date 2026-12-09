"""
:mod:`tests.unit.test_u_parser` module.

Unit tests for :mod:`popo._parser`.

Notes
-----
Verify parser construction, root capture, and isolated argument defaults.
"""

from pathlib import Path

import pytest

from popo._commands import NATIVE_HANDLERS
from popo._parser import create_parser

# SECTION: TESTS


class TestCommandParser:
    """Exercise argument contracts without inspecting consumer repositories."""

    @pytest.mark.parametrize(
        'arguments',
        (
            ['check-docs'],
            ['check-all', '--profile', 'offline'],
            ['upstream', 'diff'],
            ['apple-ci-matrix'],
            ['release-source-fingerprint'],
        ),
    )
    def test_construction_captures_independent_roots(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        arguments: list[str],
    ) -> None:
        """
        Retain each parser's construction-time root after directory changes.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Root with two empty consumer directories and no configuration.
        monkeypatch : pytest.MonkeyPatch
            Restore the process directory after constructing both parsers.
        arguments : list[str]
            Root-bearing command and any nonfilesystem selection arguments.
        """
        first = tmp_path / 'first'
        second = tmp_path / 'second'
        first.mkdir()
        second.mkdir()
        monkeypatch.chdir(first)
        original = create_parser()
        monkeypatch.chdir(second)
        replacement = create_parser()
        assert original.parse_args(arguments).root == first
        assert replacement.parse_args(arguments).root == second
        assert original.parse_args([*arguments, '--root', 'relative']).root == Path(
            'relative',
        )
        assert list(first.iterdir()) == list(second.iterdir()) == []

    @pytest.mark.parametrize(
        'arguments',
        (['check-upstream-manifests'], ['upstream', 'validate'], ['upstream', 'diff']),
    )
    def test_repeated_parsing_does_not_share_append_defaults(
        self,
        arguments: list[str],
    ) -> None:
        """
        Keep argument lists independent across parses and parser instances.

        Parameters
        ----------
        arguments : list[str]
            Native upstream command or alias with repeatable source overrides.
        """
        parser = create_parser()
        selected = parser.parse_args(
            [*arguments, '--upstream-source', 'example=local'],
        )
        selected.upstream_source.append('other=elsewhere')
        for fresh in (
            parser.parse_args(arguments),
            create_parser().parse_args(arguments),
        ):
            assert fresh.upstream_source == []
            assert fresh.handler is NATIVE_HANDLERS['check-upstream-manifests']
        assert selected.upstream_source == ['example=local', 'other=elsewhere']


# !SECTION
