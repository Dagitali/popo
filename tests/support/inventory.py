"""
:mod:`tests.support.inventory` module.

Shared test support for inventory scenarios.

Notes
-----
Create small committed Git repositories for source-inventory acceptance tests.
"""

from pathlib import Path

from tests.support.git import GitRunner

# SECTION: FUNCTIONS


def git(
    root: Path,
    *args: str,
) -> str:
    """
    Run bounded Git fixture commands without user hooks or commit signing.

    Ignore inherited Git overrides and system/global configuration so fixture
    commands remain confined to the explicit disposable repository. Preserve
    ordinary process settings such as executable search paths.

    Parameters
    ----------
    root : pathlib.Path
        Disposable repository directory.
    *args : str
        Git arguments for synthetic setup, never production repositories.

    Returns
    -------
    str
        UTF-8 stdout with universal newlines and trailing whitespace removed.

    Raises
    ------
    subprocess.CalledProcessError, subprocess.TimeoutExpired
        Git fails or exceeds 30 seconds.
    OSError, UnicodeError
        Git cannot launch or output cannot decode.
    """
    return (
        GitRunner('Synthetic Fixture')(root, *args)
        .decode('utf-8')
        .replace('\r\n', '\n')
        .replace('\r', '\n')
        .strip()
    )


def repository(
    root: Path,
) -> str:
    """
    Commit text and binary fixtures, then dirty both worktree and index.

    Parameters
    ----------
    root : pathlib.Path
        Existing empty temporary directory.

    Returns
    -------
    str
        Full commit ID identifying original source bytes.

    Raises
    ------
    OSError, UnicodeError
        Fixture files cannot be written or Git output decoded.
    subprocess.CalledProcessError, subprocess.TimeoutExpired
        Repository setup fails or times out.
    """
    git(root, 'init', '--template=')
    (root / 'a_b.txt').write_bytes(b'committed\n')
    (root / 'a-b.txt').write_bytes(b'\x00\xff\nblob')
    git(root, 'add', '.')
    git(root, 'commit', '-m', 'Synthetic source')
    commit = git(root, 'rev-parse', 'HEAD')
    git(root, 'tag', 'fixture-tag')
    (root / 'a_b.txt').write_text('staged edit', encoding='utf-8')
    git(root, 'add', 'a_b.txt')
    (root / 'a_b.txt').write_text('unstaged edit', encoding='utf-8')
    (root / 'untracked.txt').write_text('not inventoried', encoding='utf-8')
    return commit


# !SECTION
