"""
:mod:`tests.unit.config.test_u_common_consumer_policy` module.

Unit tests for :mod:`popo.config._common`.

Notes
-----
Protect standalone policy precedence and read-only failure boundaries.
"""

import tomllib
from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.config import ConfigurationError
from popo.config._common import read_popo
from popo.config.selection import CheckPlan, load_plan
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


@pytest.mark.parametrize('loader', (read_popo, load_plan), ids=('settings', 'plan'))
class TestConsumerConfiguration:
    """Keep standalone precedence deterministic and configuration read-only."""

    @pytest.mark.parametrize('content', ('[', 'checks = 1\nchecks = 2'))
    def test_invalid_standalone(
        self,
        write_file: FileWriter,
        tmp_path: Path,
        content: str,
        loader: Callable[[Path], object],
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
        loader : collections.abc.Callable[[pathlib.Path], object]
            Settings reader or aggregate-plan loader under test.

        Notes
        -----
        Compare complete native TOML diagnostics on the current interpreter,
        including the chained parser cause. The selected standalone policy
        is read once as UTF-8; valid fallback metadata must remain unread.
        """
        standalone = write_file('popo.toml', content)
        write_file('pyproject.toml', '[tool.popo]\nchecks=["check-docs"]')
        before = snapshot_files(tmp_path)
        with pytest.raises(tomllib.TOMLDecodeError) as native:
            tomllib.loads(content)
        with (
            patch.object(
                Path,
                'read_text',
                autospec=True,
                side_effect=Path.read_text,
            ) as read,
            pytest.raises(ConfigurationError) as raised,
        ):
            loader(tmp_path)
        assert str(raised.value) == f'{standalone}: invalid TOML: {native.value}'
        assert isinstance(raised.value.__cause__, tomllib.TOMLDecodeError)
        assert str(raised.value.__cause__) == str(native.value)
        read.assert_called_once_with(standalone, encoding='utf-8')
        assert snapshot_files(tmp_path) == before

    def test_standalone_precedence(
        self,
        write_file: FileWriter,
        tmp_path: Path,
        loader: Callable[[Path], object],
    ) -> None:
        """
        A standalone policy does not parse or merge Python metadata.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        loader : collections.abc.Callable[[pathlib.Path], object]
            Settings reader or aggregate-plan loader under test.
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
            result = loader(tmp_path)
        expected = (
            {'checks': ['check-docs']}
            if loader is read_popo
            else CheckPlan(standalone, ('check-docs',), 'explicit checks')
        )
        assert result == expected
        read.assert_called_once_with(standalone, encoding='utf-8')
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'kind,error_type',
        (
            ('directory', OSError),
            ('dangling', FileNotFoundError),
            ('undecodable', UnicodeDecodeError),
        ),
    )
    def test_unreadable_standalone(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        loader: Callable[[Path], object],
        kind: str,
        error_type: type[OSError | UnicodeError],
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
            Directory, dangling symlink, or undecodable standalone policy.
        error_type : type[OSError | UnicodeError]
            Native failure that must propagate without reading fallback data.
        symlink : Callable[[Path, Path], None]
            Platform-aware fixture creating a symbolic link or skipping
            support.
        """
        write_file('pyproject.toml', '[tool.popo]\nchecks=["check-docs"]')
        path = tmp_path / 'popo.toml'
        if kind == 'directory':
            path.mkdir()
        elif kind == 'dangling':
            symlink(path, tmp_path / 'absent')
        else:
            path.write_bytes(b'\xffPRIVATE policy')
        before = snapshot_files(tmp_path)
        with (
            patch.object(
                Path,
                'read_text',
                autospec=True,
                side_effect=Path.read_text,
            ) as read,
            pytest.raises(error_type),
        ):
            loader(tmp_path)
        read.assert_called_once_with(path, encoding='utf-8')
        assert snapshot_files(tmp_path) == before
        if kind == 'directory':
            assert path.is_dir()
        elif kind == 'dangling':
            assert path.is_symlink()
            assert path.readlink() == tmp_path / 'absent'


# !SECTION
