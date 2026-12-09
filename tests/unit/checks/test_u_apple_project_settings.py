"""
:mod:`tests.unit.checks.test_u_apple_project_settings` module.

Unit tests for :mod:`popo.checks.apple_project`.

Notes
-----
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

    #: Shared mutation location for valid and malformed condition-token forms.
    CONDITION_POINTER = (
        'objects',
        'CLOUD',
        'buildSettings',
        'SWIFT_ACTIVE_COMPILATION_CONDITIONS',
    )

    @pytest.mark.parametrize('reverse', (False, True), ids=('forward', 'reversed'))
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
                CONDITION_POINTER,
                'CLOUD_MODE_EXTRA',
                'conditional build settings differ',
            ),
            (
                CONDITION_POINTER,
                {},
                'invalid condition tokens',
            ),
            (
                CONDITION_POINTER,
                [{}],
                'invalid condition tokens',
            ),
            (
                CONDITION_POINTER,
                ['CLOUD_MODE', {}],
                'invalid condition tokens',
            ),
            pytest.param(
                CONDITION_POINTER,
                '$(inherited) CLOUD_MODE',
                None,
                id='string-tokens',
            ),
            pytest.param(
                CONDITION_POINTER,
                ['$(inherited)', 'CLOUD_MODE'],
                None,
                id='array-tokens',
            ),
        ),
    )
    def test_conditional_settings_are_read_only(
        self,
        apple_consumer: Path,
        pointer: tuple[str, ...],
        value: object,
        message: str | None,
        reverse: bool,
    ) -> None:
        """
        Accept literal settings and reject aliases, malformed tokens, or drift.

        Inspect real OpenStep, scheme, and test-source fixtures unchanged.
        Equivalent string/array condition tokens remain valid in either
        native configuration-reference order; defects cannot pass silently
        when the order changes.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Disposable native project.
        pointer : tuple[str, ...]
            Object-graph location to replace.
        value : object
            Valid string/array tokens or an invalid synthetic setting value.
            Values belong to the disposable fixture, never a real consumer.
        message : str or None
            Complete owned rejection reason without a command prefix, or None
            for accepted equivalent tokens.
        reverse : bool
            Whether native configuration references appear in reverse order.
        """
        path = apple_consumer / 'Example.xcodeproj/project.pbxproj'
        document = mapping(parse_project(path.read_text(encoding='utf-8')))
        objects = mapping(document['objects'])
        listing = mapping(objects['CONFIGS'])
        listing['buildConfigurations'] = (
            ['CLOUD', 'LOCAL'] if reverse else ['LOCAL', 'CLOUD']
        )
        target = document
        for key in pointer[:-1]:
            target = mapping(target[key])
        target[pointer[-1]] = value
        write_project(apple_consumer, document)
        before = snapshot_files(apple_consumer)
        assert apple_project.validate(
            load_contract_config(apple_consumer, 'apple-project'),
        ) == ([] if message is None else [f'apple-project: {message}'])
        assert snapshot_files(apple_consumer) == before


# !SECTION
