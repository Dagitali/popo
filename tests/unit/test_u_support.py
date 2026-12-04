"""
:mod:`tests.unit.test_u_support` module.

Cover automation discovery, release versions and source-import fallback.
"""

import runpy
from collections.abc import Callable
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from popo.support import automation_paths, normalize_release
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestAutomationDiscovery:
    """
    Verify safe defaults when optional repository data is absent.

    Notes
    -----
    Exercise automation discovery and absent directories without reading
    matching YAML contents or following directory symlinks.
    """

    def test_automation_discovery_preserves_sorted_glob_matches(
        self,
        tmp_path: Path,
        write_file: FileWriter,
    ) -> None:
        """
        Sort both YAML suffixes recursively without filtering directories.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            Callable for writing test files.
        """
        for filename in (
            'z.yml',
            'a.yaml',
            'nested/c.yml',
            '.github/hidden.yaml',
            'build/generated.yml',
            'nested/ignored.yml.txt',
            'ignored.txt',
        ):
            write_file(filename, 'fixture')
        (tmp_path / 'folder.yaml').mkdir()
        before = snapshot_files(tmp_path)
        with patch.object(Path, 'walk', autospec=True, side_effect=Path.walk) as walk:
            assert automation_paths(tmp_path) == [
                tmp_path / name
                for name in (
                    '.github/hidden.yaml',
                    'a.yaml',
                    'build/generated.yml',
                    'folder.yaml',
                    'nested/c.yml',
                    'z.yml',
                )
            ]
        walk.assert_called_once_with(tmp_path)
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('suffix', ('.yml', '.yaml', '.YML', '.YAML'))
    def test_automation_discovery_preserves_symlink_and_case_matching(
        self,
        tmp_path: Path,
        symlink: Callable[[Path, Path], None],
        suffix: str,
    ) -> None:
        """
        Keep native glob case rules without descending directory symlinks.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated parent of discovery root and external targets.
        symlink : collections.abc.Callable
            Link creator that skips environments without symlink support.
        suffix : str
            YAML suffix tested under the current platform's glob rules.
        """
        root = tmp_path / 'consumer'
        root.mkdir()
        external = tmp_path / 'external'
        external.mkdir()
        target = external / 'workflow.yml'
        target.write_text('', encoding='utf-8')
        symlink(root / f'file{suffix}', target)
        symlink(root / f'directory{suffix}', external)
        symlink(root / f'missing{suffix}', external / 'absent')
        before = snapshot_files(tmp_path)
        matches = suffix.islower() or Path('a') == Path('A')
        expected = (
            [root / f'{name}{suffix}' for name in ('directory', 'file', 'missing')]
            if matches
            else []
        )
        with patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened:
            assert automation_paths(root) == expected
        opened.assert_not_called()
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('kind', ('absent', 'file', 'empty-directory'))
    def test_empty_automation_discovery(
        self,
        tmp_path: Path,
        kind: str,
    ) -> None:
        """
        Verify shared discovery returns no paths without a populated directory.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        kind : str
            Absent path, ordinary file or existing empty directory.
        """
        path = tmp_path / 'automation'
        if kind == 'file':
            path.write_text('fixture', encoding='utf-8')
        elif kind == 'empty-directory':
            path.mkdir()
        before = snapshot_files(tmp_path)
        with patch.object(Path, 'walk', autospec=True, side_effect=Path.walk) as walk:
            assert automation_paths(path) == []
        if kind == 'empty-directory':
            walk.assert_called_once_with(path)
        else:
            walk.assert_not_called()
        assert snapshot_files(tmp_path) == before
        assert path.exists() == (kind != 'absent')


@pytest.mark.parametrize('prefix', ('', 'v'), ids=('plain', 'v-prefixed'))
class TestReleaseNormalization:
    """Require canonical ASCII releases with only an optional lowercase v."""

    @pytest.mark.parametrize('version', ['0.0.0', '1.2.3', '10.20.30'])
    def test_normalize_release_ascii_components(
        self,
        version: str,
        prefix: str,
    ) -> None:
        """
        Preserve ASCII version components and remove only the v prefix.

        Parameters
        ----------
        version : str
            Version value supplied to the parser or policy comparison.
        prefix : str
            Prefix inserted into the source or configuration input.
        """
        assert normalize_release(prefix + version) == version

    @pytest.mark.parametrize('digit', ['١', '１'])
    @pytest.mark.parametrize('component', [0, 1, 2])
    def test_normalize_release_rejects_non_ascii_digits(
        self,
        digit: str,
        component: int,
        prefix: str,
    ) -> None:
        """
        Reject Unicode digits even after a valid ASCII leading digit.

        Parameters
        ----------
        digit : str
            Digit spelling supplied to release-version parsing.
        component : int
            Numeric version component selected for mutation.
        prefix : str
            Prefix inserted into the source or configuration input.
        """
        parts = ['1', '2', '3']
        parts[component] += digit
        with pytest.raises(ValueError, match='release version must use'):
            normalize_release(prefix + '.'.join(parts))

    @pytest.mark.parametrize(
        'version',
        (
            '',
            '1',
            '1.2',
            '1.2.3.4',
            '01.2.3',
            '1.02.3',
            '1.2.03',
            '1.2.3-rc.1',
            '1.2.3+build',
            ' 1.2.3',
            '1.2.3 ',
            'V1.2.3',
        ),
    )
    def test_normalize_release_rejects_noncanonical_versions(
        self,
        prefix: str,
        version: str,
    ) -> None:
        """
        Reject partial versions, zero padding, suffixes and extra syntax.

        Parameters
        ----------
        prefix : str
            Prefix inserted into the source or configuration input.
        version : str
            Version value supplied to the parser or policy comparison.
        """
        with pytest.raises(ValueError, match='^release version must use '):
            normalize_release(prefix + version)


class TestSourceVersion:
    """
    Verify safe defaults when optional installation data is absent.

    Notes
    -----
    Version lookup is patched for source execution and restored after each
    scenario; no package installation is required.
    """

    @pytest.mark.parametrize(
        'declared,expected',
        (
            pytest.param(None, '0.1.0', id='uninstalled-fallback'),
            pytest.param('1.2.3', '1.2.3', id='installed-stable'),
            pytest.param('1.2.3rc1', '1.2.3rc1', id='installed-prerelease'),
            pytest.param('1.2.3.dev7+local', '1.2.3.dev7+local', id='installed-local'),
        ),
    )
    def test_distribution_version(
        self,
        repository_root: Path,
        monkeypatch: pytest.MonkeyPatch,
        declared: str | None,
        expected: str,
    ) -> None:
        """
        Preserve installed metadata and the explicit source-import fallback.

        Parameters
        ----------
        repository_root : pathlib.Path
            Checkout containing canonical project files.
        monkeypatch : pytest.MonkeyPatch
            Restore environment, attributes, and working directory.
        declared : str or None
            Synthetic installed version, or None for absent metadata.
        expected : str
            Complete exported version, including prerelease/local suffixes.

        Notes
        -----
        Verify absent distribution metadata uses the source-import fallback.
        That fallback supports imports; it is not release or tag evidence.
        """
        version = Mock(
            return_value=declared,
            side_effect=PackageNotFoundError('popo') if declared is None else None,
        )
        monkeypatch.setattr('importlib.metadata.version', version)
        namespace = runpy.run_path(str(repository_root / 'src/popo/__init__.py'))
        assert namespace['__version__'] == expected
        assert namespace['__all__'] == ['__version__']
        version.assert_called_once_with('popo')

    @pytest.mark.parametrize('error_type', (PermissionError, RuntimeError))
    def test_metadata_errors_propagate(
        self,
        repository_root: Path,
        monkeypatch: pytest.MonkeyPatch,
        error_type: type[Exception],
    ) -> None:
        """
        Propagate unexpected lookup errors instead of inventing a version.

        Parameters
        ----------
        repository_root : Path
            Checkout containing the public package initializer.
        monkeypatch : pytest.MonkeyPatch
            Restore the original installed-metadata lookup after the case.
        error_type : type[Exception]
            Read or lookup failure unrelated to absent distribution metadata.
        """
        error = error_type('metadata lookup failed')
        version = Mock(side_effect=error)
        monkeypatch.setattr('importlib.metadata.version', version)
        with pytest.raises(error_type, check=lambda raised: raised is error):
            runpy.run_path(str(repository_root / 'src/popo/__init__.py'))
        version.assert_called_once_with('popo')


# !SECTION
