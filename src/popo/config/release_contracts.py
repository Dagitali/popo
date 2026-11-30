"""
:mod:`popo.config.release_contracts` module.

Load opt-in evidence and Apple artifact report policy without native tools.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

from jsonschema import Draft202012Validator

from ._common import ConfigurationError, read_popo, require_table
from .apple_contracts import FORMAT, PATHS, STRINGS, TEXT

# SECTION: CONSTANTS


LITERALS = {
    'type': 'object',
    'additionalProperties': {
        'type': ['string', 'integer', 'boolean', 'array', 'object', 'null'],
    },
}
RULES = {
    'type': 'object',
    'additionalProperties': False,
    'properties': {
        'expected': LITERALS,
        'forbidden': STRINGS,
        'not-equal': LITERALS,
        'contains': {
            'type': 'object',
            'additionalProperties': {
                'type': 'array',
                'minItems': 1,
                'uniqueItems': True,
                'items': TEXT,
            },
        },
    },
}
EVIDENCE_SCHEMA = {
    'type': 'object',
    'additionalProperties': False,
    'required': ['identity', 'gates', 'variants', 'legacy-variant'],
    'properties': {
        'identity': {
            'type': 'object',
            'minProperties': 1,
            'additionalProperties': False,
            'required': ['appName', 'minimumOS'],
            'properties': {
                'appName': TEXT,
                'minimumOS': {
                    'type': 'object',
                    'minProperties': 1,
                    'additionalProperties': TEXT,
                },
            },
        },
        'gates': STRINGS,
        'variants': {
            'type': 'object',
            'minProperties': 1,
            'propertyNames': TEXT,
            'additionalProperties': {
                'type': 'array',
                'uniqueItems': True,
                'items': TEXT,
            },
        },
        'legacy-variant': TEXT,
        'records': PATHS,
        'sources': PATHS,
        'artifact-reject': STRINGS,
    },
}
ARTIFACT_SCHEMA = {
    'type': 'object',
    'additionalProperties': False,
    'required': ['info', 'entitlements', 'profiles'],
    'properties': {
        'reports': PATHS,
        'team': {'type': 'string', 'pattern': '^[A-Z0-9]{10}$'},
        'info': RULES,
        'entitlements': RULES,
        'profiles': {
            'type': 'array',
            'minItems': 1,
            'items': {
                'type': 'object',
                'additionalProperties': False,
                'required': ['platform', 'variant', 'info', 'entitlements'],
                'properties': {
                    'platform': TEXT,
                    'variant': TEXT,
                    'info': RULES,
                    'entitlements': RULES,
                },
            },
        },
    },
}


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class ReleaseContractConfig:
    """
    Store validated consumer policy and its resolved input boundary.

    Attributes
    ----------
    root : pathlib.Path
        Explicit repository root used for relative report and source paths.
    rules : dict[str, Any]
        Strictly validated evidence or artifact rules, without app defaults.
    """

    root: Path
    rules: dict[str, Any]


# !SECTION


# SECTION: FUNCTIONS


def load_release_config(
    root: Path,
    domain: Literal['release-evidence', 'apple-artifact'],
) -> ReleaseContractConfig:
    """
    Load one strict domain without merging standalone and embedded policy.

    Parameters
    ----------
    root : pathlib.Path
        Consumer checkout containing Popo configuration.
    domain : {'release-evidence', 'apple-artifact'}
        Requested read-only report contract.

    Returns
    -------
    ReleaseContractConfig
        Validated policy with semantic variant and profile checks applied.

    Raises
    ------
    ConfigurationError
        Fields, references, regular expressions, or profile keys are invalid.
    OSError, UnicodeError
        Consumer configuration cannot be read or decoded.
    """
    table = cast(
        dict[str, Any],
        require_table(read_popo(root).get(domain), name=domain),
    )
    schema = EVIDENCE_SCHEMA if domain == 'release-evidence' else ARTIFACT_SCHEMA
    if not Draft202012Validator(schema, format_checker=FORMAT).is_valid(table):
        raise ConfigurationError(f'{domain}: invalid contract settings')
    try:
        json.dumps(table, allow_nan=False)
    except (ValueError, TypeError, RecursionError) as error:
        raise ConfigurationError(
            f'{domain}: policy requires finite JSON values',
        ) from error
    if domain == 'release-evidence':
        if table['legacy-variant'] not in table['variants'] or any(
            set(gates) - set(table['gates']) for gates in table['variants'].values()
        ):
            raise ConfigurationError('release-evidence: invalid variant gates')
        try:
            for pattern in table.get('artifact-reject', []):
                re.compile(pattern, re.IGNORECASE)
        except re.error as error:
            raise ConfigurationError(
                'release-evidence: invalid rejection pattern',
            ) from error
    else:
        keys = [(item['platform'], item['variant']) for item in table['profiles']]
        if len(keys) != len(set(keys)):
            raise ConfigurationError(
                'apple-artifact: duplicate platform/variant profile',
            )
    return ReleaseContractConfig(root.resolve(), table)


# !SECTION
