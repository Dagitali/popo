"""
:mod:`tests.unit.test_u_artifact_report` module.

Validate captured signing claims, strict plist inputs, and narrow policy overrides.
"""

import plistlib
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from popo.artifact_report import CONTAINERS, compose
from popo.config.release_contracts import load_release_config
from tests.support.release_contracts import artifact

# SECTION: CONSTANTS


PLIST_FORMAT_XML = getattr(
    plistlib,
    'FMT_XML',
    getattr(getattr(plistlib, 'PlistFormat', object()), 'XML', None),
)
PLIST_FORMAT_BINARY = getattr(
    plistlib,
    'FMT_BINARY',
    getattr(getattr(plistlib, 'PlistFormat', object()), 'BINARY', None),
)


# !SECTION


# SECTION: HELPERS


def report(
    root: Path,
    **overrides: Any,
) -> dict[str, Any]:
    """Compose synthetic captured inputs through actual configured policy."""
    return compose(
        load_release_config(root.parent, 'apple-artifact'),
        root,
        info=overrides.get('info', 'Info.plist'),
        entitlements=overrides.get('entitlements', 'entitlements.plist'),
        signature_details=overrides.get('signature_details', 'signature.txt'),
        variant=overrides.get('variant', 'local'),
        signature_verified=overrides.get('signature_verified', True),
        bundle_id=overrides.get('bundle_id'),
        team=overrides.get('team'),
        cloud_container=overrides.get('cloud_container'),
    )


# !SECTION


# SECTION: TESTS


class TestArtifactReport:
    """Verify captured artifact reports contracts with isolated fixtures."""

    def test_duplicate_plist_keys(
        self,
        artifact_inputs: Path,
    ) -> None:
        """Reject duplicate dictionary members, including nested entries."""
        path = artifact_inputs / 'entitlements.plist'
        path.write_bytes(
            b'<plist><dict><key>nested</key><dict><key>x</key><true/>'
            b'<key>x</key><false/></dict></dict></plist>',
        )
        with pytest.raises(ValueError, match='duplicate plist key'):
            report(artifact_inputs)

    @pytest.mark.parametrize('expansion', ('escaped-string', 'shared-subtrees'))
    def test_expanded_report_is_bounded(
        self,
        artifact_inputs: Path,
        expansion: str,
    ) -> None:
        """
        Bound JSON expansion from small binary plists before allocating output.
        """
        value: Any = '\0' * 1_500_000
        if expansion == 'shared-subtrees':
            value = 'x' * 1024
            for _ in range(14):
                value = [value, value]
        path = artifact_inputs / 'Info.plist'
        path.write_bytes(
            plistlib.dumps(
                artifact()['info'] | {'Extra': value},
                fmt=PLIST_FORMAT_BINARY,
            ),
        )
        assert path.stat().st_size < 8 * 1024 * 1024
        with pytest.raises(ValueError, match='report exceeds'):
            report(artifact_inputs)

    @pytest.mark.parametrize(
        'fault',
        ('malformed', 'xml', 'utf8', 'symlink', 'oversized', 'array'),
    )
    def test_invalid_captured_files(
        self,
        artifact_inputs: Path,
        fault: str,
    ) -> None:
        """Bound and confine files and reject malformed/non-object metadata."""
        path = artifact_inputs / 'Info.plist'
        if fault == 'malformed':
            path.write_bytes(b'PRIVATE invalid plist')
        elif fault == 'xml':
            path.write_bytes(b'<?xml version="1.0"?><plist><dict>')
        elif fault == 'utf8':
            (artifact_inputs / 'signature.txt').write_bytes(b'\xff')
        elif fault == 'symlink':
            target = artifact_inputs / 'original.plist'
            path.rename(target)
            path.symlink_to(target)
        elif fault == 'oversized':
            path.write_bytes(b' ' * (8 * 1024 * 1024 + 1))
        else:
            path.write_bytes(plistlib.dumps([]))
        with pytest.raises((OSError, ValueError, TypeError)):
            report(artifact_inputs)

    @pytest.mark.parametrize(
        'values',
        (
            {'signature_verified': False},
            {'signature_verified': 1},
            {'variant': 'unknown'},
            {'bundle_id': ''},
            {'bundle_id': 'PRIVATE;command'},
            {'team': 'invalid'},
            {'cloud_container': 'invalid'},
            {'cloud_container': 'iCloud.example.app'},
            {'info': '../Info.plist'},
        ),
    )
    def test_invalid_requests(
        self,
        artifact_inputs: Path,
        values: dict[str, Any],
    ) -> None:
        """
        Never replace missing verification or configured rules with defaults.
        """
        with pytest.raises((OSError, ValueError, TypeError)):
            report(artifact_inputs, **values)

    @pytest.mark.parametrize(
        'details',
        (
            '',
            'TeamIdentifier=PRIVATE\n',
            'TeamIdentifier=ABCDEFGHIJ\nTeamIdentifier=ABCDEFGHIJ\n',
            'TeamIdentifier=ABCDEFGHIJ\nSignature=adhoc\n',
            'TeamIdentifier=ZYXWV98765\n',
        ),
    )
    def test_invalid_signature_details(
        self,
        artifact_inputs: Path,
        details: str,
    ) -> None:
        """
        Reject absent, ambiguous, ad-hoc, and unexpected signing observations.
        """
        (artifact_inputs / 'signature.txt').write_text(details)
        with pytest.raises(ValueError):
            report(artifact_inputs)

    @pytest.mark.parametrize(
        'value',
        (b'PRIVATE', datetime(2026, 1, 1), float('inf')),
    )
    def test_non_json_plist_values(
        self,
        artifact_inputs: Path,
        value: Any,
    ) -> None:
        """
        Reject plist-only or nonfinite values rather than coercing their types.
        """
        metadata = artifact()['info'] | {'Extra': value}
        (artifact_inputs / 'Info.plist').write_bytes(plistlib.dumps(metadata))
        with pytest.raises((ValueError, TypeError)):
            report(artifact_inputs)

    def test_overrides_preserve_policy(
        self,
        artifact_inputs: Path,
    ) -> None:
        """
        Apply explicit identities only in memory without weakening other
        fields.
        """
        config = load_release_config(artifact_inputs.parent, 'apple-artifact')
        config.rules['profiles'][1]['entitlements']['contains'][CONTAINERS] = [
            'iCloud.old.app',
        ]
        before = deepcopy(config.rules)
        metadata = artifact()['info'] | {
            'CFBundleIdentifier': 'com.example.other',
            'StorageMode': 'cloud',
        }
        grants = {'cloud-services': ['CloudKit'], CONTAINERS: ['iCloud.example.other']}
        (artifact_inputs / 'Info.plist').write_bytes(plistlib.dumps(metadata))
        (artifact_inputs / 'entitlements.plist').write_bytes(plistlib.dumps(grants))
        (artifact_inputs / 'signature.txt').write_text('TeamIdentifier=ZYXWV98765\n')
        result = compose(
            config,
            artifact_inputs,
            info='Info.plist',
            entitlements='entitlements.plist',
            signature_details='signature.txt',
            variant='cloud',
            signature_verified=True,
            bundle_id='com.example.other',
            team='ZYXWV98765',
            cloud_container='iCloud.example.other',
        )
        assert result['signature']['teamIdentifier'] == 'ZYXWV98765'
        assert config.rules == before
        assert result['info'] == metadata

    @pytest.mark.parametrize('fault', ('undeclared-bundle', 'scalar-container'))
    def test_overrides_require_compatible_rules(
        self,
        artifact_inputs: Path,
        fault: str,
    ) -> None:
        """
        Do not invent bundle rules or silently change container value types.
        """
        config = load_release_config(artifact_inputs.parent, 'apple-artifact')
        options: dict[str, str] = {}
        if fault == 'undeclared-bundle':
            config.rules['info'].pop('expected')
            options['bundle_id'] = 'com.example.other'
        else:
            config.rules['profiles'][0]['entitlements']['expected'][CONTAINERS] = (
                'scalar'
            )
            options['cloud_container'] = 'iCloud.example.other'
        before = deepcopy(config.rules)
        with pytest.raises(ValueError, match='declared'):
            compose(
                config,
                artifact_inputs,
                info='Info.plist',
                entitlements='entitlements.plist',
                signature_details='signature.txt',
                variant='local',
                signature_verified=True,
                **options,
            )
        assert config.rules == before

    @pytest.mark.parametrize('format', (PLIST_FORMAT_XML, PLIST_FORMAT_BINARY))
    def test_plist_formats(
        self,
        artifact_inputs: Path,
        format: plistlib.PlistFormat,
    ) -> None:
        """Preserve typed fields across both native plist encodings."""
        for name in ('Info.plist', 'entitlements.plist'):
            path = artifact_inputs / name
            path.write_bytes(
                plistlib.dumps(plistlib.loads(path.read_bytes()), fmt=format),
            )
        assert report(artifact_inputs) == artifact()


# !SECTION
