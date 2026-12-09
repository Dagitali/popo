"""
:mod:`tests.unit.checks.test_u_apple_ci` module.

Unit tests for :mod:`popo.checks.apple_ci`.

Notes
-----
Cover strict declarations, matrix constraints, and confined input handling.
"""

from copy import deepcopy
from pathlib import Path
from typing import Any, Literal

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

    @pytest.mark.parametrize(
        'update,expanded,profiles',
        (
            pytest.param('none', False, None, id='ordinary'),
            pytest.param(
                'none',
                True,
                (('compact', '26.0'), ('dual', '26.1'), ('tablet', '26.2')),
                id='expanded',
            ),
            pytest.param(
                'compiler',
                False,
                (('compact', '28.1'), ('tablet', '28.1')),
                id='updated-ordinary',
            ),
            pytest.param(
                'compiler',
                True,
                (('compact', '26.0'), ('dual', '26.1'), ('tablet', '28.1')),
                id='updated-expanded',
            ),
            pytest.param('omit-row', False, None, id='reduced-ordinary'),
            pytest.param(
                'omit-row',
                True,
                (('dual', '26.1'), ('tablet', '26.2')),
                id='reduced-expanded',
            ),
        ),
    )
    def test_resolved_contracts_preserve_versions_rows_and_inputs(
        self,
        apple_ci_consumer: Path,
        expected_ci_document: dict[str, Any],
        update: Literal['none', 'compiler', 'omit-row'],
        expanded: bool,
        profiles: tuple[tuple[str, str], ...] | None,
    ) -> None:
        """
        Preserve ordered layouts, independent versions, rules, and input bytes.

        Use declaration values without a fixed compiler or runtime policy.
        Ordinary and expanded coverage remain distinct, and an explicit list
        may omit optional rows without inferring a required group size.
        Compare complete independent documents and preserve loaded rules as
        well as all consumer inputs during loading, resolution, and validation.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit groups, versions, and confined files.
        expected_ci_document : dict[str, Any]
            Independent complete versions and compile/ordinary verify rows.
        update : {'none', 'compiler', 'omit-row'}
            Retain declarations, update compiler/runtime aliases, or remove one
            optional expanded-coverage row.
        expanded : bool
            Select configured expanded coverage instead of ordinary coverage.
        profiles : tuple[tuple[str, str], ...] or None
            Independent ordered iOS profile/OS expectations, or None to retain
            the fixture's ordinary rows. The macOS host remains unchanged.
        """
        source = apple_ci_consumer / 'ci.toml'
        content = source.read_text(encoding='utf-8')
        if update == 'compiler':
            assert content.count('26.2') == 2
            source.write_text(content.replace('26.2', '28.1'), encoding='utf-8')
            (apple_ci_consumer / '.swift-version').write_text(
                '6.5.1\n',
                encoding='utf-8',
            )
            expected_ci_document['versions'].update(
                {'swift-version': '6.5.1', 'xcode-version': '28.1'},
            )
        elif update == 'omit-row':
            original = '"compact:minimum", '
            assert content.count(original) == 1
            source.write_text(content.replace(original, '', 1), encoding='utf-8')
            # Removing one valid row is intentionally valid, independent of
            # group size.
        if profiles is not None:
            expected_ci_document['matrices']['verify'] = [
                {'platform': 'iOS', 'profile': profile, 'os': os_version}
                for profile, os_version in profiles
            ] + [{'platform': 'macOS', 'profile': 'host', 'os': ''}]
        before = snapshot_files(apple_ci_consumer)
        config = load_apple_ci_config(apple_ci_consumer)
        rules_before = deepcopy(config.rules)
        assert resolve(config, expanded=expanded) == expected_ci_document
        assert validate(config) == []
        assert config.rules == rules_before
        assert snapshot_files(apple_ci_consumer) == before


# !SECTION
