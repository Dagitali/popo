"""
:mod:`tests.unit.checks.test_u_docs_discovery` module.

Test local Markdown targets, heading anchors, and ignored build output.

Cover local target resolution, discovery and containment offline.

The Markdown suites collectively cover local link resolution without
accessing external sites.

Notes
-----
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

# SECTION: TESTS


class TestMarkdownDiscovery:
    """Prune ignored trees while preserving lexical source discovery."""

    @pytest.mark.parametrize('ignored', sorted(docs.IGNORED_PARTS))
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
        assert all(ignored not in path.parts for path in scanned)
        assert snapshot_files(tmp_path) == before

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
        symlink(root / 'file.md', target)
        symlink(root / 'directory.md', external)
        symlink(root / 'other-directory', external)
        symlink(root / 'missing.md', external / 'missing')
        before = snapshot_files(tmp_path)
        assert docs._markdown_paths(root) == sorted(
            (
                directory,
                child,
                root / 'file.md',
                root / 'directory.md',
                root / 'missing.md',
            ),
        )
        assert snapshot_files(tmp_path) == before


class TestMarkdownSourceSelection:
    """Separate discovery exclusions from explicit target validation."""

    def test_checks_github_but_ignores_generated_files(
        self,
        tmp_path: Path,
        write_file: FileWriter,
    ) -> None:
        """
        Verify checks github but ignores generated files.

        Verify discovery includes GitHub Markdown and excludes generated/vendor
        paths.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        """
        for directory in (
            '.github',
            'dist',
            '.venv',
            'docs/build',
            'node_modules',
            'frontend/node_modules/vendor',
        ):
            write_file(f'{directory}/README.md', '[Missing](missing.md)\n')
        path = tmp_path / '.github/README.md'
        assert validate(tmp_path) == [
            f'{path}:1: local target does not exist: missing.md',
        ]

    @pytest.mark.parametrize(
        'name',
        ['docs/building.md', 'docs/build-guide/README.md', 'node_modules-guide.md'],
    )
    def test_exclusions_match_path_components_not_substrings(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        name: str,
    ) -> None:
        """
        Keep maintained documentation whose name resembles build output.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        name : str
            Maintained Markdown path chosen to resemble an excluded directory
            name.
        """
        source = write_file(name, '[Missing](missing.md)\n')
        assert validate(tmp_path) == [
            f'{source}:1: local target does not exist: missing.md',
        ]

    def test_linked_targets_in_excluded_directories(
        self,
        tmp_path: Path,
        write_file: FileWriter,
    ) -> None:
        """
        Discovery exclusions do not disable validation of explicit links.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        """
        write_file('node_modules/demo/README.md', '# Package\n')
        source = write_file(
            'README.md',
            '[Package](node_modules/demo/README.md#missing)\n',
        )
        assert validate(tmp_path) == [
            f'{source}:1: anchor does not exist: node_modules/demo/README.md#missing',
        ]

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
