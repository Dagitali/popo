"""
:mod:`tests.unit.checks.test_u_docs_discovery` module.

Unit tests for :mod:`popo.checks.docs`.

Notes
-----
Test local Markdown targets, heading anchors, and ignored build output.

Cover local target resolution, discovery and containment offline.

The Markdown suites collectively cover local link resolution without accessing
external sites.

Create local fixtures for headings, references, code fences, discovery
exclusions, and containment rules. Symlink scenarios skip when the platform
cannot create them; external destinations are not fetched.
"""

import os
from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.checks import docs
from popo.checks.docs import validate
from tests.support.files import FileWriter, snapshot_files

# SECTION: CONSTANTS


EXPECTED_IGNORED_DIRECTORIES = (
    '.git',
    '.mypy_cache',
    '.pytest_cache',
    '.ruff_cache',
    '.venv',
    '__pycache__',
    'build',
    'dist',
    'htmlcov',
    'node_modules',
)


# !SECTION


# SECTION: TESTS


class TestMarkdownDiscovery:
    """
    Prune ignored trees while preserving lexical source discovery.

    Notes
    -----
    Scan each eligible directory exactly once without imposing filesystem
    enumeration order. Preserve fixture bytes and every symlink's target text.
    """

    @pytest.mark.parametrize('ignored', EXPECTED_IGNORED_DIRECTORIES)
    def test_ignored_directories_are_not_scanned(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        ignored: str,
    ) -> None:
        """
        Skip ignored subtrees before scanning their contents.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Root containing ignored and similarly named eligible paths.
        write_file : FileWriter
            Writer creating isolated discovery inputs.
        ignored : str
            Exact ignored directory component at either nesting depth.
        """
        for prefix in ('', 'docs/'):
            write_file(f'{prefix}{ignored}/nested/README.md', '')
        expected = [
            write_file(f'docs/{ignored}-guide/README.md', ''),
            write_file(f'{ignored}.md', ''),
            write_file('.github/README.md', ''),
        ]
        before = snapshot_files(tmp_path)
        with patch.object(os, 'scandir', wraps=os.scandir) as scan:
            assert docs._markdown_paths(tmp_path) == sorted(expected)
        scanned = [
            Path(call.args[0]).relative_to(tmp_path) for call in scan.call_args_list
        ]
        assert sorted(scanned) == sorted(
            (
                Path('.'),
                Path('docs'),
                Path('docs') / f'{ignored}-guide',
                Path('.github'),
            ),
        )
        assert snapshot_files(tmp_path) == before

    def test_ignored_directory_contract(self) -> None:
        """
        Pin exclusions independently so policy edits cannot remove test cases.
        """
        assert docs.IGNORED_PARTS == set(EXPECTED_IGNORED_DIRECTORIES)

    def test_markdown_directories_and_symlinks_remain_selected(
        self,
        tmp_path: Path,
        symlink: Callable[[Path, Path], None],
    ) -> None:
        """
        Retain non-file glob matches without following symlink directories.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Root containing a consumer tree and external link targets.
        symlink : collections.abc.Callable
            Fixture creating links or skipping unsupported environments.
        """
        root = tmp_path / 'consumer'
        directory = root / 'folder.md'
        directory.mkdir(parents=True)
        child = directory / 'child.md'
        child.write_text('', encoding='utf-8')
        external = tmp_path / 'external'
        external.mkdir()
        target = external / 'README.md'
        target.write_text('', encoding='utf-8')
        links = {
            'file.md': target,
            'directory.md': external,
            'other-directory': external,
            'missing.md': external / 'missing',
        }
        for name, destination in links.items():
            symlink(root / name, destination)
        link_targets = {name: os.readlink(root / name) for name in links}
        before = snapshot_files(tmp_path)
        with patch.object(os, 'scandir', wraps=os.scandir) as scan:
            assert docs._markdown_paths(root) == sorted(
                (
                    directory,
                    child,
                    root / 'file.md',
                    root / 'directory.md',
                    root / 'missing.md',
                ),
            )
        assert sorted(
            Path(call.args[0]).resolve() for call in scan.call_args_list
        ) == sorted((root.resolve(), directory.resolve()))
        assert {name: os.readlink(root / name) for name in links} == link_targets
        assert snapshot_files(tmp_path) == before


class TestMarkdownSourceSelection:
    """Separate discovery exclusions from explicit target validation."""

    @pytest.mark.parametrize(
        'paths',
        (
            (
                '.github/README.md',
                'dist/README.md',
                '.venv/README.md',
                'docs/build/README.md',
                'node_modules/README.md',
                'frontend/node_modules/vendor/README.md',
            ),
            *(
                (name,)
                for name in (
                    'docs/building.md',
                    'docs/build-guide/README.md',
                    'node_modules-guide.md',
                )
            ),
        ),
    )
    def test_exclusions_preserve_maintained_sources(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        paths: tuple[str, ...],
    ) -> None:
        """
        Include GitHub Markdown while excluding generated/vendor directories.

        Keep maintained documentation whose name resembles build output;
        exclusions match path components rather than substrings. Only the
        selected source is read, even beside ignored Markdown with bad links.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        paths : tuple[str, ...]
            Maintained source first, optionally followed by generated/vendor
            paths, all containing the same broken link. Maintained names may
            resemble excluded directories; their diagnostic remains visible.
        """
        for name in paths:
            write_file(name, '[Missing](missing.md)\n')
        source = tmp_path / paths[0]
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            assert validate(tmp_path) == [
                f'{source}:1: local target does not exist: missing.md',
            ]
        read.assert_called_once_with(source, encoding='utf-8')
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'data,undecodable',
        (
            pytest.param(b'# External source\n', False, id='readable-source'),
            pytest.param(b'\xffPRIVATE', True, id='undecodable-source'),
        ),
    )
    def test_discovered_source_symlinks_keep_lexical_policy(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        symlink: Callable[[Path, Path], None],
        data: bytes,
        undecodable: bool,
    ) -> None:
        """
        Preserve source-symlink inspection separately from target confinement.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Fixture owner containing the consumer and its external source.
        write_file : FileWriter
            Writer creating the caller-owned external source file.
        symlink : collections.abc.Callable[[Path, Path], None]
            Platform-aware link creator for the lexical Markdown source.
        data : bytes
            Valid Markdown or invalid UTF-8 whose decoding error propagates.
        undecodable : bool
            Whether reading the selected source must raise UnicodeDecodeError.

        Notes
        -----
        The public validator confines resolved link destinations. Source
        discovery intentionally retains lexical matches and may read a source
        symlink outside the root; this is not a filesystem sandbox.
        """
        root = tmp_path / 'consumer'
        root.mkdir()
        target = write_file('outside/source.md', '')
        target.write_bytes(data)
        source = root / 'source.md'
        symlink(source, target)
        before = snapshot_files(tmp_path)
        with patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened:
            if undecodable:
                with pytest.raises(UnicodeDecodeError):
                    validate(root)
            else:
                assert validate(root) == []
        assert [call.args[0] for call in opened.call_args_list] == [source]
        assert source.is_symlink()
        assert source.resolve() == target
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('fragment,valid', (('missing', False), ('package', True)))
    def test_linked_targets_in_excluded_directories(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        fragment: str,
        valid: bool,
    ) -> None:
        """
        Discovery exclusions do not disable validation of explicit links.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        fragment : str
            Missing or existing heading in an explicitly linked ignored file.
        valid : bool
            Whether the requested fragment exists in the target document.
        """
        target = write_file('node_modules/demo/README.md', '# Package\n')
        source = write_file(
            'README.md',
            f'[Package](node_modules/demo/README.md#{fragment})\n',
        )
        before = snapshot_files(tmp_path)
        with patch.object(docs, '_anchors', wraps=docs._anchors) as anchors:
            assert validate(tmp_path) == (
                []
                if valid
                else [
                    f'{source}:1: anchor does not exist: '
                    f'node_modules/demo/README.md#{fragment}',
                ]
            )
        anchors.assert_called_once_with(target.resolve())
        assert snapshot_files(tmp_path) == before

    def test_missing_root(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Verify a missing repository root produces a discovery diagnostic.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        """
        root = tmp_path / 'missing'
        assert validate(root) == [f'repository root does not exist: {root}']
        assert not root.exists()


# !SECTION
