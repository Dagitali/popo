"""
:mod:`tests.support.documentation` module.

Shared test support for documentation scenarios.

Notes
-----
Name independent markup interpreters used by documentation unit suites.
"""

from dataclasses import dataclass

from popo.checks._source_documentation import DocumentationInterpreter

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class DocumentationCase:
    """
    Pair native markup and policy identities with an evidence interpreter.

    Attributes
    ----------
    style : str
        Native markup identity, numpy or docc, used for intentional syntax
        and policy differences.
    domain : str
        Source-policy table associated with the native markup conventions.
    interpret : DocumentationInterpreter
        Native reader for text and the required result section. Construction
        does not interpret text or change any source or consumer policy.
    """

    style: str
    domain: str
    interpret: DocumentationInterpreter


# !SECTION
