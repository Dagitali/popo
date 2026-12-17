"""
:mod:`popo.checks.dbt_package` module.

Verify the Git package and installed SQL without network or writes.
"""

import hashlib
import json
import re
from pathlib import Path, PurePosixPath

import yaml

from .file_manifest import confined

# SECTION: FUNCTIONS


def verify(
    root: Path,
    *,
    repository: str,
    package_name: str,
    manifest: str,
    project_directory: str,
    metadata_only: bool = False,
) -> None:
    """
    Validate dependency metadata and optionally installed package bytes.

    Parameters
    ----------
    root : Path
        Consumer checkout containing the reviewed source hashes and dbt
        lock.
    repository : str
        Approved Git URL, independent of the untrusted manifest.
    package_name : str
        Expected dbt project identity and installed directory name.
    manifest : str
        Root-relative reviewed pin manifest.
    project_directory : str
        Root-relative dbt consumer directory.
    metadata_only : bool, optional
        Validate acquisition inputs before explicit dependency
        installation.

    Raises
    ------
    ValueError
        If the repository, revision, lock, file paths or installed bytes
        drift.
    OSError
        If required metadata or installed source cannot be read.
    """
    root = root.resolve()
    manifest_path = confined(root, manifest)
    project_root = confined(root, project_directory)
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', package_name):
        raise ValueError('Unsafe dbt package name')
    pin = json.loads(manifest_path.read_text())
    if pin['repository'] != repository or not re.fullmatch(
        r'[0-9a-f]{40}',
        pin['revision'],
    ):
        raise ValueError(
            'Shared dbt source requires an approved immutable Git pin',
        )
    package = {'git': repository, 'revision': pin['revision']}
    declaration = yaml.safe_load((project_root / 'packages.yml').read_text())
    lock_path = project_root / 'package-lock.yml'
    lock = yaml.safe_load(lock_path.read_text())
    if declaration != {'packages': [package]}:
        raise ValueError('dbt declaration differs from the reviewed Git pin')
    if lock['packages'] != [{**package, 'name': package_name}]:
        raise ValueError('dbt lock differs from the reviewed Git pin')
    if hashlib.sha256(lock_path.read_bytes()).hexdigest() != pin['lock_sha256']:
        raise ValueError('dbt lock bytes differ from the reviewed lock')
    files = pin['files']
    if not {'LICENSE', 'dbt_project.yml', 'models/schema.yml'} <= files.keys():
        raise ValueError('Missing required shared dbt source hashes')
    for name, digest in files.items():
        relative = PurePosixPath(name)
        if (
            not relative.parts
            or relative.is_absolute()
            or '..' in relative.parts
            or str(relative) != name
            or '\\' in name
            or (
                name not in ('LICENSE', 'dbt_project.yml')
                and relative.parts[0] not in ('models', 'tests')
            )
            or not re.fullmatch(r'[0-9a-f]{64}', digest)
        ):
            raise ValueError('Unsafe shared dbt source hash entry')
    if metadata_only:
        return
    destination = project_root / 'dbt_packages' / package_name
    if (
        destination.parent.is_symlink()
        or destination.is_symlink()
        or not destination.is_dir()
    ):
        raise ValueError(
            'Missing or linked shared package; install the reviewed dbt package',
        )
    actual = {}
    for name in (
        'LICENSE',
        'dbt_project.yml',
        'models',
        'tests',
        'macros',
        'analyses',
        'seeds',
        'snapshots',
        'packages.yml',
        'dependencies.yml',
        '.dbtignore',
    ):
        path = destination / name
        paths = [path, *path.rglob('*')] if path.is_dir() else [path]
        for candidate in paths:
            if candidate.is_symlink():
                raise ValueError('Shared dbt source must not contain symlinks')
            if candidate.is_file():
                relative_name = candidate.relative_to(destination).as_posix()
                actual[relative_name] = hashlib.sha256(
                    candidate.read_bytes(),
                ).hexdigest()
    if actual != files:
        raise ValueError(
            'Installed shared dbt source differs; install the reviewed dbt package',
        )
    project = yaml.safe_load((destination / 'dbt_project.yml').read_text())
    if project['name'] != package_name or project['version'] != pin['version']:
        raise ValueError(
            'Shared dbt project identity differs from its release pin',
        )


# !SECTION
