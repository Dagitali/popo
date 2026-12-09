"""
:mod:`tests.unit.checks.test_u_docs_containment` module.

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


DESTINATION_FORMS = (
    pytest.param('[Outside]({target})', id='link'),
    pytest.param('![Outside]({target})', id='image'),
    pytest.param('[outside]: {target}', id='reference'),
)


# !SECTION


# SECTION: TESTS


class TestMarkdownContainment:
    """Confine resolved targets while preserving consumer and linked bytes."""

    @pytest.mark.parametrize(
        'target',
        (
            '../outside.md',
            '%2e%2e/outside.md',
            '../absent.md',
            '..%2Foutside.md',
            '%2e%2e%2Foutside.md',
            '%2E%2E/outside.md',
        ),
    )
    @pytest.mark.parametrize('syntax', DESTINATION_FORMS)
    @pytest.mark.parametrize('fragment', ('', '#outside'))
    def test_rejects_repository_escapes(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        target: str,
        syntax: str,
        fragment: str,
    ) -> None:
        """
        Reject traversal without requiring target files or reading anchors.

        Open the selected source exactly once, including encoded parent paths
        and separators; never parse anchors while rejecting an escape.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        target : str
            Literal or percent-encoded parent traversal destination, including
            independently encoded dots and slash separators.
        syntax : str
            Link, image, or reference-definition template with one destination.
        fragment : str
            Optional heading fragment that must not cause an external read.
        """
        write_file('outside.md', '# Outside\n')
        target += fragment
        link = syntax.format(target=target)
        source = write_file('repo/README.md', link)
        before = snapshot_files(tmp_path)
        with (
            patch.object(
                docs,
                '_anchors',
                side_effect=AssertionError('must not inspect anchors'),
            ) as anchors,
            patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened,
        ):
            assert validate(tmp_path / 'repo') == [
                f'{source}:1: link escapes repository: {target}',
            ]
        anchors.assert_not_called()
        assert [call.args[0] for call in opened.call_args_list] == [source]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'target,link_path,directory',
        (
            ('external#secret', 'external', False),
            ('directory/', 'directory', True),
            ('docs/#secret', 'docs/README.md', False),
        ),
    )
    @pytest.mark.parametrize('syntax', DESTINATION_FORMS)
    @pytest.mark.parametrize(
        'data',
        (b'# Secret\n', b'\xffPRIVATE', pytest.param(None, id='dangling-target')),
    )
    def test_rejects_symlinked_targets_outside_root(
        self,
        write_file: FileWriter,
        target: str,
        symlink: Callable[[Path, Path], None],
        syntax: str,
        link_path: str,
        directory: bool,
        data: bytes | None,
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
        syntax : str
            Link, image, or unused reference-definition destination template.
        link_path : str
            Only the root-relative link needed by the selected destination.
        directory : bool
            Link to the external parent directory rather than its file.
        data : bytes or None
            Valid Markdown or invalid UTF-8 that must remain unread, or None
            to remove the target and its parent after creating the link.

        Notes
        -----
        Select only the intended source document so a symlinked README is
        inspected as a destination. Only the selected source may be opened,
        exactly once. Lexical source discovery has a separate
        contract and is not a resolved-target filesystem sandbox.
        Dangling targets still fail containment before missing-file checks;
        native link target text must remain unchanged in every case.
        """
        outside = write_file('outside/private.md', '')
        if data is not None:
            outside.write_bytes(data)
        source = write_file('repo/README.md', syntax.format(target=target) + '\n')
        root = source.parent
        link = root / link_path
        link.parent.mkdir(parents=True, exist_ok=True)
        linked_target = outside.parent if directory else outside
        symlink(link, linked_target)
        link_target = os.readlink(link)
        if data is None:
            outside.unlink()
            outside.parent.rmdir()
        before = snapshot_files(root.parent)
        with (
            patch.object(docs, '_markdown_paths', return_value=[source]) as sources,
            patch.object(docs, '_anchors') as anchors,
            patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened,
        ):
            assert validate(root) == [
                f'{source}:1: link escapes repository: {target}',
            ]
        sources.assert_called_once_with(root)
        anchors.assert_not_called()
        assert [call.args[0] for call in opened.call_args_list] == [source]
        assert link.is_symlink()
        assert os.readlink(link) == link_target
        assert link.resolve() == linked_target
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
