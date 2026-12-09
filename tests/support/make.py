"""
:mod:`tests.support.make` module.

Shared test support for make scenarios.

Notes
-----
Run fixture-owned Make commands with bounded execution and isolated overrides.
"""

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class MakeRunner:
    """
    Retain the executable, copied checkout, and environment exclusion policy.

    Attributes
    ----------
    executable : str
        Discovered Make executable; construction does not launch it.
    checkout : pathlib.Path
        Temporary checkout prepared by the unit-only fixture.
    excluded_environment : frozenset[str]
        Inherited Make controls and configurable variables omitted per call.
        Each invocation reads the current process environment rather than
        retaining an environment snapshot or sharing mutable override state.
    """

    executable: str
    checkout: Path
    excluded_environment: frozenset[str]

    def __call__(
        self,
        *args: str,
    ) -> subprocess.CompletedProcess[str]:
        """
        Invoke Make in the copied checkout with a controlled environment.

        Parameters
        ----------
        *args : str
            Targets, options, and variable assignments passed to Make.

        Returns
        -------
        subprocess.CompletedProcess[str]
            Captured stdout/stderr and exit status, including unsuccessful
            commands.

        Raises
        ------
        subprocess.TimeoutExpired
            If Make exceeds 60 seconds.
        OSError, UnicodeError
            If process startup or captured-output decoding fails.

        Notes
        -----
        Use --no-print-directory and the runner's copied checkout
        and sanitized environment. Nonzero exits are returned rather than
        raised.
        """
        return subprocess.run(
            [self.executable, '--no-print-directory', *args],
            cwd=self.checkout,
            env={
                key: value
                for key, value in os.environ.items()
                if key not in self.excluded_environment
            },
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )


# !SECTION
