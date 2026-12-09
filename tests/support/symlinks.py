"""
:mod:`tests.support.symlinks` module.

Shared test support for symlinks scenarios.

Notes
-----
Share platform-aware symlink creation across test layers.
"""

import errno
from collections.abc import Callable
from pathlib import Path

import pytest

# SECTION: FIXTURES


@pytest.fixture(name='symlink')
def symlink_fixture() -> Callable[[Path, Path], None]:
    """
    Provide a symlink creator that skips unsupported platform operations.

    Returns
    -------
    collections.abc.Callable[[pathlib.Path, pathlib.Path], None]
        Create the first path as a link to the second, preserving directory
        targets on Windows. Parent directories must already exist.

    Notes
    -----
    The callable skips only unavailable symlink operations and permission
    restrictions. Other :exc:`OSError` failures propagate rather than masking
    broken fixture setup. The fixture itself does not create links.
    """

    def create(
        link: Path,
        target: Path,
    ) -> None:
        """
        Link fixture paths or skip when platform capabilities prevent it.

        Parameters
        ----------
        link : pathlib.Path
            New symlink location with an existing parent directory.
        target : pathlib.Path
            File or directory to reference; relative or dangling file targets
            are permitted without changing the stored link text.

        Raises
        ------
        OSError
            If creation fails for reasons other than platform restrictions.

        Notes
        -----
        Determine directory targets relative to the link's parent, including
        when Windows requires an explicit target type. Absolute targets retain
        their original meaning.
        """
        try:
            link.symlink_to(
                target,
                target_is_directory=(link.parent / target).is_dir(),
            )
        except NotImplementedError:
            pytest.skip('Symlinks are unavailable on this platform')
        except OSError as error:
            if error.errno not in {
                errno.EPERM,
                errno.EACCES,
                errno.ENOSYS,
                errno.ENOTSUP,
            }:
                raise
            pytest.skip(f'Symlinks are unavailable: {error}')

    return create


# !SECTION
