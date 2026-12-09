"""
:mod:`tests.unit.checks.test_u_apple_artifact` module.

Unit tests for :mod:`popo.checks.apple_artifact`.

Notes
-----
Test supplied Apple artifact-report structure and consumer policy rules.
"""

import tomllib
from contextlib import nullcontext
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

import pytest

from popo.checks import apple_artifact
from tests.support.release_contracts import POLICY, artifact

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class ArtifactReportCase:
    """
    Validate supplied claims while protecting both input object graphs.

    Attributes
    ----------
    rules : dict[str, Any]
        Fresh trusted fixture policy, parsed without consumer configuration
        discovery or schema validation; those have separate test suites.
    """

    rules: dict[str, Any]

    def __call__(self, report: object, variant: str | None = None) -> None:
        """
        Check one report and preserve inputs even when validation fails.

        Parameters
        ----------
        report : object
            Supplied report, including deliberately malformed JSON values.
        variant : str or None, optional
            Explicit expected profile variant, if selected by the caller.

        Raises
        ------
        ValueError, TypeError, KeyError, RecursionError
            The report or its required claims violate the contract.
        AssertionError
            Validation changed the report or consumer rules.
        """
        original_report, original_rules = deepcopy((report, self.rules))
        try:
            apple_artifact.validate_report(report, self.rules, variant)
        finally:
            assert report == original_report
            assert self.rules == original_rules


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='artifact_case')
def artifact_case_fixture() -> ArtifactReportCase:
    """
    Return independent in-memory rules for report validation.

    Returns
    -------
    ArtifactReportCase
        Read-only validation guard with freshly parsed trusted policy data.
    """
    return ArtifactReportCase(tomllib.loads(POLICY)['tool']['popo']['apple-artifact'])


# !SECTION


# SECTION: TESTS


class TestReleaseReports:
    """Verify offline artifact claims with isolated consumer rules."""

    def test_absent_optional_team_and_present_false_debug_flag(
        self,
        artifact_case: ArtifactReportCase,
    ) -> None:
        """
        Allow any valid team when unpinned and explicit Boolean false flags.

        Parameters
        ----------
        artifact_case : ArtifactReportCase
            Independent in-memory rules and input-preservation assertions.
        """
        del artifact_case.rules['team']
        report = artifact()
        report['signature']['teamIdentifier'] = 'ZYXWVUTSRQ'
        report['entitlements']['get-task-allow'] = False
        artifact_case(report)

    @pytest.mark.parametrize(
        'section,key,value,message',
        tuple(
            (section, key, value, message)
            for message, cases in (
                (
                    'report requires successful non-ad-hoc signature verification',
                    (
                        ('signature', 'verified', False),
                        ('signature', 'verified', 1),
                        ('signature', 'adhoc', True),
                        ('signature', 'adhoc', 0),
                    ),
                ),
                (
                    'report requires a valid signing team',
                    (('signature', 'teamIdentifier', 'bad'),),
                ),
                (
                    'signing team differs',
                    (('signature', 'teamIdentifier', 'ZYXWVUTSRQ'),),
                ),
                (
                    'unsupported platform/variant profile',
                    (('info', 'CFBundleSupportedPlatforms', ['iPhoneSimulator']),),
                ),
                (
                    'report requires one platform',
                    (('info', 'CFBundleSupportedPlatforms', ['MacOSX', 'iPhoneOS']),),
                ),
                (
                    'required metadata or entitlement differs',
                    (
                        ('info', 'CFBundleIdentifier', 'private-value'),
                        ('info', 'LSMinimumSystemVersion', '27.1'),
                        ('info', 'StorageMode', 'cloud'),
                        ('entitlements', 'app-sandbox', 1),
                        ('entitlements', 'app-sandbox', False),
                    ),
                ),
                (
                    'disallowed metadata or entitlement value',
                    (
                        ('entitlements', 'get-task-allow', True),
                        ('entitlements', 'get-task-allow', 'true'),
                        ('entitlements', 'get-task-allow', 1),
                    ),
                ),
                (
                    'forbidden metadata or entitlement is present',
                    (('entitlements', 'cloud-services', []),),
                ),
            )
            for section, key, value in cases
        ),
    )
    def test_artifact_report_contracts(
        self,
        artifact_case: ArtifactReportCase,
        section: str,
        key: str,
        value: object,
        message: str,
    ) -> None:
        """
        Reject wrong metadata, profiles, teams, and debug entitlement types.

        Parameters
        ----------
        artifact_case : ArtifactReportCase
            Independent in-memory rules and input-preservation assertions.
        section : str
            Supplied report section containing the field under test.
        key : str
            Exact report or entitlement key receiving the replacement value.
        value : object
            Case-specific replacement retaining its native type for contract
            validation.
        message : str
            Exact owned diagnostic, without exposing supplied field values.
        """
        report = artifact()
        report[section][key] = value
        with pytest.raises(ValueError) as raised:
            artifact_case(report)
        assert str(raised.value) == message

    @pytest.mark.parametrize(
        'services,accepted',
        (
            (None, False),
            ([], False),
            (1, False),
            ('CloudKit', False),
            (['Other'], False),
            ([1], False),
            (['CloudKit', 1], False),
            (['CloudKit', {}], False),
            (['CloudKit'], True),
            (['Other', 'CloudKit'], True),
            (['CloudKit', 'CloudKit'], True),
        ),
    )
    def test_cloud_membership(
        self,
        artifact_case: ArtifactReportCase,
        services: object,
        accepted: bool,
    ) -> None:
        """
        Require string-array membership without substring or type coercion.

        Accept required members with extra strings or duplicate entries.
        Reject malformed collections even when they contain the required
        service; unhashable invalid members must produce the owned diagnostic.
        Preserve native input types and both report/policy object graphs.

        Parameters
        ----------
        artifact_case : ArtifactReportCase
            Independent in-memory rules and input-preservation assertions.
        services : object
            Entitlement value retaining its native type, including malformed
            containers or arrays with extra, duplicate, or invalid members.
        accepted : bool
            Independent expectation for a string array containing every
            required cloud service.
        """
        report = artifact()
        report['variant'] = report['info']['StorageMode'] = 'cloud'
        report['entitlements']['cloud-services'] = services
        with nullcontext() if accepted else pytest.raises(ValueError) as error:
            artifact_case(report, 'cloud')
        if error is not None:
            assert str(error.value) == 'required entitlement array members are missing'

    @pytest.mark.parametrize('value', (None, [], True, 2))
    @pytest.mark.parametrize(
        'field,message',
        (
            (None, 'artifact report must be an object'),
            ('info', 'artifact report sections must be objects'),
            ('entitlements', 'artifact report sections must be objects'),
            ('signature', 'artifact report sections must be objects'),
            ('schemaVersion', 'unsupported artifact report schema'),
            ('variant', 'artifact variant differs'),
        ),
    )
    def test_malformed_report_sections(
        self,
        artifact_case: ArtifactReportCase,
        value: object,
        field: str | None,
        message: str,
    ) -> None:
        """
        Reject malformed top-level report and section structures.

        Parameters
        ----------
        artifact_case : ArtifactReportCase
            Independent in-memory rules and input-preservation assertions.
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
        if field is None:
            report = value
        else:
            report = artifact()
            report[field] = value
        with pytest.raises(ValueError) as raised:
            artifact_case(report)
        assert str(raised.value) == message


# !SECTION
