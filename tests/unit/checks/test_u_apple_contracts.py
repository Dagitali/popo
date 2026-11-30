"""
:mod:`tests.unit.checks.test_u_apple_contracts` module.

Verify generic native contracts using disposable projects, assets, and apps.
"""

import binascii
import json
import plistlib
import struct
from pathlib import Path
from typing import Any

import pytest

from popo.checks import apple_project, apple_resources
from popo.checks._apple_inputs import read_bytes, xml_input
from popo.checks._openstep import parse_project
from popo.config import ConfigurationError
from popo.config.apple_contracts import load_contract_config
from tests.support.apple_contracts import png, write_project
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestAppleProject:
    """Keep native graph relationships and Swift test ownership structural."""

    def test_valid_contract_is_read_only(
        self,
        apple_consumer: Path,
    ) -> None:
        """
        Inspect real OpenStep, scheme, and test-source fixtures unchanged.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Synthetic consumer with independent names and configuration.
        """
        before = snapshot_files(apple_consumer)
        assert not apple_project.validate(
            load_contract_config(apple_consumer, 'apple-project'),
        )
        assert snapshot_files(apple_consumer) == before

    @pytest.mark.parametrize(
        'pointer,value',
        [
            (('rootObject',), 'MISSING'),
            (('objects', 'ROOT', 'isa'), 'PBXGroup'),
            (('objects', 'ROOT', 'targets'), ['APP', 'APP', 'TEST']),
            (('objects', 'ROOT', 'targets'), {'APP': 'APP', 'TEST': 'TEST'}),
            (('objects', 'APP', 'productReference'), 'MISSING'),
            (('objects', 'PRODUCT', 'isa'), 'PBXGroup'),
            (('objects', 'APP', 'fileSystemSynchronizedGroups'), []),
            (
                ('objects', 'APP', 'fileSystemSynchronizedGroups'),
                {'SOURCES': 'SOURCES'},
            ),
            (('objects', 'SOURCES', 'path'), 'Elsewhere'),
            (('objects', 'SOURCES', 'isa'), 'PBXGroup'),
            (('objects', 'TEST', 'name'), 'Example'),
            (('objects', 'CONFIGS', 'isa'), 'PBXGroup'),
            (('objects', 'CONFIGS', 'buildConfigurations'), []),
            (('objects', 'CONFIGS', 'buildConfigurations'), ['LOCAL', 'LOCAL']),
            (('objects', 'CLOUD', 'isa'), 'PBXGroup'),
            (('objects', 'CLOUD', 'name'), 'Debug'),
            (('objects', 'LOCAL', 'buildSettings', 'INFOPLIST_FILE'), 'Wrong.plist'),
            (('objects', 'CLOUD', 'buildSettings', 'StorageMode'), 'local'),
            (
                (
                    'objects',
                    'CLOUD',
                    'buildSettings',
                    'SWIFT_ACTIVE_COMPILATION_CONDITIONS',
                ),
                'CLOUD_MODE_EXTRA',
            ),
        ],
    )
    def test_graph_drift_fails(
        self,
        apple_consumer: Path,
        pointer: tuple[str, ...],
        value: Any,
    ) -> None:
        """
        Reject broken membership, aliases, and conditional-setting drift.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Disposable native project.
        pointer : tuple[str, ...]
            Object-graph location to replace.
        value : Any
            Invalid fixture value; never a real consumer setting.
        """
        document = parse_project(
            (apple_consumer / 'Example.xcodeproj/project.pbxproj').read_text(),
        )
        target = document
        for key in pointer[:-1]:
            target = target[key]
        target[pointer[-1]] = value
        write_project(apple_consumer, document)
        assert apple_project.validate(
            load_contract_config(apple_consumer, 'apple-project'),
        )

    @pytest.mark.parametrize(
        'old,new',
        [
            ('BlueprintIdentifier="APP"', 'BlueprintIdentifier="MISSING"'),
            ('BlueprintName="Example"', 'BlueprintName="Wrong"'),
            ('container:Example.xcodeproj', 'container:Elsewhere.xcodeproj'),
            ('isEnabled="YES"', 'isEnabled="NO"'),
            ('TestAction', 'LaunchAction'),
            ('<Scheme>', '<NotScheme>'),
            ('<Scheme>', '<!DOCTYPE Scheme [<!ENTITY content "value">]><Scheme>'),
        ],
    )
    def test_scheme_drift_fails(
        self,
        apple_consumer: Path,
        old: str,
        new: str,
    ) -> None:
        """
        Validate actual XML references and enabled disposable test arguments.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Disposable scheme and project graph.
        old, new : str
            Exact synthetic fragment and invalid replacement.
        """
        path = (
            apple_consumer / 'Example.xcodeproj/xcshareddata/xcschemes/Example.xcscheme'
        )
        path.write_text(path.read_text().replace(old, new))
        assert apple_project.validate(
            load_contract_config(apple_consumer, 'apple-project'),
        )

    @pytest.mark.parametrize(
        'field,value',
        [
            ('selectedTests', ['Missing/testOpen()']),
            ('selectedTests', ['SmokeTests/testMissing()']),
            ('skippedTests', ['SmokeTests/testMissing()']),
            ('selectedTests', 'SmokeTests'),
            ('selectedTests', [False]),
            ('target', {'name': 'ExampleUITests', 'identifier': 'APP'}),
            (
                'target',
                {
                    'name': 'ExampleUITests',
                    'identifier': 'TEST',
                    'containerPath': 'container:Wrong.xcodeproj',
                },
            ),
        ],
    )
    def test_plan_drift_fails(
        self,
        apple_consumer: Path,
        field: str,
        value: Any,
    ) -> None:
        """
        Reject invalid test targets and selected or skipped test references.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Disposable project and plan.
        field : str
            Synthetic plan-member field to replace.
        value : Any
            Malformed or unresolved member value.
        """
        path = apple_consumer / 'Smoke.xctestplan'
        document = json.loads(path.read_text())
        document['testTargets'][0][field] = value
        path.write_text(json.dumps(document))
        assert apple_project.validate(
            load_contract_config(apple_consumer, 'apple-project'),
        )

    @pytest.mark.parametrize(
        'source',
        [
            '// class SmokeTests { func testOpen() {} func testOther() {} }',
            'let note = "class SmokeTests { func testOpen() {} }"',
            'class SmokeTests {}\n'
            'class Other { func testOpen() {} func testOther() {} }',
            'class SmokeTests { class Nested { '
            'func testOpen() {} func testOther() {} } }',
            'extension SmokeTests { func testOpen() {} func testOther() {} }',
        ],
    )
    def test_hidden_or_unrelated_methods_do_not_satisfy_plan(
        self,
        apple_consumer: Path,
        source: str,
    ) -> None:
        """
        Use native Swift ownership rather than matching comments or strings.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Synthetic test-source checkout.
        source : str
            Misleading text without the required directly owned suite methods.
        """
        (apple_consumer / 'UITests/Smoke.swift').write_text(source)
        assert apple_project.validate(
            load_contract_config(apple_consumer, 'apple-project'),
        )


class TestAppleResources:
    """Validate source images and explicitly selected packaged metadata."""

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
        document = json.loads(path.read_text())
        document['images'][0][field] = value
        path.write_text(json.dumps(document))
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
        path.write_text(path.read_text().replace('<path d="M0 0L1 1"/>', replacement))
        assert apple_resources.validate(
            load_contract_config(apple_consumer, 'apple-resources'),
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
        policy.write_text(
            policy.read_text().replace(
                'size = "1x1"',
                f'size = "83.5x83.5", scale = "{scale}"',
            ),
        )
        path = apple_consumer / 'Assets/Icon.appiconset/Contents.json'
        document = json.loads(path.read_text())
        document['images'][0].update(size='83.5x83.5', scale=scale)
        path.write_text(json.dumps(document))
        (apple_consumer / 'Assets/Icon.appiconset/icon.png').write_bytes(png(167, 167))
        failures = apple_resources.validate(
            load_contract_config(apple_consumer, 'apple-resources'),
        )
        assert (not failures) == accepted


class TestAppleContractInputs:
    """
    Fail closed on malformed policy, missing selections, and unsafe paths.
    """

    @pytest.mark.parametrize(
        'old,new',
        [
            ('project = "Example.xcodeproj/project.pbxproj"', 'project = "../secret"'),
            ('project = "Example.xcodeproj/project.pbxproj"', 'project = "C:/secret"'),
            ('[apple-project]', '[apple-project]\nunknown = true'),
            ('Example = ["Sources"]', 'Example = []'),
            ('target = "Example"', 'target = "Missing"'),
            ('view-box = "0 0 1 1"', 'view-box = false'),
        ],
    )
    def test_configuration_is_strict(
        self,
        apple_consumer: Path,
        old: str,
        new: str,
    ) -> None:
        """
        Reject malformed paths, unknown fields, and unselected targets.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Consumer with the two opt-in contract tables.
        old, new : str
            Exact policy fragment and invalid replacement.
        """
        path = apple_consumer / 'popo.toml'
        path.write_text(path.read_text().replace(old, new))
        domain = 'apple-resources' if old.startswith('view-box') else 'apple-project'
        with pytest.raises(ConfigurationError):
            load_contract_config(apple_consumer, domain)

    @pytest.mark.parametrize(
        'relative',
        (
            'Example.xcodeproj/project.pbxproj',
            'UITests/Smoke.swift',
            'Smoke.xctestplan',
            'Example.xcodeproj/xcshareddata/xcschemes/Example.xcscheme',
        ),
    )
    def test_missing_or_symlinked_project_inputs_fail(
        self,
        apple_consumer: Path,
        tmp_path: Path,
        relative: str,
    ) -> None:
        """
        Reject both missing files and links instead of silently reducing scope.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Configured source selection.
        tmp_path : pathlib.Path
            Disposable boundary for the link target.
        relative : str
            Required input to remove, then replace with a symlink.
        """
        path = apple_consumer / relative
        data = path.read_bytes()
        path.unlink()
        config = load_contract_config(apple_consumer, 'apple-project')
        assert apple_project.validate(config)
        destination = tmp_path / 'outside.txt'
        destination.write_bytes(data)
        try:
            path.symlink_to(destination)
        except OSError:
            pytest.skip('symlink creation is unavailable on this host')
        assert apple_project.validate(config)

    def test_bounded_reads_and_utf16_entities_fail(
        self,
        apple_consumer: Path,
    ) -> None:
        """
        Bound byte reads and reject encoded entity declarations before parsing.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Disposable ordinary input directory.
        """
        path = apple_consumer / 'huge.txt'
        path.write_bytes(b'x' * (8 * 1024 * 1024 + 1))
        with pytest.raises(ValueError):
            read_bytes(apple_consumer, 'huge.txt')
        path.write_bytes(
            '<!DOCTYPE x [<!ENTITY y "value">]><x>&y;</x>'.encode('utf-16'),
        )
        with pytest.raises((UnicodeError, ValueError)):
            xml_input(apple_consumer, 'huge.txt')


# !SECTION
