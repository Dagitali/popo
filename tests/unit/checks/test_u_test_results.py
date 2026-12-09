"""
:mod:`tests.unit.checks.test_u_test_results` module.

Unit tests for :mod:`popo.checks.test_results`.

Notes
-----
Exercise strict report schema and configurable summary acceptance.
"""

from copy import deepcopy
from typing import cast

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

    @pytest.mark.parametrize('relaxed', (False, True), ids=('default', 'relaxed'))
    @pytest.mark.parametrize(
        'field,value,message',
        (
            *(
                (field, value, 'malformed native test counts')
                for field in (
                    'totalTestCount',
                    'passedTests',
                    'failedTests',
                    'skippedTests',
                )
                for value in (True, False, -1, '1', 1.0, None, ...)
            ),
            *(
                pytest.param(
                    'totalTestCount',
                    total,
                    'native test counts disagree with total',
                    id=f'inconsistent-total-{total}',
                )
                for total in (0, 2)
            ),
            *(
                pytest.param(
                    None,
                    value,
                    'malformed native test counts',
                    id=f'root-{type(value).__name__}',
                )
                for value in (None, cast(object, []), 'PRIVATE', 1, False)
            ),
            *(
                pytest.param(
                    'runtimeWarnings',
                    value,
                    'malformed native runtime warnings',
                    id=f'warnings-{type(value).__name__}',
                )
                for value in (False, 0, cast(object, {}), '', None)
            ),
        ),
    )
    def test_schema_and_arithmetic_cannot_be_relaxed(
        self,
        passing_result_summary: dict[str, object],
        relaxed_thresholds: dict[str, int],
        relaxed: bool,
        field: str | None,
        value: object,
        message: str,
    ) -> None:
        """
        Reject invalid native shapes and arithmetic under either policy.

        Counts must be present, nonnegative integers; booleans are invalid.
        Totals must equal the component sum, even with relaxed limits. Require
        a mapping root without disclosing its contents, and reject malformed
        false-like warning collections instead of treating them as clean
        evidence. Validation must preserve reports and both threshold policies.

        Parameters
        ----------
        passing_result_summary : dict[str, object]
            Fresh accepted native-summary mapping, isolated per scenario.
        relaxed_thresholds : dict[str, int]
            Explicit relaxed limits that cannot bypass schema or arithmetic.
        relaxed : bool
            Select relaxed limits instead of the default acceptance policy.
        field : str or None
            Native field to replace or remove; None supplies an invalid root.
        value : object
            Replacement field/root, or Ellipsis to remove a required count.
        message : str
            Complete redacted diagnostic, independent of native report values.
        """
        report: object = value
        if field is not None:
            summary = passing_result_summary | {field: value}
            if value is ...:
                del summary[field]
            report = summary
        inputs = (report, passing_result_summary, THRESHOLDS, relaxed_thresholds)
        before = deepcopy(inputs)
        policy = relaxed_thresholds if relaxed else THRESHOLDS
        assert xcode_summary(report, policy) == [message]
        assert inputs == before


# !SECTION
