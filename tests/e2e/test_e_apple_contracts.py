"""
:mod:`tests.e2e.test_e_apple_contracts` module.

End-to-end tests for installed Apple project and resource checks.

Notes
-----
Exercise extracted Apple checks in installed wheels and source distributions.
"""

from pathlib import Path

import pytest

from tests.support.installation import Installation

# SECTION: TESTS


@pytest.mark.parametrize('module', (False, True))
class TestInstalledAppleContracts:
    """Verify installed project/resource checks and source drift."""

    @pytest.mark.parametrize(
        'command',
        ('check-apple-project', 'check-apple-resources'),
    )
    def test_installed_apple_contracts(
        self,
        installation: Installation,
        apple_consumer: Path,
        module: bool,
        command: str,
    ) -> None:
        """
        Require the new public CLI without checkout imports or native tools.

        Parameters
        ----------
        installation : Installation
            Isolated wheel or sdist installation outside the checkout.
        apple_consumer : pathlib.Path
            Independent synthetic source and artifact inputs.
        module : bool
            Invoke python -m popo instead of the console script.
        command : str
            Explicit installed contract command.
        """
        arguments = [command, '--root', str(apple_consumer), '--format', 'json']
        if command == 'check-apple-resources':
            arguments += [
                '--app',
                str(apple_consumer / 'artifacts/Example.app'),
                '--variant',
                'local',
            ]
        result = installation.run(*arguments, module=module)
        assert result.returncode == 0, result.stdout + result.stderr
        (apple_consumer / 'Example.xcodeproj/project.pbxproj').write_text(
            'PRIVATE DATA',
        )
        (apple_consumer / 'Assets/Icon.appiconset/icon.png').write_bytes(
            b'PRIVATE DATA',
        )
        result = installation.run(*arguments, module=module)
        assert result.returncode == 1
        assert 'PRIVATE DATA' not in result.stdout + result.stderr


# !SECTION
