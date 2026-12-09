"""
:mod:`tests.unit.checks.test_u_source_boundaries` module.

Unit tests for :mod:`popo.checks._source_boundaries`.

Notes
-----
Check shared import matching, symbol ordering, and iterator consumption.
"""

from pathlib import Path

import pytest

from popo.checks import _source_boundaries
from popo.config.source_boundaries import BoundaryLayer
from popo.config.source_checks import SourceCheckConfig

# SECTION: TESTS


class TestImportMatching:
    """Preserve exact names, dot boundaries and native descendant policies."""

    @pytest.mark.parametrize('descendants', (False, True))
    @pytest.mark.parametrize(
        'target,exact_message,descendant_message',
        (
            ('Allowed', '', ''),
            ('Allowed.child', 'forbidden import', ''),
            ('AllowedExtra', 'forbidden import', 'forbidden import'),
            ('allowed', 'forbidden import', 'forbidden import'),
            ('Blocked', 'forbidden layer import', 'forbidden layer import'),
            ('Blocked.child', 'forbidden import', 'forbidden layer import'),
        ),
    )
    def test_exact_and_descendant_matching(
        self,
        tmp_path: Path,
        descendants: bool,
        target: str,
        exact_message: str,
        descendant_message: str,
    ) -> None:
        """
        Keep forbidden ownership ahead of an overlapping allowlist.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        descendants : bool
            Whether dotted descendant matching is enabled.
        target : str
            Import target tested against the configured matching rule.
        exact_message, descendant_message : str
            Complete finding prefixes under exact or dotted matching, or an
            empty string when the policy accepts the import.
        """
        layer = BoundaryLayer(
            'core',
            SourceCheckConfig(tmp_path, 'python-source', (), (), {}),
            ('Allowed', 'Blocked'),
            (),
            (),
        )
        expected = descendant_message if descendants else exact_message
        references = iter((_source_boundaries.ImportReference(3, target),))
        assert _source_boundaries.import_findings(
            references,
            layer,
            'source',
            forbidden_targets={'Blocked'},
            allow_descendants=descendants,
        ) == ([f'source:3: core: {expected} {target}'] if expected else [])
        assert list(references) == []

    @pytest.mark.parametrize('forbidden', (False, True))
    @pytest.mark.parametrize('descendants', (False, True))
    @pytest.mark.parametrize(
        'policy_name,target,exact_match,descendant_match',
        (
            ('pkg', 'pkg.child.leaf', False, True),
            ('pkg.child', 'pkg.child.leaf', False, True),
            ('pkg', 'pkg_extra.child', False, False),
            ('pkg.', 'pkg.child', False, False),
            ('pkg.', 'pkg..child', False, True),
            ('pkg', 'pkg.', False, True),
            ('', '.child', False, True),
            ('', '', True, True),
            ('.', '..child', False, True),
            ('pkg.child', 'pkg.child', True, True),
        ),
    )
    def test_literal_policy_names(
        self,
        tmp_path: Path,
        forbidden: bool,
        descendants: bool,
        policy_name: str,
        target: str,
        exact_match: bool,
        descendant_match: bool,
    ) -> None:
        """
        Preserve literal prefix matching, duplicate findings and input order.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Root used to construct policy without reading files.
        forbidden : bool
            Test forbidden ownership instead of an import allowlist.
        descendants : bool
            Enable Python dotted-descendant matching.
        policy_name : str
            Literal policy name, including directly constructed edge cases.
        target : str
            Imported target supplied by a native analyzer.
        exact_match, descendant_match : bool
            Expected matches under exact and dotted-descendant policies.
        """
        names = (policy_name, policy_name)
        layer = BoundaryLayer(
            'core',
            SourceCheckConfig(tmp_path, 'python-source', (), (), {}),
            None if forbidden else names,
            (),
            (),
        )
        matches = descendant_match if descendants else exact_match
        message = 'forbidden layer import' if forbidden else 'forbidden import'
        reject = matches if forbidden else not matches
        lines = (7, 3, 7)
        references = (
            _source_boundaries.ImportReference(line, target) for line in lines
        )
        assert _source_boundaries.import_findings(
            references,
            layer,
            'source',
            forbidden_targets=names if forbidden else (),
            allow_descendants=descendants,
        ) == (
            [f'source:{line}: core: {message} {target}' for line in lines]
            if reject
            else []
        )
        assert list(references) == []
        assert layer.allowed_imports == (None if forbidden else names)


class TestSymbolReporting:
    """
    Cover symbol reporting.

    Share exact matching, deduplication and order across native collectors.
    """

    @pytest.mark.parametrize('forbidden', ((), ('Blocked', 'Other')))
    def test_native_candidates_are_filtered_once_in_location_order(
        self,
        forbidden: tuple[str, ...],
    ) -> None:
        """
        Skip unused candidates or consume once with unique ordered findings.

        Parameters
        ----------
        forbidden : tuple[str, ...]
            Names explicitly forbidden by the boundary policy.
        """
        reference = _source_boundaries.SymbolReference
        observations = (
            reference(3, 'Other'),
            reference(2, 'Other'),
            reference(2, 'Blocked'),
            reference(2, 'Blocked'),
            reference(1, 'blocked'),
            reference(1, 'Allowed'),
        )
        candidates = iter(observations)
        assert _source_boundaries.symbol_findings(
            candidates,
            forbidden,
            'source',
            'Core',
        ) == (
            [
                'source:2: Core: forbidden symbol Blocked',
                'source:2: Core: forbidden symbol Other',
                'source:3: Core: forbidden symbol Other',
            ]
            if forbidden
            else []
        )
        assert list(candidates) == ([] if forbidden else list(observations))


# !SECTION
