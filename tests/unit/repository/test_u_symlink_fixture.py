"""
:mod:`tests.unit.repository.test_u_symlink_fixture` module.

Unit tests for platform-aware fixture symlink creation.

Notes
-----
Verify fixture link target classification without requiring native symlinks.
"""

from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import pytest

# SECTION: TESTS


class TestSymlinkFixture:
    """Preserve target text and classify directories relative to the link."""

    @pytest.mark.parametrize('relative', (False, True), ids=('absolute', 'relative'))
    @pytest.mark.parametrize('directory', (False, True), ids=('file', 'directory'))
    def test_target_type_uses_link_parent(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        symlink: Callable[[Path, Path], None],
        relative: bool,
        directory: bool,
    ) -> None:
        """
        Supply the correct native target type without rewriting stored paths.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable working directory containing the link's separate parent.
        monkeypatch : pytest.MonkeyPatch
            Restore the working directory after isolating relative lookups.
        symlink : collections.abc.Callable[[pathlib.Path, pathlib.Path], None]
            Shared fixture whose native link operation is intercepted.
        relative : bool
            Use target text relative to the link's parent instead of absolute.
        directory : bool
            Create a directory target instead of a regular fixture file.
        """
        monkeypatch.chdir(tmp_path)
        parent = tmp_path / 'links'
        parent.mkdir()
        target = parent / 'target'
        if directory:
            target.mkdir()
        else:
            target.write_bytes(b'fixture')
        selected = Path('target') if relative else target
        link = parent / 'alias'
        with patch.object(Path, 'symlink_to', autospec=True) as create:
            symlink(link, selected)
        create.assert_called_once_with(link, selected, target_is_directory=directory)


# !SECTION
