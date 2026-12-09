"""
:mod:`tests.unit.test_u_coverage` module.

Unit tests for :mod:`popo.coverage`.

Notes
-----
Protect coverage selection, counts, duplicate handling and output privacy.
"""

import json
from copy import deepcopy

import pytest

from popo.coverage import Metric, document, markdown, summarize
from tests.support.coverage import export_report

# SECTION: FIXTURES


@pytest.fixture(name='metric_names')
def metric_names_fixture(
    adapter: str,
) -> tuple[str, ...]:
    """
    Supply the complete ordered metric contract for each export adapter.

    Parameters
    ----------
    adapter : str
        Explicitly parameterized LLVM or Xcode export adapter.

    Returns
    -------
    tuple[str, ...]
        Expected public metric names, independent of normalization output.
        LLVM reports lines, functions and regions; Xcode reports only lines.
    """
    return ('lines', 'functions', 'regions') if adapter == 'llvm' else ('lines',)


# !SECTION


# SECTION: TESTS


@pytest.mark.parametrize('adapter', ('llvm', 'xccov'))
class TestCoverage:
    """Exercise normalization and exported-input reads without native tools."""

    @pytest.mark.parametrize('reverse', (False, True))
    def test_duplicate_contracts_are_adapter_specific(
        self,
        adapter: str,
        reverse: bool,
        metric_names: tuple[str, ...],
    ) -> None:
        """
        Add LLVM blocks and select best Xcode file coverage in either order.

        Parameters
        ----------
        adapter : str
            Explicitly parameterized LLVM or Xcode export adapter.
        reverse : bool
            Whether to reverse the target/block discovery order.
        metric_names : tuple[str, ...]
            Complete ordered metric contract for the selected adapter.
        """
        rows = [('App/File.swift', 10, 100), ('App/File.swift', 40, 100)]
        summary = summarize(
            export_report(adapter, rows[::-1] if reverse else rows),
            adapter,
            ('**/App/**/*.swift',),
        )
        assert summary.files == 1
        expected = Metric(50, 200) if adapter == 'llvm' else Metric(40, 100)
        assert summary.metrics == tuple((name, expected) for name in metric_names)

    @pytest.mark.parametrize('reverse', (False, True))
    def test_interleaved_duplicates_keep_distinct_file_counts(
        self,
        adapter: str,
        reverse: bool,
        metric_names: tuple[str, ...],
    ) -> None:
        """
        Aggregate repeated paths without confusing records with source files.

        Parameters
        ----------
        adapter : str
            Explicitly parameterized LLVM or Xcode export adapter.
        reverse : bool
            Whether records arrive in reverse block or target order.
        metric_names : tuple[str, ...]
            Complete ordered metric contract for the selected adapter.
        """
        rows = [
            ('App/A.swift', 10, 100),
            ('App/B.swift', 4, 20),
            ('App/A.swift', 40, 100),
            ('App/A.swift', 40, 100),
            ('App/B.swift', 6, 20),
            ('App/B.swift', 3, 20),
            ('App/A.swift', 0, 100),
        ]
        summary = summarize(
            export_report(adapter, rows[::-1] if reverse else rows),
            adapter,
            ('**/*.swift',),
        )
        assert summary.files == 2
        expected = Metric(103, 460) if adapter == 'llvm' else Metric(46, 120)
        assert summary.metrics == tuple((name, expected) for name in metric_names)

    def test_missing_selection_is_unavailable(
        self,
        adapter: str,
    ) -> None:
        """
        Keep absent selected sources distinct from measured zero coverage.

        Parameters
        ----------
        adapter : str
            Explicitly parameterized LLVM or Xcode export adapter.
        """
        with pytest.raises(ValueError, match='measurement unavailable'):
            summarize(export_report(adapter, []), adapter, ('**/*.swift',))

    def test_selection_exclusion_and_private_outputs(
        self,
        adapter: str,
        metric_names: tuple[str, ...],
    ) -> None:
        """
        Exclude generated/test records before reading their metrics.

        Parameters
        ----------
        adapter : str
            Explicitly parameterized LLVM or Xcode export adapter.
        metric_names : tuple[str, ...]
            Complete ordered metric contract for the selected adapter.
        """
        rows = [
            ('PRIVATE/App/Domain/A.swift', 1, 4),
            ('PRIVATE/App/Domain/Nested/B.swift', 2, 6),
            ('PRIVATE/DerivedSources/App/Domain/C.swift', 100, 100),
            ('PRIVATE/App/Tests/D.swift', 100, 100),
            ('PRIVATE/App/Domain/notes.txt', 100, 100),
        ]
        report = export_report(adapter, rows)
        groups = report['data' if adapter == 'llvm' else 'targets']
        assert isinstance(groups, list)
        for group, (path, _, _) in zip(groups[2:], rows[2:], strict=True):
            group['files'] = [{'filename' if adapter == 'llvm' else 'path': path}]
        before = deepcopy(report)
        summary = summarize(
            report,
            adapter,
            ('**/App/Domain/**/*.swift',),
            ('**/DerivedSources/**',),
        )
        assert summary.files == 2
        data = document(summary)
        assert data == {
            'schema_version': 1,
            'adapter': adapter,
            'files': 2,
            'metrics': {
                name: {'covered': 3, 'total': 10, 'percent': 30.0}
                for name in metric_names
            },
        }
        assert markdown(summary) == (
            '# Coverage\n\n'
            '| Metric | Covered | Total | Percent |\n'
            '| --- | ---: | ---: | ---: |\n'
            + ''.join(f'| {name} | 3 | 10 | 30.0% |\n' for name in metric_names)
        )
        assert 'PRIVATE' not in markdown(summary) + json.dumps(data)
        assert report == before

    @pytest.mark.parametrize('zero', (None, 'allow', 'reject'))
    def test_zero_coverage_remains_available(
        self,
        adapter: str,
        metric_names: tuple[str, ...],
        zero: str | None,
    ) -> None:
        """
        Keep measured zero-percent data available under every total policy.

        Parameters
        ----------
        adapter : str
            Explicitly parameterized LLVM or Xcode export adapter.
        metric_names : tuple[str, ...]
            Complete ordered metric contract for the selected adapter.
        zero : str or None
            Explicit override or adapter-default zero-total policy.
        """
        report = export_report(adapter, [('App/Empty.swift', 0, 5)])
        before = deepcopy(report)
        measured = summarize(report, adapter, ('**/*.swift',), zero_total=zero)
        assert measured.files == 1
        assert measured.metrics == tuple((name, Metric(0, 5)) for name in metric_names)
        assert '| lines | 0 | 5 | 0.0% |' in markdown(measured)
        assert report == before

    @pytest.mark.parametrize('zero', (None, 'allow', 'reject'))
    def test_zero_totals_are_explicit(
        self,
        adapter: str,
        zero: str | None,
    ) -> None:
        """
        Preserve adapter defaults and distinguish empty from zero-percent data.

        Parameters
        ----------
        adapter : str
            Explicitly parameterized LLVM or Xcode export adapter.
        zero : str or None
            Explicit override or adapter-default zero-total policy.
        """
        report = export_report(adapter, [('App/Empty.swift', 0, 0)])
        before = deepcopy(report)
        rejects = zero == 'reject' or (zero is None and adapter == 'xccov')
        if rejects:
            with pytest.raises(ValueError, match='no executable'):
                summarize(report, adapter, ('**/*.swift',), zero_total=zero)
        else:
            summary = summarize(report, adapter, ('**/*.swift',), zero_total=zero)
            assert '| lines | 0 | 0 | 0.0% |' in markdown(summary)
        assert report == before


class TestNativeCoverage:
    """Preserve distinct LLVM and Xcode duplicate-record contracts."""

    def test_inconsistent_xcode_denominators_fail(self) -> None:
        """Reject conflicting totals instead of silently choosing one."""
        report = export_report(
            'xccov',
            [('App/File.swift', 1, 2), ('App/File.swift', 2, 3)],
        )
        before = deepcopy(report)
        with pytest.raises(ValueError, match='inconsistent duplicate'):
            summarize(report, 'xccov', ('**/App/**/*.swift',))
        assert report == before

    def test_llvm_duplicates_preserve_independent_metrics(self) -> None:
        """Sum each LLVM metric independently across repeated file records."""
        report = {
            'data': [
                {
                    'files': [
                        {
                            'filename': 'App/A.swift',
                            'summary': {
                                'lines': {'covered': 1, 'count': 2},
                                'functions': {'covered': 3, 'count': 4},
                                'regions': {'covered': 5, 'count': 6},
                            },
                        },
                        {
                            'filename': 'App/A.swift',
                            'summary': {
                                'lines': {'covered': 7, 'count': 8},
                                'functions': {'covered': 9, 'count': 10},
                                'regions': {'covered': 11, 'count': 12},
                            },
                        },
                    ],
                },
            ],
        }
        before = deepcopy(report)
        summary = summarize(report, 'llvm', ('**/*.swift',))
        assert summary.files == 1
        assert summary.metrics == (
            ('lines', Metric(8, 10)),
            ('functions', Metric(12, 14)),
            ('regions', Metric(16, 18)),
        )
        assert report == before

    @pytest.mark.parametrize(
        'rows,message',
        (
            (
                [('App/A.swift', 2, 3), ('App/A.swift', 1, 2)],
                'inconsistent duplicate coverage totals',
            ),
            (
                [
                    ('App/A.swift', 1, 2),
                    ('App/A.swift', 2, 3),
                    ('App/B.swift', -1, 2),
                ],
                'invalid coverage count arithmetic',
            ),
        ),
        ids=('lower-covered-conflict', 'later-invalid-count'),
    )
    def test_xcode_conflicts_preserve_record_validation_precedence(
        self,
        rows: list[tuple[str, int, int]],
        message: str,
    ) -> None:
        """
        Validate every record before reporting a duplicate denominator error.

        Parameters
        ----------
        rows : list[tuple[str, int, int]]
            Conflicting duplicates with an optional later malformed record.
        message : str
            Exact error expected under the established validation precedence.
        """
        with pytest.raises(ValueError, match=f'^{message}$'):
            summarize(export_report('xccov', rows), 'xccov', ('**/*.swift',))


# !SECTION
