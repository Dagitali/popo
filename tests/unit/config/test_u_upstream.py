"""
:mod:`tests.unit.config.test_u_upstream` module.

Unit tests for :mod:`popo.config.upstream`.

Notes
-----
Verify explicit upstream policy loading independently of copied-file inputs.
"""

from pathlib import Path

import pytest

from popo.config import ConfigurationError
from popo.config.upstream import UpstreamConfig, load_upstream_config
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: TESTS


@pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
class TestUpstreamConfiguration:
    """
    Load strict standalone and embedded policies without inspecting copies.
    """

    @pytest.mark.parametrize(
        'settings,message',
        (
            pytest.param(
                '',
                'upstream policy must be explicitly configured',
                id='missing',
            ),
            pytest.param(
                '[tool.popo.upstream]\nextra=true',
                'upstream policy contains unsupported settings',
                id='unknown',
            ),
            pytest.param(
                '[tool.popo.upstream]\nmanifests=[]',
                'upstream.manifests must select distinct inputs',
                id='empty',
            ),
            pytest.param(
                '[tool.popo.upstream]\nmanifests=["a", "a"]',
                'upstream.manifests contains duplicates',
                id='duplicate',
            ),
            pytest.param(
                '[tool.popo.upstream]\nmanifests=["../a"]',
                'upstream.manifests: requires a confined literal path',
                id='escape',
            ),
            pytest.param(
                '[tool.popo.upstream]\nmanifests=["C:/manifest.json"]',
                'upstream.manifests forbids drive paths',
                id='manifest-drive',
            ),
            pytest.param(
                '[tool.popo.upstream]\nmanifests=["a"]\ninclude=["C:/*.txt"]',
                'upstream.include forbids drive paths',
                id='include-drive',
            ),
            pytest.param(
                '[tool.popo.upstream]\nmanifests=["a"]\nrequire-pinned="false"',
                'upstream.require-pinned must be boolean',
                id='boolean',
            ),
        ),
    )
    def test_invalid_configuration(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        settings: str,
        message: str,
    ) -> None:
        """
        Fail closed for invalid opt-in configuration.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable consumer whose policy alone is replaced.
        write_file : FileWriter
            UTF-8 writer creating the selected configuration file.
        filename : str
            Standalone or embedded policy source.
        settings : str
            Malformed policy selection, without copied-file fixtures.
        message : str
            Exact owned configuration diagnostic.
        """
        PolicyWriter(write_file, filename)(settings)
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_upstream_config(tmp_path)
        assert str(raised.value) == message
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('pinned', (None, True, False))
    def test_complete_policy_preserves_pinning_defaults(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        pinned: bool | None,
    ) -> None:
        """
        Load ordered selections without requiring manifests to exist.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer containing only its policy, without copied files.
        write_file : FileWriter
            UTF-8 writer creating the selected configuration file.
        filename : str
            Standalone or embedded policy source.
        pinned : bool or None
            Explicit pinning choice, or None to retain required pinning.
        """
        settings = (
            '[tool.popo.upstream]\n'
            'manifests=["second.json", "copies/first.json"]\n'
            'include=["copies/*.txt", "other/**/*.py"]\n'
        )
        if pinned is not None:
            settings += f'require-pinned={str(pinned).lower()}\n'
        PolicyWriter(write_file, filename)(settings)
        before = snapshot_files(tmp_path)
        assert load_upstream_config(tmp_path) == UpstreamConfig(
            root=tmp_path.resolve(),
            manifests=('second.json', 'copies/first.json'),
            include=('copies/*.txt', 'other/**/*.py'),
            require_pinned=True if pinned is None else pinned,
        )
        assert snapshot_files(tmp_path) == before


# !SECTION
