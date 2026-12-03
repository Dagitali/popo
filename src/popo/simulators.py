"""
:mod:`popo.simulators` module.

Select from supplied CoreSimulator JSON without invoking native tools.
"""

import json
import math
import re
import uuid
from typing import Any, Literal, cast

from .checks._apple_inputs import checked, unique_object
from .config.apple_simulators import SimulatorProfile
from .config.swift_policy import VERSION_PATTERN, parse_version

# SECTION: CONSTANTS


MAX_INPUT_BYTES = 8 * 1024 * 1024
RUNTIME_RELEASE = re.compile(
    r'(?P<version>[0-9]+-[0-9]+(?:-[0-9]+)?)'
    r'(?:-[A-Za-z]+[1-9][0-9]*-(?:0|[1-9][0-9]*))?',
)
TYPE_ID = re.compile(r'com\.apple\.CoreSimulator\.SimDeviceType\.[A-Za-z0-9_.-]+')


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _matches(
    name: str,
    profile: SimulatorProfile,
) -> bool:
    """Apply literal profile matching, without regex or shell evaluation."""
    return (
        name.startswith(profile.prefix)
        and (not profile.contains or any(part in name for part in profile.contains))
        and not name.startswith(profile.excluded_prefixes)
        and not any(part in name for part in profile.excluded_fragments)
    )


def _runtime(
    identifier: str,
    platform: str,
) -> tuple[str, tuple[int, int, int]] | None:
    """
    Parse a release and optional hardware qualifier for the requested platform.
    """
    prefix = f'com.apple.CoreSimulator.SimRuntime.{platform}-'
    if not identifier.startswith(prefix):
        return None
    match = RUNTIME_RELEASE.fullmatch(identifier.removeprefix(prefix))
    checked(match is not None, 'malformed simulator runtime identifier')
    assert match is not None
    version = match['version'].replace('-', '.')
    checked(
        VERSION_PATTERN.fullmatch(version) is not None,
        'malformed simulator runtime identifier',
    )
    return version, parse_version(version)


def _runtime_metadata(
    inventory: dict[str, Any],
    platform: str,
) -> dict[str, Any] | None:
    """
    Validate optional runtime metadata, including identifiers and
    availability.
    """
    if 'runtimes' not in inventory:
        return None
    values = inventory['runtimes']
    checked(isinstance(values, list), 'runtimes must be an array')
    runtimes: dict[str, Any] = {}
    for item in values:
        checked(
            isinstance(item, dict) and _text(item.get('identifier')),
            'invalid runtime metadata',
        )
        identifier = item['identifier']
        runtime = _runtime(identifier, platform)
        if runtime is None:
            continue
        checked(identifier not in runtimes, 'duplicate runtime metadata')
        version = item.get('version')
        checked(
            isinstance(version, str) and VERSION_PATTERN.fullmatch(version),
            'runtime version requires a numeric release',
        )
        checked(
            parse_version(version) == runtime[1],
            'runtime version differs from its identifier',
        )
        checked(
            type(item.get('isAvailable')) is bool,
            'runtime availability must be boolean',
        )
        runtimes[identifier] = item
    return runtimes


def _text(
    value: Any,
) -> bool:
    """Require bounded nonblank text without control characters."""
    return (
        isinstance(value, str)
        and 0 < len(value) <= 512
        and bool(value.strip())
        and all(ord(char) >= 32 and ord(char) != 127 for char in value)
    )


# !SECTION


# SECTION: FUNCTIONS


def decode_inventory(
    data: bytes,
) -> dict[str, Any]:
    """
    Decode bounded inventory JSON without duplicate keys or non-finite values.

    Parameters
    ----------
    data : bytes
        Caller-supplied UTF-8 data; no native inventory is discovered.

    Returns
    -------
    dict[str, Any]
        Unambiguous inventory object; selection validates its native fields.

    Raises
    ------
    ValueError, UnicodeError, RecursionError
        The bytes are oversized, undecodable, malformed, or ambiguous JSON.
    """
    checked(len(data) <= MAX_INPUT_BYTES, 'inventory exceeds eight MiB limit')

    # parse_constant receives only JSON's three non-finite tokens.
    def reject_constant(value: str) -> None:
        """Reject non-finite JSON tokens without exposing input contents."""
        checked(False, 'non-finite inventory values are not permitted')

    def finite_float(value: str) -> float:
        """
        Reject numeric overflow instead of accepting infinite inventory values.
        """
        number = float(value)
        checked(math.isfinite(number), 'non-finite inventory values are not permitted')
        return number

    inventory = json.loads(
        data.decode('utf-8'),
        object_pairs_hook=unique_object,
        parse_constant=reject_constant,
        parse_float=finite_float,
    )
    checked(isinstance(inventory, dict), 'inventory must be an object')
    return cast(dict[str, Any], inventory)


def select(
    inventory: dict[str, Any],
    profiles: dict[str, SimulatorProfile],
    profile_name: str,
    *,
    os_version: str | None = None,
    kind: Literal['device', 'device-type'] = 'device',
) -> dict[str, str] | None:
    """
    Select one available device or runtime-supported device type, without I/O.

    Parameters
    ----------
    inventory : dict[str, Any]
        Decoded CoreSimulator inventory. Devices require the devices object;
        device types require runtime metadata with supportedDeviceTypes.
    profiles : dict[str, SimulatorProfile]
        Validated consumer rules, with no implicit device-name conventions.
    profile_name : str
        Explicit profile key to select.
    os_version : str or None, optional
        Exact major.minor family, exact major.minor.patch, or configured
        ordering across installed versions when omitted.
    kind : {'device', 'device-type'}, optional
        Installed UUID selection or supported type lookup; neither creates,
        downloads, boots, erases, or changes any device.

    Returns
    -------
    dict[str, str] or None
        Whitelisted name, platform, runtime, os, and kind metadata plus udid
        for devices or identifier for types. None means valid input without
        a match. Paths and arbitrary extra inventory fields are not returned.

    Raises
    ------
    ValueError
        Profile, request, or relevant inventory fields are malformed,
        ambiguous, unavailable in metadata, or inconsistent.

    Notes
    -----
    Two-component requests include all patches of exactly that minor;
    three-component requests match exactly. Duplicate device IDs fail even
    when names differ. Unrelated platform entries are not selection inputs.
    Unavailable devices may reference removed runtimes without metadata.
    Availability is an inventory claim, not a live readiness check.
    """
    checked(kind in ('device', 'device-type'), 'unknown selection kind')
    checked(profile_name in profiles, 'unknown simulator profile')
    profile = profiles[profile_name]
    requested = None
    if os_version is not None:
        checked(VERSION_PATTERN.fullmatch(os_version), 'invalid requested runtime')
        requested = parse_version(os_version)
        if os_version.count('.') == 1:
            upper = (requested[0], requested[1] + 1, 0)
            intersects = upper > profile.minimum and (
                profile.maximum is None or requested < profile.maximum
            )
        else:
            intersects = requested >= profile.minimum and (
                profile.maximum is None or requested < profile.maximum
            )
        checked(intersects, 'requested runtime is outside the configured profile range')
    runtimes = _runtime_metadata(inventory, profile.platform)
    if kind == 'device':
        values = inventory.get('devices')
        checked(isinstance(values, dict), 'devices must be an object')
    else:
        checked(runtimes is not None, 'device-type selection requires runtimes')
        values = {
            key: item.get('supportedDeviceTypes', [])
            for key, item in (runtimes or {}).items()
        }
    candidates: list[tuple[tuple[int, int, int], dict[str, str]]] = []
    identities: set[str] = set()
    for identifier, items in cast(dict[str, Any], values).items():
        checked(_text(identifier), 'invalid runtime key')
        runtime = _runtime(identifier, profile.platform)
        if runtime is None:
            continue
        checked(isinstance(items, list), 'runtime entries must be arrays')
        version_text, version = runtime
        metadata = runtimes.get(identifier) if runtimes is not None else None
        runtime_available = metadata is None or metadata['isAvailable']
        for item in items:
            checked(
                isinstance(item, dict) and _text(item.get('name')),
                'invalid device metadata',
            )
            key = 'udid' if kind == 'device' else 'identifier'
            identity = item.get(key)
            checked(_text(identity), 'invalid device identifier')
            if kind == 'device':
                checked(
                    str(uuid.UUID(identity)).lower() == identity.lower(),
                    'device identifier must be a UUID',
                )
                checked(
                    type(item.get('isAvailable')) is bool,
                    'device availability must be boolean',
                )
                available = item['isAvailable']
                checked(
                    runtimes is None or metadata is not None or not available,
                    'device runtime metadata is missing',
                )
                normalized = identity.lower()
            else:
                checked(TYPE_ID.fullmatch(identity), 'invalid device type identifier')
                available = True
                # A supported type may legitimately occur in multiple runtimes.
                normalized = identifier + ':' + identity
            checked(normalized not in identities, 'duplicate device identifier')
            identities.add(normalized)
            allowed = version >= profile.minimum and (
                profile.maximum is None or version < profile.maximum
            )
            if requested is not None:
                allowed = allowed and (
                    version[:2] == requested[:2]
                    if os_version and os_version.count('.') == 1
                    else version == requested
                )
            if (
                available
                and runtime_available
                and allowed
                and _matches(item['name'], profile)
            ):
                candidates.append(
                    (
                        version,
                        {
                            'kind': kind,
                            'name': item['name'],
                            key: identity,
                            'runtime': identifier,
                            'os': version_text,
                            'platform': profile.platform,
                        },
                    ),
                )
    if not candidates:
        return None
    if profile.order == 'latest':
        newest = max(version for version, _ in candidates)
        candidates = [entry for entry in candidates if entry[0] == newest]
    return min(
        candidates,
        key=lambda entry: (
            entry[1]['name'],
            entry[1].get('udid', entry[1].get('identifier', '')),
            entry[0],
            entry[1]['runtime'],
        ),
    )[1]


# !SECTION
