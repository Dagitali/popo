"""
:mod:`tests.unit.checks.test_u_release_evidence` module.

Unit tests for :mod:`popo.checks.release_evidence`.

Notes
-----
Test release record identities, source bindings, gates, and schema history.
"""

from pathlib import Path
from typing import TypedDict

import pytest

from popo.checks import release_evidence
from popo.config.release_contracts import load_release_config
from tests.support.release_contracts import evidence

# SECTION: TYPED DICTIONARIES


class RecordOptions(TypedDict, total=False):
    """
    Type caller-selected identities and readiness requirements.

    Attributes
    ----------
    version, variant, source_digest : str
        Explicit release version, storage variant, or expected source digest.
    build : int
        Explicit positive build identity.
    require_ready : bool
        Require current source-bound evidence with complete gates.
    """

    version: str
    variant: str
    source_digest: str
    build: int
    require_ready: bool


# !SECTION


# SECTION: TESTS


class TestReleaseRecords:
    """Verify release evidence records with isolated consumer policies."""

    @pytest.mark.parametrize('status', ('pending', 'failed'))
    def test_drafts_remain_incomplete(
        self,
        release_consumer: Path,
        status: str,
    ) -> None:
        """
        Allow a draft structurally without declaring distribution readiness.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        status : str
            Pending or failed gate status that must not establish readiness.
        """
        config = load_release_config(release_consumer, 'release-evidence')
        record = evidence('a' * 64)
        record['status'] = 'draft'
        record['evidence']['build']['status'] = status
        release_evidence.validate_record(record, config.rules)
        with pytest.raises(ValueError, match='incomplete'):
            release_evidence.validate_record(record, config.rules, require_ready=True)

    @pytest.mark.parametrize(
        'options',
        (
            {'version': '1.2.1'},
            {'build': 8},
            {'variant': 'cloud'},
            {'source_digest': 'b' * 64},
        ),
    )
    def test_explicit_identity_binding(
        self,
        release_consumer: Path,
        options: RecordOptions,
    ) -> None:
        """
        Compare caller-selected identities without inferring current releases.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        options : RecordOptions
            Explicit expected identities or readiness options passed to
            evidence validation.
        """
        config = load_release_config(release_consumer, 'release-evidence')
        with pytest.raises(ValueError):
            release_evidence.validate_record(
                evidence('a' * 64),
                config.rules,
                **options,
            )

    @pytest.mark.parametrize(
        'mutation',
        ('missing', 'extra', 'unwaivable', 'waiver-artifact', 'failed', 'pending'),
    )
    def test_gate_completeness(
        self,
        release_consumer: Path,
        mutation: str,
    ) -> None:
        """
        Never promote omitted, failed, pending, or unauthorized waived gates.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        mutation : str
            Named gate-state or record-shape change whose contract is checked.
        """
        config = load_release_config(release_consumer, 'release-evidence')
        record = evidence('a' * 64)
        if mutation == 'missing':
            del record['evidence']['build']
        elif mutation == 'extra':
            record['evidence']['extra'] = record['evidence']['build'].copy()
        elif mutation == 'unwaivable':
            record['evidence']['build'] = record['evidence']['sync'].copy()
        elif mutation == 'waiver-artifact':
            record['evidence']['sync']['artifact'] = 'artifacts/unverified'
        else:
            record['evidence']['build']['status'] = mutation
        with pytest.raises(ValueError):
            release_evidence.validate_record(record, config.rules)

    @pytest.mark.parametrize(
        'field,value',
        (
            ('status', 'unknown'),
            ('notes', ''),
            ('notes', 7),
            ('build', True),
            ('build', 6),
            ('sourceDigest', 'b' * 64),
            ('artifact', ''),
            ('artifact', 'placeholder/private'),
            ('artifact', None),
            ('recordedAt', '2026-11-30T10:00:00'),
            ('recordedAt', 'private-invalid-date'),
            ('recordedAt', None),
        ),
    )
    def test_invalid_passing_gates(
        self,
        release_consumer: Path,
        field: str,
        value: object,
    ) -> None:
        """
        Require real source/build bindings and timezone-bearing timestamps.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        field : str
            Record/report field receiving the selected mutation, or None for
            the whole document.
        value : object
            Case-specific replacement retaining its native type for contract
            validation.
        """
        config = load_release_config(release_consumer, 'release-evidence')
        record = evidence('a' * 64)
        record['evidence']['build'][field] = value
        with pytest.raises(ValueError):
            release_evidence.validate_record(record, config.rules)

    @pytest.mark.parametrize(
        'field,value',
        (
            ('schemaVersion', True),
            ('schemaVersion', 4),
            ('appName', 'private-value'),
            ('version', '01.2.0'),
            ('version', 1),
            ('build', True),
            ('build', 0),
            ('status', 'published'),
            ('minimumOS', {}),
            ('storageMode', 'unknown'),
            ('sourceDigest', 'a' * 63),
            ('sourceDigest', 7),
            ('evidence', []),
        ),
    )
    def test_invalid_record_fields(
        self,
        release_consumer: Path,
        field: str,
        value: object,
    ) -> None:
        """
        Reject malformed identities without depending on consumer app names.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        field : str
            Record/report field receiving the selected mutation, or None for
            the whole document.
        value : object
            Case-specific replacement retaining its native type for contract
            validation.
        """
        config = load_release_config(release_consumer, 'release-evidence')
        record = evidence('a' * 64)
        record[field] = value
        with pytest.raises(ValueError):
            release_evidence.validate_record(record, config.rules)

    @pytest.mark.parametrize(
        'options',
        (
            pytest.param({'require_ready': True}, id='readiness'),
            pytest.param({'source_digest': 'a' * 64}, id='source-binding'),
        ),
    )
    def test_legacy_records_cannot_claim_current_readiness(
        self,
        release_consumer: Path,
        options: RecordOptions,
    ) -> None:
        """
        Retain legacy structure acceptance while rejecting current source
        claims.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        options : RecordOptions
            Explicit expected identities or readiness options passed to
            evidence validation.
        """
        config = load_release_config(release_consumer, 'release-evidence')
        with pytest.raises(
            ValueError,
            match='^historical evidence lacks source binding$',
        ):
            release_evidence.validate_record(
                evidence('a' * 64, schema=1),
                config.rules,
                **options,
            )

    @pytest.mark.parametrize('schema', (1, 2, 3))
    @pytest.mark.parametrize('variant', ('local', 'cloud'))
    def test_record_schema_compatibility(
        self,
        release_consumer: Path,
        schema: int,
        variant: str,
    ) -> None:
        """
        Preserve historical structure checks and modern source bindings.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        schema : int
            Historical or current release-evidence schema version under test.
        variant : str
            Explicit configured storage/deployment variant; its semantics are
            not inferred.
        """
        config = load_release_config(release_consumer, 'release-evidence')
        release_evidence.validate_record(
            evidence('a' * 64, schema=schema, variant=variant),
            config.rules,
        )


# !SECTION
