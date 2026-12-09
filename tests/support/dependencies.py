"""
:mod:`tests.support.dependencies` module.

Shared test support for dependencies scenarios.

Notes
-----
Write independent metadata and requirements for dependency-policy scenarios.
"""

from dataclasses import dataclass

from popo.config import DependencyConfig, DependencyMode
from tests.support.files import FileWriter

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class DependencyWriter:
    """
    Retain a trusted consumer writer without parsing dependency declarations.

    Attributes
    ----------
    write_file : FileWriter
        Fresh fixture writer; construction performs no filesystem operations.
    """

    write_file: FileWriter

    def __call__(
        self,
        metadata: str,
        requirements: str,
        mode: DependencyMode,
    ) -> DependencyConfig:
        """
        Write both explicit inputs and describe their comparison policy.

        Parameters
        ----------
        metadata : str
            Complete project TOML, including intentionally malformed cases.
        requirements : str
            Raw requirements or constraint text, without interpretation.
        mode : DependencyMode
            Explicit exact or minimum-constraints comparison policy.

        Returns
        -------
        DependencyConfig
            Paths to pyproject.toml and requirements.txt beneath the writer's
            root. Inputs and settings are not loaded, resolved, or validated.

        Raises
        ------
        OSError, UnicodeError
            Input directories or UTF-8 fixture files cannot be written.
        """
        return DependencyConfig(
            self.write_file('pyproject.toml', metadata),
            self.write_file('requirements.txt', requirements),
            mode,
        )


# !SECTION
