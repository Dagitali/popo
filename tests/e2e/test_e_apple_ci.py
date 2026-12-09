"""
:mod:`tests.e2e.test_e_apple_ci` module.

End-to-end tests for installed Apple CI commands.

Notes
-----
Verify installed Apple CI commands without source imports or native tools.
"""

import json
from pathlib import Path

import pytest

from tests.support.installation import Installation

# SECTION: TESTS


@pytest.mark.parametrize('module', (False, True))
class TestInstalledAppleCI:
    """Verify packaged CI checks, matrices, and private failures."""

    @pytest.mark.parametrize('command', ('check-apple-ci-policy', 'apple-ci-matrix'))
    def test_installed_apple_ci(
        self,
        installation: Installation,
        apple_ci_consumer: Path,
        module: bool,
        command: str,
    ) -> None:
        """
        Require packaged resolver modules and redacted failure exit codes.

        Parameters
        ----------
        installation : Installation
            Clean wheel/sdist installation runner with isolated imports and
            installed entry points.
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        module : bool
            Run through python -m popo when true, otherwise use the installed
            console script.
        command : str
            Public CLI command selected by the scenario.
        """
        args = [command, '--root', str(apple_ci_consumer)]
        if command == 'check-apple-ci-policy':
            args += ['--format', 'json']
        else:
            args += ['--expanded']
        result = installation.run(*args, module=module)
        assert result.returncode == 0, result.stdout + result.stderr
        document = json.loads(result.stdout)
        if command == 'apple-ci-matrix':
            assert len(document['matrices']['verify']) == 4
        else:
            assert document['passed']
        (apple_ci_consumer / '.swift-version').write_text('PRIVATE CONTENT')
        result = installation.run(*args, module=module)
        assert result.returncode == 1
        assert 'PRIVATE CONTENT' not in result.stdout + result.stderr


# !SECTION
