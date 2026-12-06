"""
:mod:`tests.unit.checks.test_u_apple_project_settings` module.

Verify conditional settings in every selected native target configuration.
"""

from pathlib import Path

import pytest

from popo.checks import apple_project
from popo.checks._openstep import parse_project
from popo.checks._xcode import mapping
from popo.config.apple_contracts import load_contract_config
from tests.support.apple_contracts import write_project
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestAppleProjectSettings:
    """
    Keep condition tokens, literal values, and configuration references exact.
    """

    @pytest.mark.parametrize(
        'pointer,value,message',
        (
            (('objects', 'CONFIGS', 'isa'), 'PBXGroup', 'invalid configuration list'),
            (
                ('objects', 'CONFIGS', 'buildConfigurations'),
                [],
                'missing target configurations',
            ),
            (
                ('objects', 'CONFIGS', 'buildConfigurations'),
                ['LOCAL', 'LOCAL'],
                'ambiguous configuration name',
            ),
            (('objects', 'CLOUD', 'isa'), 'PBXGroup', 'invalid build configuration'),
            (('objects', 'CLOUD', 'name'), 'Debug', 'ambiguous configuration name'),
            (
                ('objects', 'LOCAL', 'buildSettings', 'INFOPLIST_FILE'),
                'Wrong.plist',
                'conditional build settings differ',
            ),
            (
                ('objects', 'CLOUD', 'buildSettings', 'StorageMode'),
                'local',
                'conditional build settings differ',
            ),
            (
                (
                    'objects',
                    'CLOUD',
                    'buildSettings',
                    'SWIFT_ACTIVE_COMPILATION_CONDITIONS',
                ),
                'CLOUD_MODE_EXTRA',
                'conditional build settings differ',
            ),
            (
                (
                    'objects',
                    'CLOUD',
                    'buildSettings',
                    'SWIFT_ACTIVE_COMPILATION_CONDITIONS',
                ),
                {},
                'invalid condition tokens',
            ),
            (
                (
                    'objects',
                    'CLOUD',
                    'buildSettings',
                    'SWIFT_ACTIVE_COMPILATION_CONDITIONS',
                ),
                [{}],
                'invalid condition tokens',
            ),
            (
                (
                    'objects',
                    'CLOUD',
                    'buildSettings',
                    'SWIFT_ACTIVE_COMPILATION_CONDITIONS',
                ),
                ['CLOUD_MODE', {}],
                'invalid condition tokens',
            ),
        ),
    )
    def test_conditional_settings_drift_fails(
        self,
        apple_consumer: Path,
        pointer: tuple[str, ...],
        value: object,
        message: str,
    ) -> None:
        """
        Reject configuration aliases, malformed tokens, and setting drift.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Disposable native project.
        pointer : tuple[str, ...]
            Object-graph location to replace.
        value : object
            Invalid fixture value; never a real consumer setting.
        message : str
            Complete owned rejection reason, excluding the command prefix.
        """
        document = mapping(
            parse_project(
                (apple_consumer / 'Example.xcodeproj/project.pbxproj').read_text(
                    encoding='utf-8',
                ),
            ),
        )
        target = document
        for key in pointer[:-1]:
            target = mapping(target[key])
        target[pointer[-1]] = value
        write_project(apple_consumer, document)
        before = snapshot_files(apple_consumer)
        assert apple_project.validate(
            load_contract_config(apple_consumer, 'apple-project'),
        ) == [f'apple-project: {message}']
        assert snapshot_files(apple_consumer) == before

    @pytest.mark.parametrize('reverse', (False, True))
    @pytest.mark.parametrize(
        'flags',
        ('$(inherited) CLOUD_MODE', ['$(inherited)', 'CLOUD_MODE']),
    )
    def test_valid_contract_is_read_only(
        self,
        apple_consumer: Path,
        reverse: bool,
        flags: str | list[str],
    ) -> None:
        """
        Inspect real OpenStep, scheme, and test-source fixtures unchanged.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Synthetic consumer with independent names and configuration.
        reverse : bool
            Whether native configuration references appear in reverse order.
        flags : str or list[str]
            Equivalent string or array form of the configured condition tokens.
        """
        path = apple_consumer / 'Example.xcodeproj/project.pbxproj'
        document = mapping(parse_project(path.read_text(encoding='utf-8')))
        objects = mapping(document['objects'])
        listing = mapping(objects['CONFIGS'])
        listing['buildConfigurations'] = (
            ['CLOUD', 'LOCAL'] if reverse else ['LOCAL', 'CLOUD']
        )
        settings = mapping(mapping(objects['CLOUD'])['buildSettings'])
        settings['SWIFT_ACTIVE_COMPILATION_CONDITIONS'] = flags
        write_project(apple_consumer, document)
        before = snapshot_files(apple_consumer)
        assert (
            apple_project.validate(
                load_contract_config(apple_consumer, 'apple-project'),
            )
            == []
        )
        assert snapshot_files(apple_consumer) == before


# !SECTION
