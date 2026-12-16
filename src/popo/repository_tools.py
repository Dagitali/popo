"""
:mod:`popo.repository_tools` module.

Public, explicit repository operations and consumer-policy adapters.

Notes
-----
Run ``python -m popo.repository_tools --help`` for explicit setup operations.
Read-only checks also participate in the normal Popo command registry.
"""

import argparse
import re
import tomllib
from collections.abc import Callable
from functools import wraps
from pathlib import Path
from urllib.parse import urlsplit

import yaml

from . import bootstrap, hook_install
from .checks import dbt_package, file_manifest, uv_sources
from .config._common import ConfigurationError, read_popo, require_table

# SECTION: PROTECTED FUNCTIONS


def _diagnosed(
    check: Callable[[argparse.Namespace], tuple[list[str], str]],
) -> Callable[[argparse.Namespace], tuple[list[str], str]]:
    """
    Convert malformed native-check inputs to structured policy failures.

    Parameters
    ----------
    check : callable
        Read-only consumer adapter whose input errors must be reported.

    Returns
    -------
    callable
        Adapter preserving structured CLI reporting on invalid inputs.
    """

    @wraps(check)
    def execute(
        args: argparse.Namespace,
    ) -> tuple[list[str], str]:
        """
        Inspect a delegated operation and preserve its reporting contract.

        Parameters
        ----------
        args : argparse.Namespace
            Parsed root and check-specific operation arguments.

        Returns
        -------
        tuple[list[str], str]
            Checker findings and its success-only message.

        Raises
        ------
        ConfigurationError
            Input errors from the delegated checker are identified as
            policy failures.
        """
        try:
            return check(args)
        except ConfigurationError:
            raise
        except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as error:
            raise ConfigurationError(
                f'{check.__name__}: invalid or unavailable contract inputs '
                f'({type(error).__name__})',
            ) from error

    return execute


# !SECTION


# SECTION: FUNCTIONS


@_diagnosed
def check_dbt(
    args: argparse.Namespace,
) -> tuple[list[str], str]:
    """
    Check consumer-selected dbt metadata and optionally installed bytes.

    Parameters
    ----------
    args : argparse.Namespace
        Root and optional metadata-only switch.

    Returns
    -------
    tuple[list[str], str]
        Empty findings and source-integrity success message.

    Raises
    ------
    ConfigurationError
        Policy, package metadata or installed source is invalid or
        unavailable.
    """
    table = require_table(policy(args.root).get('dbt'), name='repository-tools.dbt')
    keys = {'repository', 'package-name', 'manifest', 'project-directory'}
    if table.keys() != keys or not all(
        isinstance(v, str) and v for v in table.values()
    ):
        raise ConfigurationError(
            'Configure all dbt package identity/path settings',
        )
    dbt_package.verify(
        args.root,
        repository=str(table['repository']),
        package_name=str(table['package-name']),
        manifest=str(table['manifest']),
        project_directory=str(table['project-directory']),
        metadata_only=getattr(args, 'metadata_only', False),
    )
    return [], 'dbt package pin, lock and reviewed source hashes match'


@_diagnosed
def check_manifest(
    args: argparse.Namespace,
) -> tuple[list[str], str]:
    """
    Dispatch the explicit file-manifest check.

    Parameters
    ----------
    args : argparse.Namespace
        Root and optional reference checkout paths.

    Returns
    -------
    tuple[list[str], str]
        Findings and success message.

    Raises
    ------
    ConfigurationError
        Policy or authoritative manifest inputs are invalid or unavailable.
    """
    manifest = policy(args.root).get('manifest')
    if not isinstance(manifest, str):
        raise ConfigurationError('Configure a file manifest explicitly')
    return file_manifest.verify(
        args.root,
        manifest=manifest,
        references=tuple(getattr(args, 'reference', [])),
    ), 'file contracts match'


@_diagnosed
def check_sources(
    args: argparse.Namespace,
) -> tuple[list[str], str]:
    """
    Check locked source origins without installing or exporting files.

    Parameters
    ----------
    args : argparse.Namespace
        Consumer root.

    Returns
    -------
    tuple[list[str], str]
        Empty findings on success and the audited registry pin count.

    Raises
    ------
    ConfigurationError
        Source policy, metadata or locked origins are invalid or
        unavailable.
    """
    project = tomllib.loads((args.root / 'pyproject.toml').read_text())
    lock = tomllib.loads((args.root / 'uv.lock').read_text())
    requirements = uv_sources.inspect_lock(
        lock,
        project['project']['name'],
        git_pins(args.root),
    )
    return [], f'approved origins and hashes for {len(requirements)} registry pins'


def git_pins(
    root: Path,
) -> dict[str, tuple[str, str]]:
    """
    Bind approved Git URLs to immutable declarations in Python metadata.

    Parameters
    ----------
    root : pathlib.Path
        Consumer containing pyproject.toml and repository-tool policy.

    Returns
    -------
    dict[str, tuple[str, str]]
        Names mapped to approved URL and exact declared commit.

    Raises
    ------
    ConfigurationError
        A URL is unsafe or a source lacks one immutable declaration.
    OSError, ValueError
        Metadata cannot be read or parsed.
    """
    sources = require_table(policy(root).get('git-sources', {}), name='git-sources')
    project = tomllib.loads((root / 'pyproject.toml').read_text())
    declarations = list(project.get('project', {}).get('dependencies', []))
    for values in project.get('dependency-groups', {}).values():
        declarations.extend(value for value in values if isinstance(value, str))
    result = {}
    for name, repository in sources.items():
        if not isinstance(repository, str):
            raise ConfigurationError('Approved Git repository must be a URL')
        url = urlsplit(repository)
        if (
            url.scheme != 'https'
            or not url.hostname
            or url.username
            or url.password
            or url.query
            or url.fragment
        ):
            raise ConfigurationError('Approved Git repositories require plain HTTPS')
        prefix = f'{name} @ git+{repository}@'
        revisions = [
            item.removeprefix(prefix)
            for item in declarations
            if isinstance(item, str) and item.startswith(prefix)
        ]
        if len(revisions) != 1 or not re.fullmatch(r'[0-9a-f]{40}', revisions[0]):
            raise ConfigurationError(
                'Declare one immutable Git source per package',
            )
        result[name] = (repository, revisions[0])
    return result


def main() -> int:
    """
    Run explicit write/network operations outside ordinary read-only checks.

    Returns
    -------
    int
        Zero on success; errors propagate with their operation context.

    Raises
    ------
    ValueError, OSError, RuntimeError
        Policy, setup prerequisites or repository operations fail.
    subprocess.CalledProcessError
        A selected external operation fails.
    SystemExit
        Argument parsing handles help or rejects invalid command-line
        options.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        'operation',
        choices=['install-hooks', 'verify-bootstrap', 'export-registry-pins'],
    )
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    args.root = args.root.resolve()
    if args.operation == 'install-hooks':
        hook_install.install(args.root)
    elif args.operation == 'verify-bootstrap':
        settings = policy(args.root)
        probe = settings.get('commit-probe', 'CHANGELOG.md')
        inputs = settings.get('immutable-inputs', ['uv.lock', 'pyproject.toml'])
        if (
            not isinstance(probe, str)
            or not isinstance(inputs, list)
            or not all(isinstance(name, str) for name in inputs)
        ):
            raise ConfigurationError('Invalid bootstrap input policy')
        bootstrap.verify(
            args.root,
            git_pins=git_pins(args.root),
            commit_probe=probe,
            immutable_inputs=tuple(inputs),
        )
    else:
        if args.output is None:
            parser.error('export-registry-pins requires --output')
        check_sources(args)
        project = tomllib.loads((args.root / 'pyproject.toml').read_text())
        lock = tomllib.loads((args.root / 'uv.lock').read_text())
        pins = uv_sources.inspect_lock(
            lock,
            project['project']['name'],
            git_pins(args.root),
        )
        args.output.write_text('\n'.join(pins) + '\n')
    return 0


def policy(
    root: Path,
) -> dict[str, object]:
    """
    Load explicit repository-tool settings without changing the consumer.

    Parameters
    ----------
    root : pathlib.Path
        Consumer root with standalone or embedded Popo policy.

    Returns
    -------
    dict[str, object]
        Consumer settings; no demo-specific defaults are inferred.

    Raises
    ------
    ConfigurationError
        Settings are absent, malformed or unsupported.
    OSError, UnicodeError
        Selected policy cannot be read.
    """
    table = require_table(
        read_popo(root).get('repository-tools'),
        name='repository-tools',
    )
    allowed = {'manifest', 'git-sources', 'dbt', 'commit-probe', 'immutable-inputs'}
    if table.keys() - allowed:
        raise ConfigurationError('Unsupported repository-tools settings')
    return table


# !SECTION


# SECTION: MAIN ENTRY POINT


if __name__ == '__main__':
    raise SystemExit(main())


# !SECTION
