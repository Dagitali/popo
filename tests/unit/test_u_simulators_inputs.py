"""
:mod:`tests.unit.test_u_simulators_inputs` module.

Unit tests for :mod:`popo.simulators`.

Notes
-----
Validate simulator JSON, inventory metadata, and explicit consumer inputs.
"""

import copy
from pathlib import Path
from typing import Any, Literal, cast

import pytest

from popo.config.apple_simulators import load_simulator_profiles
from popo.simulators import MAX_INPUT_BYTES, decode_inventory, select

# SECTION: TESTS


class TestSimulatorInputs:
    """Verify rejected simulator inputs with isolated offline fixtures."""

    def test_finite_json_numbers_and_overflow(self) -> None:
        """
        Allow ordinary JSON numbers while rejecting floating-point overflow.
        """
        assert decode_inventory(b'{"value": 0.5}') == {'value': 0.5}
        with pytest.raises(
            ValueError,
            match='^non-finite inventory values are not permitted$',
        ):
            decode_inventory(b'{"value": 1e999}')

    @pytest.mark.parametrize(
        'problem,message',
        [
            pytest.param(problem, message, id=problem)
            for problem, message in {
                'devices-shape': 'devices must be an object',
                'entries-shape': 'runtime entries must be arrays',
                'bad-runtime': 'malformed simulator runtime identifier',
                'bad-name': 'invalid device metadata',
                'bad-uuid': 'badly formed hexadecimal UUID string',
                'boolean': 'device availability must be boolean',
                'duplicate': 'duplicate device identifier',
                'missing-runtime': 'device runtime metadata is missing',
                'duplicate-runtime': 'duplicate runtime metadata',
                'version-mismatch': 'runtime version differs from its identifier',
                'runtime-boolean': 'runtime availability must be boolean',
                'runtime-shape': 'runtimes must be an array',
                'runtime-item': 'invalid runtime metadata',
                'runtime-version': 'runtime version requires a numeric release',
                'types-shape': 'runtime entries must be arrays',
                'type-id': 'invalid device type identifier',
                'duplicate-type': 'duplicate device identifier',
            }.items()
        ],
    )
    def test_invalid_inventory(
        self,
        simulator_consumer: Path,
        simulator_inventory: dict[str, Any],
        problem: str,
        message: str,
    ) -> None:
        """
        Reject malformed relevant inventory and conflicting identity metadata.

        Parameters
        ----------
        simulator_consumer : pathlib.Path
            Isolated consumer declaring explicit offline simulator name and
            runtime rules.
        simulator_inventory : dict[str, Any]
            Fresh nested device/runtime inventory with deterministic identities
            and private extra fields.
        problem : str
            Named inventory-shape or identity defect applied before selection.
        message : str
            Exact expected owned diagnostic, distinct from private input
            contents.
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
            elif problem == 'duplicate-type':
                values = data['runtimes'][0]['supportedDeviceTypes']
                values.append(values[0].copy())
            else:
                pytest.fail(f'unhandled inventory problem: {problem}')
        before = copy.deepcopy(data)
        with pytest.raises(ValueError, match=f'^{message}$'):
            select(
                data,
                load_simulator_profiles(simulator_consumer),
                'compact',
                kind=kind,
            )
        assert data == before

    @pytest.mark.parametrize(
        'data',
        (
            b'[]',
            b'PRIVATE',
            b'\xff',
            b'{"devices": {}, "devices": {}}',
            b'{"devices": {}, "value": NaN}',
            b'x' * (MAX_INPUT_BYTES + 1),
        ),
    )
    def test_invalid_json(
        self,
        data: bytes,
    ) -> None:
        """
        Bound input size and reject duplicate or non-finite JSON data.

        Parameters
        ----------
        data : bytes
            Raw JSON bytes used to exercise decoding and inspection limits.
        """
        with pytest.raises(ValueError):
            decode_inventory(data)

    @pytest.mark.parametrize(
        'version',
        ('26', '26-2', '026.2', '26.2\nPRIVATE', '25.0', '27.0'),
    )
    def test_invalid_request(
        self,
        simulator_consumer: Path,
        simulator_inventory: dict[str, Any],
        version: str,
    ) -> None:
        """
        Reject malformed and out-of-range runtime requests before selecting.

        Parameters
        ----------
        simulator_consumer : pathlib.Path
            Isolated consumer declaring explicit offline simulator name and
            runtime rules.
        simulator_inventory : dict[str, Any]
            Fresh nested device/runtime inventory with deterministic identities
            and private extra fields.
        version : str
            Explicit runtime release or minor family requested from the
            configured profile.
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
        (('missing', 'device'), ('compact', 'unknown')),
    )
    def test_invalid_selector(
        self,
        simulator_consumer: Path,
        profile: str,
        kind: str,
    ) -> None:
        """
        Reject unknown profiles and operation kinds rather than using defaults.

        Parameters
        ----------
        simulator_consumer : pathlib.Path
            Isolated consumer declaring explicit offline simulator name and
            runtime rules.
        profile : str
            Explicit consumer simulator profile identifier; no profile is
            inferred.
        kind : str
            Operation kind including an unsupported spelling that must be
            rejected.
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
        (
            '-x',
            '-iPhone',
            '-iPhone19',
            '-iPhone19-4-extra',
            '-iPhone019-4',
            '-iPhone19-04',
            '-iPhone19-4\n',
            '-iPhone19-4/PRIVATE',
            '-0-0-0',
        ),
    )
    def test_malformed_runtime_qualifiers(
        self,
        simulator_consumer: Path,
        suffix: str,
    ) -> None:
        """
        Reject arbitrary suffixes instead of ignoring a partially parsed
        identifier.

        Parameters
        ----------
        simulator_consumer : pathlib.Path
            Isolated consumer declaring explicit offline simulator name and
            runtime rules.
        suffix : str
            Runtime identifier suffix chosen to exercise strict qualifier
            parsing.
        """
        inventory: dict[str, Any] = {
            'devices': {'com.apple.CoreSimulator.SimRuntime.iOS-26-2' + suffix: []},
        }
        with pytest.raises(
            ValueError,
            match=r'(malformed simulator runtime identifier|invalid runtime key)',
        ):
            select(inventory, load_simulator_profiles(simulator_consumer), 'large')

    @pytest.mark.parametrize('kind', ('device', 'device-type'))
    def test_qualified_runtime_version_mismatch(
        self,
        simulator_consumer: Path,
        qualified_simulator_inventory: dict[str, Any],
        kind: Literal['device', 'device-type'],
    ) -> None:
        """
        A hardware suffix never bypasses identifier/version consistency checks.

        Parameters
        ----------
        simulator_consumer : pathlib.Path
            Isolated consumer declaring explicit offline simulator name and
            runtime rules.
        qualified_simulator_inventory : dict[str, Any]
            Fresh inventory retaining hardware-qualified runtime identities and
            an unavailable stale device.
        kind : Literal['device', 'device-type']
            Installed device or supported device-type selection mode.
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


# !SECTION
