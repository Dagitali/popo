"""
:mod:`tests.unit.checks.test_u_apple_resources_apps` module.

Unit tests for :mod:`popo.checks.apple_resources`.

Notes
-----
Verify explicitly selected app metadata and packaged privacy manifests.
"""

import plistlib
from pathlib import Path

import pytest

from popo.checks import apple_resources
from popo.config.apple_contracts import load_contract_config
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestAppleResourceApps:
    """Compare packaged metadata without building or signing applications."""

    @pytest.mark.parametrize('mode', ('local', 'cloud'))
    @pytest.mark.parametrize('explicit', (False, True), ids=('inferred', 'explicit'))
    @pytest.mark.parametrize('fmt', (plistlib.FMT_XML, plistlib.FMT_BINARY))
    def test_macos_artifact_layout_and_variant_selection(
        self,
        apple_consumer: Path,
        mode: str,
        explicit: bool,
        fmt: plistlib.PlistFormat,
    ) -> None:
        """
        Inspect Mac bundle locations and select configured variants.

        Infer a configured local or cloud variant, or require it explicitly,
        with either native property-list encoding.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Explicit artifact boundary, not a real installed app.
        mode : str
            Configured local or cloud metadata variant.
        explicit : bool
            Whether to require the variant instead of inferring a match.
        fmt : plistlib.PlistFormat
            XML or binary encoding used for packaged metadata and privacy.
        """
        app = apple_consumer / 'artifacts/Example.app'
        resources = app / 'Contents/Resources'
        resources.mkdir(parents=True)
        path = app / 'Info.plist'
        info = plistlib.loads(path.read_bytes())
        info['StorageMode'] = mode
        info['LSMinimumSystemVersion'] = info.pop('MinimumOSVersion')
        (app / 'Contents/Info.plist').write_bytes(plistlib.dumps(info, fmt=fmt))
        path.unlink()
        (app / 'PrivacyInfo.xcprivacy').rename(resources / 'PrivacyInfo.xcprivacy')
        privacy = resources / 'PrivacyInfo.xcprivacy'
        privacy.write_bytes(
            plistlib.dumps(plistlib.loads(privacy.read_bytes()), fmt=fmt),
        )
        before = snapshot_files(apple_consumer)
        assert (
            apple_resources.validate(
                load_contract_config(apple_consumer, 'apple-resources'),
                app=app,
                variant=mode if explicit else None,
            )
            == []
        )
        assert snapshot_files(apple_consumer) == before

    @pytest.mark.parametrize(
        'key,value,message',
        (
            (
                'CFBundleIdentifier',
                'private-input-must-not-appear',
                'packaged app metadata differs',
            ),
            ('ITSAppUsesNonExemptEncryption', 0, 'packaged app metadata differs'),
            ('MinimumOSVersion', '26.0', 'packaged deployment minimum differs'),
            ('StorageMode', 'unknown', 'packaged app variant differs'),
        ),
    )
    def test_packaged_metadata_drift_fails(
        self,
        apple_consumer: Path,
        key: str,
        value: object,
        message: str,
    ) -> None:
        """
        Compare literal field types and configured variants without leaks.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Source privacy and packaged app fixture.
        key : str
            Packaged metadata field to replace.
        value : object
            Wrong literal value or primitive type.
        message : str
            Exact trusted diagnostic, excluding supplied metadata values.
        """
        app = apple_consumer / 'artifacts/Example.app'
        path = app / 'Info.plist'
        document = plistlib.loads(path.read_bytes())
        document[key] = value
        path.write_bytes(plistlib.dumps(document))
        before = snapshot_files(apple_consumer)
        failures = apple_resources.validate(
            load_contract_config(apple_consumer, 'apple-resources'),
            app=app,
        )
        assert failures == [f'apple-resources: <app>: {message}']
        assert snapshot_files(apple_consumer) == before

    @pytest.mark.parametrize(
        'problem,message',
        (
            ('missing', 'packaged privacy manifest is missing or ambiguous'),
            ('duplicate', 'packaged privacy manifest is missing or ambiguous'),
            ('different', 'packaged privacy manifest differs from source'),
            ('wrong-type', 'packaged privacy manifest differs from source'),
        ),
    )
    def test_packaged_privacy_drift_fails(
        self,
        apple_consumer: Path,
        problem: str,
        message: str,
    ) -> None:
        """
        Require exactly one packaged privacy manifest equal to its source.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Source and packaged privacy fixture.
        problem : str
            Missing, ambiguous, or mismatching packaged evidence.
        message : str
            Exact trusted diagnostic for the selected privacy defect.
        """
        app = apple_consumer / 'artifacts/Example.app'
        path = app / 'PrivacyInfo.xcprivacy'
        if problem == 'missing':
            path.unlink()
        elif problem == 'duplicate':
            extra = app / 'Contents/Resources/PrivacyInfo.xcprivacy'
            extra.parent.mkdir(parents=True)
            extra.write_bytes(path.read_bytes())
        else:
            path.write_bytes(
                plistlib.dumps(
                    {'NSPrivacyTracking': 0 if problem == 'wrong-type' else True},
                ),
            )
        before = snapshot_files(apple_consumer)
        assert apple_resources.validate(
            load_contract_config(apple_consumer, 'apple-resources'),
            app=app,
        ) == [f'apple-resources: <app>: {message}']
        assert snapshot_files(apple_consumer) == before

    @pytest.mark.parametrize('variant', (None, 'local'))
    def test_source_and_artifact_are_read_only(
        self,
        apple_consumer: Path,
        variant: str | None,
    ) -> None:
        """
        Inspect both source assets and an explicit app without native tools.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Complete source/artifact fixture.
        variant : str or None
            Explicit compiled variant, or matching any configured variant.
        """
        before = snapshot_files(apple_consumer)
        config = load_contract_config(apple_consumer, 'apple-resources')
        assert apple_resources.validate(config) == []
        assert (
            apple_resources.validate(
                config,
                app=apple_consumer / 'artifacts/Example.app',
                variant=variant,
            )
            == []
        )
        assert snapshot_files(apple_consumer) == before


# !SECTION
