"""
:mod:`tests.unit.checks.test_u_apple_metadata` module.

Unit tests for :mod:`popo.checks.apple_metadata`.

Notes
-----
Exercise typed Apple metadata comparisons and native project selection.
"""

import pytest

from popo.checks.apple_metadata import _same

# SECTION: TESTS


class TestMetadataComparison:
    """Preserve exact native value types without invoking tools."""

    @pytest.mark.parametrize(
        'actual,expected,equal',
        (
            (False, 0, False),
            ([True], [1], False),
            ({'v': False}, {'v': 0}, False),
            ([], [1], False),
            ({'a': 1}, {'b': 1}, False),
            (1.5, 1.5, True),
        ),
    )
    def test_typed_comparison(
        self,
        actual: object,
        expected: object,
        equal: bool,
    ) -> None:
        """
        Distinguish Boolean, numeric and nested collection expectations.

        Parameters
        ----------
        actual, expected : object
            Native values and configured comparison values.
        equal : bool
            Exact recursive comparison result.
        """
        assert _same(actual, expected) is equal


# !SECTION
