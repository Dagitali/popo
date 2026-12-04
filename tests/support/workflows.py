"""
:mod:`tests.support.workflows` module.

Load checkout workflow documents without executing their contents.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import yaml

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class WorkflowLoader:
    """
    Retain a checkout root for deferred workflow reads.

    Attributes
    ----------
    repository_root : pathlib.Path
        Checkout containing the workflow documents. Construction reads nothing.

    Notes
    -----
    Each call reads the selected file afresh with string-valued YAML scalars;
    instances retain no parsed documents or mutable shared state.
    """

    repository_root: Path

    def __call__(
        self,
        name: str,
    ) -> dict[str, Any]:
        """
        Read a checkout workflow with string-valued YAML scalars.

        Parameters
        ----------
        name : str
            Workflow filename joined to the fixture's .github/workflows
            directory.

        Returns
        -------
        dict[str, typing.Any]
            Parsed workflow document, narrowed to a dictionary for test
            assertions.

        Raises
        ------
        OSError, UnicodeError
            If reading or UTF-8 decoding fails.
        yaml.YAMLError
            If the workflow is not valid YAML.

        Notes
        -----
        :class:`yaml.BaseLoader` preserves all scalar values as strings. The
        :func:`typing.cast` does not validate the parsed document's shape.
        Supply trusted fixture filenames; path containment is not enforced by
        this helper.
        """
        path = self.repository_root / '.github' / 'workflows' / name
        return cast(
            dict[str, Any],
            yaml.load(path.read_text(encoding='utf-8'), Loader=yaml.BaseLoader),
        )


# !SECTION
