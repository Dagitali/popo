"""
:mod:`tests.unit.config.test_u_common_consumer_policy` module.

Protect standalone policy precedence and read-only failure boundaries.
"""

from collections.abc import Callable
from pathlib import Path
from unittest.mock import call, patch

import pytest

from popo.config import ConfigurationError
from popo.config._common import read_popo
from popo.config.selection import load_plan
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestConsumerConfiguration:
    """Keep standalone precedence deterministic and configuration read-only."""

    @pytest.mark.parametrize('content', ('[', 'checks = 1\nchecks = 2'))
    def test_invalid_standalone(
        self,
        write_file: FileWriter,
        tmp_path: Path,
        content: str,
    ) -> None:
        """
        Malformed standalone TOML cannot silently fall back to defaults.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        content : str
            Text written to the scenario input.
        """
        write_file('popo.toml', content)
        write_file('pyproject.toml', '[tool.popo]\nchecks=["check-docs"]')
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError, match='invalid TOML'):
            read_popo(tmp_path)
        assert snapshot_files(tmp_path) == before

    def test_standalone_precedence(
        self,
        write_file: FileWriter,
        tmp_path: Path,
    ) -> None:
        """
        A standalone policy does not parse or merge Python metadata.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        """
        standalone = write_file('popo.toml', 'checks=["check-docs"]')
        write_file('pyproject.toml', '[')
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            assert read_popo(tmp_path) == {'checks': ['check-docs']}
            assert load_plan(tmp_path).source == standalone
        assert read.call_args_list == [
            call(standalone, encoding='utf-8'),
            call(standalone, encoding='utf-8'),
        ]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('loader', (read_popo, load_plan), ids=('settings', 'plan'))
    @pytest.mark.parametrize('kind', ('directory', 'dangling'))
    def test_unreadable_standalone(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        loader: Callable[[Path], object],
        kind: str,
        symlink: Callable[[Path, Path], None],
    ) -> None:
        """
        Reject unreadable standalone inputs despite valid fallback metadata.

        Neither settings reads nor plan loading may inspect Python metadata
        after selecting the malformed standalone input.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            UTF-8 writer creating valid fallback Python metadata.
        loader : collections.abc.Callable[[pathlib.Path], object]
            Settings reader or aggregate-plan loader under test.
        kind : str
            Directory or dangling-symlink shape of the standalone policy.
        symlink : Callable[[Path, Path], None]
            Platform-aware fixture creating a symbolic link or skipping
            support.
        """
        write_file('pyproject.toml', '[tool.popo]\nchecks=["check-docs"]')
        path = tmp_path / 'popo.toml'
        if kind == 'directory':
            path.mkdir()
        else:
            symlink(path, tmp_path / 'absent')
        before = snapshot_files(tmp_path)
        with (
            patch.object(
                Path,
                'read_text',
                autospec=True,
                side_effect=Path.read_text,
            ) as read,
            pytest.raises(OSError),
        ):
            loader(tmp_path)
        read.assert_called_once_with(path, encoding='utf-8')
        assert snapshot_files(tmp_path) == before
        assert path.is_dir() if kind == 'directory' else path.is_symlink()


# !SECTION
