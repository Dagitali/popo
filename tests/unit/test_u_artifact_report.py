"""
:mod:`tests.unit.test_u_artifact_report` module.

Unit tests for :mod:`popo.artifact_report`.

Notes
-----
Validate captured signing claims, strict plist inputs, and narrow policy
overrides.
"""

import plistlib
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from popo.artifact_report import CONTAINERS, compose
from popo.config.release_contracts import ReleaseContractConfig, load_release_config
from tests.support.files import snapshot_files
from tests.support.release_contracts import artifact

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class CapturedReport:
    """
    Retain captured inputs and policy while checking composition is read-only.

    Attributes
    ----------
    root : pathlib.Path
        Explicit directory containing synthetic captured files.
    config : ReleaseContractConfig
        Fresh consumer policy; tests may adapt rules before composition.
    """

    root: Path
    config: ReleaseContractConfig

    def __call__(
        self,
        *,
        info: str = 'Info.plist',
        entitlements: str = 'entitlements.plist',
        signature_details: str = 'signature.txt',
        variant: str = 'local',
        signature_verified: bool = True,
        bundle_id: str | None = None,
        team: str | None = None,
        cloud_container: str | None = None,
    ) -> dict[str, Any]:
        """
        Compose synthetic captured inputs through actual configured policy.

        Parameters
        ----------
        info, entitlements, signature_details : str, optional
            Explicit relative filenames for supplied plist and detail inputs.
        variant : str, optional
            Configured candidate variant, local by default.
        signature_verified : bool, optional
            Synthetic caller verification claim, never inferred from logs.
        bundle_id, team, cloud_container : str or None, optional
            Explicit in-memory identity overrides; None retains policy rules.

        Returns
        -------
        dict[str, Any]
            Validated supplied claims, without independent verification.

        Raises
        ------
        OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError
            Composition fails; original exceptions propagate unchanged.
        AssertionError
            Composition changes consumer files or the configured policy.
        """
        rules_before = deepcopy(self.config.rules)
        files_before = snapshot_files(self.root.parent)
        try:
            return compose(
                self.config,
                self.root,
                info=info,
                entitlements=entitlements,
                signature_details=signature_details,
                variant=variant,
                signature_verified=signature_verified,
                bundle_id=bundle_id,
                team=team,
                cloud_container=cloud_container,
            )
        finally:
            assert self.config.rules == rules_before
            assert snapshot_files(self.root.parent) == files_before


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='report')
def report_fixture(
    artifact_inputs: Path,
) -> CapturedReport:
    """
    Load one fresh policy for the scenario's captured report composer.

    Parameters
    ----------
    artifact_inputs : pathlib.Path
        Synthetic capture directory beneath an isolated consumer repository.

    Returns
    -------
    CapturedReport
        Callable retaining independent policy and explicit captured inputs.
    """
    return CapturedReport(
        artifact_inputs,
        load_release_config(artifact_inputs.parent, 'apple-artifact'),
    )


# !SECTION


# SECTION: TESTS


class TestArtifactReport:
    """Verify captured artifact reports contracts with isolated fixtures."""

    def test_duplicate_plist_keys(
        self,
        artifact_inputs: Path,
        report: CapturedReport,
    ) -> None:
        """
        Reject duplicate dictionary members, including nested entries.

        Parameters
        ----------
        artifact_inputs : pathlib.Path
            Synthetic captured plist and signing-detail files beneath an
            isolated consumer root.
        report : CapturedReport
            Callable composing supplied claims while checking unchanged policy
            and consumer bytes.
        """
        path = artifact_inputs / 'entitlements.plist'
        path.write_bytes(
            b'<plist><dict><key>nested</key><dict><key>x</key><true/>'
            b'<key>x</key><false/></dict></dict></plist>',
        )
        with pytest.raises(ValueError, match='duplicate plist key'):
            report()

    @pytest.mark.parametrize('expansion', ('escaped-string', 'shared-subtrees'))
    def test_expanded_report_is_bounded(
        self,
        artifact_inputs: Path,
        report: CapturedReport,
        expansion: str,
    ) -> None:
        """
        Bound JSON expansion from small binary plists before allocating output.

        Parameters
        ----------
        artifact_inputs : pathlib.Path
            Synthetic captured plist and signing-detail files beneath an
            isolated consumer root.
        report : CapturedReport
            Callable composing supplied claims while checking unchanged policy
            and consumer bytes.
        expansion : str
            Escaped-string or shared-subtree shape that expands beyond the JSON
            inspection bound.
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
                fmt=plistlib.FMT_BINARY,
            ),
        )
        assert path.stat().st_size < 8 * 1024 * 1024
        with pytest.raises(ValueError, match='report exceeds'):
            report()

    @pytest.mark.parametrize(
        'fault',
        ('malformed', 'xml', 'utf8', 'symlink', 'oversized', 'array'),
    )
    def test_invalid_captured_files(
        self,
        artifact_inputs: Path,
        report: CapturedReport,
        symlink: Callable[[Path, Path], None],
        fault: str,
    ) -> None:
        """
        Bound and confine files and reject malformed/non-object metadata.

        Parameters
        ----------
        artifact_inputs : pathlib.Path
            Synthetic captured plist and signing-detail files beneath an
            isolated consumer root.
        report : CapturedReport
            Callable composing supplied claims while checking unchanged policy
            and consumer bytes.
        symlink : collections.abc.Callable[[pathlib.Path, pathlib.Path], None]
            Platform-aware creator skipping only unavailable link operations.
        fault : str
            Named captured-input or override-rule defect applied before
            composition.
        """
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
            symlink(path, target)
        elif fault == 'oversized':
            path.write_bytes(b' ' * (8 * 1024 * 1024 + 1))
        else:
            path.write_bytes(plistlib.dumps([]))
        with pytest.raises((OSError, ValueError, TypeError)):
            report()

    @pytest.mark.parametrize(
        'values,message',
        (
            *(
                (
                    {'signature_verified': value},
                    'report requires successful non-ad-hoc signature verification',
                )
                for value in (False, 1, None, 'true')
            ),
            ({'variant': 'unknown'}, 'unknown variant'),
            ({'bundle_id': ''}, 'invalid bundle identifier override'),
            ({'bundle_id': 'PRIVATE;command'}, 'invalid bundle identifier override'),
            ({'team': 'invalid'}, 'invalid signing team override'),
            ({'cloud_container': 'invalid'}, 'invalid container override'),
            (
                {'cloud_container': 'iCloud.example.app'},
                'container override needs declared variant rule',
            ),
            (
                {'info': '../Info.plist'},
                'Apple input: requires a confined literal path',
            ),
        ),
    )
    def test_invalid_requests(
        self,
        report: CapturedReport,
        values: dict[str, Any],
        message: str,
    ) -> None:
        """
        Never replace missing verification or configured rules with defaults.

        Parameters
        ----------
        report : CapturedReport
            Callable composing supplied claims while checking unchanged policy
            and consumer bytes.
        values : dict[str, Any]
            Explicit request overrides, including deliberately invalid native
            types.
        message : str
            Exact expected owned diagnostic, distinct from private input
            contents.
        """
        with pytest.raises(ValueError) as raised:
            report(**values)
        assert str(raised.value) == message

    @pytest.mark.parametrize(
        'details,message',
        (
            ('', 'signature details require one signing team'),
            ('TeamIdentifier=PRIVATE\n', 'report requires a valid signing team'),
            (
                'TeamIdentifier=ABCDEFGHIJ\nTeamIdentifier=ABCDEFGHIJ\n',
                'signature details require one signing team',
            ),
            (
                'TeamIdentifier=ABCDEFGHIJ\nSignature=adhoc\n',
                'report requires successful non-ad-hoc signature verification',
            ),
            ('TeamIdentifier=ZYXWV98765\n', 'signing team differs'),
        ),
    )
    def test_invalid_signature_details(
        self,
        artifact_inputs: Path,
        report: CapturedReport,
        details: str,
        message: str,
    ) -> None:
        """
        Reject absent, ambiguous, ad-hoc, and unexpected signing observations.

        Parameters
        ----------
        artifact_inputs : pathlib.Path
            Synthetic captured plist and signing-detail files beneath an
            isolated consumer root.
        report : CapturedReport
            Callable composing supplied claims while checking unchanged policy
            and consumer bytes.
        details : str
            Synthetic signing-detail text, not independently verified signature
            evidence.
        message : str
            Exact expected owned diagnostic, distinct from private input
            contents.
        """
        (artifact_inputs / 'signature.txt').write_text(details, encoding='utf-8')
        with pytest.raises(ValueError) as raised:
            report()
        assert str(raised.value) == message

    @pytest.mark.parametrize(
        'value',
        (b'PRIVATE', datetime(2026, 1, 1), float('inf')),
    )
    def test_non_json_plist_values(
        self,
        artifact_inputs: Path,
        report: CapturedReport,
        value: Any,
    ) -> None:
        """
        Reject plist-only or nonfinite values rather than coercing their types.

        Parameters
        ----------
        artifact_inputs : pathlib.Path
            Synthetic captured plist and signing-detail files beneath an
            isolated consumer root.
        report : CapturedReport
            Callable composing supplied claims while checking unchanged policy
            and consumer bytes.
        value : Any
            Case-specific replacement retaining its native type for contract
            validation.
        """
        metadata = artifact()['info'] | {'Extra': value}
        (artifact_inputs / 'Info.plist').write_bytes(plistlib.dumps(metadata))
        with pytest.raises((ValueError, TypeError)):
            report()

    def test_overrides_preserve_policy(
        self,
        artifact_inputs: Path,
        report: CapturedReport,
    ) -> None:
        """
        Apply explicit identities only in memory without weakening other
        fields.

        Parameters
        ----------
        artifact_inputs : pathlib.Path
            Synthetic captured plist and signing-detail files beneath an
            isolated consumer root.
        report : CapturedReport
            Callable composing supplied claims while checking unchanged policy
            and consumer bytes.
        """
        config = report.config
        config.rules['profiles'][1]['entitlements']['contains'][CONTAINERS] = [
            'iCloud.old.app',
        ]
        metadata = artifact()['info'] | {
            'CFBundleIdentifier': 'com.example.other',
            'StorageMode': 'cloud',
        }
        grants = {'cloud-services': ['CloudKit'], CONTAINERS: ['iCloud.example.other']}
        (artifact_inputs / 'Info.plist').write_bytes(plistlib.dumps(metadata))
        (artifact_inputs / 'entitlements.plist').write_bytes(plistlib.dumps(grants))
        (artifact_inputs / 'signature.txt').write_text('TeamIdentifier=ZYXWV98765\n')
        result = report(
            variant='cloud',
            bundle_id='com.example.other',
            team='ZYXWV98765',
            cloud_container='iCloud.example.other',
        )
        assert result == {
            'schemaVersion': 1,
            'variant': 'cloud',
            'signature': {
                'verified': True,
                'adhoc': False,
                'teamIdentifier': 'ZYXWV98765',
            },
            'info': metadata,
            'entitlements': grants,
        }

    @pytest.mark.parametrize(
        'fault,bundle_id,cloud_container,message',
        (
            (
                'undeclared-bundle',
                'com.example.other',
                None,
                'bundle override needs declared rule',
            ),
            (
                'scalar-container',
                None,
                'iCloud.example.other',
                'container override requires a declared string array',
            ),
        ),
    )
    def test_overrides_require_compatible_rules(
        self,
        report: CapturedReport,
        fault: str,
        bundle_id: str | None,
        cloud_container: str | None,
        message: str,
    ) -> None:
        """
        Do not invent bundle rules or silently change container value types.

        Parameters
        ----------
        report : CapturedReport
            Callable composing supplied claims while checking unchanged policy
            and consumer bytes.
        fault : str
            Named captured-input or override-rule defect applied before
            composition.
        bundle_id : str | None
            Explicit bundle identifier override, or None to preserve the
            configured identity.
        cloud_container : str | None
            Explicit container override, or None to retain declared variant
            rules.
        message : str
            Exact expected owned diagnostic, distinct from private input
            contents.
        """
        config = report.config
        if fault == 'undeclared-bundle':
            config.rules['info'].pop('expected')
        else:
            config.rules['profiles'][0]['entitlements']['expected'][CONTAINERS] = (
                'scalar'
            )
        with pytest.raises(ValueError) as raised:
            report(bundle_id=bundle_id, cloud_container=cloud_container)
        assert str(raised.value) == message

    @pytest.mark.parametrize(
        'plist_format',
        (
            pytest.param(plistlib.FMT_XML, id='xml'),
            pytest.param(plistlib.FMT_BINARY, id='binary'),
        ),
    )
    @pytest.mark.parametrize(
        'details',
        (
            'TeamIdentifier=ABCDEFGHIJ\n',
            'TeamIdentifier=ABCDEFGHIJ',
            'Captured detail\nTeamIdentifier=ABCDEFGHIJ\nAdditional observation\n',
        ),
    )
    def test_plist_formats(
        self,
        artifact_inputs: Path,
        report: CapturedReport,
        plist_format: plistlib.PlistFormat,
        details: str,
    ) -> None:
        """
        Preserve typed fields across both native plist encodings.

        Notes
        -----
        The explicit synthetic caller claim permits success; unrelated detail
        lines and the presence of a final newline do not verify signatures.

        Parameters
        ----------
        artifact_inputs : pathlib.Path
            Synthetic captured plist and signing-detail files beneath an
            isolated consumer root.
        report : CapturedReport
            Callable composing supplied claims while checking unchanged policy
            and consumer bytes.
        plist_format : plistlib.PlistFormat
            Native XML or binary encoding used for the same typed plist fields.
        details : str
            Synthetic signing-detail text, not independently verified signature
            evidence.
        """
        (artifact_inputs / 'signature.txt').write_text(details, encoding='utf-8')
        for name in ('Info.plist', 'entitlements.plist'):
            path = artifact_inputs / name
            path.write_bytes(
                plistlib.dumps(plistlib.loads(path.read_bytes()), fmt=plist_format),
            )
        assert report() == artifact()


# !SECTION
