"""
:mod:`popo.checks.apple_artifact` module.

Inspect explicitly supplied signed-export reports, never signatures or archives.
"""

import json
import re
from typing import Any

from ..config.release_contracts import ReleaseContractConfig
from ._apple_inputs import ContractViolation, checked, confined, discover, json_input

# SECTION: FUNCTIONS


def check_fields(
    values: dict[str, Any],
    rules: dict[str, Any],
) -> None:
    """
    Apply typed equality, absence, value, and array membership rules.

    Parameters
    ----------
    values : dict[str, Any]
        Observed Info.plist or entitlement fields from an explicit report.
    rules : dict[str, Any]
        Validated consumer rules, evaluated without printing field values.

    Raises
    ------
    ValueError, TypeError, RecursionError
        Fields are missing, malformed, or violate consumer expectations.
    """
    for key, expected in rules.get('expected', {}).items():
        checked(
            key in values and same_value(values[key], expected),
            'required metadata or entitlement differs',
        )
    checked(
        not any(key in values for key in rules.get('forbidden', [])),
        'forbidden metadata or entitlement is present',
    )
    for key, forbidden in rules.get('not-equal', {}).items():
        checked(
            key not in values
            or (
                type(values[key]) is type(forbidden)
                and not same_value(values[key], forbidden)
            ),
            'disallowed metadata or entitlement value',
        )
    for key, required in rules.get('contains', {}).items():
        observed = values.get(key)
        checked(
            isinstance(observed, list)
            and all(isinstance(item, str) for item in observed)
            and set(required) <= set(observed),
            'required entitlement array members are missing',
        )


def same_value(
    actual: Any,
    expected: Any,
) -> bool:
    """
    Compare JSON structures without conflating Boolean and integer values.

    Parameters
    ----------
    actual : Any
        Observed report value.
    expected : Any
        Consumer-selected literal value.

    Returns
    -------
    bool
        Whether canonical JSON encodings agree, including primitive types.

    Raises
    ------
    ValueError, TypeError, RecursionError
        Values cannot be represented as finite JSON structures.
    """
    return json.dumps(actual, sort_keys=True, allow_nan=False) == json.dumps(
        expected,
        sort_keys=True,
        allow_nan=False,
    )


def validate_report(
    report: Any,
    rules: dict[str, Any],
    variant: str | None = None,
) -> None:
    """
    Check reported signing facts and one platform/variant profile.

    This validates supplied claims, not report provenance or signature truth.
    The caller must run native signature verification separately and retain
    the report's association with the exact artifact.

    Parameters
    ----------
    report : Any
        Schema-v1 JSON metadata, entitlement, signing, and variant report.
    rules : dict[str, Any]
        Consumer-owned metadata, entitlement, and optional team requirements.
    variant : str or None, optional
        Explicit expected variant, or None to inspect the reported profile.

    Raises
    ------
    ValueError, TypeError, KeyError, RecursionError
        The report or its required claims violate the contract.
    """
    checked(isinstance(report, dict), 'artifact report must be an object')
    json.dumps(report, allow_nan=False)
    checked(
        type(report.get('schemaVersion')) is int and report['schemaVersion'] == 1,
        'unsupported artifact report schema',
    )
    info, entitlements, signature = (
        report.get(key) for key in ('info', 'entitlements', 'signature')
    )
    checked(
        all(isinstance(item, dict) for item in (info, entitlements, signature)),
        'artifact report sections must be objects',
    )
    checked(
        signature.get('verified') is True and signature.get('adhoc') is False,
        'report requires successful non-ad-hoc signature verification',
    )
    team = signature.get('teamIdentifier')
    checked(
        isinstance(team, str) and re.fullmatch(r'[A-Z0-9]{10}', team),
        'report requires a valid signing team',
    )
    checked('team' not in rules or team == rules['team'], 'signing team differs')
    mode = report.get('variant')
    checked(
        isinstance(mode, str) and (variant is None or mode == variant),
        'artifact variant differs',
    )
    platforms = info.get('CFBundleSupportedPlatforms')
    checked(
        isinstance(platforms, list)
        and len(platforms) == 1
        and isinstance(platforms[0], str),
        'report requires one platform',
    )
    profiles = [
        item
        for item in rules['profiles']
        if item['platform'] == platforms[0] and item['variant'] == mode
    ]
    checked(len(profiles) == 1, 'unsupported platform/variant profile')
    for policy in (rules, profiles[0]):
        check_fields(info, policy['info'])
        check_fields(entitlements, policy['entitlements'])


def validate(
    config: ReleaseContractConfig,
    *,
    report: str | None = None,
    variant: str | None = None,
) -> list[str]:
    """
    Return redacted findings for explicit or configured artifact reports.

    Parameters
    ----------
    config : ReleaseContractConfig
        Validated consumer policy and confined report boundary.
    report : str or None, optional
        Exact root-relative JSON report, replacing configured discovery.
    variant : str or None, optional
        Explicit expected profile variant to require for every selected report.

    Returns
    -------
    list[str]
        Trusted diagnostics without report contents or raw input errors.
    """
    try:
        checked(
            variant is None
            or any(item['variant'] == variant for item in config.rules['profiles']),
            'unknown expected artifact variant',
        )
        paths = (
            [confined(config.root, report)]
            if report
            else discover(
                config.root,
                config.rules.get('reports', []),
            )
        )
        checked(paths, 'explicit report or configured reports are required')
        for path in paths:
            validate_report(
                json_input(config.root, path.relative_to(config.root).as_posix()),
                config.rules,
                variant,
            )
    except ContractViolation as error:
        return [f'apple-artifact: {error}']
    except (OSError, ValueError, TypeError, KeyError, UnicodeError, RecursionError):
        return ['apple-artifact: invalid or unreadable artifact report']
    return []


# !SECTION
