"""
:mod:`tests.unit.checks.test_u_release_evidence_fingerprint` module.

Unit tests for :mod:`popo.checks.release_evidence`.

Notes
-----
Verify source fingerprint framing, clean-worktree requirements, and boundaries.
"""

import hashlib
from collections.abc import Callable
from pathlib import Path
from unittest.mock import Mock

import pytest

from popo.checks import release_evidence
from popo.config.release_contracts import ReleaseContractConfig, load_release_config
from tests.support.files import snapshot_files
from tests.support.release_contracts import git

# SECTION: CONSTANTS


# Explicit v1 frames keep the oracle independent of Git output and file reads.
ORIGINAL_FRAME = (
    b'Sources/input.txt\0' + bytes.fromhex('00 00 00 00 00 00 00 08') + b'example\n'
)
MODIFIED_FRAME = (
    b'Sources/input.txt\0' + bytes.fromhex('00 00 00 00 00 00 00 08') + b'changed\n'
)
DELETED_FRAME = (
    b'Sources/input.txt\0' + bytes.fromhex('00 00 00 00 00 00 00 09') + b'<deleted>'
)
UNTRACKED_FRAME = (
    ORIGINAL_FRAME
    + b'Sources/new name.txt\0'
    + bytes.fromhex('00 00 00 00 00 00 00 09')
    + b'new\0bytes'
)


# !SECTION


# SECTION: TESTS


class TestReleaseFingerprint:
    """Verify worktree framing, clean-source rules, and input boundaries."""

    @pytest.mark.parametrize(
        'require_committed',
        (False, True),
        ids=('worktree', 'clean'),
    )
    @pytest.mark.parametrize(
        'change,frame,dirty',
        (
            ('unchanged', ORIGINAL_FRAME, False),
            ('untracked', UNTRACKED_FRAME, True),
            ('modified', MODIFIED_FRAME, True),
            ('deleted', DELETED_FRAME, True),
            ('staged', MODIFIED_FRAME, True),
            ('ignored', ORIGINAL_FRAME, False),
            ('outside', ORIGINAL_FRAME, False),
        ),
    )
    def test_fingerprint_v1_bytes(
        self,
        release_consumer: Path,
        change: str,
        frame: bytes,
        dirty: bool,
        require_committed: bool,
    ) -> None:
        """
        Match the original framing for tracked/untracked bytes and deletions.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        change : str
            Named source-tree change whose fingerprint behavior is checked.
        frame : bytes
            Explicit expected v1 bytes with NUL paths, eight-byte big-endian
            lengths, exact content, and the tracked-deletion marker.
        dirty : bool
            Whether this selected change violates the clean-source requirement.
        require_committed : bool
            Whether to reject selected staged, unstaged, or untracked changes.
        """
        root = release_consumer
        source = root / 'Sources/input.txt'
        if change == 'untracked':
            (root / 'Sources/new name.txt').write_bytes(b'new\x00bytes')
        elif change in ('modified', 'staged'):
            source.write_bytes(b'changed\n')
            if change == 'staged':
                git(root, 'add', 'Sources')
        elif change == 'deleted':
            source.unlink()
        elif change == 'ignored':
            (root / '.gitignore').write_text('Sources/ignored\n', encoding='utf-8')
            (root / 'Sources/ignored').write_text('ignored', encoding='utf-8')
        elif change == 'outside':
            (root / 'unselected').write_text('not selected', encoding='utf-8')
        config = load_release_config(root, 'release-evidence')
        before = snapshot_files(root)
        if dirty and require_committed:
            with pytest.raises(ValueError) as raised:
                release_evidence.fingerprint(config, require_committed=True)
            assert str(raised.value) == 'selected sources are uncommitted'
        else:
            assert (
                release_evidence.fingerprint(
                    config,
                    require_committed=require_committed,
                )
                == hashlib.sha256(frame).hexdigest()
            )
        assert snapshot_files(root) == before

    @pytest.mark.parametrize('target_name', ('pyproject.toml', 'missing-target'))
    def test_symlink_sources_are_rejected(
        self,
        release_consumer: Path,
        symlink: Callable[[Path, Path], None],
        target_name: str,
    ) -> None:
        """
        Avoid hashing linked content outside the selected source tree.

        Existing and dangling targets are rejected before content inspection.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        symlink : collections.abc.Callable[[Path, Path], None]
            Platform-aware creator for caller-owned fixture paths; unsupported
            link operations skip.
        target_name : str
            Existing policy file or absent target within the disposable root.
        """
        source = release_consumer / 'Sources/input.txt'
        source.unlink()
        target = release_consumer / target_name
        symlink(source, target)
        config = load_release_config(release_consumer, 'release-evidence')
        before = snapshot_files(release_consumer)
        with pytest.raises(ValueError) as raised:
            release_evidence.fingerprint(config)
        assert str(raised.value) == 'symlinked sources are not permitted'
        assert snapshot_files(release_consumer) == before
        assert source.readlink() == target

    @pytest.mark.parametrize(
        'listing',
        (
            b'Sources/input.txt\0Sources/new name.txt\0',
            b'Sources/new name.txt\0Sources/input.txt\0Sources/new name.txt\0',
        ),
        ids=('ordered', 'reversed-with-duplicates'),
    )
    def test_git_listing_order_and_duplicates_do_not_change_framing(
        self,
        release_consumer: Path,
        monkeypatch: pytest.MonkeyPatch,
        listing: bytes,
    ) -> None:
        """
        Hash unique selected paths in order and request the exact Git listing.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Isolated committed source tree with a new binary file.
        monkeypatch : pytest.MonkeyPatch
            Restore the Git-output adapter after supplying controlled paths.
        listing : bytes
            Complete or reordered/duplicated NUL-delimited selected paths.
        """
        (release_consumer / 'Sources/new name.txt').write_bytes(b'new\0bytes')
        config = load_release_config(release_consumer, 'release-evidence')
        read_git = Mock(return_value=listing)
        monkeypatch.setattr(release_evidence, 'git_output', read_git)
        before = snapshot_files(release_consumer)
        assert (
            release_evidence.fingerprint(config)
            == hashlib.sha256(
                UNTRACKED_FRAME,
            ).hexdigest()
        )
        read_git.assert_called_once_with(
            release_consumer,
            'ls-files',
            '--cached',
            '--others',
            '--exclude-standard',
            '-z',
            '--',
            'Sources',
        )
        assert snapshot_files(release_consumer) == before

    @pytest.mark.parametrize('sources', (None, []), ids=('absent', 'empty'))
    def test_required_pathspecs_fail_before_git(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        sources: list[str] | None,
    ) -> None:
        """
        Reject direct callers without source selections before invoking Git.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Empty consumer boundary, without configuration or Git setup.
        monkeypatch : pytest.MonkeyPatch
            Restore the Git-output adapter after checking preflight behavior.
        sources : list[str] or None
            Explicitly empty pathspecs, or None for an absent source setting.
        """
        config = ReleaseContractConfig(
            tmp_path,
            {} if sources is None else {'sources': sources},
        )
        read_git = Mock(side_effect=AssertionError('Git must not run'))
        monkeypatch.setattr(release_evidence, 'git_output', read_git)
        with pytest.raises(ValueError) as raised:
            release_evidence.fingerprint(config)
        assert str(raised.value) == 'source fingerprint requires configured pathspecs'
        read_git.assert_not_called()
        assert list(tmp_path.iterdir()) == []


# !SECTION
