"""
:mod:`tests.unit.checks.test_u_source_boundaries_contracts` module.

Unit tests for :mod:`popo.checks._source_boundaries`.

Notes
-----
Check shared language-analyzer ordering, failures and read-only contracts.
"""

from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple
from unittest.mock import Mock, call, patch

import pytest

from popo.checks import _source_boundaries, python_boundaries, swift_boundaries
from popo.checks._source_inputs import read_source
from popo.config.source_boundaries import (
    BoundaryConfig,
    load_boundaries_config,
)
from tests.support.files import snapshot_files

# SECTION: NAMED TUPLES


class BoundaryCase(NamedTuple):
    """
    Describe native boundary syntax and analyzer expectations.

    Keep native syntax and expected lexical differences beside a validator.

    Attributes
    ----------
    domain : str
        Policy domain for the selected Python or Swift case.
    validate : collections.abc.Callable
        Public validator exercised by both language scenarios.
    reference : str
        Native reference text for the diagnostic-order contract.
    symbol_lines : tuple[int, ...]
        Expected symbol locations. Swift includes import-line tokens;
        Python inspects AST references.
    analyzer : type
        Native parser and ownership adapter patched independently per test.
    declaration : str
        Native ownership declaration included in readable shared inputs.
    """

    domain: str
    validate: Callable[[BoundaryConfig], list[str]]
    reference: str
    symbol_lines: tuple[int, ...]
    analyzer: (
        type[python_boundaries._PythonBoundaryAnalyzer]
        | type[swift_boundaries._SwiftBoundaryAnalyzer]
    )
    declaration: str


# !SECTION


# SECTION: CONSTANTS


BOUNDARY_CASES = (
    pytest.param(
        BoundaryCase(
            'python-boundaries',
            python_boundaries.validate,
            'x = Forbidden + Forbidden',
            (2,),
            python_boundaries._PythonBoundaryAnalyzer,
            'class Owned:\n pass',
        ),
        id='python',
    ),
    pytest.param(
        BoundaryCase(
            'swift-boundaries',
            swift_boundaries.validate,
            'let x = Forbidden + Forbidden',
            (1, 2),
            swift_boundaries._SwiftBoundaryAnalyzer,
            'struct Owned {}',
        ),
        id='swift',
    ),
)


# !SECTION


# SECTION: TESTS


@pytest.mark.parametrize('boundary_case', BOUNDARY_CASES)
class TestBoundaryContracts:
    """Exercise both structural analyzers through their public validators."""

    def test_diagnostic_order_and_read_only_inputs(
        self,
        tmp_path: Path,
        boundary_case: BoundaryCase,
    ) -> None:
        """
        Keep selection failures before imports and deduplicated symbols.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        boundary_case : BoundaryCase
            Language-specific boundary policy and source-writing helpers.
        """
        domain = boundary_case.domain
        (tmp_path / 'popo.toml').write_text(
            f'[[{domain}.layers]]\nname="core"\n'
            'include=["missing", "source"]\nallowed-imports=[]\n'
            'forbidden-symbols=["Forbidden"]\n',
            encoding='utf-8',
        )
        (tmp_path / 'source').write_text(
            f'import Forbidden\n{boundary_case.reference}',
            encoding='utf-8',
        )
        before = snapshot_files(tmp_path)
        config = load_boundaries_config(tmp_path, domain)
        findings = boundary_case.validate(config)
        assert findings == [
            'core: no inputs match: missing',
            'source:1: core: forbidden import Forbidden',
            *(
                f'source:{line}: core: forbidden symbol Forbidden'
                for line in boundary_case.symbol_lines
            ),
        ]
        assert snapshot_files(tmp_path) == before

    def test_unreadable_source_fails_without_source_disclosure(
        self,
        tmp_path: Path,
        boundary_case: BoundaryCase,
    ) -> None:
        """
        Return redacted decoding diagnostics for both language front ends.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        boundary_case : BoundaryCase
            Language-specific boundary policy and source-writing helpers.
        """
        domain = boundary_case.domain
        (tmp_path / 'popo.toml').write_text(
            f'[[{domain}.layers]]\nname="core"\ninclude=["source"]',
            encoding='utf-8',
        )
        (tmp_path / 'source').write_bytes(b'PRIVATE\xff')
        before = snapshot_files(tmp_path)
        findings = boundary_case.validate(load_boundaries_config(tmp_path, domain))
        assert findings == ['source: cannot read UTF-8 input']
        assert snapshot_files(tmp_path) == before


@pytest.mark.parametrize('boundary_case', BOUNDARY_CASES)
class TestOverlappingBoundaryLayers:
    """Retain layer-specific evaluation while preparing each input once."""

    @pytest.mark.parametrize(
        'with_sibling',
        (False, True),
        ids=('shared-only', 'sibling'),
    )
    @pytest.mark.parametrize(
        'content,expected',
        (
            pytest.param(b'', '', id='empty'),
            pytest.param(b'original', 'original', id='readable'),
            pytest.param(b'PRIVATE\xff', None, id='undecodable'),
        ),
    )
    def test_overlapping_layers_read_once(
        self,
        tmp_path: Path,
        boundary_case: BoundaryCase,
        content: bytes,
        expected: str | None,
        with_sibling: bool,
    ) -> None:
        """
        Read overlapping inputs once per run and refresh later observations.

        A failed shared input cannot hide a readable sibling. Each validation
        gets a fresh read counter, and repaired contents are read again.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        boundary_case : BoundaryCase
            Language-specific boundary policy and source-writing helpers.
        content : bytes
            Empty, readable or invalid UTF-8 contents of the shared input.
        expected : str or None
            Decoded contents, or None when the initial read must fail.
        with_sibling : bool
            Select an independent readable file after the shared source.
        """
        domain = boundary_case.domain
        source = tmp_path / 'source'
        sibling = tmp_path / 'tail'
        selected = [source, sibling] if with_sibling else [source]
        include = '["source", "tail"]' if with_sibling else '["source"]'
        if with_sibling:
            sibling.write_text('independent', encoding='utf-8')
        (tmp_path / 'popo.toml').write_text(
            ''.join(
                f'[[{domain}.layers]]\nname="{name}"\ninclude={include}\n'
                for name in ('one', 'two')
            ),
            encoding='utf-8',
        )
        config = load_boundaries_config(tmp_path, domain)
        for current, decoded in ((content, expected), (b'refreshed', 'refreshed')):
            source.write_bytes(current)
            expected_sources = {sibling: 'independent'} if with_sibling else {}
            if decoded is not None:
                expected_sources[source] = decoded
            before = snapshot_files(tmp_path)
            with patch.object(
                _source_boundaries,
                'read_source',
                wraps=read_source,
            ) as read:
                paths, sources, failures = _source_boundaries.boundary_sources(config)
            assert paths == {'one': selected, 'two': selected}
            assert sources == expected_sources
            assert read.call_args_list == [call(path, tmp_path) for path in selected]
            assert failures == (
                [] if decoded is not None else ['source: cannot read UTF-8 input']
            )
            assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('readable', (False, True))
    def test_overlapping_selections_prepare_once(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        boundary_case: BoundaryCase,
        readable: bool,
    ) -> None:
        """
        Prepare each input once and preserve independent layer findings.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        monkeypatch : pytest.MonkeyPatch
            Pytest fixture restoring patched attributes and environment values.
        boundary_case : BoundaryCase
            Language-specific boundary policy and source-writing helpers.
        readable : bool
            Whether the selected input can be read.
        """
        analyzer = boundary_case.analyzer
        parse = Mock(wraps=analyzer.parse)
        monkeypatch.setattr(analyzer, 'parse', staticmethod(parse))
        targets = Mock(wraps=analyzer.targets)
        monkeypatch.setattr(analyzer, 'targets', staticmethod(targets))
        findings = Mock(wraps=analyzer.findings)
        monkeypatch.setattr(analyzer, 'findings', staticmethod(findings))
        domain = boundary_case.domain
        (tmp_path / 'popo.toml').write_text(
            ''.join(
                f'[[{domain}.layers]]\nname="{name}"\n'
                'include=["source"]\nallowed-imports=[]\n'
                for name in ('first', 'second')
            ),
            encoding='utf-8',
        )
        path = tmp_path / 'source'
        text = 'import Blocked\n' + boundary_case.declaration
        if readable:
            path.write_text(text, encoding='utf-8')
        else:
            path.write_bytes(b'PRIVATE\xff')
        before = snapshot_files(tmp_path)
        assert boundary_case.validate(load_boundaries_config(tmp_path, domain)) == (
            [
                f'source:1: {name}: forbidden import Blocked'
                for name in ('first', 'second')
            ]
            if readable
            else ['source: cannot read UTF-8 input']
        )
        if readable:
            parse.assert_called_once_with(text, 'source')
            assert [
                invocation.args[3].name for invocation in findings.call_args_list
            ] == [
                'first',
                'second',
            ]
        else:
            parse.assert_not_called()
            findings.assert_not_called()
        targets.assert_called_once()
        assert targets.call_args.args[:2] == (path, tmp_path)
        parsed = targets.call_args.args[2]
        assert (parsed is not None) is readable
        for invocation in findings.call_args_list:
            assert invocation.args[0] is parsed
            assert invocation.args[1:3] == (path, tmp_path)
        assert snapshot_files(tmp_path) == before


# !SECTION
