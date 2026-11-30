"""
:mod:`popo.config.apple_ci` module.

Configure read-only Apple CI declarations and consumer-owned matrix rules.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from jsonschema import Draft202012Validator

from ._common import ConfigurationError, read_popo, require_table
from .apple_contracts import FORMAT, PATH

# SECTION: CONSTANTS


NAME = {'type': 'string', 'pattern': r'^[A-Za-z][A-Za-z0-9_-]*(?![\s\S])'}
NAMES = {'type': 'array', 'items': NAME, 'uniqueItems': True}
ROW = {
    'type': 'object',
    'additionalProperties': False,
    'required': ['platform', 'profile'],
    'properties': {'platform': NAME, 'profile': NAME},
}
GROUP = {
    'type': 'object',
    'additionalProperties': False,
    'required': ['coverage', 'generic-selectors', 'allow-runtime'],
    'properties': {
        'coverage': NAME,
        'expanded-coverage': NAME,
        'generic-selectors': NAMES,
        'allow-runtime': {'type': 'boolean'},
    },
}
SCHEMA = {
    'type': 'object',
    'additionalProperties': False,
    'required': [
        'policy',
        'swift-version-file',
        'generic-selectors',
        'simulator-profiles',
        'groups',
    ],
    'properties': {
        'policy': PATH,
        'swift-version-file': PATH,
        'generic-selectors': {
            'type': 'object',
            'propertyNames': NAME,
            'additionalProperties': ROW,
        },
        'simulator-profiles': {
            'type': 'object',
            'propertyNames': NAME,
            'additionalProperties': NAME,
        },
        'groups': {
            'type': 'object',
            'minProperties': 1,
            'propertyNames': NAME,
            'additionalProperties': GROUP,
        },
    },
}


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class AppleCIConfig:
    """
    Store declaration paths and matrix rules without native observations.

    Attributes
    ----------
    root : pathlib.Path
        Resolved consumer root used to confine declaration inputs.
    rules : dict[str, Any]
        Validated configuration snapshot. Freezing prevents rebinding, not
        mutation of nested dictionaries; callers must treat rules as read-only.
    """

    root: Path
    rules: dict[str, Any]


# !SECTION


# SECTION: FUNCTIONS


def load_apple_ci_config(
    root: Path,
) -> AppleCIConfig:
    """
    Load strict CI rules from standalone or embedded Popo configuration.

    Parameters
    ----------
    root : pathlib.Path
        Consumer checkout; standalone popo.toml takes precedence.

    Returns
    -------
    AppleCIConfig
        Validated rules with disjoint selector namespaces and known references.
        Declaration files are read separately by the resolver.

    Raises
    ------
    ConfigurationError
        Missing, unknown, unsafe, malformed, inconsistent, or unreadable
        settings. Input contents and absolute paths are not echoed.
    OSError
        The supplied repository root cannot be resolved.
    """
    try:
        table = cast(
            dict[str, Any],
            require_table(
                read_popo(root).get('apple-ci-policy'),
                name='apple-ci-policy',
            ),
        )
    except (ConfigurationError, OSError, UnicodeError) as error:
        raise ConfigurationError(
            'apple-ci-policy: cannot load contract settings',
        ) from error
    valid = Draft202012Validator(SCHEMA, format_checker=FORMAT).is_valid(table)
    if not valid:
        raise ConfigurationError('apple-ci-policy: invalid contract settings')
    generic = table['generic-selectors']
    if set(generic) & set(table['simulator-profiles']) or any(
        set(group['generic-selectors']) - set(generic)
        for group in table['groups'].values()
    ):
        raise ConfigurationError('apple-ci-policy: invalid selector references')
    return AppleCIConfig(root.resolve(), table)


# !SECTION
