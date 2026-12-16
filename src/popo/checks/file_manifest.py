"""
:mod:`popo.checks.file_manifest` module.

Validate consumer-selected file contracts without changing recorded bytes.
"""

import hashlib
import json
import re
from pathlib import Path, PurePosixPath
from typing import Any

# SECTION: PROTECTED FUNCTIONS


def _object(
    pairs: list[tuple[str, Any]],
) -> dict[str, Any]:
    """
    Reject ambiguous JSON objects instead of accepting the last key.

    Parameters
    ----------
    pairs : list[tuple[str, Any]]
        JSON object members whose keys must remain distinct.

    Returns
    -------
    dict[str, Any]
        Reviewed object members retained for validation.

    Raises
    ------
    ValueError
        An object repeats a key and would otherwise silently overwrite it.

    Notes
    -----
    The JSON object-pairs callback accepts recursively decoded values of
    arbitrary types. Manifest validation checks their required structure
    before interpreting paths and hashes.
    """
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate manifest key')
        result[key] = value
    return result


# !SECTION


# SECTION: FUNCTIONS


def confined(
    root: Path,
    name: str,
) -> Path:
    """
    Resolve an ordinary consumer path without following symlinks.

    Parameters
    ----------
    root : pathlib.Path
        Resolved repository boundary.
    name : str
        Canonical relative POSIX path.

    Returns
    -------
    pathlib.Path
        Confined path; existence is checked by the caller.

    Raises
    ------
    ValueError
        A path escapes, is noncanonical, or has a symlinked component.
    """
    relative = PurePosixPath(name)
    if (
        not name
        or relative.is_absolute()
        or '..' in relative.parts
        or str(relative) != name
        or '\\' in name
        or ':' in name
        or name == '.'
    ):
        raise ValueError('Unsafe repository-relative path')
    path = root
    for part in relative.parts:
        path /= part
        if path.is_symlink():
            raise ValueError('Symlinked contract inputs are not permitted')
    return path


def verify(
    root: Path,
    *,
    manifest: str,
    references: tuple[Path, ...] = (),
) -> list[str]:
    """
    Check reviewed file bytes and optional independent reference trees.

    Parameters
    ----------
    root : pathlib.Path
        Repository containing the authoritative manifest.
    manifest : str
        Canonical root-relative JSON manifest path.
    references : tuple[pathlib.Path, ...], optional
        Additional checkouts required to share the same manifest and bytes.

    Returns
    -------
    list[str]
        Missing, unsafe or changed-file diagnostics.

    Raises
    ------
    OSError, UnicodeError
        The authoritative manifest cannot be read.
    ValueError
        Manifest structure, version, paths or hashes are invalid.
    """
    root = root.resolve()
    document = json.loads(
        confined(root, manifest).read_text(),
        object_pairs_hook=_object,
    )
    if not isinstance(document, dict):
        raise ValueError('Unsupported file manifest')
    if document.keys() != {'version', 'files'}:
        raise ValueError('Unsupported file manifest')
    version = document['version']
    if not isinstance(version, int) or isinstance(version, bool) or version != 1:
        raise ValueError('Unsupported file manifest')
    files = document['files']
    if not isinstance(files, dict) or not files:
        raise ValueError('Unsupported file manifest')
    files = document['files']
    for name, digest in files.items():
        confined(root, name)
        if not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest):
            raise ValueError('Invalid SHA-256 contract entry')
    failures = []
    for checkout in (root, *(path.resolve() for path in references)):
        for name, expected in files.items():
            try:
                path = confined(checkout, name)
                if not path.is_file():
                    failures.append(f'{checkout.name}: missing {name}')
                elif hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                    failures.append(f'{checkout.name}: changed {name}')
            except (OSError, ValueError):
                failures.append(f'{checkout.name}: missing or unsafe {name}')
        if checkout != root:
            try:
                other = json.loads(
                    confined(checkout, manifest).read_text(),
                    object_pairs_hook=_object,
                )
                if other != document:
                    failures.append(f'{checkout.name}: manifest differs')
            except (OSError, ValueError):
                failures.append(
                    f'{checkout.name}: missing or invalid manifest',
                )
    return failures


# !SECTION
