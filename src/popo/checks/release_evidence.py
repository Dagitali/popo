"""
:mod:`popo.checks.release_evidence` module.

Validate source-bound release facts without generating or updating evidence.
"""

import hashlib
import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

from ..config._common import read_literal_path
from ..config.release_contracts import ReleaseContractConfig
from ._apple_inputs import ContractViolation, checked, confined, discover, json_input

# SECTION: CONSTANTS


DIGEST = re.compile(r'[0-9a-f]{64}')
VERSION = re.compile(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)')


# !SECTION


# SECTION: FUNCTIONS


def fingerprint(
    config: ReleaseContractConfig,
    *,
    require_committed: bool = False,
) -> str:
    """
    Preserve the git-worktree-v1 source digest framing used by consumers.

    Hash sorted Git-selected tracked/untracked paths, a NUL, an eight-byte
    big-endian content length, and exact worktree bytes. Deleted tracked files
    use the literal bytes ``<deleted>``. This is not a committed-tree hash.

    Parameters
    ----------
    config : ReleaseContractConfig
        Configured source pathspecs and repository boundary.
    require_committed : bool, optional
        Reject selected staged, unstaged, or untracked changes before hashing.

    Returns
    -------
    str
        Lowercase SHA-256 digest with framing compatible with git-worktree-v1.

    Raises
    ------
    OSError, ValueError, UnicodeError, subprocess.SubprocessError
        Sources are unsafe, uncommitted when required, unavailable, excessive,
        or changed during hashing; Git cannot inspect the selected checkout.
    """
    sources = config.rules.get('sources')
    checked(sources, 'source fingerprint requires configured pathspecs')
    assert sources is not None
    if require_committed:
        checked(
            not git_output(config.root, 'status', '--porcelain', '-z', '--', *sources),
            'selected sources are uncommitted',
        )
    listing = git_output(
        config.root,
        'ls-files',
        '--cached',
        '--others',
        '--exclude-standard',
        '-z',
        '--',
        *sources,
    )
    names = sorted(set(filter(None, listing.decode('utf-8').split('\0'))))
    checked(names, 'source fingerprint selection is empty')
    digest = hashlib.sha256()
    for name in names:
        # Check the lexical path and every existing parent, even for deletions.

        read_literal_path(name, 'source fingerprint input')
        checked(':' not in name, 'drive paths are not permitted')
        path = config.root
        for component in name.split('/'):
            path /= component
            checked(not path.is_symlink(), 'symlinked sources are not permitted')
        if not path.exists():
            data = b'<deleted>'
            digest.update(name.encode() + b'\0' + len(data).to_bytes(8, 'big') + data)
            continue
        path = confined(config.root, name)
        before = path.stat()
        checked(before.st_size <= 512 * 1024 * 1024, 'source file exceeds limit')
        digest.update(name.encode() + b'\0' + before.st_size.to_bytes(8, 'big'))
        count = 0
        with path.open('rb') as stream:
            while block := stream.read(1024 * 1024):
                count += len(block)
                checked(count <= before.st_size, 'source changed during hashing')
                digest.update(block)
        after = path.stat()
        checked(
            count == before.st_size
            and before.st_mtime_ns == after.st_mtime_ns
            and before.st_ino == after.st_ino,
            'source changed during hashing',
        )
    return digest.hexdigest()


def git_output(
    root: Path,
    *arguments: str,
) -> bytes:
    """
    Run a bounded, non-refreshing Git inspection without filesystem monitors.

    Parameters
    ----------
    root : pathlib.Path
        Explicit repository checkout.
    *arguments : str
        Read-only Git operation and independently validated selectors.

    Returns
    -------
    bytes
        Captured standard output; raw Git errors are never returned to users.

    Raises
    ------
    OSError, subprocess.SubprocessError, ValueError
        Git fails, times out, or returns an excessive path listing.
    """
    environment = {
        key: value for key, value in os.environ.items() if not key.startswith('GIT_')
    }
    environment['GIT_OPTIONAL_LOCKS'] = '0'
    result = subprocess.run(
        [
            'git',
            '-C',
            str(root),
            '-c',
            'core.fsmonitor=false',
            '-c',
            'core.untrackedCache=false',
            *arguments,
        ],
        capture_output=True,
        timeout=60,
        env=environment,
        check=True,
    )
    checked(len(result.stdout) <= 32 * 1024 * 1024, 'Git listing exceeds limit')
    return result.stdout


def validate_record(
    record: Any,
    rules: dict[str, Any],
    *,
    version: str | None = None,
    build: int | None = None,
    source_digest: str | None = None,
    variant: str | None = None,
    require_ready: bool = False,
) -> None:
    """
    Validate historical schema-v1 or source-bound schema-v2/v3 evidence.

    Parameters
    ----------
    record : Any
        Parsed JSON record; shape and primitive types are checked explicitly.
    rules : dict[str, Any]
        Validated consumer identities, gates, variants, and rejection patterns.
    version : str or None, optional
        Explicit expected semantic version, never inferred from a tag.
    build : int or None, optional
        Explicit positive build identity to require.
    source_digest : str or None, optional
        Computed current source fingerprint to match for modern records.
    variant : str or None, optional
        Explicit storage/deployment variant to require.
    require_ready : bool, optional
        Require modern, ready evidence with no pending or failed gates.

    Raises
    ------
    ValueError, TypeError, KeyError
        A record, identity, gate, source binding, or timestamp is invalid.
    """
    checked(isinstance(record, dict), 'record must be an object')
    json.dumps(record, allow_nan=False)
    schema = record.get('schemaVersion')
    checked(type(schema) is int and schema in (1, 2, 3), 'unsupported record schema')
    modern = schema >= 2
    for key, expected in rules['identity'].items():
        checked(
            type(record.get(key)) is type(expected) and record[key] == expected,
            'release identity contract differs',
        )
    checked(
        isinstance(record.get('version'), str) and VERSION.fullmatch(record['version']),
        'invalid release version',
    )
    checked(
        type(record.get('build')) is int and record['build'] > 0,
        'invalid release build',
    )
    checked(version is None or record['version'] == version, 'release version differs')
    checked(build is None or record['build'] == build, 'release build differs')
    checked(record.get('status') in ('draft', 'ready'), 'invalid release status')
    mode = record.get('storageMode') if schema == 3 else rules['legacy-variant']
    checked(
        isinstance(mode, str) and mode in rules['variants'],
        'invalid record variant',
    )
    checked(variant is None or mode == variant, 'release variant differs')
    if modern:
        checked(
            isinstance(record.get('sourceDigest'), str)
            and DIGEST.fullmatch(record['sourceDigest']),
            'invalid source digest',
        )
        checked(
            source_digest is None or record['sourceDigest'] == source_digest,
            'release source fingerprint differs',
        )
    elif source_digest is not None or require_ready:
        raise ContractViolation('historical evidence lacks source binding')
    evidence = record.get('evidence')
    checked(
        isinstance(evidence, dict) and set(evidence) == set(rules['gates']),
        'missing or unknown evidence gates',
    )
    complete = True
    for item_name, item in evidence.items():
        checked(isinstance(item, dict), 'gate must be an object')
        status = item.get('status')
        checked(
            status in ('pending', 'failed', 'passed', 'not_applicable'),
            'invalid gate status',
        )
        checked(
            isinstance(item.get('notes'), str) and item['notes'].strip(),
            'gate notes are required',
        )
        if status == 'not_applicable':
            checked(
                schema == 3 and item_name in rules['variants'][mode],
                'gate cannot be waived for this variant',
            )
            checked(
                all(
                    item.get(key) is None
                    for key in ('artifact', 'build', 'sourceDigest', 'recordedAt')
                ),
                'waived gate claims passing artifacts',
            )
            continue
        if status != 'passed':
            complete = False
            continue
        checked(
            type(item.get('build')) is int and item['build'] == record['build'],
            'gate belongs to a different build',
        )
        if modern:
            checked(
                item.get('sourceDigest') == record['sourceDigest'],
                'gate belongs to a different source fingerprint',
            )
        artifact = item.get('artifact')
        checked(
            isinstance(artifact, str) and artifact.strip(),
            'passing gate requires an artifact reference',
        )
        checked(
            not any(
                re.search(pattern, artifact, re.IGNORECASE)
                for pattern in rules.get('artifact-reject', [])
            ),
            'artifact reference is a placeholder',
        )
        checked(isinstance(item.get('recordedAt'), str), 'gate timestamp is required')
        stamp = datetime.fromisoformat(item['recordedAt'].replace('Z', '+00:00'))
        checked(stamp.tzinfo is not None, 'gate timestamp must include timezone')
    if require_ready or record['status'] == 'ready':
        checked(
            record['status'] == 'ready' and complete,
            'distribution evidence is incomplete',
        )


def validate(
    config: ReleaseContractConfig,
    *,
    record: str | None = None,
    version: str | None = None,
    build: int | None = None,
    variant: str | None = None,
    match_source: bool = False,
    require_ready: bool = False,
) -> list[str]:
    """
    Inspect selected records and return redacted offline findings.

    Parameters
    ----------
    config : ReleaseContractConfig
        Validated consumer policy and input boundary.
    record : str or None, optional
        Exact root-relative JSON record, replacing configured record discovery.
    version : str or None, optional
        Explicit expected version.
    build : int or None, optional
        Explicit expected build.
    variant : str or None, optional
        Explicit expected variant.
    match_source : bool, optional
        Compute and require the configured current worktree fingerprint.
    require_ready : bool, optional
        Require one explicit source-bound, ready candidate and clean sources.

    Returns
    -------
    list[str]
        Trusted diagnostics without raw record contents or external paths.
    """
    try:
        checked(
            version is None or VERSION.fullmatch(version),
            'invalid expected version',
        )
        checked(
            build is None or type(build) is int and build > 0,
            'invalid expected build',
        )
        checked(
            variant is None or variant in config.rules['variants'],
            'unknown variant',
        )
        if require_ready:
            checked(
                record
                and version is not None
                and build is not None
                and variant is not None
                and match_source,
                'readiness needs explicit record, identity, variant, and source match',
            )
        digest = (
            fingerprint(config, require_committed=require_ready)
            if match_source
            else None
        )
        paths = (
            [confined(config.root, record)]
            if record
            else discover(
                config.root,
                config.rules.get('records', []),
            )
        )
        checked(paths, 'explicit record or configured records are required')
        for path in paths:
            validate_record(
                json_input(config.root, path.relative_to(config.root).as_posix()),
                config.rules,
                version=version,
                build=build,
                variant=variant,
                source_digest=digest,
                require_ready=require_ready,
            )
    except ContractViolation as error:
        return [f'release-evidence: {error}']
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        UnicodeError,
        RecursionError,
        subprocess.SubprocessError,
    ):
        return ['release-evidence: invalid or unreadable evidence/source input']
    return []


# !SECTION
