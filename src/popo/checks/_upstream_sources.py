"""
:mod:`popo.checks._upstream_sources` module.

Verify immutable source objects from explicitly supplied local Git
repositories.
"""

import hashlib
import os
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

# SECTION: FUNCTIONS


def verify_source(
    upstream: dict[str, Any],
    entry: dict[str, Any],
    sources: Sequence[str],
) -> str | None:
    """
    Compare an upstream hash with local Git bytes at the declared revision.

    Parameters
    ----------
    upstream : dict[str, Any]
        Schema-valid repository identity, tag, state, and commit reference.
    entry : dict[str, Any]
        Schema-valid upstream filename and expected original SHA-256.
    sources : Sequence[str]
        Explicit ``REPOSITORY=PATH`` mappings; paths are never stored or
        printed.

    Returns
    -------
    str or None
        A sanitized finding on unavailable or mismatched evidence, otherwise
        None. This proves local object consistency, not remote authenticity.
        No network, hooks, filters, checkout, or arbitrary shell is executed.

    Raises
    ------
    KeyError, TypeError
        Direct inputs violate the documented schema-valid mapping contract.

    Notes
    -----
    Git startup/command failures, decoding errors, malformed tree output,
    and unavailable local objects become sanitized return findings. These
    inspection errors do not propagate or expose raw Git diagnostics.
    """
    matches = [
        item.split('=', 1)[1]
        for item in sources
        if item.startswith(upstream['repository'] + '=')
    ]
    if len(matches) != 1 or not matches[0]:
        return 'exactly one explicit local upstream source is required'
    if upstream['revision'] is None:
        return 'source verification requires an immutable revision'
    source = Path(matches[0])
    environment = {
        key: value for key, value in os.environ.items() if not key.startswith('GIT_')
    }
    environment['GIT_NO_REPLACE_OBJECTS'] = '1'
    command = ['git', '-C', str(source)]
    try:

        def read(*arguments: str) -> bytes:
            """
            Read one bounded local Git object command as uninterpreted bytes.

            Parameters
            ----------
            *arguments : str
                Read-only Git arguments appended to the retained explicit
                repository.

            Returns
            -------
            bytes
                Captured standard output without decoding or whitespace
                removal.

            Raises
            ------
            OSError, subprocess.SubprocessError
                Git cannot launch, exits unsuccessfully, or exceeds fifteen
                seconds.

            Notes
            -----
            The enclosing verifier converts these failures into a sanitized
            finding;
            raw Git stderr is discarded and inherited GIT_ overrides are
            excluded.
            """
            return subprocess.check_output(
                command + list(arguments),
                env=environment,
                stderr=subprocess.DEVNULL,
                timeout=15,
            )

        revision = upstream['revision']
        observed = (
            read('rev-parse', '--verify', revision + '^{commit}').decode().strip()
        )
        if observed != revision:
            return 'upstream revision does not identify the declared commit'
        if upstream['tag'] is not None:
            tagged = (
                read(
                    'rev-parse',
                    '--verify',
                    'refs/tags/' + upstream['tag'] + '^{commit}',
                )
                .decode()
                .strip()
            )
            if tagged != revision:
                return 'upstream tag does not resolve to the declared commit'
        mode = (
            read('ls-tree', revision, '--', entry['upstreamPath']).decode().split()[0]
        )
        if mode not in ('100644', '100755'):
            return 'upstream source is not an ordinary Git blob'
        content = read('show', revision + ':' + entry['upstreamPath'])
        if hashlib.sha256(content).hexdigest() != entry['upstreamSha256']:
            return 'upstream SHA-256 mismatch at the immutable revision'
    except (OSError, ValueError, IndexError, UnicodeError, subprocess.SubprocessError):
        return 'local upstream object verification failed'
    return None


# !SECTION
