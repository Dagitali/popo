"""
:mod:`tests.unit.test_u_release_draft` module.

Protect draft applicability, validation, and independence from policy state.
"""

import tomllib
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from popo.checks.release_evidence import validate_record
from popo.config.release_contracts import ReleaseContractConfig
from popo.release_draft import draft
from tests.support.release_contracts import POLICY

# SECTION: FIXTURES


@pytest.fixture(name='config')
def config_fixture(
    tmp_path: Path,
) -> ReleaseContractConfig:
    """Return independent, valid consumer evidence policy."""
    return ReleaseContractConfig(
        tmp_path,
        tomllib.loads(POLICY)['tool']['popo']['release-evidence'],
    )


# !SECTION


# SECTION: TESTS


class TestReleaseDraft:
    """Verify pending release drafts contracts with isolated fixtures."""

    @pytest.mark.parametrize('variant', ('local', 'cloud', 'custom'))
    def test_draft_applicability(
        self,
        config: ReleaseContractConfig,
        variant: str,
    ) -> None:
        """Apply configured exemptions without inferring variant semantics."""
        config.rules['variants']['custom'] = ['build', 'sync']
        before = deepcopy(config.rules)
        record = draft(
            config,
            version='1.2.0',
            build=7,
            variant=variant,
            source_digest='a' * 64,
        )
        assert record['schemaVersion'] == 3
        assert record['status'] == 'draft'
        assert record['storageMode'] == variant
        assert list(record['evidence']) == ['build', 'sync']
        assert record['appName'] == 'Example'
        assert record['version'] == '1.2.0'
        assert record['build'] == 7
        assert record['sourceDigest'] == 'a' * 64
        for name, gate in record['evidence'].items():
            exempt = name in config.rules['variants'][variant]
            assert gate['status'] == ('not_applicable' if exempt else 'pending')
            assert gate['notes']
            assert all(
                gate[key] is None
                for key in (
                    'artifact',
                    'build',
                    'sourceDigest',
                    'recordedAt',
                )
            )
        validate_record(record, config.rules)
        with pytest.raises(ValueError, match='incomplete'):
            validate_record(record, config.rules, require_ready=True)
        record['minimumOS']['iOS'] = 'changed'
        assert config.rules == before

    @pytest.mark.parametrize(
        'field,value',
        (
            ('version', '1.2'),
            ('version', '01.2.0'),
            ('version', '1.2.0-beta'),
            ('build', 0),
            ('build', -1),
            ('build', True),
            ('build', '7'),
            ('variant', 'unknown'),
            ('source_digest', 'A' * 64),
            ('source_digest', 'a' * 63),
            ('source_digest', 'z' * 64),
        ),
    )
    def test_invalid_inputs(
        self,
        config: ReleaseContractConfig,
        field: str,
        value: Any,
    ) -> None:
        """Reject malformed identities, digests, and unknown variants."""
        arguments: dict[str, Any] = {
            'version': '1.2.0',
            'build': 7,
            'variant': 'local',
            'source_digest': 'a' * 64,
        }
        arguments[field] = value
        with pytest.raises((ValueError, TypeError)):
            draft(config, **arguments)


# !SECTION
