"""
:mod:`tests.unit.checks.test_u_docs_containment` module.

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

from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.checks import docs
from popo.checks.docs import validate
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestMarkdownContainment:
    """Confine resolved targets while preserving consumer and linked bytes."""

    @pytest.mark.parametrize(
        'target',
        ['../outside.md', '%2e%2e/outside.md', '../absent.md'],
    )
    @pytest.mark.parametrize(
        'reference',
        [False, True],
    )
    @pytest.mark.parametrize('fragment', ('', '#outside'))
    def test_rejects_repository_escapes(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        target: str,
        reference: bool,
        fragment: str,
    ) -> None:
        """
        Reject traversal before checking existence or reading target anchors.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        target : str
            Literal or percent-encoded parent traversal destination.
        reference : bool
            Whether to use a reference definition instead of an inline link.
        fragment : str
            Optional heading fragment that must not cause an external read.
        """
        write_file('outside.md', '# Outside\n')
        target += fragment
        link = f'[outside]: {target}' if reference else f'[Outside]({target})'
        source = write_file('repo/README.md', link)
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'open',
            autospec=True,
            side_effect=Path.open,
        ) as opened:
            assert validate(tmp_path / 'repo') == [
                f'{source}:1: link escapes repository: {target}',
            ]
        assert {call.args[0].resolve() for call in opened.call_args_list} == {
            source.resolve(),
        }
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'target',
        ['external#secret', 'directory/', 'docs/#secret'],
    )
    @pytest.mark.parametrize('reference', (False, True))
    def test_rejects_symlinked_targets_outside_root(
        self,
        write_file: FileWriter,
        target: str,
        symlink: Callable[[Path, Path], None],
        reference: bool,
    ) -> None:
        """
        Resolve links and directory README targets before anchor inspection.

        Parameters
        ----------
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        symlink : collections.abc.Callable
            Platform-aware creator for temporary symbolic links.
        target : str
            Symlinked file, directory, or directory-README destination.
        reference : bool
            Use an unused reference definition instead of an inline link.
        """
        outside = write_file('outside/private.md', '# Secret\n')
        content = f'[outside]: {target}' if reference else f'[Outside]({target})'
        source = write_file('repo/README.md', content + '\n')
        root = source.parent
        (root / 'docs').mkdir()
        symlink(root / 'external', outside)
        symlink(root / 'directory', outside.parent)
        symlink(root / 'docs/README.md', outside)
        before = snapshot_files(root.parent)
        with patch.object(docs, '_anchors') as anchors:
            assert validate(root) == [
                f'{source}:1: link escapes repository: {target}',
            ]
            anchors.assert_not_called()
        assert snapshot_files(root.parent) == before

    def test_relative_root_allows_parent_links_within_repository(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Reject escapes rather than every use of a parent-directory component.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        monkeypatch : pytest.MonkeyPatch
            Restore environment, attributes, and working directory.
        """
        write_file('repo/README.md', '# Home\n')
        write_file('repo/docs/guide.md', '[Home](../README.md#home)\n')
        before = snapshot_files(tmp_path)
        monkeypatch.chdir(tmp_path)
        assert validate(Path('repo')) == []
        assert snapshot_files(tmp_path) == before


# !SECTION
