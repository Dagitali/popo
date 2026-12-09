"""
:mod:`tests.unit.test_u_release_draft` module.

Unit tests for :mod:`popo.release_draft`.

Notes
-----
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
from tests.support.files import snapshot_files
from tests.support.release_contracts import POLICY

# SECTION: FIXTURES


@pytest.fixture(name='config')
def config_fixture(
    tmp_path: Path,
) -> ReleaseContractConfig:
    """
    Return independent, valid consumer evidence policy.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Disposable root; policy is parsed in memory without consumer files.

    Returns
    -------
    ReleaseContractConfig
        Fresh identity, gates, variants, and evidence policy for each case.
    """
    return ReleaseContractConfig(
        tmp_path,
        tomllib.loads(POLICY)['tool']['popo']['release-evidence'],
    )


@pytest.fixture(name='draft_arguments')
def draft_arguments_fixture() -> dict[str, Any]:
    """
    Provide fresh explicit identities for draft acceptance and rejection cases.

    Returns
    -------
    dict[str, Any]
        Valid keyword arguments; mutation cases deliberately admit wrong types.
    """
    return {
        'version': '1.2.0',
        'build': 7,
        'variant': 'local',
        'source_digest': 'a' * 64,
    }


# !SECTION


# SECTION: TESTS


class TestReleaseDraft:
    """Verify pending release drafts contracts with isolated fixtures."""

    @pytest.mark.parametrize('reverse_gates', (False, True))
    @pytest.mark.parametrize(
        'variant,exempt_gates',
        (('local', ('sync',)), ('cloud', ()), ('custom', ('build', 'sync'))),
    )
    def test_draft_applicability(
        self,
        config: ReleaseContractConfig,
        draft_arguments: dict[str, Any],
        variant: str,
        exempt_gates: tuple[str, ...],
        reverse_gates: bool,
    ) -> None:
        """
        Apply configured exemptions without inferring variant semantics.

        Parameters
        ----------
        config : ReleaseContractConfig
            Fresh consumer policy, including a custom fully exempt variant.
        draft_arguments : dict[str, Any]
            Explicit valid identities, independent of policy-derived values.
        variant : str
            Configured candidate variant, without implied deployment behavior.
        exempt_gates : tuple[str, ...]
            Independently declared gates expected to be not applicable.
        reverse_gates : bool
            Reverse policy declarations to verify sorted evidence output.
        """
        config.rules['variants']['custom'] = ['build', 'sync']
        if reverse_gates:
            config.rules['gates'].reverse()
        before = deepcopy(config.rules)
        files_before = snapshot_files(config.root)
        arguments = draft_arguments | {'variant': variant}
        record = draft(config, **arguments)
        expected = {
            'schemaVersion': 3,
            'status': 'draft',
            'storageMode': variant,
            'appName': 'Example',
            'minimumOS': {'iOS': '27.0', 'macOS': '27.0'},
            'version': '1.2.0',
            'build': 7,
            'sourceDigest': 'a' * 64,
            'evidence': {
                name: {
                    'status': 'not_applicable' if name in exempt_gates else 'pending',
                    'artifact': None,
                    'build': None,
                    'sourceDigest': None,
                    'recordedAt': None,
                    'notes': (
                        'Not applicable for the configured candidate variant.'
                        if name in exempt_gates
                        else 'Not yet verified for this candidate.'
                    ),
                }
                for name in ('build', 'sync')
            },
        }
        assert record == expected
        assert list(record['evidence']) == ['build', 'sync']
        validate_record(record, config.rules)
        with pytest.raises(ValueError) as raised:
            validate_record(record, config.rules, require_ready=True)
        assert str(raised.value) == 'distribution evidence is incomplete'
        second = draft(config, **arguments)
        record['minimumOS']['iOS'] = 'changed'
        record['evidence']['build']['notes'] = 'changed'
        assert second == expected
        assert config.rules == before
        assert snapshot_files(config.root) == files_before

    @pytest.mark.parametrize(
        'field,value,message',
        (
            *(
                ('version', value, 'invalid release version')
                for value in ('1.2', '01.2.0', '1.2.0-beta', None, True)
            ),
            *(
                ('build', value, 'invalid release build')
                for value in (0, -1, True, '7', 7.0, None)
            ),
            ('variant', 'unknown', 'invalid draft variant'),
            ('variant', None, 'invalid draft variant'),
            *(
                ('source_digest', value, 'invalid source digest')
                for value in ('A' * 64, 'a' * 63, 'z' * 64, None)
            ),
        ),
    )
    def test_invalid_inputs(
        self,
        config: ReleaseContractConfig,
        draft_arguments: dict[str, Any],
        field: str,
        value: Any,
        message: str,
    ) -> None:
        """
        Reject malformed identities, digests, and unknown variants.

        Parameters
        ----------
        config : ReleaseContractConfig
            Valid policy whose state must survive failed draft construction.
        draft_arguments : dict[str, Any]
            Fresh valid inputs, changed in exactly one selected field.
        field : str
            Explicit keyword argument receiving the invalid value.
        value : Any
            Deliberately invalid input, including unsupported primitive types.
        message : str
            Exact owned diagnostic for the invalid identity or variant.
        """
        before = deepcopy(config.rules)
        files_before = snapshot_files(config.root)
        arguments = draft_arguments | {field: value}
        with pytest.raises(ValueError) as raised:
            draft(config, **arguments)
        assert str(raised.value) == message
        assert config.rules == before
        assert snapshot_files(config.root) == files_before


# !SECTION
