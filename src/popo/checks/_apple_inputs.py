"""
:mod:`popo.checks._apple_inputs` module.

Bound and confine explicit Apple contract inputs without executing tools.
"""

import json
import stat
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from ..config._common import read_literal_path

# SECTION: ERRORS


class ContractViolation(ValueError):
    """Carry a diagnostic owned by the validator, never raw input contents."""


# !SECTION


# SECTION: FUNCTIONS


def checked(
    condition: object,
    message: str,
) -> None:
    """
    Reject an unmet invariant even under optimized Python.

    Parameters
    ----------
    condition : object
        Truth-valued validation result.
    message : str
        Trusted diagnostic with no private input values.

    Raises
    ------
    ContractViolation
        The supplied invariant is false.
    """
    if not condition:
        raise ContractViolation(message)


def confined(
    root: Path,
    relative: str,
    *,
    directory: bool = False,
) -> Path:
    """
    Require a confined ordinary input without symlinked components.

    Parameters
    ----------
    root : pathlib.Path
        Resolved source or artifact boundary.
    relative : str
        Relative POSIX input name; source paths and references use this check.
    directory : bool, optional
        Require a directory instead of an ordinary file.

    Returns
    -------
    pathlib.Path
        Safe lexical input path after component and file-type checks.

    Raises
    ------
    OSError, ValueError
        An input is missing, unsafe, symlinked, or of the wrong type.
    """
    read_literal_path(relative, 'Apple input')
    checked(':' not in relative, 'drive paths are not permitted')
    path = root
    for part in relative.split('/'):
        path /= part
        checked(not path.is_symlink(), 'symlinked inputs are not permitted')
    mode = path.stat().st_mode
    checked(
        stat.S_ISDIR(mode) if directory else stat.S_ISREG(mode),
        'unexpected input type',
    )
    return path


def discover(
    root: Path,
    patterns: list[str],
) -> list[Path]:
    """
    Expand each configured glob without silently skipping missing inputs.

    Parameters
    ----------
    root : pathlib.Path
        Consumer boundary.
    patterns : list[str]
        Validated root-relative globs or literal names.

    Returns
    -------
    list[pathlib.Path]
        Sorted, deduplicated ordinary inputs; each pattern must match a file.

    Raises
    ------
    OSError, ValueError
        A pattern matches nothing, an input is unsafe, or discovery fails.
    """
    paths = set()
    for pattern in patterns:
        matches = sorted(root.glob(pattern))
        checked(bool(matches), 'configured pattern matched no inputs')
        for path in matches:
            paths.add(confined(root, path.relative_to(root).as_posix()))
    return sorted(paths)


def json_input(
    root: Path,
    relative: str,
) -> Any:
    """
    Read bounded UTF-8 JSON, rejecting ambiguous duplicate keys.

    Parameters
    ----------
    root : pathlib.Path
        Explicit source or artifact boundary.
    relative : str
        Confined relative JSON filename.

    Returns
    -------
    Any
        Parsed JSON; callers validate the required native shape.

    Raises
    ------
    OSError, ValueError, UnicodeError, RecursionError
        Input is unsafe, unreadable, oversized, ambiguous, or malformed.
    """
    return json.loads(
        read_bytes(root, relative).decode('utf-8'),
        object_pairs_hook=unique_object,
    )


def read_bytes(
    root: Path,
    relative: str,
) -> bytes:
    """
    Read at most eight MiB from a confined regular file.

    Parameters
    ----------
    root : pathlib.Path
        Explicit source or artifact boundary.
    relative : str
        Confined relative filename.

    Returns
    -------
    bytes
        Unmodified bounded input bytes.

    Raises
    ------
    OSError, ValueError
        The input is unsafe, unavailable, or exceeds the inspection limit.
    """
    path = confined(root, relative)
    with path.open('rb') as stream:
        data = stream.read(8 * 1024 * 1024 + 1)
    checked(len(data) <= 8 * 1024 * 1024, 'input exceeds eight MiB inspection limit')
    return data


def unique_object(
    pairs: list[tuple[str, Any]],
) -> dict[str, Any]:
    """
    Reject duplicate JSON keys without retaining only the last value.

    Parameters
    ----------
    pairs : list[tuple[str, Any]]
        Decoder-provided object members.

    Returns
    -------
    dict[str, Any]
        Unambiguous decoded object.

    Raises
    ------
    ContractViolation
        Duplicate keys occur in an object.
    """
    result: dict[str, Any] = {}
    for key, value in pairs:
        checked(key not in result, 'duplicate JSON key')
        result[key] = value
    return result


def xml_input(
    root: Path,
    relative: str,
) -> ET.Element:
    """
    Parse bounded XML without allowing document-type/entity declarations.

    Parameters
    ----------
    root : pathlib.Path
        Explicit input boundary.
    relative : str
        Confined relative XML filename.

    Returns
    -------
    xml.etree.ElementTree.Element
        Parsed native scheme or SVG root element.

    Raises
    ------
    OSError, ValueError, ET.ParseError
        Input is unsafe, unreadable, oversized, or malformed XML.
    """
    data = read_bytes(root, relative)
    text = data.decode('utf-8-sig')
    checked(
        '<!DOCTYPE' not in text.upper() and '<!ENTITY' not in text.upper(),
        'XML declarations are not permitted',
    )
    return ET.fromstring(text)


# !SECTION
