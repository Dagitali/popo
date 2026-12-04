"""
:mod:`tests.unit.checks.test_u_test_results` module.

Exercise strict report schema and configurable summary acceptance.
"""

from copy import deepcopy

import pytest

from popo.checks.test_results import xcode_summary
from popo.config.test_results import THRESHOLDS

# SECTION: FIXTURES


@pytest.fixture(name='relaxed_thresholds')
def relaxed_thresholds_fixture() -> dict[str, int]:
    """
    Supply fresh relaxed acceptance limits without weakening schema rules.

    Returns
    -------
    dict[str, int]
        Zero minimum counts and maximum counts of one for failures, skips and
        warnings. Arithmetic and input-shape requirements remain mandatory.
    """
    return THRESHOLDS | {
        'minimum-tests': 0,
        'minimum-passed': 0,
        'maximum-failed': 1,
        'maximum-skipped': 1,
        'maximum-warnings': 1,
    }


# !SECTION


# SECTION: TESTS


class TestResultAdapter:
    """Validate the named report schema without echoing native payloads."""

    @pytest.mark.parametrize(
        'changes,thresholds',
        (
            (
                {'totalTestCount': 0, 'passedTests': 0},
                ('minimum-tests', 'minimum-passed'),
            ),
            (
                {'passedTests': 0, 'failedTests': 1},
                ('minimum-passed', 'maximum-failed'),
            ),
            ({'totalTestCount': 2, 'failedTests': 1}, ('maximum-failed',)),
            ({'totalTestCount': 2, 'skippedTests': 1}, ('maximum-skipped',)),
            (
                {'runtimeWarnings': [{'message': 'PRIVATE BALANCE'}]},
                ('maximum-warnings',),
            ),
        ),
    )
    def test_acceptance_is_consumer_configurable(
        self,
        passing_result_summary: dict[str, object],
        relaxed_thresholds: dict[str, int],
        changes: dict[str, object],
        thresholds: tuple[str, ...],
    ) -> None:
        """
        Reject all threshold violations and permit an explicit relaxed policy.

        Parameters
        ----------
        passing_result_summary : dict[str, object]
            Fresh accepted native-summary mapping, isolated per scenario.
        relaxed_thresholds : dict[str, int]
            Fresh acceptance limits allowing each selected violation.
        changes : dict[str, object]
            Count or warning replacements introducing acceptance violations.
        thresholds : tuple[str, ...]
            Every failing acceptance setting, in diagnostic order.
        """
        report = passing_result_summary | changes
        before = deepcopy((report, THRESHOLDS, relaxed_thresholds))
        findings = xcode_summary(report, THRESHOLDS)
        assert findings == [
            f'{threshold} acceptance threshold not satisfied'
            for threshold in thresholds
        ]
        assert 'PRIVATE BALANCE' not in str(findings)
        assert xcode_summary(report, relaxed_thresholds) == []
        assert (report, THRESHOLDS, relaxed_thresholds) == before

    @pytest.mark.parametrize(
        'field',
        ('totalTestCount', 'passedTests', 'failedTests', 'skippedTests'),
    )
    @pytest.mark.parametrize('value', (True, False, -1, '1', 1.0, None, ...))
    def test_counts_are_required_nonnegative_integers(
        self,
        passing_result_summary: dict[str, object],
        field: str,
        value: object,
    ) -> None:
        """
        Reject malformed or missing counts before arithmetic acceptance.

        Parameters
        ----------
        passing_result_summary : dict[str, object]
            Fresh accepted native-summary mapping, isolated per scenario.
        field : str
            Required native count field selected for mutation.
        value : object
            Malformed value or the sentinel selecting field removal.
        """
        if value is ...:
            del passing_result_summary[field]
        else:
            passing_result_summary[field] = value
        assert xcode_summary(passing_result_summary, THRESHOLDS) == [
            'malformed native test counts',
        ]

    @pytest.mark.parametrize('total', (0, 2))
    def test_inconsistent_totals_are_not_threshold_overrides(
        self,
        passing_result_summary: dict[str, object],
        relaxed_thresholds: dict[str, int],
        total: int,
    ) -> None:
        """
        Always require internally consistent counts even with relaxed limits.

        Parameters
        ----------
        passing_result_summary : dict[str, object]
            Fresh accepted native-summary mapping, isolated per scenario.
        relaxed_thresholds : dict[str, int]
            Explicit relaxed policy that cannot bypass count arithmetic.
        total : int
            Total below or above the sum of the component counts.
        """
        passing_result_summary['totalTestCount'] = total
        assert xcode_summary(passing_result_summary, relaxed_thresholds) == [
            'native test counts disagree with total',
        ]

    @pytest.mark.parametrize('root', (None, [], 'PRIVATE', 1, False))
    def test_invalid_root_is_redacted(
        self,
        root: object,
    ) -> None:
        """
        Require a mapping and avoid including invalid root contents.

        Parameters
        ----------
        root : object
            Invalid JSON root supplied directly to the named adapter.
        """
        assert xcode_summary(root, THRESHOLDS) == ['malformed native test counts']

    @pytest.mark.parametrize('warnings', (False, 0, {}, '', None))
    def test_warning_collections_must_be_lists(
        self,
        passing_result_summary: dict[str, object],
        warnings: object,
    ) -> None:
        """
        Do not treat malformed false-like warning fields as clean evidence.

        Parameters
        ----------
        passing_result_summary : dict[str, object]
            Fresh accepted native-summary mapping, isolated per scenario.
        warnings : object
            Malformed false-like warning value that must not count as clean
            evidence.
        """
        assert xcode_summary(
            passing_result_summary | {'runtimeWarnings': warnings},
            THRESHOLDS,
        ) == [
            'malformed native runtime warnings',
        ]


# !SECTION
