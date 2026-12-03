"""
:mod:`tests.unit.checks.test_u_apple_project` module.

Verify generic native contracts using disposable projects, assets, and apps.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from popo.checks import apple_project
from popo.checks._openstep import parse_project
from popo.config.apple_contracts import load_contract_config
from tests.support.apple_contracts import write_project
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestAppleProject:
    """Keep native graph relationships and Swift test ownership structural."""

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
            (apple_consumer / 'Example.xcodeproj/project.pbxproj').read_text(
                encoding='utf-8',
            ),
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
        document = json.loads(path.read_text(encoding='utf-8'))
        document['testTargets'][0][field] = value
        path.write_text(json.dumps(document), encoding='utf-8')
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
        original = path.read_text(encoding='utf-8')
        assert old in original
        path.write_text(original.replace(old, new), encoding='utf-8')
        assert apple_project.validate(
            load_contract_config(apple_consumer, 'apple-project'),
        )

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


# !SECTION
