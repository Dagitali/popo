"""
:mod:`tests.unit.test_u_simulators` module.

Unit tests for :mod:`popo.simulators`.

Notes
-----
Validate pure inventory selection, numeric ordering, and strict consumer rules.
"""

from collections.abc import Iterator
from copy import deepcopy
from pathlib import Path
from typing import Any, Literal

import pytest

from popo.config.apple_simulators import SimulatorProfile, load_simulator_profiles
from popo.simulators import select
from tests.support.files import snapshot_files

# SECTION: FIXTURES


@pytest.fixture(name='simulator_profiles')
def simulator_profiles_fixture(
    simulator_consumer: Path,
) -> Iterator[dict[str, SimulatorProfile]]:
    """
    Load fresh profiles and preserve their state throughout a selection case.

    Parameters
    ----------
    simulator_consumer : pathlib.Path
        Disposable consumer with explicit matching and runtime policy.

    Yields
    ------
    dict[str, SimulatorProfile]
        Fresh validated profiles, without native discovery or execution.
    """
    profiles = load_simulator_profiles(simulator_consumer)
    before = deepcopy(profiles)
    files_before = snapshot_files(simulator_consumer)
    yield profiles
    assert profiles == before
    assert snapshot_files(simulator_consumer) == files_before


@pytest.fixture(name='expected_large_selection')
def expected_large_selection_fixture(
    kind: Literal['device', 'device-type'],
) -> dict[str, str]:
    """
    Specify complete large-profile output independently of inventory traversal.

    Parameters
    ----------
    kind : {'device', 'device-type'}
        Installed device or supported type selected by the requesting case.

    Returns
    -------
    dict[str, str]
        Exact whitelisted identity, runtime, OS, platform, name, and kind.
    """
    return {
        'kind': kind,
        'name': 'Phone Max',
        'runtime': 'com.apple.CoreSimulator.SimRuntime.iOS-26-10',
        'os': '26.10',
        'platform': 'iOS',
    } | (
        {'udid': '00000000-0000-0000-0000-000000000004'}
        if kind == 'device'
        else {'identifier': 'com.apple.CoreSimulator.SimDeviceType.Phone-Max'}
    )


# !SECTION


# SECTION: TESTS


class TestSimulatorSelection:
    """Verify offline simulator selection contracts with isolated fixtures."""

    @pytest.mark.parametrize('reverse_runtimes', (False, True))
    @pytest.mark.parametrize('profile', ('large', 'compat'))
    @pytest.mark.parametrize(
        'suffixes,expected_suffix',
        (
            (('', '-0'), ''),
            (('', '-iPhone19-4'), ''),
            (('-0-iPhone19-4', '-iPhone19-4'), '-0-iPhone19-4'),
        ),
    )
    def test_equivalent_runtime_type_ties_are_explicit(
        self,
        simulator_profiles: dict[str, SimulatorProfile],
        profile: str,
        suffixes: tuple[str, str],
        expected_suffix: str,
        reverse_runtimes: bool,
    ) -> None:
        """
        Do not let equivalent runtime spellings make type choice
        order-dependent.

        Parameters
        ----------
        simulator_profiles : dict[str, SimulatorProfile]
            Fresh validated simulator profiles checked unchanged when the
            fixture finishes.
        profile : str
            Explicit consumer simulator profile identifier; no profile is
            inferred.
        suffixes : tuple[str, str]
            Equivalent numeric-release spellings retaining distinct native
            runtime identities.
        expected_suffix : str
            Independent native runtime suffix expected to win a deterministic
            tie.
        reverse_runtimes : bool
            Reverse runtime declarations before selecting the expected
            equivalent release.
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
        if reverse_runtimes:
            values.reverse()
        inventory = {'runtimes': values}
        before = deepcopy(inventory)
        assert select(inventory, simulator_profiles, profile, kind='device-type') == {
            'kind': 'device-type',
            'name': 'Phone Max',
            'identifier': 'com.apple.CoreSimulator.SimDeviceType.Phone-Max',
            'runtime': identifier + expected_suffix,
            'os': '26.2' + expected_suffix.partition('-iPhone')[0].replace('-', '.'),
            'platform': 'iOS',
        }
        assert inventory == before

    @pytest.mark.parametrize('kind', ('device', 'device-type'))
    def test_hardware_qualified_runtime(
        self,
        simulator_profiles: dict[str, SimulatorProfile],
        qualified_simulator_inventory: dict[str, Any],
        kind: Literal['device', 'device-type'],
        expected_large_selection: dict[str, str],
    ) -> None:
        """
        Select by the OS release while retaining the full native runtime
        identity.

        Parameters
        ----------
        simulator_profiles : dict[str, SimulatorProfile]
            Fresh validated simulator profiles checked unchanged when the
            fixture finishes.
        qualified_simulator_inventory : dict[str, Any]
            Fresh inventory retaining hardware-qualified runtime identities and
            an unavailable stale device.
        kind : Literal['device', 'device-type']
            Installed device or supported device-type selection mode.
        expected_large_selection : dict[str, str]
            Independent complete expected result for the selected device or
            supported-type kind.
        """
        result = select(
            qualified_simulator_inventory,
            simulator_profiles,
            'large',
            os_version='26.10',
            kind=kind,
        )
        expected = expected_large_selection | {
            'runtime': 'com.apple.CoreSimulator.SimRuntime.iOS-26-10-iPhone19-4',
        }
        assert result == expected
        assert (
            select(
                qualified_simulator_inventory,
                simulator_profiles,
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
                simulator_profiles,
                'large',
                os_version='26.10',
                kind=kind,
            )
            == expected
        )
        if kind == 'device':
            del qualified_simulator_inventory['runtimes']
            assert (
                select(
                    qualified_simulator_inventory,
                    simulator_profiles,
                    'large',
                    os_version='26.10',
                )
                == expected
            )

    def test_minor_request_intersects_patch_floor(
        self,
        simulator_consumer: Path,
        simulator_inventory: dict[str, Any],
    ) -> None:
        """
        Accept a minor family containing an allowed patch above its zero patch.

        Parameters
        ----------
        simulator_consumer : pathlib.Path
            Isolated consumer declaring explicit offline simulator name and
            runtime rules.
        simulator_inventory : dict[str, Any]
            Fresh nested device/runtime inventory with deterministic identities
            and private extra fields.
        """
        source = simulator_consumer / 'pyproject.toml'
        content = source.read_text(encoding='utf-8')
        replacements = {
            'minimum-version = "26.0"': 'minimum-version = "26.10.1"',
            'maximum-version-exclusive = "27.0"': (
                'maximum-version-exclusive = "26.10.2"'
            ),
        }
        for before, after in replacements.items():
            assert before in content
            content = content.replace(before, after)
        source.write_text(content, encoding='utf-8')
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
        simulator_profiles: dict[str, SimulatorProfile],
        simulator_inventory: dict[str, Any],
    ) -> None:
        """
        Accept devices-only exports and return absence without inventing a
        device.

        Parameters
        ----------
        simulator_profiles : dict[str, SimulatorProfile]
            Fresh validated simulator profiles checked unchanged when the
            fixture finishes.
        simulator_inventory : dict[str, Any]
            Fresh nested device/runtime inventory with deterministic identities
            and private extra fields.
        """
        assert select({'devices': {}}, simulator_profiles, 'compact') is None
        simulator_inventory.pop('runtimes')
        assert select(simulator_inventory, simulator_profiles, 'compact') is not None
        with pytest.raises(ValueError):
            select(
                simulator_inventory,
                simulator_profiles,
                'compact',
                kind='device-type',
            )

    @pytest.mark.parametrize(
        'profile,version,identity,name,os_version',
        (
            ('compact', None, 3, 'Phone Zeta', '26.10.1'),
            ('compact', '26.2', 1, 'Phone Alpha', '26.2'),
            ('compact', '26.10', 3, 'Phone Zeta', '26.10.1'),
            ('compact', '26.10.0', 2, 'Phone Zeta', '26.10'),
            ('compat', None, 1, 'Phone Alpha', '26.2'),
            ('large', '26.10', 4, 'Phone Max', '26.10'),
            ('dual', '26.10', 5, 'Phone Duo', '26.10'),
            ('tablet', '26.10', 6, 'Tablet', '26.10'),
        ),
    )
    def test_numeric_selection(
        self,
        simulator_profiles: dict[str, SimulatorProfile],
        simulator_inventory: dict[str, Any],
        profile: str,
        version: str | None,
        identity: int,
        name: str,
        os_version: str,
    ) -> None:
        """
        Honor numeric runtime ordering, exact requests, and distinct profile
        rules.

        Parameters
        ----------
        simulator_profiles : dict[str, SimulatorProfile]
            Fresh validated simulator profiles checked unchanged when the
            fixture finishes.
        simulator_inventory : dict[str, Any]
            Fresh nested device/runtime inventory with deterministic identities
            and private extra fields.
        profile : str
            Explicit consumer simulator profile identifier; no profile is
            inferred.
        version : str | None
            Optional requested minor family or exact OS runtime release.
        identity : int
            Independent numeric suffix of the expected complete synthetic
            device UUID.
        name : str
            Exact expected selected device display name.
        os_version : str
            Exact expected OS release text returned by inventory selection.
        """
        before = deepcopy(simulator_inventory)
        result = select(
            simulator_inventory,
            simulator_profiles,
            profile,
            os_version=version,
        )
        assert result == {
            'kind': 'device',
            'name': name,
            'udid': f'00000000-0000-0000-0000-{identity:012d}',
            'runtime': 'com.apple.CoreSimulator.SimRuntime.iOS-'
            + os_version.replace('.', '-'),
            'os': os_version,
            'platform': 'iOS',
        }
        assert simulator_inventory == before

    @pytest.mark.parametrize(
        'state',
        ('unavailable', 'available', 'malformed', 'duplicate'),
    )
    def test_removed_runtime_devices(
        self,
        simulator_profiles: dict[str, SimulatorProfile],
        qualified_simulator_inventory: dict[str, Any],
        state: str,
    ) -> None:
        """
        Ignore removed runtimes only for valid, explicitly unavailable devices.

        Parameters
        ----------
        simulator_profiles : dict[str, SimulatorProfile]
            Fresh validated simulator profiles checked unchanged when the
            fixture finishes.
        qualified_simulator_inventory : dict[str, Any]
            Fresh inventory retaining hardware-qualified runtime identities and
            an unavailable stale device.
        state : str
            Availability or identity state assigned to a removed-runtime
            device.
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
        if state == 'unavailable':
            result = select(qualified_simulator_inventory, simulator_profiles, 'large')
            assert result is not None and result['name'] == 'Phone Max'
        else:
            with pytest.raises(ValueError):
                select(qualified_simulator_inventory, simulator_profiles, 'large')

    @pytest.mark.parametrize('reverse_inventory', (False, True))
    @pytest.mark.parametrize('kind', ('device', 'device-type'))
    def test_types_and_stable_order(
        self,
        simulator_profiles: dict[str, SimulatorProfile],
        simulator_inventory: dict[str, Any],
        kind: Literal['device', 'device-type'],
        expected_large_selection: dict[str, str],
        reverse_inventory: bool,
    ) -> None:
        """
        Keep selection independent of input ordering and support native type
        lookup.

        Parameters
        ----------
        simulator_profiles : dict[str, SimulatorProfile]
            Fresh validated simulator profiles checked unchanged when the
            fixture finishes.
        simulator_inventory : dict[str, Any]
            Fresh nested device/runtime inventory with deterministic identities
            and private extra fields.
        kind : Literal['device', 'device-type']
            Installed device or supported device-type selection mode.
        expected_large_selection : dict[str, str]
            Independent complete expected result for the selected device or
            supported-type kind.
        reverse_inventory : bool
            Reverse runtime and device order before checking order-independent
            selection.
        """
        if reverse_inventory:
            simulator_inventory['devices'] = dict(
                reversed(simulator_inventory['devices'].items()),
            )
            simulator_inventory['runtimes'].reverse()
            for values in simulator_inventory['devices'].values():
                values.reverse()
        before = deepcopy(simulator_inventory)
        assert (
            select(simulator_inventory, simulator_profiles, 'large', kind=kind)
            == expected_large_selection
        )
        assert simulator_inventory == before

    @pytest.mark.parametrize('kind', ('device', 'device-type'))
    def test_unavailable_runtime_is_not_a_match(
        self,
        simulator_profiles: dict[str, SimulatorProfile],
        simulator_inventory: dict[str, Any],
        kind: Literal['device', 'device-type'],
    ) -> None:
        """
        Require runtime availability even when a device claims availability.

        Parameters
        ----------
        simulator_profiles : dict[str, SimulatorProfile]
            Fresh validated simulator profiles checked unchanged when the
            fixture finishes.
        simulator_inventory : dict[str, Any]
            Fresh nested device/runtime inventory with deterministic identities
            and private extra fields.
        kind : Literal['device', 'device-type']
            Installed device or supported device-type selection mode.
        """
        for item in simulator_inventory['runtimes']:
            item['isAvailable'] = False
        assert (
            select(simulator_inventory, simulator_profiles, 'compact', kind=kind)
            is None
        )

    def test_unrelated_platform_is_not_a_selection_input(
        self,
        simulator_profiles: dict[str, SimulatorProfile],
        simulator_inventory: dict[str, Any],
    ) -> None:
        """
        Ignore unrelated platforms without attempting to interpret their
        fields.

        Parameters
        ----------
        simulator_profiles : dict[str, SimulatorProfile]
            Fresh validated simulator profiles checked unchanged when the
            fixture finishes.
        simulator_inventory : dict[str, Any]
            Fresh nested device/runtime inventory with deterministic identities
            and private extra fields.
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
            simulator_profiles,
            'compact',
        )
        assert result is not None and result['os'] == '26.10.1'


# !SECTION
