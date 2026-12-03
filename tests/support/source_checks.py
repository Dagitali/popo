"""
:mod:`tests.support.source_checks` module.

Share independent Python and Swift source-check cases across unit suites.
"""

from collections.abc import Callable
from dataclasses import dataclass

import pytest

from popo.checks import python_source, swift_source
from popo.config.source_checks import SourceCheckConfig

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class SourceCase:
    """
    Name one language's independent source-policy inputs and validator.

    Attributes
    ----------
    domain : str
        Explicit opt-in policy table used to load source-check configuration.
    filename : str
        Synthetic source filename retaining the selected language's suffix.
    validate : collections.abc.Callable[[SourceCheckConfig], list[str]]
        Native read-only validator. Constructing a case never invokes it;
        tests retain responsibility for isolated inputs and configuration.
    """

    domain: str
    filename: str
    validate: Callable[[SourceCheckConfig], list[str]]


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(
    name='source_case',
    params=['python', 'swift'],
)
def source_case_fixture(
    request: pytest.FixtureRequest,
) -> SourceCase:
    """
    Select independent language cases sharing discovery and limit rules.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Pytest request carrying the selected fixture parameter.

    Returns
    -------
    SourceCase
        Native source policy/parser helpers for the selected language.
    """
    return (
        SourceCase('python-source', 'sample.py', python_source.validate)
        if request.param == 'python'
        else SourceCase('swift-source', 'sample.swift', swift_source.validate)
    )


# !SECTION
