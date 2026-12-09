"""
:mod:`tests.support.files` module.

Shared test support for files scenarios.

Notes
-----
Types and byte snapshots shared by temporary repository fixtures.
"""

from dataclasses import dataclass
from pathlib import Path

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class FileWriter:
    """
    Write trusted UTF-8 fixture paths beneath a retained consumer root.

    Attributes
    ----------
    root : pathlib.Path
        Temporary consumer directory joined with each supplied fixture path.
        Construction creates no files or directories. Callers own containment;
        absolute paths and parent traversal are not rejected or normalized.

    Notes
    -----
    Each fixture receives its own immutable writer with no shared mutable
    state. Calling it creates parent directories and overwrites existing files,
    preserving the fixture's callable interface and filesystem error behavior.
    """

    root: Path

    def __call__(
        self,
        relative_path: str,
        content: str,
    ) -> Path:
        """
        Create a UTF-8 fixture file and return its path.

        Parameters
        ----------
        relative_path : str
            Path joined to the writer's ``root``. The caller is
            responsible for supplying a trusted path; containment is not
            enforced.
        content : str
            Text written to the file, replacing any existing contents.

        Returns
        -------
        pathlib.Path
            Written file path after creating its parent directories.

        Raises
        ------
        OSError, UnicodeError
            If directory creation or UTF-8 writing fails.
        """
        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
        return path


# !SECTION


# SECTION: FUNCTIONS


def snapshot_files(
    root: Path,
) -> dict[Path, bytes]:
    """
    Read consumer fixture bytes for before/after comparisons.

    Parameters
    ----------
    root : pathlib.Path
        Trusted temporary consumer directory; inspect files recursively.

    Returns
    -------
    dict[pathlib.Path, bytes]
        Repository-relative file paths and their exact bytes. Each invocation
        rereads the files so additions, removals and content changes are
        visible.
        Empty directories and other filesystem metadata are not captured.

    Raises
    ------
    OSError
        If an existing file cannot be read.
    """
    return {
        path.relative_to(root): path.read_bytes()
        for path in root.rglob('*')
        if path.is_file()
    }


# !SECTION
