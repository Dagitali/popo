"""
:mod:`tests.unit.checks.test_u_source_declarations` module.

Verify shared callable requirements and physical parameter layout.
"""

import pytest

from popo.checks._source_declarations import (
    CallableRequirements,
    ParameterSpan,
    ResultSection,
    parameter_lines,
)

# SECTION: TESTS


class TestCallableRequirementNormalization:
    """
    Cover callable requirement normalization.

    Select shared vocabulary after each language collects native evidence.
    """

    @pytest.mark.parametrize('exceptions', (False, True))
    @pytest.mark.parametrize(
        'returns,yields,section',
        (
            (False, False, ''),
            (True, False, 'Returns'),
            (False, True, 'Yields'),
            (True, True, 'Yields'),
        ),
    )
    def test_result_priority_and_independent_exception_requirements(
        self,
        returns: bool,
        yields: bool,
        exceptions: bool,
        section: ResultSection,
    ) -> None:
        """
        Keep generator priority and preserve the native exception flag.

        Parameters
        ----------
        returns : bool
            Whether the callable requires result documentation.
        yields : bool
            Whether the callable requires generator-result documentation.
        exceptions : bool
            Exception evidence or policy selected for the scenario.
        section : ResultSection
            Documentation section or required result kind under test.
        """
        result = CallableRequirements.from_observations(
            returns=returns,
            yields=yields,
            exceptions=exceptions,
        )
        assert result == CallableRequirements(section, exceptions)
        assert result.result_section == section
        assert result.exception_required is exceptions


class TestParameterLayout:
    """
    Cover parameter layout.

    Evaluate comparable spans while preserving native parameter discovery.
    """

    @pytest.mark.parametrize(
        'spans,expected',
        (
            ((), True),
            (((2, 2),), True),
            (((3, 3), (2, 2)), True),
            (((1, 1),), False),
            (((0, 0),), False),
            (((2, 3),), False),
            (((2, None),), False),
            (((2, 2), (2, 2)), False),
        ),
    )
    def test_distinct_single_line_spans_follow_the_declaration(
        self,
        spans: tuple[tuple[int, int | None], ...],
        expected: bool,
    ) -> None:
        """
        Accept unordered iterators and reject each physical-layout failure.

        Parameters
        ----------
        spans : tuple[tuple[int, int | None], ...]
            Physical parameter spans used in layout validation.
        expected : bool
            Expected result for the selected parameterized scenario.
        """
        assert (
            parameter_lines(
                1,
                (ParameterSpan(start, end) for start, end in spans),
            )
            is expected
        )


# !SECTION
