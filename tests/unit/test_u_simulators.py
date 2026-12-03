"""
:mod:`tests.unit.test_u_simulators` module.

Validate pure inventory selection, numeric ordering, and strict consumer rules.
"""

import copy
from pathlib import Path
from typing import Any, Literal, cast

import pytest

from popo.config import ConfigurationError
from popo.config.apple_simulators import load_simulator_profiles
from popo.simulators import MAX_INPUT_BYTES, decode_inventory, select

# SECTION: TESTS


class TestSimulatorSelection:
    """Verify offline simulator selection contracts with isolated fixtures."""

    @pytest.mark.parametrize('profile', ['large', 'compat'])
    @pytest.mark.parametrize(
        'suffixes',
        [('', '-0'), ('', '-iPhone19-4'), ('-0-iPhone19-4', '-iPhone19-4')],
    )
    def test_equivalent_runtime_type_ties_are_explicit(
        self,
        simulator_consumer: Path,
        profile: str,
        suffixes: tuple[str, str],
    ) -> None:
        """
        Do not let equivalent runtime spellings make type choice
        order-dependent.
        """
        identifier = 'com.apple.CoreSimulator.SimRuntime.iOS-26-2'
        values = [
            {
                'identifier': identifier + suffix,
                'version': '26.2' + suffix.partition('-iPhone')[0].replace('-', '.'),
                'isAvailable': True,
                'supportedDeviceTypes': [
                    {
                        'name': 'Phone Max',
                        'identifier': (
                            'com.apple.CoreSimulator.SimDeviceType.Phone-Max'
                        ),
                    },
                ],
            }
            for suffix in suffixes
        ]
        rules = load_simulator_profiles(simulator_consumer)
        first = select({'runtimes': values}, rules, profile, kind='device-type')
        values.reverse()
        assert select({'runtimes': values}, rules, profile, kind='device-type') == first
        assert first is not None
        assert first['runtime'] == min(value['identifier'] for value in values)

    def test_finite_json_numbers_and_overflow(self) -> None:
        """
        Allow ordinary JSON numbers while rejecting floating-point overflow.
        """
        assert decode_inventory(b'{"value": 0.5}') == {'value': 0.5}
        with pytest.raises(ValueError):
            decode_inventory(b'{"value": 1e999}')

    @pytest.mark.parametrize('kind', ['device', 'device-type'])
    def test_hardware_qualified_runtime(
        self,
        simulator_consumer: Path,
        qualified_simulator_inventory: dict[str, Any],
        kind: Literal['device', 'device-type'],
    ) -> None:
        """
        Select by the OS release while retaining the full native runtime
        identity.
        """
        profiles = load_simulator_profiles(simulator_consumer)
        result = select(
            qualified_simulator_inventory,
            profiles,
            'large',
            os_version='26.10',
            kind=kind,
        )
        assert result is not None
        assert (
            result['runtime']
            == 'com.apple.CoreSimulator.SimRuntime.iOS-26-10-iPhone19-4'
        )
        assert result['os'] == '26.10'
        assert result['name'] == 'Phone Max'
        assert (
            select(
                qualified_simulator_inventory,
                profiles,
                'large',
                os_version='26.2',
                kind=kind,
            )
            is None
        )
        qualified_simulator_inventory['runtimes'].reverse()
        assert (
            select(
                qualified_simulator_inventory,
                profiles,
                'large',
                os_version='26.10',
                kind=kind,
            )
            == result
        )
        if kind == 'device':
            del qualified_simulator_inventory['runtimes']
            assert (
                select(
                    qualified_simulator_inventory,
                    profiles,
                    'large',
                    os_version='26.10',
                )
                == result
            )

    @pytest.mark.parametrize(
        'before,after',
        [
            ('"latest"', '"oldest"'),
            ('"26.0"', '"26"'),
            ('"26.0"', '" 26.0"'),
            ('"27.0"', '"25.0"'),
            ('name-prefix', 'unknown-field'),
            ('contains-any = ["Max", "Plus"]', 'contains-any = ["Max", "Max"]'),
            ('name-prefix = "Phone"', 'name-prefix = "PRIVATE\\n"'),
        ],
    )
    def test_invalid_config(
        self,
        simulator_consumer: Path,
        before: str,
        after: str,
    ) -> None:
        """
        Reject unknown fields, malformed versions, ranges, and duplicate
        matchers.
        """
        source = simulator_consumer / 'pyproject.toml'
        source.write_text(source.read_text().replace(before, after))
        with pytest.raises(ConfigurationError):
            load_simulator_profiles(simulator_consumer)

    @pytest.mark.parametrize(
        'problem',
        [
            'devices-shape',
            'entries-shape',
            'bad-runtime',
            'bad-name',
            'bad-uuid',
            'boolean',
            'duplicate',
            'missing-runtime',
            'duplicate-runtime',
            'version-mismatch',
            'runtime-boolean',
            'runtime-shape',
            'runtime-item',
            'runtime-version',
            'types-shape',
            'type-id',
            'duplicate-type',
        ],
    )
    def test_invalid_inventory(
        self,
        simulator_consumer: Path,
        simulator_inventory: dict[str, Any],
        problem: str,
    ) -> None:
        """
        Reject malformed relevant inventory and conflicting identity metadata.
        """
        data = simulator_inventory
        runtime = 'com.apple.CoreSimulator.SimRuntime.iOS-26-2'
        device = data['devices'][runtime][0]
        kind: Literal['device', 'device-type'] = 'device'
        if problem == 'devices-shape':
            data['devices'] = []
        elif problem == 'entries-shape':
            data['devices'][runtime] = {}
        elif problem == 'bad-runtime':
            data['devices'][runtime + '-x'] = []
        elif problem == 'bad-name':
            device['name'] = 'PRIVATE\n'
        elif problem == 'bad-uuid':
            device['udid'] = 'PRIVATE'
        elif problem == 'boolean':
            device['isAvailable'] = 1
        elif problem == 'duplicate':
            data['devices'][runtime].append(device.copy())
        elif problem == 'missing-runtime':
            data['runtimes'] = []
        elif problem == 'duplicate-runtime':
            data['runtimes'].append(data['runtimes'][0])
        elif problem == 'version-mismatch':
            data['runtimes'][0]['version'] = '26.3'
        elif problem == 'runtime-boolean':
            data['runtimes'][0]['isAvailable'] = 1
        elif problem == 'runtime-shape':
            data['runtimes'] = {}
        elif problem == 'runtime-item':
            data['runtimes'] = [False]
        elif problem == 'runtime-version':
            data['runtimes'][0]['version'] = 'PRIVATE'
        else:
            kind = 'device-type'
            if problem == 'types-shape':
                data['runtimes'][0]['supportedDeviceTypes'] = {}
            elif problem == 'type-id':
                supported_types = data['runtimes'][0]['supportedDeviceTypes']
                supported_types[0]['identifier'] = 'PRIVATE'
            else:
                values = data['runtimes'][0]['supportedDeviceTypes']
                values.append(values[0].copy())
        with pytest.raises(ValueError):
            select(
                data,
                load_simulator_profiles(simulator_consumer),
                'compact',
                kind=kind,
            )

    @pytest.mark.parametrize(
        'data',
        [
            b'[]',
            b'PRIVATE',
            b'\xff',
            b'{"devices": {}, "devices": {}}',
            b'{"devices": {}, "value": NaN}',
            b'x' * (MAX_INPUT_BYTES + 1),
        ],
    )
    def test_invalid_json(
        self,
        data: bytes,
    ) -> None:
        """Bound input size and reject duplicate or non-finite JSON data."""
        with pytest.raises((ValueError, UnicodeError)):
            decode_inventory(data)

    @pytest.mark.parametrize(
        'version',
        ['26', '26-2', '026.2', '26.2\nPRIVATE', '25.0', '27.0'],
    )
    def test_invalid_request(
        self,
        simulator_consumer: Path,
        simulator_inventory: dict[str, Any],
        version: str,
    ) -> None:
        """
        Reject malformed and out-of-range runtime requests before selecting.
        """
        with pytest.raises(ValueError):
            select(
                simulator_inventory,
                load_simulator_profiles(simulator_consumer),
                'compact',
                os_version=version,
            )

    @pytest.mark.parametrize(
        'profile,kind',
        [('missing', 'device'), ('compact', 'unknown')],
    )
    def test_invalid_selector(
        self,
        simulator_consumer: Path,
        profile: str,
        kind: str,
    ) -> None:
        """
        Reject unknown profiles and operation kinds rather than using defaults.
        """
        with pytest.raises(ValueError):
            select(
                {'devices': {}},
                load_simulator_profiles(simulator_consumer),
                profile,
                kind=cast(Any, kind),
            )

    @pytest.mark.parametrize(
        'suffix',
        [
            '-x',
            '-iPhone',
            '-iPhone19',
            '-iPhone19-4-extra',
            '-iPhone019-4',
            '-iPhone19-04',
            '-iPhone19-4\n',
            '-iPhone19-4/PRIVATE',
            '-0-0-0',
        ],
    )
    def test_malformed_runtime_qualifiers(
        self,
        simulator_consumer: Path,
        suffix: str,
    ) -> None:
        """
        Reject arbitrary suffixes instead of ignoring a partially parsed
        identifier.
        """
        inventory = {
            'devices': {'com.apple.CoreSimulator.SimRuntime.iOS-26-2' + suffix: []},
        }
        with pytest.raises(
            ValueError,
            match=r'(malformed simulator runtime identifier|invalid runtime key)',
        ):
            select(inventory, load_simulator_profiles(simulator_consumer), 'large')

    def test_minor_request_intersects_patch_floor(
        self,
        simulator_consumer: Path,
        simulator_inventory: dict[str, Any],
    ) -> None:
        """
        Accept a minor family containing an allowed patch above its zero patch.
        """
        source = simulator_consumer / 'pyproject.toml'
        source.write_text(
            source.read_text()
            .replace('minimum-version = "26.0"', 'minimum-version = "26.10.1"')
            .replace(
                'maximum-version-exclusive = "27.0"',
                'maximum-version-exclusive = "26.10.2"',
            ),
        )
        profiles = load_simulator_profiles(simulator_consumer)
        result = select(
            simulator_inventory,
            profiles,
            'compact',
            os_version='26.10',
        )
        assert result is not None and result['os'] == '26.10.1'
        with pytest.raises(ValueError):
            select(simulator_inventory, profiles, 'compact', os_version='26.10.0')

    def test_missing_match_and_optional_runtime_metadata(
        self,
        simulator_consumer: Path,
        simulator_inventory: dict[str, Any],
    ) -> None:
        """
        Accept devices-only exports and return absence without inventing a
        device.
        """
        profiles = load_simulator_profiles(simulator_consumer)
        assert select({'devices': {}}, profiles, 'compact') is None
        simulator_inventory.pop('runtimes')
        assert select(simulator_inventory, profiles, 'compact') is not None
        with pytest.raises(ValueError):
            select(simulator_inventory, profiles, 'compact', kind='device-type')

    @pytest.mark.parametrize(
        'profile,version,identity',
        [
            ('compact', None, 3),
            ('compact', '26.2', 1),
            ('compact', '26.10', 3),
            ('compact', '26.10.0', 2),
            ('compat', None, 1),
            ('large', '26.10', 4),
            ('dual', '26.10', 5),
            ('tablet', '26.10', 6),
        ],
    )
    def test_numeric_selection(
        self,
        simulator_consumer: Path,
        simulator_inventory: dict[str, Any],
        profile: str,
        version: str | None,
        identity: int,
    ) -> None:
        """
        Honor numeric runtime ordering, exact requests, and distinct profile
        rules.
        """
        before = copy.deepcopy(simulator_inventory)
        result = select(
            simulator_inventory,
            load_simulator_profiles(simulator_consumer),
            profile,
            os_version=version,
        )
        assert result is not None
        assert result['udid'].endswith(f'{identity:012d}')
        assert result['platform'] == 'iOS' and result['kind'] == 'device'
        assert 'dataPath' not in result
        assert simulator_inventory == before

    @pytest.mark.parametrize('kind', ['device', 'device-type'])
    def test_qualified_runtime_version_mismatch(
        self,
        simulator_consumer: Path,
        qualified_simulator_inventory: dict[str, Any],
        kind: Literal['device', 'device-type'],
    ) -> None:
        """
        A hardware suffix never bypasses identifier/version consistency checks.
        """
        for runtime in qualified_simulator_inventory['runtimes']:
            if runtime['identifier'].endswith('-iPhone19-4'):
                runtime['version'] = '26.11'
        with pytest.raises(ValueError, match='runtime version differs'):
            select(
                qualified_simulator_inventory,
                load_simulator_profiles(simulator_consumer),
                'large',
                kind=kind,
            )

    @pytest.mark.parametrize(
        'state',
        ['unavailable', 'available', 'malformed', 'duplicate'],
    )
    def test_removed_runtime_devices(
        self,
        simulator_consumer: Path,
        qualified_simulator_inventory: dict[str, Any],
        state: str,
    ) -> None:
        """
        Ignore removed runtimes only for valid, explicitly unavailable devices.
        """
        stale = qualified_simulator_inventory['devices'][
            'com.apple.CoreSimulator.SimRuntime.iOS-25-0'
        ][0]
        if state == 'available':
            stale['isAvailable'] = True
        elif state == 'malformed':
            stale['isAvailable'] = 0
        elif state == 'duplicate':
            stale['udid'] = qualified_simulator_inventory['devices'][
                'com.apple.CoreSimulator.SimRuntime.iOS-26-2'
            ][0]['udid']
        profiles = load_simulator_profiles(simulator_consumer)
        if state == 'unavailable':
            result = select(qualified_simulator_inventory, profiles, 'large')
            assert result is not None and result['name'] == 'Phone Max'
        else:
            with pytest.raises(ValueError):
                select(qualified_simulator_inventory, profiles, 'large')

    def test_standalone_precedence(
        self,
        simulator_consumer: Path,
    ) -> None:
        """
        Do not merge missing or malformed standalone settings with embedded
        policy.
        """
        (simulator_consumer / 'popo.toml').write_text('unknown = true')
        with pytest.raises(ConfigurationError):
            load_simulator_profiles(simulator_consumer)

    @pytest.mark.parametrize('kind', ['device', 'device-type'])
    def test_types_and_stable_order(
        self,
        simulator_consumer: Path,
        simulator_inventory: dict[str, Any],
        kind: Literal['device', 'device-type'],
    ) -> None:
        """
        Keep selection independent of input ordering and support native type
        lookup.
        """
        profiles = load_simulator_profiles(simulator_consumer)
        first = select(simulator_inventory, profiles, 'large', kind=kind)
        assert first is not None
        simulator_inventory['devices'] = dict(
            reversed(simulator_inventory['devices'].items()),
        )
        simulator_inventory['runtimes'].reverse()
        for values in simulator_inventory['devices'].values():
            values.reverse()
        assert select(simulator_inventory, profiles, 'large', kind=kind) == first
        if kind == 'device-type':
            assert first['identifier'].endswith('Phone-Max')
            assert 'udid' not in first

    def test_unavailable_runtime_is_not_a_match(
        self,
        simulator_consumer: Path,
        simulator_inventory: dict[str, Any],
    ) -> None:
        """
        Require runtime availability even when a device claims availability.
        """
        for item in simulator_inventory['runtimes']:
            item['isAvailable'] = False
        profiles = load_simulator_profiles(simulator_consumer)
        assert select(simulator_inventory, profiles, 'compact') is None
        assert (
            select(simulator_inventory, profiles, 'compact', kind='device-type') is None
        )

    def test_unrelated_platform_is_not_a_selection_input(
        self,
        simulator_consumer: Path,
        simulator_inventory: dict[str, Any],
    ) -> None:
        """
        Ignore unrelated platforms without attempting to interpret their
        fields.
        """
        runtime_identifier = 'com.apple.CoreSimulator.SimRuntime.tvOS-26-0'
        simulator_inventory['devices'][runtime_identifier] = None
        simulator_inventory['runtimes'].append(
            {
                'identifier': runtime_identifier,
            },
        )
        result = select(
            simulator_inventory,
            load_simulator_profiles(simulator_consumer),
            'compact',
        )
        assert result is not None and result['os'] == '26.10.1'


# !SECTION
