"""
:mod:`tests.unit.checks.test_u_apple_ci` module.

Cover strict declarations, matrix constraints, and confined input handling.
"""

from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from popo.checks.apple_ci import resolve, validate
from popo.config.apple_ci import load_apple_ci_config
from tests.support.files import snapshot_files

# SECTION: FIXTURES


@pytest.fixture(name='expected_ci_document')
def expected_ci_document_fixture() -> dict[str, Any]:
    """
    Specify complete ordinary matrices independently of loaded configuration.

    Returns
    -------
    dict[str, Any]
        Fresh version and matrix expectations with literal ordering and empty
        OS strings for generic selectors; no declarations are read or parsed.
    """
    return {
        'versions': {
            'minimum-macos-version': '26.0.1',
            'xcode-version': '26.2',
            'swift-version': '6.2.1',
        },
        'matrices': {
            'compile': [
                {'platform': 'macOS', 'profile': 'host', 'os': ''},
                {'platform': 'iOS', 'profile': 'generic', 'os': ''},
            ],
            'verify': [
                {'platform': 'iOS', 'profile': 'compact', 'os': '26.2'},
                {'platform': 'iOS', 'profile': 'tablet', 'os': '26.2'},
                {'platform': 'macOS', 'profile': 'host', 'os': ''},
            ],
        },
    }


# !SECTION


# SECTION: TESTS


class TestAppleCI:
    """Verify offline Apple CI policy contracts with isolated fixtures."""

    def test_compiler_and_alias_updates_propagate(
        self,
        apple_ci_consumer: Path,
        expected_ci_document: dict[str, Any],
    ) -> None:
        """
        Use declaration values without a fixed compiler or runtime policy.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        expected_ci_document : dict[str, Any]
            Complete independent versions and rows before the explicit update.
        """
        source = apple_ci_consumer / 'ci.toml'
        content = source.read_text(encoding='utf-8')
        assert content.count('26.2') == 2
        source.write_text(content.replace('26.2', '28.1'), encoding='utf-8')
        (apple_ci_consumer / '.swift-version').write_text('6.5.1\n', encoding='utf-8')
        expected_ci_document['versions'].update(
            {'swift-version': '6.5.1', 'xcode-version': '28.1'},
        )
        expected_ci_document['matrices']['verify'] = [
            {'platform': 'iOS', 'profile': 'compact', 'os': '28.1'},
            {'platform': 'iOS', 'profile': 'tablet', 'os': '28.1'},
            {'platform': 'macOS', 'profile': 'host', 'os': ''},
        ]
        config = load_apple_ci_config(apple_ci_consumer)
        rules_before = deepcopy(config.rules)
        before = snapshot_files(apple_ci_consumer)
        assert resolve(config) == expected_ci_document
        assert config.rules == rules_before
        assert snapshot_files(apple_ci_consumer) == before

    @pytest.mark.parametrize('expanded', (False, True))
    def test_resolve_readonly(
        self,
        apple_ci_consumer: Path,
        expanded: bool,
        expected_ci_document: dict[str, Any],
    ) -> None:
        """
        Preserve order, distinct layouts, independent versions, and input
        bytes.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        expanded : bool
            Select configured expanded coverage instead of ordinary coverage.
        expected_ci_document : dict[str, Any]
            Independent complete document specifying verify row counts and
            every version, platform, profile, and OS string.
        """
        if expanded:
            expected_ci_document['matrices']['verify'] = [
                {'platform': 'iOS', 'profile': 'compact', 'os': '26.0'},
                {'platform': 'iOS', 'profile': 'dual', 'os': '26.1'},
                {'platform': 'iOS', 'profile': 'tablet', 'os': '26.2'},
                {'platform': 'macOS', 'profile': 'host', 'os': ''},
            ]
        before = snapshot_files(apple_ci_consumer)
        config = load_apple_ci_config(apple_ci_consumer)
        rules_before = deepcopy(config.rules)
        assert resolve(config, expanded=expanded) == expected_ci_document
        assert validate(config) == []
        assert config.rules == rules_before
        assert snapshot_files(apple_ci_consumer) == before

    def test_coverage_can_omit_optional_rows(
        self,
        apple_ci_consumer: Path,
        expected_ci_document: dict[str, Any],
    ) -> None:
        """
        Permit a smaller explicit coverage list without inferring group size.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Independent consumer containing valid ordinary and expanded rows.
        expected_ci_document : dict[str, Any]
            Complete versions and compile expectations retained unchanged.
        """
        source = apple_ci_consumer / 'ci.toml'
        content = source.read_text(encoding='utf-8')
        original = '"compact:minimum", '
        assert content.count(original) == 1
        source.write_text(content.replace(original, '', 1), encoding='utf-8')
        # Removing one valid row is intentionally valid, independent of group size.
        expected_ci_document['matrices']['verify'] = [
            {'platform': 'iOS', 'profile': 'dual', 'os': '26.1'},
            {'platform': 'iOS', 'profile': 'tablet', 'os': '26.2'},
            {'platform': 'macOS', 'profile': 'host', 'os': ''},
        ]
        config = load_apple_ci_config(apple_ci_consumer)
        rules_before = deepcopy(config.rules)
        before = snapshot_files(apple_ci_consumer)
        assert resolve(config, expanded=True) == expected_ci_document
        assert validate(config) == []
        assert config.rules == rules_before
        assert snapshot_files(apple_ci_consumer) == before


# !SECTION
