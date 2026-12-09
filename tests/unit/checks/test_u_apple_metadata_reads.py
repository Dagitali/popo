"""
:mod:`tests.unit.checks.test_u_apple_metadata_reads` module.

Unit tests for :mod:`popo.checks.apple_metadata`.

Notes
-----
Verify per-run Apple metadata read caching without hiding independent rules.
"""

import plistlib
from dataclasses import replace
from pathlib import Path
from unittest.mock import call, patch

import pytest

from popo.checks.apple_metadata import validate
from popo.config.apple_metadata import AppleRule
from tests.support.apple_metadata import PROJECT
from tests.support.files import snapshot_files

# SECTION: CONSTANTS


METADATA_FAILURE = 'metadata missing, invalid or violates policy'


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='rule', params=('plist', 'xcode'))
def rule_fixture(
    request: pytest.FixtureRequest,
) -> AppleRule:
    """
    Select a valid metadata rule without creating or reading native files.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Property-list or Xcode adapter selected for this independent case.

    Returns
    -------
    AppleRule
        Rule requiring one private key to remain absent in native metadata.
    """
    kind = str(request.param)
    return AppleRule(
        'first',
        'metadata',
        kind,
        {},
        ('PrivateMissing',),
        'Example' if kind == 'xcode' else '',
        ('Debug',) if kind == 'xcode' else (),
        (),
    )


# !SECTION


# SECTION: TESTS


class TestAppleMetadataReads:
    """Observe each path/adapter once while retaining rule-local findings."""

    @pytest.mark.parametrize(
        'failure',
        ('missing', 'malformed', 'nonobject', 'undecodable'),
    )
    def test_failed_documents_are_cached_and_later_runs_refresh(
        self,
        tmp_path: Path,
        rule: AppleRule,
        failure: str,
    ) -> None:
        """
        Reuse read/parse failures and inspect repairs on the next run.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated consumer root containing at most one native input.
        rule : AppleRule
            Valid plist or Xcode selection supplied by the adapter fixture.
        failure : str
            Missing input, malformed serialization, non-dictionary root, or
            undecodable bytes rejected before rule evaluation.

        Notes
        -----
        Repeat rejection and repair after a successful run so cached successes
        cannot hide later damage or deletion. Each stage starts a fresh read
        spy and preserves the selected input's current bytes or absence.
        """
        path = tmp_path / rule.path
        damaged = {
            'missing': None,
            'malformed': b'PRIVATE {} {}',
            'nonobject': plistlib.dumps([]) if rule.kind == 'plist' else b'()',
            'undecodable': b'\xffPRIVATE',
        }[failure]
        repaired = plistlib.dumps({}) if rule.kind == 'plist' else PROJECT.encode()
        rules = tuple(
            replace(rule, identity=name) for name in ('first', 'second', 'third')
        )
        failures = [f'{item.identity}: {METADATA_FAILURE}' for item in rules]
        for content, expected in ((damaged, failures), (repaired, [])) * 2:
            if content is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(content)
            before = snapshot_files(tmp_path)
            with patch.object(
                Path,
                'read_bytes',
                autospec=True,
                side_effect=Path.read_bytes,
            ) as read:
                assert validate(tmp_path, rules) == expected
                read.assert_called_once_with(path)
            assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('invalid_first', (False, True))
    def test_same_path_keeps_adapter_caches_independent(
        self,
        tmp_path: Path,
        rule: AppleRule,
        invalid_first: bool,
    ) -> None:
        """
        Cache native successes and failures separately for the same path.

        Interleave two rules per adapter. A rejected format cannot poison a
        valid adapter, and cached success cannot bypass another adapter's
        parser. Read twice per run, once for each adapter, in either order.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated consumer containing one valid native metadata file.
        rule : AppleRule
            Adapter matching the file's native format.
        invalid_first : bool
            Whether the incompatible adapter inspects the shared path first.
        """
        path = tmp_path / rule.path
        path.write_bytes(
            plistlib.dumps({}) if rule.kind == 'plist' else PROJECT.encode(),
        )
        other_kind = 'xcode' if rule.kind == 'plist' else 'plist'
        incompatible = replace(
            rule,
            identity='other-first',
            kind=other_kind,
            target='Example' if other_kind == 'xcode' else '',
            configurations=('Debug',) if other_kind == 'xcode' else (),
        )
        pair = (incompatible, rule) if invalid_first else (rule, incompatible)
        rules = (
            *pair,
            *(replace(item, identity=f'{item.identity}-again') for item in pair),
        )
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'read_bytes',
            autospec=True,
            side_effect=Path.read_bytes,
        ) as read:
            assert validate(tmp_path, rules) == [
                f'{name}: {METADATA_FAILURE}'
                for name in ('other-first', 'other-first-again')
            ]
        assert read.call_args_list == [call(path), call(path)]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('failure_first', (True, False))
    def test_policy_failure_does_not_poison_the_document_cache(
        self,
        tmp_path: Path,
        rule: AppleRule,
        failure_first: bool,
    ) -> None:
        """
        Preserve later successful rules after a mismatch in shared metadata.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated consumer root containing valid native metadata.
        rule : AppleRule
            Rule with an absent-key requirement that the document satisfies.
        failure_first : bool
            Whether the rejected policy runs before the successful rule.

        Notes
        -----
        A rejected policy must not poison later successful rules, and cached
        document success must not bypass later policy checks. Both orders
        share exactly one native read and preserve the input bytes.
        """
        path = tmp_path / rule.path
        path.write_bytes(
            plistlib.dumps({}) if rule.kind == 'plist' else PROJECT.encode(),
        )
        rules = (
            replace(rule, expected={'MissingSetting': True}),
            replace(rule, identity='second'),
        )
        if not failure_first:
            rules = rules[::-1]
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'read_bytes',
            autospec=True,
            side_effect=Path.read_bytes,
        ) as read:
            assert validate(tmp_path, rules) == [
                f'first: {METADATA_FAILURE}',
            ]
        read.assert_called_once_with(path)
        assert snapshot_files(tmp_path) == before


# !SECTION
