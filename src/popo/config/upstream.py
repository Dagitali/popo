"""
:mod:`popo.config.upstream` module.

Configure explicit upstream-manifest inputs and copied-file coverage.
"""

from dataclasses import dataclass
from pathlib import Path

from ._common import (
    ConfigurationError,
    read_literal_path,
    read_patterns,
    read_popo,
    read_strings,
    require_table,
)

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class UpstreamConfig:
    """
    Store consumer-owned offline manifest-validation policy.

    Attributes
    ----------
    root : pathlib.Path
        Resolved consumer root confining all inspected files.
    manifests : tuple[str, ...]
        Required literal root-relative manifest filenames.
    include : tuple[str, ...]
        Optional root-relative globs whose files require manifest coverage.
    require_pinned : bool
        Reject unreleased provenance unless explicitly disabled by the owner.
    """

    root: Path
    manifests: tuple[str, ...]
    include: tuple[str, ...]
    require_pinned: bool


# !SECTION


# SECTION: FUNCTIONS


def load_upstream_config(
    root: Path,
) -> UpstreamConfig:
    """
    Load strict upstream policy without inspecting copied files.

    Parameters
    ----------
    root : pathlib.Path
        Consumer containing standalone or embedded Popo policy.

    Returns
    -------
    UpstreamConfig
        Validated selections; pinning is required by default.

    Raises
    ------
    ConfigurationError
        Policy is missing, unknown, malformed, or has unsafe selections.
    OSError, UnicodeError
        Consumer configuration cannot be read or decoded.
    """
    root = root.resolve()
    settings = read_popo(root)
    if 'upstream' not in settings:
        raise ConfigurationError('upstream policy must be explicitly configured')
    table = require_table(settings['upstream'], name='upstream')
    if table.keys() - {'manifests', 'include', 'require-pinned'}:
        raise ConfigurationError('upstream policy contains unsupported settings')
    manifests = read_strings(table.get('manifests'), 'upstream.manifests')
    if not manifests or len(set(manifests)) != len(manifests):
        raise ConfigurationError('upstream.manifests must select distinct inputs')
    for name in manifests:
        read_literal_path(name, 'upstream.manifests')
        if ':' in name:
            raise ConfigurationError('upstream.manifests forbids drive paths')
    pinned = table.get('require-pinned', True)
    if not isinstance(pinned, bool):
        raise ConfigurationError('upstream.require-pinned must be boolean')
    include = read_patterns(
        table.get('include', []),
        'upstream.include',
        required=False,
    )
    for pattern in include:
        read_literal_path(pattern, 'upstream.include')
        if ':' in pattern:
            raise ConfigurationError('upstream.include forbids drive paths')
    return UpstreamConfig(root, manifests, include, pinned)


# !SECTION
