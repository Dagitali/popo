"""
:mod:`tests.unit.checks.test_u_source_declarations` module.

Unit tests for :mod:`popo.checks._source_declarations`.

Notes
-----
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

    @pytest.mark.parametrize('declaration_line', (1, 7, 100))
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
        declaration_line: int,
        spans: tuple[tuple[int, int | None], ...],
        expected: bool,
    ) -> None:
        """
        Accept unordered iterators and reject each physical-layout failure.

        Preserve layout decisions when the declaration and all spans move
        together, including missing endpoints and invalid earlier positions.

        Parameters
        ----------
        declaration_line : int
            One-based declaration location to which each case is translated.
        spans : tuple[tuple[int, int | None], ...]
            Physical parameter spans relative to a declaration on line one.
        expected : bool
            Expected result for the selected parameterized scenario.
        """
        offset = declaration_line - 1
        parameters = (
            ParameterSpan(start + offset, None if end is None else end + offset)
            for start, end in spans
        )
        assert parameter_lines(declaration_line, parameters) is expected


# !SECTION
