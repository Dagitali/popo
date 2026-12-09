"""
:mod:`tests.support.apple_contracts` module.

Shared test support for apple contracts scenarios.

Notes
-----
Provide synthetic Apple contracts without application names or native tools.
"""

import binascii
import json
import plistlib
import struct
import zlib
from pathlib import Path
from typing import Any

import pytest

# SECTION: FUNCTIONS


def png(
    width: int = 1,
    height: int = 1,
) -> bytes:
    """
    Encode tiny opaque RGB fixtures with valid checksums and pixel rows.

    Parameters
    ----------
    width, height : int, optional
        Positive synthetic dimensions, defaulting to one pixel.

    Returns
    -------
    bytes
        Complete noninterlaced 8-bit RGB PNG input.
    """

    def chunk(
        kind: bytes,
        data: bytes,
    ) -> bytes:
        """
        Frame synthetic chunk data with its size and CRC.

        Parameters
        ----------
        kind : bytes
            Four-byte PNG chunk type.
        data : bytes
            Synthetic chunk payload.

        Returns
        -------
        bytes
            Framed payload with its computed CRC.
        """
        return (
            struct.pack('>I', len(data))
            + kind
            + data
            + struct.pack('>I', binascii.crc32(kind + data) & 0xFFFFFFFF)
        )

    header = struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)
    rows = (b'\0' + b'\x24\x66\x42' * width) * height
    return (
        b'\x89PNG\r\n\x1a\n'
        + chunk(b'IHDR', header)
        + chunk(b'IDAT', zlib.compress(rows))
        + chunk(b'IEND', b'')
    )


def write_project(
    root: Path,
    document: dict[str, Any],
) -> None:
    """
    Serialize synthetic native dictionaries into real OpenStep syntax.

    Parameters
    ----------
    root : pathlib.Path
        Disposable consumer directory with an Example.xcodeproj folder.
    document : dict[str, Any]
        Synthetic dictionaries, arrays, and string settings.
    """

    def encode(value: Any) -> str:
        """
        Render a supported synthetic OpenStep value.

        Parameters
        ----------
        value : Any
            String, list, or mapping owned by the fixture.

        Returns
        -------
        str
            OpenStep value with quoted keys and scalar values.
        """
        if isinstance(value, dict):
            return (
                '{'
                + ''.join(
                    json.dumps(key) + '=' + encode(item) + ';'
                    for key, item in value.items()
                )
                + '}'
            )
        if isinstance(value, list):
            return '(' + ','.join(encode(item) for item in value) + ')'
        return json.dumps(value)

    (root / 'Example.xcodeproj/project.pbxproj').write_text(encode(document))


# !SECTION


# SECTION: FIXTURES


@pytest.fixture
def apple_consumer(
    tmp_path: Path,
) -> Path:
    """
    Build real synthetic project, icon, SVG, plist, and packaged inputs.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Disposable consumer boundary, separate from the actual repository.

    Returns
    -------
    pathlib.Path
        Configured consumer root with an explicit app artifact under artifacts.
    """
    for name in (
        'Example.xcodeproj/xcshareddata/xcschemes',
        'UITests',
        'Assets/Icon.appiconset',
        'Assets/Brand.icon/Assets',
        'artifacts/Example.app',
    ):
        (tmp_path / name).mkdir(parents=True)
    (
        tmp_path / 'popo.toml'
    ).write_text("""checks = ["check-apple-project", "check-apple-resources"]
[profiles.apple]
checks = ["check-apple-project", "check-apple-resources"]
[apple-project]
project = "Example.xcodeproj/project.pbxproj"
schemes = ["Example.xcodeproj/xcshareddata/xcschemes/*.xcscheme"]
test-plans = ["*.xctestplan"]
[apple-project.targets]
Example = ["Sources"]
ExampleUITests = ["UITests"]
[apple-project.test-sources]
ExampleUITests = ["UITests/*.swift"]
[[apple-project.scheme-arguments]]
path = "Example.xcodeproj/xcshareddata/xcschemes/Example.xcscheme"
arguments = ["--disposable"]
[[apple-project.settings-rules]]
target = "Example"
condition = {setting = "SWIFT_ACTIVE_COMPILATION_CONDITIONS", token = "CLOUD_MODE"}
enabled = {INFOPLIST_FILE = "Config/Cloud.plist", StorageMode = "cloud"}
disabled = {INFOPLIST_FILE = "Config/Local.plist", StorageMode = "local"}
[[apple-resources.icon-sets]]
path = "Assets/Icon.appiconset"
slots = [{idiom = "universal", platform = "ios", size = "1x1"}]
[[apple-resources.layered-icons]]
path = "Assets/Brand.icon"
minimum-layers = 2
view-box = "0 0 1 1"
forbidden-elements = ["image", "text", "script", "style", "foreignObject"]
[apple-resources.app]
expected = {CFBundleIdentifier = "org.example.product", \
ITSAppUsesNonExemptEncryption = false}
privacy-manifest = "PrivacyInfo.xcprivacy"
variants = {local = {StorageMode = "local"}, cloud = {StorageMode = "cloud"}}
minimum-os = {keys = ["MinimumOSVersion", "LSMinimumSystemVersion"], expected = "27.0"}
""")
    objects = {
        'ROOT': {'isa': 'PBXProject', 'targets': ['APP', 'TEST']},
        'APP': {
            'isa': 'PBXNativeTarget',
            'name': 'Example',
            'productReference': 'PRODUCT',
            'fileSystemSynchronizedGroups': ['SOURCES'],
            'buildConfigurationList': 'CONFIGS',
        },
        'TEST': {
            'isa': 'PBXNativeTarget',
            'name': 'ExampleUITests',
            'productReference': 'TESTPRODUCT',
            'fileSystemSynchronizedGroups': ['TESTS'],
        },
        'PRODUCT': {'isa': 'PBXFileReference'},
        'TESTPRODUCT': {'isa': 'PBXFileReference'},
        'SOURCES': {
            'isa': 'PBXFileSystemSynchronizedRootGroup',
            'path': 'Sources',
        },
        'TESTS': {
            'isa': 'PBXFileSystemSynchronizedRootGroup',
            'path': 'UITests',
        },
        'CONFIGS': {
            'isa': 'XCConfigurationList',
            'buildConfigurations': ['LOCAL', 'CLOUD'],
        },
        'LOCAL': {
            'isa': 'XCBuildConfiguration',
            'name': 'Debug',
            'buildSettings': {
                'SWIFT_ACTIVE_COMPILATION_CONDITIONS': '',
                'INFOPLIST_FILE': 'Config/Local.plist',
                'StorageMode': 'local',
            },
        },
        'CLOUD': {
            'isa': 'XCBuildConfiguration',
            'name': 'CloudDebug',
            'buildSettings': {
                'SWIFT_ACTIVE_COMPILATION_CONDITIONS': '$(inherited) CLOUD_MODE',
                'INFOPLIST_FILE': 'Config/Cloud.plist',
                'StorageMode': 'cloud',
            },
        },
    }
    write_project(tmp_path, {'rootObject': 'ROOT', 'objects': objects})
    (tmp_path / 'Example.xcodeproj/xcshareddata/xcschemes/Example.xcscheme').write_text(
        """<Scheme>
  <BuildAction>
    <BuildableReference BlueprintIdentifier="APP" BlueprintName="Example"
      ReferencedContainer="container:Example.xcodeproj"/>
  </BuildAction>
  <TestAction><CommandLineArguments>
    <CommandLineArgument argument="--disposable" isEnabled="YES"/>
  </CommandLineArguments></TestAction>
</Scheme>""",
    )
    plan = {
        'testTargets': [
            {
                'target': {
                    'name': 'ExampleUITests',
                    'identifier': 'TEST',
                    'containerPath': 'container:Example.xcodeproj',
                },
                'selectedTests': ['SmokeTests/testOpen()'],
                'skippedTests': ['SmokeTests/testOther()'],
            },
        ],
    }
    (tmp_path / 'Smoke.xctestplan').write_text(json.dumps(plan))
    (tmp_path / 'UITests/Smoke.swift').write_text("""import XCTest
class SmokeTests: XCTestCase {
    func testOpen() {}
}
extension SmokeTests {
    func testOther() {}
}
""")
    (tmp_path / 'Assets/Icon.appiconset/Contents.json').write_text(
        json.dumps(
            {
                'images': [
                    {
                        'filename': 'icon.png',
                        'idiom': 'universal',
                        'platform': 'ios',
                        'size': '1x1',
                    },
                ],
            },
        ),
    )
    (tmp_path / 'Assets/Icon.appiconset/icon.png').write_bytes(png())
    (tmp_path / 'Assets/Brand.icon/icon.json').write_text(
        json.dumps(
            {
                'groups': [
                    {
                        'layers': [
                            {'image-name': 'paper.svg'},
                            {'image-name': 'mark.svg'},
                        ],
                    },
                ],
            },
        ),
    )
    for name in ('paper.svg', 'mark.svg'):
        (tmp_path / f'Assets/Brand.icon/Assets/{name}').write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1">'
            '<path d="M0 0L1 1"/></svg>',
        )
    privacy = plistlib.dumps({'NSPrivacyTracking': False})
    (tmp_path / 'PrivacyInfo.xcprivacy').write_bytes(privacy)
    (tmp_path / 'artifacts/Example.app/PrivacyInfo.xcprivacy').write_bytes(privacy)
    (tmp_path / 'artifacts/Example.app/Info.plist').write_bytes(
        plistlib.dumps(
            {
                'CFBundleIdentifier': 'org.example.product',
                'ITSAppUsesNonExemptEncryption': False,
                'MinimumOSVersion': '27.0',
                'StorageMode': 'local',
            },
        ),
    )
    return tmp_path


# !SECTION
