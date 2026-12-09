"""
:mod:`tests.support.discovery` module.

Shared test support for discovery scenarios.

Notes
-----
Inject scoped filesystem failures without replacing unaffected discovery.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal
from unittest.mock import patch

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class DiscoveryFault:
    """
    Select one discovery operation and retain native filesystem behavior.

    Attributes
    ----------
    operation : {'glob', 'is_file'}
        Operation selected for failure injection.
    target : pathlib.Path
        Exact glob directory or file-inspection path that must fail.
    error : type[OSError] or type[ValueError]
        Exception class raised with private details for redaction checks.
    pattern : str or None
        Exact glob selection that fails after yielding its real matches;
        unused for file inspection.

    Notes
    -----
    Capture native methods before installing patches. Unselected paths retain
    their real results and native error behavior. Construction changes no
    filesystem or process state; scoped patches restore both methods.
    """

    operation: Literal['glob', 'is_file']
    target: Path
    error: type[OSError | ValueError]
    pattern: str | None = None
    _glob: Callable[[Path, str], Iterator[Path]] = field(
        default_factory=lambda: Path.glob,
        init=False,
        repr=False,
    )
    _is_file: Callable[[Path], bool] = field(
        default_factory=lambda: Path.is_file,
        init=False,
        repr=False,
    )

    def glob(
        self,
        path: Path,
        pattern: str,
    ) -> Iterator[Path]:
        """
        Yield real matches and inject the selected discovery failure.

        Parameters
        ----------
        path : pathlib.Path
            Input directory inspected by the operation.
        pattern : str
            Glob or literal selection passed to the operation.

        Yields
        ------
        pathlib.Path
            Real matching paths yielded before any injected discovery error.

        Raises
        ------
        OSError, ValueError
            Native discovery fails, or the selected fault class is raised
            after earlier matches have already been yielded.
        """
        yield from self._glob(path, pattern)
        if self.operation == 'glob' and path == self.target and pattern == self.pattern:
            raise self.error('PRIVATE DISCOVERY DETAILS')

    def is_file(
        self,
        path: Path,
    ) -> bool:
        """
        Inspect real file status and inject the selected inspection failure.

        Parameters
        ----------
        path : pathlib.Path
            Input path inspected by the operation.

        Returns
        -------
        bool
            Real file status for inputs not selected for failure injection.

        Raises
        ------
        OSError, ValueError
            Native inspection fails, or the selected fault class is raised.
        """
        if self.operation == 'is_file' and path == self.target:
            raise self.error('PRIVATE INSPECTION DETAILS')
        return self._is_file(path)

    @contextmanager
    def patched(self) -> Iterator[None]:
        """
        Install bound-path adapters and restore them when the scope exits.

        Yields
        ------
        None
            Both Path methods delegate to this immutable fault selection.
            Autospecced adapters preserve the path argument when called as
            instance methods. Exceptions propagate after patch restoration.
        """
        with (
            patch.object(Path, 'glob', autospec=True, side_effect=self.glob),
            patch.object(Path, 'is_file', autospec=True, side_effect=self.is_file),
        ):
            yield


# !SECTION
