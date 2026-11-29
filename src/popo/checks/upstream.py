"""
:mod:`popo.checks.upstream` module.

Validate vendored-file provenance and reviewed customizations without network
I/O.
"""

import hashlib
import json
import stat
from collections.abc import Sequence
from datetime import UTC, date, datetime
from importlib.resources import files
from itertools import islice
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from popo.config.upstream import UpstreamConfig

from ._upstream_sources import verify_source

# SECTION: CONSTANTS


MAX_MANIFEST_BYTES = 2 * 1024 * 1024


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _confined_file(
    root: Path,
    path: Path,
) -> Path:
    """
    Require an ordinary file with no symlinked path components.

    Parameters
    ----------
    root : pathlib.Path
        Resolved repository boundary.
    path : pathlib.Path
        Lexically confined candidate file.

    Returns
    -------
    pathlib.Path
        Unchanged path after inspecting every component without following
        links.

    Raises
    ------
    OSError, ValueError
        A component is unavailable, symlinked, outside root, or not regular.
    """
    relative = path.relative_to(root)
    current = root
    for part in relative.parts:
        current /= part
        if current.is_symlink():
            raise ValueError('symlinked inputs are not permitted')
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError('input is not a regular file')
    return path


def _file_findings(
    config: UpstreamConfig,
    manifest: Path,
    document: dict[str, Any],
    today: date,
    claimed: set[str],
    sources: Sequence[str],
    verify_bytes: bool,
    show_diff: bool,
) -> list[str]:
    """
    Compare local bytes, customization reviews, coverage, and optional sources.

    Parameters
    ----------
    config : UpstreamConfig
        Consumer boundary and immutable-reference policy.
    manifest : pathlib.Path
        Validated manifest defining paths relative to its parent directory.
    document : dict[str, Any]
        Schema-valid manifest; raw file contents are never emitted.
    today : datetime.date
        Evaluation date for review deadlines.
    claimed : set[str]
        Root-relative file claims accumulated across manifests, updated in
        place.
    sources : Sequence[str]
        Explicit repository-URL-to-local-checkout mappings for Git
        verification.
    verify_bytes : bool
        Compare local bytes after validating safe file paths.
    show_diff : bool
        Include expected and observed public digests in mismatch findings.

    Returns
    -------
    list[str]
        Stable, root-relative diagnostics without file contents. Public
        checksums are included only for explicitly requested diff output.
    """
    failures = []
    label = manifest.relative_to(config.root).as_posix()
    upstream = document['upstream']
    if config.require_pinned and upstream['state'] == 'unreleased':
        failures.append(f'{label}: immutable upstream revision is required')
    for index, entry in enumerate(document['files']):
        target = manifest.parent / entry['path']
        name = target.relative_to(config.root).as_posix()
        # Case collisions are not portable across supported consumer platforms.
        identity = name.casefold()
        if identity in claimed or target == manifest:
            failures.append(
                f'{label}: files/{index}: duplicate or self-referential path',
            )
            continue
        claimed.add(identity)
        if entry['upstreamSha256'] != entry['sha256']:
            review = entry.get('customization')
            if review is None:
                failures.append(
                    f'{label}: files/{index}: local customization requires review',
                )
            else:
                reviewed = date.fromisoformat(review['reviewedOn'])
                deadline = date.fromisoformat(review['reviewBy'])
                if reviewed > today or deadline < reviewed or deadline < today:
                    failures.append(
                        f'{label}: files/{index}: '
                        'customization review is invalid or expired',
                    )
        elif 'customization' in entry:
            failures.append(
                f'{label}: files/{index}: customization must describe changed bytes',
            )
        try:
            path = _confined_file(config.root, target)
            if verify_bytes:
                with path.open('rb') as stream:
                    checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
                if checksum != entry['sha256']:
                    detail = (
                        f'; expected {entry['sha256']}; observed {checksum}'
                        if show_diff
                        else ''
                    )
                    failures.append(
                        f'{label}: files/{index}: local SHA-256 mismatch{detail}',
                    )
        except (OSError, ValueError):
            failures.append(
                f'{label}: files/{index}: local file is missing, unsafe, or unreadable',
            )
        if sources:
            error = verify_source(upstream, entry, sources)
            if error:
                failures.append(f'{label}: files/{index}: {error}')
    return failures


def _object(
    pairs: list[tuple[str, Any]],
) -> dict[str, Any]:
    """
    Reject duplicate JSON object keys rather than accepting the final value.

    Parameters
    ----------
    pairs : list[tuple[str, Any]]
        Decoder-provided object entries in source order.

    Returns
    -------
    dict[str, Any]
        Unambiguous object mapping.

    Raises
    ------
    ValueError
        An object contains duplicate keys.
    """
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON object key')
        result[key] = value
    return result


# !SECTION


# SECTION: FUNCTIONS


def validate(
    config: UpstreamConfig,
    *,
    today: date | None = None,
    sources: Sequence[str] = (),
    verify_bytes: bool = True,
    show_diff: bool = False,
) -> list[str]:
    """
    Validate configured manifests using a bundled, versioned JSON Schema.

    Parameters
    ----------
    config : UpstreamConfig
        Required manifests, optional coverage globs, and provenance policy.
    today : datetime.date or None, optional
        Fixed evaluation date for deterministic review tests; defaults to the
        current UTC date.
    sources : Sequence[str], optional
        Explicit ``REPOSITORY=PATH`` mappings enabling local Git-object checks.
        Without mappings, hashes are checked locally but provenance is not
        authenticated against an upstream repository. No files are fetched.
    verify_bytes : bool, optional
        Compare local SHA-256 values; false validates metadata and safe paths.
    show_diff : bool, optional
        Emit expected and observed digests for local checksum differences.
        File contents are never included.

    Returns
    -------
    list[str]
        Schema, path, checksum, review, provenance, and coverage findings.
        Missing inputs and malformed JSON are findings, never silent skips.
    """
    schema = json.loads(
        files('popo').joinpath('schemas/upstream-manifest-v2.schema.json').read_text(),
    )
    validator = Draft202012Validator(schema, format_checker=FormatChecker(['date']))
    failures = []
    claimed: set[str] = set()
    repositories: set[str] = set()
    for name in config.manifests:
        manifest = config.root / name
        try:
            path = _confined_file(config.root, manifest)
            if path.stat().st_size > MAX_MANIFEST_BYTES:
                raise ValueError('manifest exceeds size limit')
            with path.open('rb') as stream:
                content = stream.read(MAX_MANIFEST_BYTES + 1)
            if len(content) > MAX_MANIFEST_BYTES:
                raise ValueError('manifest exceeds size limit')
            document = json.loads(content.decode('utf-8'), object_pairs_hook=_object)
            errors = list(islice(validator.iter_errors(document), 20))
            if errors:
                failures.append(
                    f'{name}: invalid upstream manifest v2 schema '
                    '(or unsupported version)',
                )
                continue
            repositories.add(document['upstream']['repository'])
            failures.extend(
                _file_findings(
                    config,
                    manifest,
                    document,
                    today or datetime.now(UTC).date(),
                    claimed,
                    sources,
                    verify_bytes,
                    show_diff,
                ),
            )
        except (OSError, UnicodeError, ValueError, RecursionError):
            failures.append(
                f'{name}: manifest is missing, unsafe, oversized, or invalid JSON',
            )
    for source in sources:
        repository, separator, checkout = source.partition('=')
        if not separator or not checkout or repository not in repositories:
            failures.append(
                'upstream sources: mapping must select a declared repository '
                'and local path',
            )
    for pattern in config.include:
        try:
            candidates = sorted(config.root.glob(pattern))
            if not any(not path.is_dir() or path.is_symlink() for path in candidates):
                failures.append(
                    f'upstream.include: pattern matched no inputs: {pattern}',
                )
            for candidate in candidates:
                if candidate.is_dir() and not candidate.is_symlink():
                    continue
                name = candidate.relative_to(config.root).as_posix()
                if name.casefold() not in claimed:
                    failures.append(
                        f'{name}: copied file is not covered by an upstream manifest',
                    )
        except (OSError, ValueError):
            failures.append('upstream.include: unable to inspect selected inputs')
    return failures


# !SECTION
