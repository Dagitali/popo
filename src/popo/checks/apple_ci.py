"""
:mod:`popo.checks.apple_ci` module.

Validate and resolve Apple CI declarations without executing native tools.
"""

import re
import tomllib
from typing import Any

from popo.config.apple_ci import NAME, AppleCIConfig

from ._apple_inputs import ContractViolation, checked, read_bytes

# SECTION: CONSTANTS


VERSION = re.compile(r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*))?')
IDENTIFIER = re.compile(NAME['pattern'])
VERSION_KEYS = ('minimum-macos-version', 'xcode-version')


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _versions(
    value: Any,
) -> bool:
    """
    Return whether a nonempty mapping contains named numeric releases.

    Parameters
    ----------
    value : Any
        Unvalidated TOML value; mapping keys are expected to be strings.

    Returns
    -------
    bool
        Whether every mapping key is a valid identifier and every value is a
        numeric two- or three-component release string.

    Raises
    ------
    TypeError
        A directly supplied mapping has a non-string key.
    """
    return (
        isinstance(value, dict)
        and bool(value)
        and all(
            IDENTIFIER.fullmatch(key)
            and isinstance(version, str)
            and VERSION.fullmatch(version)
            for key, version in value.items()
        )
    )


def _rows(
    config: AppleCIConfig,
    policy: dict[str, Any],
) -> dict[str, Any]:
    """
    Resolve every coverage declaration, including inactive variants.

    Parameters
    ----------
    config : AppleCIConfig
        Validated group rules, generic selectors, and simulator profile names.
    policy : dict[str, Any]
        Parsed coverage selections and validated runtime alias declarations.

    Returns
    -------
    dict[str, Any]
        Coverage names mapped to ordered platform/profile/OS row dictionaries.
        Generic selectors use an empty OS string. Shared declarations must
        satisfy every group that references them.

    Raises
    ------
    ContractViolation
        Coverage names, selections, group permissions, aliases, or normalized
        row identities violate the configured contract.
    KeyError, TypeError, ValueError
        Direct inputs violate the prevalidated rule or version-table shape.
    """
    rules = config.rules
    coverage = policy['coverage']
    groups = rules['groups']
    referenced = {
        group[key]
        for group in groups.values()
        for key in ('coverage', 'expanded-coverage')
        if key in group
    }
    checked(
        isinstance(coverage, dict) and set(coverage) == referenced,
        'coverage declarations differ from configured group references',
    )
    resolved: dict[str, Any] = {}
    for group in groups.values():
        for key in ('coverage', 'expanded-coverage'):
            if key not in group:
                continue
            name = group[key]
            selections = coverage[name]
            checked(
                isinstance(selections, list) and bool(selections),
                'coverage requires a nonempty selection array',
            )
            rows = []
            identities = set()
            for selection in selections:
                checked(isinstance(selection, str), 'selection must be a string')
                if selection in rules['generic-selectors']:
                    checked(
                        selection in group['generic-selectors'],
                        'generic selector is not permitted in this group',
                    )
                    row = {**rules['generic-selectors'][selection], 'os': ''}
                else:
                    checked(
                        group['allow-runtime'],
                        'runtime selections are not permitted in this group',
                    )
                    parts = selection.split(':')
                    checked(len(parts) == 2, 'runtime selection requires profile:alias')
                    profile, alias = parts
                    checked(
                        profile in rules['simulator-profiles'],
                        'unknown simulator profile',
                    )
                    checked(alias in policy['runtimes'], 'unknown runtime alias')
                    row = {
                        'platform': rules['simulator-profiles'][profile],
                        'profile': profile,
                        'os': policy['runtimes'][alias],
                    }
                version = (
                    tuple(map(int, (row['os'] + '.0.0').split('.')[:3]))
                    if row['os']
                    else ()
                )
                identity = (row['platform'], row['profile'], version)
                checked(identity not in identities, 'duplicate resolved coverage row')
                identities.add(identity)
                rows.append(row)
            # Shared coverage declarations must satisfy every referencing group.
            resolved[name] = rows
    return resolved


# !SECTION


# SECTION: FUNCTIONS


def resolve(
    config: AppleCIConfig,
    *,
    expanded: bool = False,
) -> dict[str, Any]:
    """
    Resolve numeric versions and named JSON matrices from confined inputs.

    Parameters
    ----------
    config : popo.config.apple_ci.AppleCIConfig
        Validated rules and consumer-owned TOML/version declaration paths.
    expanded : bool, optional
        Select explicitly mapped expanded variants, falling back to ordinary
        coverage only where no expanded variant is configured.

    Returns
    -------
    dict[str, Any]
        Separate versions and matrices objects. Rows preserve declared order
        and contain platform, profile, and os strings. Generic rows use an
        empty os. No values are written to files or environment variables.

    Raises
    ------
    OSError, ValueError, UnicodeError
        Inputs are missing, unsafe, oversized, malformed, or inconsistent.
        All groups and runtime declarations are validated in both modes.

    Notes
    -----
    Host, Xcode, Swift, and simulator versions are independent declarations;
    no deployment target, installed toolchain, or runtime availability is
    inferred. No subprocesses, network requests, or native tools are used.
    """
    rules = config.rules
    policy = tomllib.loads(read_bytes(config.root, rules['policy']).decode('utf-8'))
    checked(
        set(policy) == {*VERSION_KEYS, 'runtimes', 'coverage'},
        'unexpected or missing Apple CI declarations',
    )
    versions = {key: policy[key] for key in VERSION_KEYS}
    versions['swift-version'] = (
        read_bytes(
            config.root,
            rules['swift-version-file'],
        )
        .decode('utf-8')
        .strip()
    )
    checked(
        _versions(versions) and _versions(policy['runtimes']),
        'Apple CI versions require numeric releases and literal aliases',
    )
    rows = _rows(config, policy)
    matrices = {
        name: rows[
            group.get('expanded-coverage', group['coverage'])
            if expanded
            else group['coverage']
        ]
        for name, group in rules['groups'].items()
    }
    return {'versions': versions, 'matrices': matrices}


def validate(
    config: AppleCIConfig,
) -> list[str]:
    """
    Inspect all CI declarations and return redacted input findings.

    Parameters
    ----------
    config : popo.config.apple_ci.AppleCIConfig
        Loaded consumer matrix contract; configuration loading is separate.

    Returns
    -------
    list[str]
        Empty on success; otherwise a trusted diagnostic without source
        contents or filesystem paths. I/O, decoding, and declaration errors
        are returned as findings rather than propagated.
    """
    try:
        resolve(config)
    except ContractViolation as error:
        return [f'apple-ci-policy: {error}']
    except (OSError, ValueError, UnicodeError):
        return ['apple-ci-policy: invalid or unreadable CI declarations']
    return []


# !SECTION
