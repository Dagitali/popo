"""
:mod:`tests.support.git` module.

Shared test support for git scenarios.

Notes
-----
Run bounded Git fixture operations with isolated configuration and overrides.
"""

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class GitRunner:
    """
    Retain a synthetic author without capturing mutable process settings.

    Attributes
    ----------
    user_name : str, optional
        Fixture commit author, defaulting to Fixture. Construction starts no
        processes and does not change files or environment variables.

    Notes
    -----
    Each call removes inherited Git controls and ignores system/global
    configuration while preserving ordinary settings such as PATH. Hooks,
    signing and terminal prompts remain disabled. Callers supply trusted
    operations and explicit disposable roots, never production repositories.
    """

    user_name: str = 'Fixture'

    def __call__(
        self,
        root: Path,
        *arguments: str,
    ) -> bytes:
        """
        Execute one isolated fixture command and retain its exact stdout.

        Parameters
        ----------
        root : pathlib.Path
            Disposable repository directory selected explicitly by the caller.
        *arguments : str
            Trusted Git operation and tokens, without shell evaluation.

        Returns
        -------
        bytes
            Captured stdout, including trailing whitespace.

        Raises
        ------
        subprocess.CalledProcessError, subprocess.TimeoutExpired
            Git exits unsuccessfully or exceeds thirty seconds.
        OSError
            The Git executable cannot be started.
        """
        return subprocess.check_output(
            [
                'git',
                '-C',
                str(root),
                '-c',
                'core.hooksPath=/dev/null',
                '-c',
                'commit.gpgsign=false',
                '-c',
                f'user.name={self.user_name}',
                '-c',
                'user.email=fixture@example.invalid',
                *arguments,
            ],
            stderr=subprocess.DEVNULL,
            timeout=30,
            env={
                key: value
                for key, value in os.environ.items()
                if not key.startswith('GIT_')
            }
            | {
                'GIT_CONFIG_NOSYSTEM': '1',
                'GIT_CONFIG_GLOBAL': os.devnull,
                'GIT_TERMINAL_PROMPT': '0',
            },
        )


# !SECTION
