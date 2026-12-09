"""
:mod:`tests.support.source_checks` module.

Shared test support for source checks scenarios.

Notes
-----
Share independent Python and Swift source-check cases across unit suites.
"""

from collections.abc import Callable
from dataclasses import dataclass

import pytest

from popo.checks import (
    _python_declarations,
    _swift_declarations,
    python_source,
    swift_source,
)
from popo.checks._source_declarations import DeclarationRecord, SourceFacts
from popo.config.source_checks import SourceCheckConfig

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class SourceCase:
    """
    Name one language's source-policy inputs, validator, and collector.

    Attributes
    ----------
    domain : str
        Explicit opt-in policy table used to load source-check configuration.
    filename : str
        Synthetic source filename retaining the selected language's suffix.
    validate : collections.abc.Callable[[SourceCheckConfig], list[str]]
        Native read-only validator. Constructing a case never invokes it;
        tests retain responsibility for isolated inputs and configuration.
    parse : collections.abc.Callable[[str], SourceFacts[DeclarationRecord]]
        Native collector returning shared facts with fresh native records.
        Construction performs no analysis; parsing does not execute sources.
    """

    domain: str
    filename: str
    validate: Callable[[SourceCheckConfig], list[str]]
    parse: Callable[[str], SourceFacts[DeclarationRecord]]


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(
    name='source_case',
    params=('python', 'swift'),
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
        SourceCase(
            'python-source',
            'sample.py',
            python_source.validate,
            _python_declarations.parse,
        )
        if request.param == 'python'
        else SourceCase(
            'swift-source',
            'sample.swift',
            swift_source.validate,
            _swift_declarations.parse,
        )
    )


# !SECTION
