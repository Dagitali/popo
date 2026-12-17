"""
:mod:`tests.unit.checks.test_u_file_manifest` module.

Unit tests for :mod:`popo.checks.file_manifest`.

Notes
-----
File contracts reject drift, path escapes and coordinated reference changes.
"""

import hashlib
import json
from pathlib import Path

import pytest

from popo.checks.file_manifest import verify

# SECTION: PROTECTED FUNCTIONS


def _project(
    root: Path,
) -> Path:
    """
    Create a temporary consumer with an explicit reviewed policy.

    Parameters
    ----------
    root : pathlib.Path
        Temporary consumer directory initialized by the helper.

    Returns
    -------
    pathlib.Path
        Temporary consumer containing the policy and files under test.
    """
    root.mkdir()
    (root / 'file').write_text('reviewed\n')
    (root / 'manifest.json').write_text(
        json.dumps(
            {
                'version': 1,
                'files': {
                    'file': hashlib.sha256((root / 'file').read_bytes()).hexdigest(),
                },
            },
        ),
    )
    return root


# !SECTION


# SECTION: TESTS


class TestFileManifest:
    """Exercise observable contracts and rejection boundaries."""

    def test_links_and_duplicate_keys_fail(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Reject symlinked inputs and ambiguous JSON manifest keys.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated directory supplied by pytest for this scenario.
        """
        root = _project(tmp_path / 'a')
        (root / 'file').unlink()
        (root / 'file').symlink_to(tmp_path / 'elsewhere')
        with pytest.raises(ValueError, match='Symlink'):
            verify(root, manifest='manifest.json')
        (root / 'manifest.json').write_text('{"version":1,"version":1,"files":{}}')
        with pytest.raises(ValueError, match='Duplicate'):
            verify(root, manifest='manifest.json')

    def test_read_only_and_independent_reference(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Detect file and reference-manifest drift without accepting new hashes.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated directory supplied by pytest for this scenario.
        """
        a = _project(tmp_path / 'a')
        b = _project(tmp_path / 'b')
        before = (a / 'manifest.json').read_bytes()
        assert verify(a, manifest='manifest.json', references=(b,)) == []
        (b / 'file').write_text('altered')
        assert verify(a, manifest='manifest.json', references=(b,))
        data = json.loads((b / 'manifest.json').read_text())
        data['files']['file'] = hashlib.sha256((b / 'file').read_bytes()).hexdigest()
        (b / 'manifest.json').write_text(json.dumps(data))
        assert verify(b, manifest='manifest.json') == []
        assert verify(a, manifest='manifest.json', references=(b,))
        assert (a / 'manifest.json').read_bytes() == before

    @pytest.mark.parametrize(
        'name',
        ['../outside', '/tmp/x', 'a/../file', 'a\\b', './file'],
    )
    def test_unsafe_paths_fail(
        self,
        tmp_path: Path,
        name: str,
    ) -> None:
        """
        Reject paths outside the canonical relative-path contract.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated directory supplied by pytest for this scenario.
        name : str
            Unsafe path inserted into the reviewed file manifest.
        """
        root = _project(tmp_path / 'a')
        manifest = root / 'manifest.json'
        data = json.loads(manifest.read_text())
        data['files'] = {name: 'a' * 64}
        manifest.write_text(json.dumps(data))
        with pytest.raises(ValueError):
            verify(root, manifest='manifest.json')


# !SECTION
