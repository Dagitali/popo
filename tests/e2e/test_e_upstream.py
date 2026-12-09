"""
:mod:`tests.e2e.test_e_upstream` module.

End-to-end tests for installed upstream governance commands and packaged
schemas.

Notes
-----
Verify packaged schemas and governance through installed wheel and sdist CLIs.
"""

from pathlib import Path

import pytest

from tests.support.installation import Installation

# SECTION: TESTS


class TestInstalledUpstream:
    """Require offline schema availability outside the source checkout."""

    @pytest.mark.parametrize('module', (False, True))
    @pytest.mark.parametrize('operation', ('validate', 'status', 'check', 'diff'))
    def test_installed_manifest_validation(
        self,
        installation: Installation,
        upstream_consumer: Path,
        module: bool,
        operation: str,
    ) -> None:
        """
        Distinguish metadata validation and drift across installed entry
        points.

        Parameters
        ----------
        installation : Installation
            Artifact installed in a disposable, isolated environment.
        upstream_consumer : pathlib.Path
            Synthetic consumer outside the Popo checkout.
        module : bool
            Select python -m popo instead of the console script.
        operation : str
            Nested read-only command available in both distributions.
        """
        arguments = ('upstream', operation, '--root', str(upstream_consumer))
        result = installation.run(*arguments, module=module)
        assert result.returncode == 0, result.stdout + result.stderr
        (upstream_consumer / 'copies/tool.txt').write_text('PRIVATE LEDGER')
        result = installation.run(*arguments, module=module)
        assert result.returncode == (0 if operation == 'validate' else 1)
        assert 'PRIVATE LEDGER' not in result.stdout + result.stderr


# !SECTION
