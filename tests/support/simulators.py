"""
:mod:`tests.support.simulators` module.

Shared test support for simulators scenarios.

Notes
-----
Provide fictional devices and explicit offline simulator-selection policy.
"""

from pathlib import Path
from typing import Any

import pytest

# SECTION: CONSTANTS


CONFIG = """[tool.popo.apple-simulators.profiles.compact]
platform = "iOS"
minimum-version = "26.0"
maximum-version-exclusive = "27.0"
name-prefix = "Phone"
exclude-prefixes = ["Phone Duo"]
exclude-contains = ["Max", "Plus"]
runtime-order = "latest"
[tool.popo.apple-simulators.profiles.compat]
platform = "iOS"
minimum-version = "26.0"
name-prefix = "Phone"
runtime-order = "name-first"
[tool.popo.apple-simulators.profiles.large]
platform = "iOS"
minimum-version = "26.0"
name-prefix = "Phone"
contains-any = ["Max", "Plus"]
exclude-prefixes = ["Phone Duo"]
runtime-order = "latest"
[tool.popo.apple-simulators.profiles.dual]
platform = "iOS"
minimum-version = "26.0"
name-prefix = "Phone Duo"
runtime-order = "latest"
[tool.popo.apple-simulators.profiles.tablet]
platform = "iOS"
minimum-version = "26.0"
name-prefix = "Tablet"
runtime-order = "latest"
"""


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='qualified_simulator_inventory')
def qualified_simulator_inventory_fixture(
    simulator_inventory: dict[str, Any],
) -> dict[str, Any]:
    """
    Include a hardware-specific runtime alongside ordinary releases.

    Parameters
    ----------
    simulator_inventory : dict[str, Any]
        Fresh base inventory, modified in place to qualify the 26.10 runtime
        and include an explicitly unavailable device on a removed runtime.

    Returns
    -------
    dict[str, Any]
        The same inventory object with matching device and runtime identities.
    """
    base = 'com.apple.CoreSimulator.SimRuntime.iOS-26-10'
    identifier = base + '-iPhone19-4'
    simulator_inventory['devices'][identifier] = simulator_inventory['devices'].pop(
        base,
    )
    for runtime in simulator_inventory['runtimes']:
        if runtime['identifier'] == base:
            runtime['identifier'] = identifier
    simulator_inventory['devices']['com.apple.CoreSimulator.SimRuntime.iOS-25-0'] = [
        {
            'name': 'Phone Removed Runtime',
            'udid': '00000000-0000-0000-0000-000000000099',
            'isAvailable': False,
        },
    ]
    return simulator_inventory


@pytest.fixture(name='simulator_consumer')
def simulator_consumer_fixture(
    tmp_path: Path,
) -> Path:
    """
    Create an independent consumer with explicit name and version rules.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Per-test consumer root receiving the embedded policy fixture.

    Returns
    -------
    pathlib.Path
        The supplied root with pyproject.toml containing CONFIG.

    Raises
    ------
    OSError, UnicodeError
        Writing the consumer policy fails.
    """
    (tmp_path / 'pyproject.toml').write_text(CONFIG)
    return tmp_path


@pytest.fixture(name='simulator_inventory')
def simulator_inventory_fixture() -> dict[str, Any]:
    """
    Return numeric-version traps, distinct profiles, and private extra fields.

    Returns
    -------
    dict[str, Any]
        Fresh nested device/runtime data with deterministic UUIDs, availability
        claims, supported type identifiers, and private payload paths. Numeric
        minor/patch versions deliberately differ from lexical ordering.
    """
    values = [
        ('26-2', 'Phone Alpha', 1, True),
        ('26-10', 'Phone Zeta', 2, True),
        ('26-10-1', 'Phone Zeta', 3, True),
        ('26-10', 'Phone Max', 4, True),
        ('26-10', 'Phone Duo', 5, True),
        ('26-10', 'Tablet', 6, True),
        ('26-10', 'Phone Offline', 7, False),
        ('27-0', 'Phone Future', 8, True),
    ]
    devices: dict[str, list[dict[str, Any]]] = {}
    for version, name, identity, available in values:
        devices.setdefault(
            'com.apple.CoreSimulator.SimRuntime.iOS-' + version,
            [],
        ).append(
            {
                'name': name,
                'udid': f'00000000-0000-0000-0000-{identity:012d}',
                'isAvailable': available,
                'dataPath': '/PRIVATE/PAYLOAD',
            },
        )
    result = {
        'devices': devices,
        'runtimes': [
            {
                'identifier': identifier,
                'version': identifier.split('iOS-')[1].replace('-', '.'),
                'isAvailable': True,
                'supportedDeviceTypes': [
                    {
                        'name': item['name'],
                        'identifier': 'com.apple.CoreSimulator.SimDeviceType.'
                        + item['name'].replace(' ', '-'),
                    }
                    for item in items
                ],
            }
            for identifier, items in devices.items()
        ],
    }
    return result


# !SECTION
