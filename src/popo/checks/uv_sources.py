"""
:mod:`popo.checks.uv_sources` module.

Validate dependency origins and export the locked advisory inventory.
"""

import re
from typing import Any, cast
from urllib.parse import urlparse

# SECTION: FUNCTIONS


def inspect_lock(
    lock: dict[str, object],
    project_name: str,
    git_pins: dict[str, tuple[str, str]],
) -> list[str]:
    """
    Check artifact hashes and origins before returning registry pins.

    Parameters
    ----------
    lock : dict[str, object]
        Parsed uv lock, including all dependency groups and platform
        variants.
    project_name : str
        Only distribution permitted to use the local editable source.
    git_pins : dict[str, tuple[str, str]]
        Approved Git package names mapped to repository and immutable
        commit.

    Returns
    -------
    list[str]
        Unique sorted registry requirements for an advisory-only audit.

    Raises
    ------
    ValueError
        If a source is unapproved, an artifact lacks a SHA-256 hash, or the
        reviewed Git revision is absent or mutable.

    Notes
    -----
    TOML decoding yields dynamic package dictionaries. The cast describes
    that parser boundary; origins and artifact fields are still validated
    at runtime before the registry inventory is returned.
    """
    if any(not re.fullmatch(r'[0-9a-f]{40}', pin[1]) for pin in git_pins.values()):
        raise ValueError('Git sources must use immutable commits')
    packages = cast(list[dict[str, Any]], lock['package'])
    requirements = set()
    found: set[str] = set()
    for package in packages:
        name = package['name']
        source = package['source']
        if source == {'editable': '.'} and name == project_name:
            continue
        if name in git_pins:
            repository, revision = git_pins[name]
            if source != {'git': f'{repository}?rev={revision}#{revision}'}:
                raise ValueError(f'Unapproved dependency origin: {name}')
            found.add(name)
            continue
        if source != {'registry': 'https://pypi.org/simple'}:
            raise ValueError(f'Unapproved dependency origin: {name}')
        artifacts = [*package.get('wheels', [])]
        if 'sdist' in package:
            artifacts.append(package['sdist'])
        if not artifacts:
            raise ValueError(f'Missing hashed artifacts: {name}')
        for artifact in artifacts:
            url = urlparse(artifact.get('url', ''))
            if (
                url.scheme != 'https'
                or url.netloc != 'files.pythonhosted.org'
                or not re.fullmatch(r'sha256:[0-9a-f]{64}', artifact.get('hash', ''))
            ):
                raise ValueError(
                    f'Unapproved artifact or missing SHA-256: {name}',
                )
        requirements.add(f'{name}=={package['version']}')
    if found != git_pins.keys():
        raise ValueError('Reviewed Git source is missing from uv.lock')
    return sorted(requirements)


# !SECTION
