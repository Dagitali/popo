"""
:mod:`tests.unit.checks.test_u_release_reports` module.

Test supplied Apple artifact-report structure and consumer policy rules.
"""

from pathlib import Path

import pytest

from popo.checks import apple_artifact
from popo.config.release_contracts import load_release_config
from tests.support.release_contracts import artifact

# SECTION: TESTS


class TestReleaseReports:
    """Verify offline artifact claims with isolated consumer rules."""

    def test_absent_optional_team_and_present_false_debug_flag(
        self,
        release_consumer: Path,
    ) -> None:
        """
        Allow any valid team when unpinned and explicit Boolean false flags.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        """
        config = load_release_config(release_consumer, 'apple-artifact')
        del config.rules['team']
        report = artifact()
        report['signature']['teamIdentifier'] = 'ZYXWVUTSRQ'
        report['entitlements']['get-task-allow'] = False
        apple_artifact.validate_report(report, config.rules)

    @pytest.mark.parametrize(
        'section,key,value',
        (
            ('signature', 'verified', False),
            ('signature', 'verified', 1),
            ('signature', 'adhoc', True),
            ('signature', 'adhoc', 0),
            ('signature', 'teamIdentifier', 'bad'),
            ('signature', 'teamIdentifier', 'ZYXWVUTSRQ'),
            ('info', 'CFBundleIdentifier', 'private-value'),
            ('info', 'CFBundleSupportedPlatforms', ['iPhoneSimulator']),
            ('info', 'CFBundleSupportedPlatforms', ['MacOSX', 'iPhoneOS']),
            ('info', 'LSMinimumSystemVersion', '27.1'),
            ('info', 'StorageMode', 'cloud'),
            ('entitlements', 'app-sandbox', 1),
            ('entitlements', 'app-sandbox', False),
            ('entitlements', 'get-task-allow', True),
            ('entitlements', 'get-task-allow', 'true'),
            ('entitlements', 'get-task-allow', 1),
            ('entitlements', 'cloud-services', []),
        ),
    )
    def test_artifact_report_contracts(
        self,
        release_consumer: Path,
        section: str,
        key: str,
        value: object,
    ) -> None:
        """
        Reject wrong metadata, profiles, teams, and debug entitlement types.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        section : str
            Supplied report section containing the field under test.
        key : str
            Exact report or entitlement key receiving the replacement value.
        value : object
            Case-specific replacement retaining its native type for contract
            validation.
        """
        config = load_release_config(release_consumer, 'apple-artifact')
        report = artifact()
        report[section][key] = value
        with pytest.raises(ValueError):
            apple_artifact.validate_report(report, config.rules)

    @pytest.mark.parametrize('value', (None, [], 1, 'CloudKit', ['Other'], [1]))
    def test_cloud_membership(
        self,
        release_consumer: Path,
        value: object,
    ) -> None:
        """
        Require actual string-array membership rather than substring matches.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        value : object
            Case-specific replacement retaining its native type for contract
            validation.
        """
        config = load_release_config(release_consumer, 'apple-artifact')
        report = artifact()
        report['variant'] = report['info']['StorageMode'] = 'cloud'
        report['entitlements']['cloud-services'] = value
        with pytest.raises(ValueError):
            apple_artifact.validate_report(report, config.rules, 'cloud')
        report['entitlements']['cloud-services'] = ['CloudKit']
        apple_artifact.validate_report(report, config.rules, 'cloud')

    @pytest.mark.parametrize('value', (None, [], True, 2))
    @pytest.mark.parametrize(
        'field,message',
        [
            (None, 'artifact report must be an object'),
            ('info', 'artifact report sections must be objects'),
            ('entitlements', 'artifact report sections must be objects'),
            ('signature', 'artifact report sections must be objects'),
            ('schemaVersion', 'unsupported artifact report schema'),
            ('variant', 'artifact variant differs'),
        ],
    )
    def test_malformed_report_sections(
        self,
        release_consumer: Path,
        value: object,
        field: str | None,
        message: str,
    ) -> None:
        """
        Reject malformed top-level report and section structures.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        value : object
            Case-specific replacement retaining its native type for contract
            validation.
        field : str | None
            Record/report field receiving the selected mutation, or None for
            the whole document.
        message : str
            Exact expected owned diagnostic, distinct from private input
            contents.
        """
        config = load_release_config(release_consumer, 'apple-artifact')
        if field is None:
            report = value
        else:
            report = artifact()
            report[field] = value
        with pytest.raises(ValueError, match=f'^{message}$'):
            apple_artifact.validate_report(report, config.rules)


# !SECTION
