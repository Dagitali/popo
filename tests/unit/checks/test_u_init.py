"""
:mod:`tests.unit.checks.test_u_init` module.

Unit tests for :mod:`popo.checks`.

Notes
-----
Verify importing the checker namespace does not eagerly load implementations.
"""

import subprocess
import sys
from pathlib import Path

# SECTION: TESTS


class TestCheckerNamespace:
    """Keep package import independent of checker initialization order."""

    def test_import_does_not_load_checkers(self, repository_root: Path) -> None:
        """
        Import in an isolated interpreter without initializing child modules.

        Parameters
        ----------
        repository_root : pathlib.Path
            Checkout providing source independently of package installation.
        """
        script = (
            'import json, sys\n'
            f'sys.path.insert(0, {str(repository_root / 'src')!r})\n'
            'import popo.checks\n'
            'print(json.dumps(sorted(name for name in sys.modules '
            'if name.startswith("popo.checks."))))\n'
        )
        completed = subprocess.run(
            [sys.executable, '-I', '-c', script],
            check=True,
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert completed.stdout == '[]\n'
        assert completed.stderr == ''


# !SECTION
