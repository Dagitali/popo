"""
:mod:`tests.support.policies` module.

Shared test support for policies scenarios.

Notes
-----
Write trusted embedded or standalone policy fixtures without loading them.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from tests.support.files import FileWriter

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class PolicyWriter:
    """
    Retain the writer, source and optional table for a consumer policy.

    Attributes
    ----------
    write_file : FileWriter
        UTF-8 writer rooted in the requesting test's temporary repository.
    filename : str
        Explicit popo.toml or pyproject.toml source selected by the fixture.
    table : str, optional
        Domain name for table-body inputs; empty for complete embedded TOML.

    Notes
    -----
    Construction performs no I/O. Complete inputs use tool.popo table or
    array-table headers, with root settings beneath [tool.popo]. Standalone
    cases remove the root header and tool.popo only from leading
    table headers; literal field values remain unchanged. This is a trusted
    fixture namespace transform, not a general TOML parser or configuration
    merger. Each call replaces the selected policy file without loading it.
    """

    write_file: FileWriter
    filename: str
    table: str = ''

    def __call__(
        self,
        settings: str,
    ) -> Path:
        """
        Preserve policy values while selecting the fixture's table namespace.

        Parameters
        ----------
        settings : str
            Embedded fixture TOML, including array-table headers, or table
            contents when an explicit domain table is configured.

        Returns
        -------
        pathlib.Path
            Written standalone or embedded consumer policy file.

        Raises
        ------
        OSError, UnicodeError
            Parent directory creation or UTF-8 policy writing fails.
        """
        if self.table:
            settings = f'[tool.popo.{self.table}]\n{settings}'
        if self.filename == 'popo.toml':
            settings = re.sub(r'(?m)^\[tool\.popo\]\n?', '', settings)
            settings = re.sub(r'(?m)^(\[\[?)tool\.popo\.', r'\1', settings)
        return self.write_file(self.filename, settings)


# !SECTION
