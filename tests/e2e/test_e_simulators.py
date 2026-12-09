"""
:mod:`tests.e2e.test_e_simulators` module.

End-to-end tests for installed simulator-selection commands.

Notes
-----
Verify public inventory selection in clean wheel and sdist installations.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from tests.support.installation import Installation

# SECTION: TESTS


@pytest.mark.parametrize('module', (False, True))
class TestInstalledSimulatorSelection:
    """Verify packaged inventory selection and redacted failures."""

    @pytest.mark.parametrize('kind', ('device', 'device-type'))
    def test_installed_simulator_selection(
        self,
        installation: Installation,
        simulator_consumer: Path,
        qualified_simulator_inventory: dict[str, Any],
        module: bool,
        kind: str,
    ) -> None:
        """
        Exercise packaged profiles, selection, output filtering, and failure
        status.

        Parameters
        ----------
        installation : Installation
            Clean wheel/sdist installation runner with isolated imports and
            installed entry points.
        simulator_consumer : pathlib.Path
            Isolated consumer declaring explicit offline simulator name and
            runtime rules.
        qualified_simulator_inventory : dict[str, Any]
            Fresh inventory retaining hardware-qualified runtime identities and
            an unavailable stale device.
        module : bool
            Run through python -m popo when true, otherwise use the installed
            console script.
        kind : str
            Installed device or supported device-type selection mode.
        """
        source = simulator_consumer / 'inventory.json'
        source.write_text(json.dumps(qualified_simulator_inventory))
        args = [
            'apple-simulator-select',
            '--root',
            str(simulator_consumer),
            '--inventory',
            'inventory.json',
            '--profile',
            'large',
            '--kind',
            kind,
        ]
        result = installation.run(*args, module=module)
        assert result.returncode == 0, result.stdout + result.stderr
        document = json.loads(result.stdout)
        assert document['name'] == 'Phone Max'
        assert document['runtime'].endswith('-iPhone19-4')
        assert document['os'] == '26.10'
        assert 'PRIVATE' not in result.stdout
        source.write_text('PRIVATE BAD INVENTORY')
        result = installation.run(*args, module=module)
        assert result.returncode == 1 and result.stdout == ''
        assert 'PRIVATE' not in result.stderr


# !SECTION
