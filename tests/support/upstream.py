"""
:mod:`tests.support.upstream` module.

Shared test support for upstream scenarios.

Notes
-----
Provide disposable copied-file manifests for checker, CLI, and installation
tests.
"""

import hashlib
import json
from pathlib import Path

import pytest

# SECTION: FIXTURES


@pytest.fixture
def upstream_consumer(
    tmp_path: Path,
) -> Path:
    """
    Create an explicit development-provenance consumer without network access.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Disposable consumer directory.

    Returns
    -------
    pathlib.Path
        Consumer root containing one valid copied file and v2 manifest.
    """
    (tmp_path / 'copies').mkdir()
    (tmp_path / 'copies/tool.txt').write_bytes(b'original\n')
    digest = hashlib.sha256(b'original\n').hexdigest()
    manifest = {
        '$schema': 'https://raw.githubusercontent.com/Dagitali/engineering/main/schemas/upstream-manifest-v2.schema.json',
        'schemaVersion': 2,
        'upstream': {
            'repository': 'https://github.com/example/tools',
            'state': 'unreleased',
            'revision': None,
            'tag': None,
        },
        'files': [
            {
                'path': 'tool.txt',
                'upstreamPath': 'tool.txt',
                'upstreamSha256': digest,
                'sha256': digest,
            },
        ],
    }
    (tmp_path / 'copies/upstream.json').write_text(json.dumps(manifest))
    (tmp_path / 'popo.toml').write_text(
        'checks=["check-upstream-manifests"]\n'
        '[upstream]\nmanifests=["copies/upstream.json"]\n'
        'include=["copies/*.txt"]\nrequire-pinned=false\n',
    )
    return tmp_path


# !SECTION
