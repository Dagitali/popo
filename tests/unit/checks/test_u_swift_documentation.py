"""
:mod:`tests.unit.checks.test_u_swift_documentation` module.

Unit tests for :mod:`popo.checks._swift_documentation`.

Notes
-----
Verify native DocC interpretation independently of source parsing and policy.
"""

# pylint: disable=protected-access

import pytest

from popo.checks import _swift_documentation
from popo.checks._source_documentation import CallableDocumentation

# SECTION: TESTS


class TestDocCInterpretation:
    """Preserve literal parameter names and content-bearing native fields."""

    @pytest.mark.parametrize(
        'text,names',
        (
            ('- Parameter `Value`: Input.', frozenset({'Value'})),
            ('- pArAmEtEr value: Input.', frozenset({'value'})),
            (
                '- Parameters:\n  - first: Input.\n  - `second`: Input.',
                frozenset({'first', 'second'}),
            ),
            ('Parameter value: ordinary prose.', frozenset()),
        ),
    )
    def test_parameter_notation(self, text: str, names: frozenset[str]) -> None:
        """
        Read singular or grouped fields without rewriting internal names.

        Parameters
        ----------
        text : str
            DocC markup or an ordinary-prose decoy.
        names : frozenset[str]
            Exact case-sensitive internal parameter names.
        """
        assert _swift_documentation._documentation(text, '') == CallableDocumentation(
            parameter_names=names,
        )


# !SECTION
