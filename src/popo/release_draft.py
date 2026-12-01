"""
:mod:`popo.release_draft` module.

Compose pending evidence from explicit identities and configured applicability.
"""

from copy import deepcopy
from typing import Any

from .checks._apple_inputs import checked
from .checks.release_evidence import validate_record
from .config.release_contracts import ReleaseContractConfig

# SECTION: FUNCTIONS


def draft(
    config: ReleaseContractConfig,
    *,
    version: str,
    build: int,
    variant: str,
    source_digest: str,
) -> dict[str, Any]:
    """
    Construct a schema-v3 draft without reading evidence or writing files.

    Parameters
    ----------
    config : ReleaseContractConfig
        Validated evidence identity, gates, and variant applicability.
    version : str
        Explicit three-component numeric release version.
    build : int
        Explicit positive build number; booleans are not accepted.
    variant : str
        Exact configured variant; no deployment semantics are inferred.
    source_digest : str
        Explicit lowercase SHA-256 digest; its source truth is not verified.

    Returns
    -------
    dict[str, Any]
        Independent draft with pending applicable gates and configured
        exemptions, without passing claims, artifacts, or timestamps.

    Raises
    ------
    ValueError, TypeError, KeyError
        Explicit inputs or the resulting evidence violate the contract.
    """
    rules = config.rules
    checked(variant in rules['variants'], 'invalid draft variant')
    exempt = rules['variants'][variant]
    record = {
        **deepcopy(rules['identity']),
        'schemaVersion': 3,
        'storageMode': variant,
        'version': version,
        'build': build,
        'sourceDigest': source_digest,
        'status': 'draft',
        'evidence': {
            name: {
                'status': 'not_applicable' if name in exempt else 'pending',
                'artifact': None,
                'build': None,
                'sourceDigest': None,
                'recordedAt': None,
                'notes': (
                    'Not applicable for the configured candidate variant.'
                    if name in exempt
                    else 'Not yet verified for this candidate.'
                ),
            }
            for name in sorted(rules['gates'])
        },
    }
    validate_record(record, rules)
    return record


# !SECTION
