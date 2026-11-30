"""
:mod:`popo.config.apple_contracts` module.

Configure offline Apple project and resource contracts without native tools.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

from jsonschema import Draft202012Validator, FormatChecker

from ._common import ConfigurationError, read_literal_path, read_popo, require_table

# SECTION: CONSTANTS


FORMAT = FormatChecker()
TEXT = {'type': 'string', 'minLength': 1, 'pattern': r'\S'}
PATH = {**TEXT, 'format': 'repo-path'}
STRINGS = {'type': 'array', 'items': TEXT, 'minItems': 1, 'uniqueItems': True}
PATHS = {**STRINGS, 'items': PATH}
EXPECTED = {
    'type': 'object',
    'minProperties': 1,
    'propertyNames': TEXT,
    'additionalProperties': {'type': ['string', 'boolean', 'integer']},
}
PROJECT_SCHEMA = {
    'type': 'object',
    'additionalProperties': False,
    'required': ['project', 'targets'],
    'properties': {
        'project': PATH,
        'targets': {
            'type': 'object',
            'minProperties': 1,
            'propertyNames': TEXT,
            'additionalProperties': PATHS,
        },
        'schemes': PATHS,
        'test-plans': PATHS,
        'test-sources': {
            'type': 'object',
            'propertyNames': TEXT,
            'additionalProperties': PATHS,
        },
        'scheme-arguments': {
            'type': 'array',
            'items': {
                'type': 'object',
                'additionalProperties': False,
                'required': ['path', 'arguments'],
                'properties': {'path': PATH, 'arguments': STRINGS},
            },
        },
        'settings-rules': {
            'type': 'array',
            'items': {
                'type': 'object',
                'additionalProperties': False,
                'required': ['target', 'condition', 'enabled', 'disabled'],
                'properties': {
                    'target': TEXT,
                    'condition': {
                        'type': 'object',
                        'additionalProperties': False,
                        'required': ['setting', 'token'],
                        'properties': {'setting': TEXT, 'token': TEXT},
                    },
                    'enabled': EXPECTED,
                    'disabled': EXPECTED,
                },
            },
        },
    },
}
POINT_SIZE = r'(?:[1-9][0-9]*(?:\.[0-9]+)?|0\.[0-9]*[1-9][0-9]*)'
SLOT = {
    'type': 'object',
    'additionalProperties': False,
    'required': ['idiom', 'size'],
    'properties': {
        'idiom': TEXT,
        'platform': TEXT,
        'size': {
            'type': 'string',
            'pattern': f'^{POINT_SIZE}x{POINT_SIZE}$',
            'maxLength': 128,
        },
        'scale': {'type': 'string', 'pattern': r'^[1-9][0-9]*x$', 'maxLength': 8},
        'appearances': {
            'type': 'array',
            'uniqueItems': True,
            'items': {
                'type': 'object',
                'additionalProperties': False,
                'required': ['appearance', 'value'],
                'properties': {'appearance': TEXT, 'value': TEXT},
            },
        },
    },
}
RESOURCE_SCHEMA = {
    'type': 'object',
    'additionalProperties': False,
    'minProperties': 1,
    'properties': {
        'icon-sets': {
            'type': 'array',
            'minItems': 1,
            'items': {
                'type': 'object',
                'additionalProperties': False,
                'required': ['path', 'slots'],
                'properties': {
                    'path': PATH,
                    'slots': {
                        'type': 'array',
                        'items': SLOT,
                        'minItems': 1,
                        'uniqueItems': True,
                    },
                },
            },
        },
        'layered-icons': {
            'type': 'array',
            'minItems': 1,
            'items': {
                'type': 'object',
                'additionalProperties': False,
                'required': [
                    'path',
                    'minimum-layers',
                    'view-box',
                    'forbidden-elements',
                ],
                'properties': {
                    'path': PATH,
                    'minimum-layers': {'type': 'integer', 'minimum': 1},
                    'view-box': TEXT,
                    'forbidden-elements': STRINGS,
                },
            },
        },
        'app': {
            'type': 'object',
            'additionalProperties': False,
            'required': ['expected', 'privacy-manifest'],
            'properties': {
                'expected': EXPECTED,
                'privacy-manifest': PATH,
                'variants': {
                    'type': 'object',
                    'minProperties': 1,
                    'propertyNames': TEXT,
                    'additionalProperties': EXPECTED,
                },
                'minimum-os': {
                    'type': 'object',
                    'additionalProperties': False,
                    'required': ['keys', 'expected'],
                    'properties': {'keys': STRINGS, 'expected': TEXT},
                },
            },
        },
    },
}


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class AppleContractConfig:
    """
    Store schema-validated consumer contracts and their file boundary.

    Attributes
    ----------
    root : pathlib.Path
        Resolved consumer root, independent of any explicitly selected app.
    rules : dict[str, Any]
        Validated project or resource rules, with no implicit app identities.
    """

    root: Path
    rules: dict[str, Any]


# !SECTION


# SECTION: FUNCTIONS


@FORMAT.checks('repo-path', raises=ConfigurationError)
def confined_path(
    value: object,
) -> bool:
    """
    Validate portable lexical input paths before any discovery.

    Parameters
    ----------
    value : object
        Schema-selected literal path or root-relative glob.

    Returns
    -------
    bool
        True for a confined path without drive prefixes or control characters.

    Raises
    ------
    ConfigurationError
        A path is absolute, ambiguous, or escapes its lexical root.
    """
    path = read_literal_path(value, 'Apple contract path')
    return ':' not in path


def load_contract_config(
    root: Path,
    domain: Literal['apple-project', 'apple-resources'],
) -> AppleContractConfig:
    """
    Load strict, opt-in contracts from standalone or embedded policy.

    Parameters
    ----------
    root : pathlib.Path
        Consumer directory containing Popo configuration.
    domain : {'apple-project', 'apple-resources'}
        Requested contract; configuration domains are not merged.

    Returns
    -------
    AppleContractConfig
        Root-confined selections and schema-valid consumer expectations.

    Raises
    ------
    ConfigurationError
        Policy is missing, unknown, malformed, or internally contradictory.
    OSError, UnicodeError
        Consumer configuration cannot be read or decoded.
    """
    table = cast(
        dict[str, Any],
        require_table(read_popo(root).get(domain), name=domain),
    )
    schema = PROJECT_SCHEMA if domain == 'apple-project' else RESOURCE_SCHEMA
    if not Draft202012Validator(schema, format_checker=FORMAT).is_valid(table):
        raise ConfigurationError(f'{domain}: invalid or unsupported contract settings')
    if domain == 'apple-project':
        targets = table['targets']
        if set(table.get('test-sources', {})) - targets.keys() or any(
            rule['target'] not in targets for rule in table.get('settings-rules', [])
        ):
            raise ConfigurationError(
                'apple-project: rule refers to an unselected target',
            )
        arguments = [item['path'] for item in table.get('scheme-arguments', [])]
        if len(arguments) != len(set(arguments)):
            raise ConfigurationError('apple-project: duplicate scheme-argument rules')
    return AppleContractConfig(root.resolve(), table)


# !SECTION
