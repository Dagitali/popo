"""
:mod:`popo.config.apple_simulators` module.

Configure offline simulator profiles without native execution or discovery.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

from jsonschema import Draft202012Validator

from ._common import ConfigurationError, read_popo, require_table
from .apple_ci import NAME
from .swift_policy import VERSION_PATTERN, parse_version

# SECTION: CONSTANTS


TEXT = {
    'type': 'string',
    'minLength': 1,
    'maxLength': 512,
    'allOf': [{'pattern': r'\S'}, {'pattern': r'^[^\x00-\x1f\x7f]+(?![\s\S])'}],
}
STRINGS = {'type': 'array', 'items': TEXT, 'uniqueItems': True}
PROFILE = {
    'type': 'object',
    'additionalProperties': False,
    'required': ['platform', 'minimum-version', 'name-prefix', 'runtime-order'],
    'properties': {
        'platform': NAME,
        'minimum-version': TEXT,
        'maximum-version-exclusive': TEXT,
        'name-prefix': TEXT,
        'contains-any': STRINGS,
        'exclude-prefixes': STRINGS,
        'exclude-contains': STRINGS,
        'runtime-order': {'enum': ['latest', 'name-first']},
    },
}
SCHEMA = {
    'type': 'object',
    'additionalProperties': False,
    'required': ['profiles'],
    'properties': {
        'profiles': {
            'type': 'object',
            'minProperties': 1,
            'propertyNames': NAME,
            'additionalProperties': PROFILE,
        },
    },
}


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class SimulatorProfile:
    """
    Describe immutable platform, runtime, and literal name matching rules.

    Attributes
    ----------
    platform : str
        Exact platform component in CoreSimulator runtime identifiers.
    minimum : tuple[int, int, int]
        Inclusive normalized runtime floor.
    maximum : tuple[int, int, int] or None
        Optional exclusive normalized ceiling.
    prefix : str
        Required case-sensitive device-name prefix.
    contains : tuple[str, ...]
        Required substring alternatives; empty means no substring requirement.
    excluded_prefixes : tuple[str, ...]
        Reject names beginning with any configured prefix.
    excluded_fragments : tuple[str, ...]
        Reject names containing any configured substring.
    order : {'latest', 'name-first'}
        Latest numeric runtime first, or legacy name/identifier ordering.
    """

    platform: str
    minimum: tuple[int, int, int]
    maximum: tuple[int, int, int] | None
    prefix: str
    contains: tuple[str, ...]
    excluded_prefixes: tuple[str, ...]
    excluded_fragments: tuple[str, ...]
    order: Literal['latest', 'name-first']


# !SECTION


# SECTION: FUNCTIONS


def load_simulator_profiles(root: Path) -> dict[str, SimulatorProfile]:
    """
    Load explicit consumer profiles from authoritative Popo configuration.

    Parameters
    ----------
    root : pathlib.Path
        Consumer checkout; standalone popo.toml replaces embedded settings.

    Returns
    -------
    dict[str, SimulatorProfile]
        Fresh mapping of immutable, validated profile rules. No inventory or
        native tools are accessed, and there are no built-in device profiles.

    Raises
    ------
    ConfigurationError
        Settings are absent, unreadable, malformed, or internally inconsistent.
        Diagnostics never echo configuration values or absolute paths.
    """
    try:
        table = cast(
            dict[str, Any],
            require_table(
                read_popo(root).get('apple-simulators'),
                name='apple-simulators',
            ),
        )
        if not Draft202012Validator(SCHEMA).is_valid(table):
            raise ConfigurationError('invalid simulator profile schema')
        result = {}
        for name, value in table['profiles'].items():
            versions = [value['minimum-version']]
            if 'maximum-version-exclusive' in value:
                versions.append(value['maximum-version-exclusive'])
            if any(VERSION_PATTERN.fullmatch(version) is None for version in versions):
                raise ConfigurationError('invalid simulator version')
            minimum = parse_version(versions[0])
            maximum = parse_version(versions[1]) if len(versions) == 2 else None
            if maximum is not None and maximum <= minimum:
                raise ConfigurationError('invalid simulator version range')
            result[name] = SimulatorProfile(
                value['platform'],
                minimum,
                maximum,
                value['name-prefix'],
                tuple(value.get('contains-any', [])),
                tuple(value.get('exclude-prefixes', [])),
                tuple(value.get('exclude-contains', [])),
                value['runtime-order'],
            )
        return result
    except (ConfigurationError, OSError, ValueError, UnicodeError) as error:
        raise ConfigurationError(
            'apple-simulators: invalid profile settings',
        ) from error


# !SECTION
