"""
:mod:`tests.unit.checks.test_u_apple_resources` module.

Verify generic native contracts using disposable projects, assets, and apps.
"""

import binascii
import json
import plistlib
import struct
from pathlib import Path
from typing import Any

import pytest

from popo.checks import apple_resources
from popo.config.apple_contracts import load_contract_config
from tests.support.apple_contracts import png
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestAppleResources:
    """Validate source images and explicitly selected packaged metadata."""

    @pytest.mark.parametrize(
        'data',
        (b'not PNG', png(2, 1), png()[:-1], png() + b'extra', b''),
    )
    def test_bad_png_fails(
        self,
        apple_consumer: Path,
        data: bytes,
    ) -> None:
        """
        Reject wrong dimensions, malformed chunks, and invalid image bytes.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Configured one-pixel catalog.
        data : bytes
            Corrupt or incorrectly sized image input.
        """
        (apple_consumer / 'Assets/Icon.appiconset/icon.png').write_bytes(data)
        assert apple_resources.validate(
            load_contract_config(apple_consumer, 'apple-resources'),
        )

    @pytest.mark.parametrize(
        'field,value',
        [
            ('size', '2x2'),
            ('scale', '2x'),
            ('filename', '../outside.png'),
            ('filename', '/outside.png'),
            ('filename', 'C:\\outside.png'),
            ('idiom', 'mac'),
        ],
    )
    def test_catalog_drift_fails(
        self,
        apple_consumer: Path,
        field: str,
        value: str,
    ) -> None:
        """
        Compare slots, dimensions, and confined image references.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Synthetic icon catalog.
        field : str
            Catalog entry field to change.
        value : str
            Invalid or mismatching value.
        """
        path = apple_consumer / 'Assets/Icon.appiconset/Contents.json'
        document = json.loads(path.read_text(encoding='utf-8'))
        document['images'][0][field] = value
        path.write_text(json.dumps(document), encoding='utf-8')
        assert apple_resources.validate(
            load_contract_config(apple_consumer, 'apple-resources'),
        )

    @pytest.mark.parametrize(
        'replacement',
        [
            '<script/>',
            '<image/>',
            '<text>label</text>',
            '<path onclick="run()"/>',
            '<use href="https://example.org/art.svg"/>',
            '<path fill="url(https://example.org/art.svg)"/>',
        ],
    )
    def test_external_or_forbidden_svg_fails(
        self,
        apple_consumer: Path,
        replacement: str,
    ) -> None:
        """
        Keep editable icon layers self-contained without evaluating SVG.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Disposable Icon Composer-style package.
        replacement : str
            Forbidden markup replacing the existing vector path.
        """
        path = apple_consumer / 'Assets/Brand.icon/Assets/mark.svg'
        original = path.read_text(encoding='utf-8')
        marker = '<path d="M0 0L1 1"/>'
        assert marker in original
        path.write_text(original.replace(marker, replacement), encoding='utf-8')
        assert apple_resources.validate(
            load_contract_config(apple_consumer, 'apple-resources'),
        )

    @pytest.mark.parametrize('scale,accepted', [('2x', True), ('1x', False)])
    def test_fractional_point_sizes_require_exact_pixels(
        self,
        apple_consumer: Path,
        scale: str,
        accepted: bool,
    ) -> None:
        """
        Support fractional point sizes without floating-point rounding.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Configured synthetic icon catalog.
        scale : str
            Pixel scale applied to the fractional point dimensions.
        accepted : bool
            Whether the result is an integral, matching raster size.
        """
        policy = apple_consumer / 'popo.toml'
        original = policy.read_text(encoding='utf-8')
        marker = 'size = "1x1"'
        assert marker in original
        policy.write_text(
            original.replace(marker, f'size = "83.5x83.5", scale = "{scale}"'),
            encoding='utf-8',
        )
        path = apple_consumer / 'Assets/Icon.appiconset/Contents.json'
        document = json.loads(path.read_text(encoding='utf-8'))
        document['images'][0].update(size='83.5x83.5', scale=scale)
        path.write_text(json.dumps(document), encoding='utf-8')
        (apple_consumer / 'Assets/Icon.appiconset/icon.png').write_bytes(png(167, 167))
        failures = apple_resources.validate(
            load_contract_config(apple_consumer, 'apple-resources'),
        )
        assert (not failures) == accepted

    def test_macos_artifact_layout_and_any_configured_variant(
        self,
        apple_consumer: Path,
    ) -> None:
        """
        Inspect Mac bundle locations and infer a configured cloud variant.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Explicit artifact boundary, not a real installed app.
        """
        app = apple_consumer / 'artifacts/Example.app'
        resources = app / 'Contents/Resources'
        resources.mkdir(parents=True)
        path = app / 'Info.plist'
        info = plistlib.loads(path.read_bytes())
        info['StorageMode'] = 'cloud'
        info['LSMinimumSystemVersion'] = info.pop('MinimumOSVersion')
        (app / 'Contents/Info.plist').write_bytes(plistlib.dumps(info))
        path.unlink()
        (app / 'PrivacyInfo.xcprivacy').rename(resources / 'PrivacyInfo.xcprivacy')
        assert not apple_resources.validate(
            load_contract_config(apple_consumer, 'apple-resources'),
            app=app,
        )

    @pytest.mark.parametrize(
        'key,value',
        [
            ('CFBundleIdentifier', 'private-input-must-not-appear'),
            ('ITSAppUsesNonExemptEncryption', 0),
            ('MinimumOSVersion', '26.0'),
            ('StorageMode', 'unknown'),
        ],
    )
    def test_packaged_metadata_drift_fails(
        self,
        apple_consumer: Path,
        key: str,
        value: Any,
    ) -> None:
        """
        Compare literal field types and configured variants without leaks.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Source privacy and packaged app fixture.
        key : str
            Packaged metadata field to replace.
        value : Any
            Wrong literal value or primitive type.
        """
        app = apple_consumer / 'artifacts/Example.app'
        path = app / 'Info.plist'
        document = plistlib.loads(path.read_bytes())
        document[key] = value
        path.write_bytes(plistlib.dumps(document))
        failures = apple_resources.validate(
            load_contract_config(apple_consumer, 'apple-resources'),
            app=app,
        )
        assert failures
        assert 'private-input-must-not-appear' not in str(failures)

    @pytest.mark.parametrize(
        'problem',
        ('missing', 'duplicate', 'different', 'wrong-type'),
    )
    def test_packaged_privacy_drift_fails(
        self,
        apple_consumer: Path,
        problem: str,
    ) -> None:
        """
        Require exactly one packaged privacy manifest equal to its source.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Source and packaged privacy fixture.
        problem : str
            Missing, ambiguous, or mismatching packaged evidence.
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
        assert apple_resources.validate(
            load_contract_config(apple_consumer, 'apple-resources'),
            app=app,
        )

    @pytest.mark.parametrize(
        'index,value,message',
        [
            (0, 0, 'opaque'),
            (1, 0, 'opaque'),
            (2, 16, 'opaque'),
            (3, 6, 'opaque'),
            (4, 1, 'encoding'),
            (5, 1, 'encoding'),
            (6, 1, 'encoding'),
            (0, 100_000_000, 'inspection limit'),
        ],
    )
    def test_png_headers_fail_before_unbounded_decode(
        self,
        apple_consumer: Path,
        index: int,
        value: int,
        message: str,
    ) -> None:
        """
        Validate header semantics and resource limits beyond CRC checking.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Configured synthetic PNG source.
        index : int
            Header tuple component to replace.
        value : int
            Unsupported or excessive header field value.
        message : str
            Expected trusted validation category.
        """
        data = bytearray(png())
        header = list(struct.unpack('>IIBBBBB', data[16:29]))
        header[index] = value
        data[16:29] = struct.pack('>IIBBBBB', *header)
        data[29:33] = struct.pack('>I', binascii.crc32(data[12:29]) & 0xFFFFFFFF)
        (apple_consumer / 'Assets/Icon.appiconset/icon.png').write_bytes(data)
        with pytest.raises(ValueError, match=message):
            apple_resources.png_size(apple_consumer, 'Assets/Icon.appiconset/icon.png')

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
        assert not apple_resources.validate(config)
        assert not apple_resources.validate(
            config,
            app=apple_consumer / 'artifacts/Example.app',
            variant=variant,
        )
        assert snapshot_files(apple_consumer) == before


# !SECTION
