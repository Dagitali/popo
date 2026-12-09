"""
:mod:`tests.unit.test_u_inventory` module.

Unit tests for :mod:`popo.inventory`.

Notes
-----
Validate committed source identity, checksums, containment and failure
behavior.
"""

import hashlib
import os
import subprocess
from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import pytest

from popo import inventory
from tests.support.files import snapshot_files
from tests.support.inventory import git, repository
from tests.support.release_contracts import git as release_git

# SECTION: CONSTANTS


GIT_FAILURE_FACTORIES = (
    pytest.param(lambda: OSError('private diagnostic'), id='launch'),
    pytest.param(lambda: subprocess.TimeoutExpired('git', 120), id='timeout'),
)


# !SECTION


# SECTION: TESTS


class TestInventoryFixtures:
    """Confine synthetic Git setup despite inherited repository overrides."""

    @pytest.mark.parametrize(
        'stdout,expected_text',
        (
            ('fixture😀\n'.encode(), 'fixture😀'),
            (b'first\r\nlast\r\n', 'first\nlast'),
            (b'first\rlast\r', 'first\nlast'),
        ),
        ids=('utf8-lf', 'crlf', 'cr'),
    )
    @pytest.mark.parametrize(
        'run_git,user_name,text_output',
        (
            (git, 'Synthetic Fixture', True),
            (release_git, 'Fixture', False),
        ),
        ids=('inventory-text', 'release-bytes'),
    )
    @pytest.mark.parametrize(
        'key',
        (
            'GIT_DIR',
            'GIT_WORK_TREE',
            'GIT_INDEX_FILE',
            'GIT_OBJECT_DIRECTORY',
            'GIT_CONFIG_COUNT',
            'GIT_SSH_COMMAND',
            'GIT_CONFIG_GLOBAL',
            'GIT_CONFIG_NOSYSTEM',
            'GIT_TERMINAL_PROMPT',
        ),
    )
    def test_git_environment_is_isolated(
        self,
        tmp_path: Path,
        key: str,
        run_git: Callable[[Path, str, str], str | bytes],
        user_name: str,
        text_output: bool,
        stdout: bytes,
        expected_text: str,
    ) -> None:
        """
        Remove inherited Git controls while preserving ordinary settings.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Explicit fixture root; no real process is launched in this test.
        key : str
            Inherited repository, configuration or transport override.
        run_git : collections.abc.Callable
            Inventory or release helper retaining its existing output type.
        user_name : str
            Synthetic author retained by the selected fixture helper.
        text_output : bool
            Whether stdout is stripped UTF-8 text instead of exact bytes.
        stdout : bytes
            Independent UTF-8 output with LF, CRLF or CR line endings.
        expected_text : str
            Literal text expectation after universal-newline normalization.
        """
        environment = {'PATH': 'fixture-path', 'POPO_TEST_MARKER': 'kept'}
        with (
            patch.dict(os.environ, environment | {key: 'PRIVATE'}, clear=True),
            patch(
                'tests.support.git.subprocess.check_output',
                autospec=True,
                return_value=stdout,
            ) as run,
        ):
            assert run_git(tmp_path, 'status', '--porcelain') == (
                expected_text if text_output else stdout
            )
        run.assert_called_once_with(
            [
                'git',
                '-C',
                str(tmp_path),
                '-c',
                'core.hooksPath=/dev/null',
                '-c',
                'commit.gpgsign=false',
                '-c',
                f'user.name={user_name}',
                '-c',
                'user.email=fixture@example.invalid',
                'status',
                '--porcelain',
            ],
            stderr=subprocess.DEVNULL,
            timeout=30,
            env=environment
            | {
                'GIT_CONFIG_NOSYSTEM': '1',
                'GIT_CONFIG_GLOBAL': os.devnull,
                'GIT_TERMINAL_PROMPT': '0',
            },
        )


class TestSourceInventory:
    """
    Cover source inventory.

    Exercise inventory semantics using isolated Git objects and CLI output.
    """

    def test_empty_commit_is_not_an_inventory(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Fail clearly for commits without inventoried file entries.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable root for synthetic Git objects and checkout edits.
        """
        git(tmp_path, 'init', '--template=')
        git(tmp_path, 'commit', '--allow-empty', '-m', 'Empty fixture')
        with pytest.raises(ValueError, match='no source files'):
            inventory.collect(tmp_path, 'HEAD')

    @pytest.mark.parametrize('error_factory', GIT_FAILURE_FACTORIES)
    def test_git_errors(
        self,
        tmp_path: Path,
        error_factory: Callable[[], Exception],
    ) -> None:
        """
        Hide private diagnostics while retaining command identity.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable root for synthetic Git objects and checkout edits.
        error_factory : collections.abc.Callable[[], Exception]
            Fresh launch or timeout error with private diagnostic text;
            exception traceback state is not shared between invocations.
        """
        with (
            patch(
                'popo.inventory.subprocess.run',
                autospec=True,
                side_effect=error_factory(),
            ),
            pytest.raises(ValueError, match='^could not run local Git rev-parse$'),
        ):
            inventory.collect(tmp_path, 'HEAD')

    def test_gitlinks_are_rejected(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Do not represent a submodule commit as fully inventoried source.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable root for synthetic Git objects and checkout edits.
        """
        commit = repository(tmp_path)
        git(
            tmp_path,
            'update-index',
            '--add',
            '--cacheinfo',
            '160000',
            commit,
            'dependency',
        )
        git(tmp_path, 'commit', '-m', 'Synthetic gitlink')
        with pytest.raises(ValueError, match='submodules'):
            inventory.collect(tmp_path, 'HEAD')

    @pytest.mark.parametrize(
        'blob,message',
        [
            pytest.param(
                blob,
                'malformed Git blob response',
                id=case,
            )
            for case, blob in (
                ('object-id', b'wrong blob 1\nx\n'),
                ('object-type', b'id tree 1\nx\n'),
                ('negative-size', b'id blob -1\n'),
                ('truncated-content', b'id blob 9\nx\n'),
                ('empty-response', b''),
                ('nonnumeric-size', b'id blob PRIVATE\nx\n'),
                ('extra-header-field', b'id blob 1 PRIVATE\nx\n'),
            )
        ]
        + [
            pytest.param(
                b'id blob 1\nx\nextra',
                'unexpected trailing Git blob data',
                id='trailing-data',
            ),
        ],
    )
    def test_malformed_batch_data_fails(
        self,
        tmp_path: Path,
        blob: bytes,
        message: str,
    ) -> None:
        """
        Verify malformed batch data fails.

        Reject mismatched IDs, types, sizes, truncation and trailing object
        data.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable root for synthetic Git objects and checkout edits.
        blob : bytes
            Malformed batch response for independent integrity scenarios.
        message : str
            Exact diagnostic independently assigned to the malformed response.
        """
        with (
            patch.object(
                inventory,
                '_git',
                side_effect=[
                    str(tmp_path).encode(),
                    b'commit',
                    b'100644 blob id\tfile\0',
                    blob,
                ],
            ),
            pytest.raises(ValueError) as raised,
        ):
            inventory.collect(tmp_path, 'HEAD')
        assert str(raised.value) == message

    def test_replacements_are_ignored(
        self,
        tmp_path: Path,
        expected_inventory_files: tuple[inventory.SourceFile, ...],
    ) -> None:
        """
        Keep local replacement refs out of committed release evidence.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable root for synthetic Git objects and checkout edits.
        expected_inventory_files : tuple[SourceFile, ...]
            Independent committed paths, modes, and content checksums.
        """
        commit = repository(tmp_path)
        git(tmp_path, 'commit', '-m', 'Staged replacement')
        git(tmp_path, 'replace', commit, 'HEAD')
        actual, files = inventory.collect(tmp_path, commit)
        assert actual == commit
        assert files == expected_inventory_files

    def test_repository_environment_is_ignored(
        self,
        tmp_path: Path,
        expected_inventory_files: tuple[inventory.SourceFile, ...],
    ) -> None:
        """
        Honor the explicit root despite inherited Git repository overrides.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable root for synthetic Git objects and checkout edits.
        expected_inventory_files : tuple[SourceFile, ...]
            Independent committed paths, modes, and content checksums.
        """
        commit = repository(tmp_path)
        with patch.dict(
            'os.environ',
            {
                'GIT_DIR': str(tmp_path / 'missing.git'),
                'GIT_WORK_TREE': '/nonexistent-fixture',
            },
        ):
            actual, files = inventory.collect(tmp_path, 'HEAD')
        assert actual == commit
        assert files == expected_inventory_files

    def test_subdirectory_is_not_a_repository_root(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Verify subdirectory is not a repository root.

        Prevent accidentally inventorying a parent repository's unrelated
        files.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable root for synthetic Git objects and checkout edits.
        """
        repository(tmp_path)
        nested = tmp_path / 'nested'
        nested.mkdir()
        with pytest.raises(ValueError, match='top-level'):
            inventory.collect(nested, 'HEAD')

    @pytest.mark.parametrize('target_exists', (False, True))
    def test_symlinks_are_not_followed(
        self,
        tmp_path: Path,
        symlink: Callable[[Path, Path], None],
        target_exists: bool,
    ) -> None:
        """
        Hash committed link text and retain executable and special path modes.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable root for synthetic Git objects and checkout edits.
        symlink : collections.abc.Callable[[pathlib.Path, pathlib.Path], None]
            Skip only unsupported or permission-restricted link operations.
        target_exists : bool
            Exercise dangling links and existing source outside the checkout.
        """
        root = tmp_path / 'checkout'
        root.mkdir()
        repository(root)
        if target_exists:
            (tmp_path / 'private-source').write_bytes(b'PRIVATE external source')
        symlink(root / 'external-link', Path('../private-source'))
        source = root / 'space\tline\nü.txt'
        source.write_bytes(b'unusual path')
        source.chmod(0o755)
        # Record the mode explicitly, independently of core.fileMode settings.
        git(root, 'add', 'external-link', source.name)
        git(root, 'update-index', '--chmod=+x', source.name)
        git(root, 'commit', '-m', 'Links and names')
        before = snapshot_files(tmp_path)
        _, files = inventory.collect(root, 'HEAD')
        assert [f.path for f in files] == [
            'a-b.txt',
            'a_b.txt',
            'external-link',
            source.name,
        ]
        by_path = {f.path: f for f in files}
        for name, mode, contents in (
            ('external-link', '120000', b'../private-source'),
            (source.name, '100755', b'unusual path'),
        ):
            assert by_path[name] == inventory.SourceFile(
                name,
                mode,
                hashlib.sha1(contents, usedforsecurity=False).hexdigest(),
                hashlib.sha256(contents).hexdigest(),
            )
        assert snapshot_files(tmp_path) == before
