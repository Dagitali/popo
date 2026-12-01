"""
:mod:`popo.artifact_report` module.

Normalize supplied signing observations with explicit in-memory policy
overrides.
"""

import json
import plistlib
import re
from copy import deepcopy
from pathlib import Path
from typing import Any
from xml.parsers.expat import ExpatError

from .checks._apple_inputs import checked, read_bytes
from .checks.apple_artifact import validate_report
from .config.release_contracts import ReleaseContractConfig

# SECTION: CONSTANTS


CONTAINERS = 'com.apple.developer.icloud-container-identifiers'
IDENTIFIER = re.compile(r'[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+')


# !SECTION


# SECTION: PROTECTED CLASSES


class _UniqueDict(dict[str, Any]):
    """Reject ambiguous XML/binary plist dictionary entries during decoding."""

    def __setitem__(self, key: str, value: Any) -> None:
        """
        Reject duplicate keys instead of silently keeping the last value.

        Parameters
        ----------
        key : str
            Decoded plist dictionary key.
        value : Any
            Native plist value retained without coercion.

        Raises
        ------
        ValueError
            The dictionary already contains the decoded key.
        """
        checked(key not in self, 'duplicate plist key')
        super().__setitem__(key, value)


# !SECTION


# SECTION: FUNCTIONS


def compose(
    config: ReleaseContractConfig,
    input_root: Path,
    *,
    info: str,
    entitlements: str,
    signature_details: str,
    variant: str,
    signature_verified: bool,
    bundle_id: str | None = None,
    team: str | None = None,
    cloud_container: str | None = None,
) -> dict[str, Any]:
    """
    Emit a validated report of supplied claims without verifying signatures.

    Parameters
    ----------
    config : ReleaseContractConfig
        Validated consumer artifact policy; it remains unchanged.
    input_root : pathlib.Path
        Explicit boundary containing the three captured ordinary files.
    info : str
        Confined relative XML/binary Info.plist filename.
    entitlements : str
        Confined relative XML/binary entitlement plist filename.
    signature_details : str
        Confined relative UTF-8 codesign detail log filename.
    variant : str
        Explicit configured deployment variant.
    signature_verified : bool
        Caller assertion that native verification succeeded for this artifact;
        never inferred from detail logs or presented as independent proof.
    bundle_id : str or None, optional
        Override the configured global expected bundle identifier in memory.
    team : str or None, optional
        Explicit expected ten-character signing team override.
    cloud_container : str or None, optional
        Override declared container rules for the selected variant only.

    Returns
    -------
    dict[str, Any]
        Schema-v1 metadata, entitlements, and signature observations after
        validating against effective policy; may contain private field values.

    Raises
    ------
    OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError
        Policy overrides, bounded files, plist values, signature observations,
        or report claims violate the contract. No files or tools are modified.
    """
    rules = deepcopy(config.rules)
    checked(any(p['variant'] == variant for p in rules['profiles']), 'unknown variant')
    if bundle_id is not None:
        checked(IDENTIFIER.fullmatch(bundle_id), 'invalid bundle identifier override')
        expected = rules['info'].get('expected', {})
        checked('CFBundleIdentifier' in expected, 'bundle override needs declared rule')
        expected['CFBundleIdentifier'] = bundle_id
    if team is not None:
        checked(re.fullmatch(r'[A-Z0-9]{10}', team), 'invalid signing team override')
        rules['team'] = team
    if cloud_container is not None:
        checked(
            cloud_container.startswith('iCloud.')
            and IDENTIFIER.fullmatch(cloud_container),
            'invalid container override',
        )
        changed = False
        for profile in rules['profiles']:
            if profile['variant'] != variant:
                continue
            fields = profile['entitlements']
            for group in ('contains', 'expected'):
                if CONTAINERS in fields.get(group, {}):
                    checked(
                        isinstance(fields[group][CONTAINERS], list)
                        and all(
                            isinstance(item, str) for item in fields[group][CONTAINERS]
                        ),
                        'container override requires a declared string array',
                    )
                    fields[group][CONTAINERS] = [cloud_container]
                    changed = True
        checked(changed, 'container override needs declared variant rule')
    root = input_root.resolve(strict=True)
    try:
        metadata = plistlib.loads(read_bytes(root, info), dict_type=_UniqueDict)
        grants = plistlib.loads(read_bytes(root, entitlements), dict_type=_UniqueDict)
    except ExpatError as error:
        raise ValueError('invalid plist syntax') from error
    lines = read_bytes(root, signature_details).decode('utf-8').splitlines()
    teams = [
        line.removeprefix('TeamIdentifier=')
        for line in lines
        if line.startswith('TeamIdentifier=')
    ]
    checked(len(teams) == 1, 'signature details require one signing team')
    report = {
        'schemaVersion': 1,
        'variant': variant,
        'info': metadata,
        'entitlements': grants,
        'signature': {
            'verified': signature_verified,
            'adhoc': any(line.startswith('Signature=adhoc') for line in lines),
            'teamIdentifier': teams[0],
        },
    }
    # Binary plists can share subtrees; bound expanded JSON before materializing it.
    size = 0
    for chunk in json.JSONEncoder(allow_nan=False).iterencode(report):
        size += len(
            chunk,
        )  # Default ASCII escaping makes character and byte counts agree.
        checked(size <= 8 * 1024 * 1024, 'report exceeds eight MiB inspection limit')
    validate_report(report, rules, variant)
    return report


# !SECTION
