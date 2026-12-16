"""
:mod:`popo.hook_install` module.

Install local hooks with the repository tool environment and uv on PATH.
"""

import shlex
import shutil
import subprocess
import sys
from pathlib import Path

# SECTION: FUNCTIONS


def install(
    root: Path,
) -> None:
    """
    Install pre-commit and pre-push hooks that work without shell activation.

    Parameters
    ----------
    root : pathlib.Path
        Consumer repository whose hooks are explicitly installed.

    Raises
    ------
    subprocess.CalledProcessError
        If Git or pre-commit installation fails.
    OSError
        If generated hook files cannot be read or updated.
    RuntimeError
        If no virtual environment or uv executable is available, or
        pre-commit
        generates an unsupported hook format.
    """
    if sys.prefix == sys.base_prefix:
        raise RuntimeError(
            'Install hooks from the configured virtual environment',
        )
    uv = shutil.which('uv')
    if uv is None:
        raise RuntimeError(
            'Install uv and rerun make hooks from a shell with uv on PATH',
        )
    uv_bin = Path(uv).absolute().parent
    root = root.resolve()
    tool_bin = Path(sys.executable).parent
    environment = Path(sys.prefix)
    subprocess.run(
        [sys.executable, '-m', 'pre_commit', 'install'],
        cwd=root,
        check=True,
    )
    directory = subprocess.check_output(
        ['git', 'rev-parse', '--git-path', 'hooks'],
        cwd=root,
        text=True,
    ).strip()
    hooks = Path(directory)
    if not hooks.is_absolute():
        hooks = root / hooks
    for name in ('pre-commit', 'pre-push'):
        path = hooks / name
        content = path.read_text()
        if not content.startswith('#!/usr/bin/env bash\n'):
            raise RuntimeError('Unexpected generated hook format')
        export = (
            'export VIRTUAL_ENV='
            + shlex.quote(str(environment))
            + '\n'
            + 'export PATH='
            + shlex.quote(str(tool_bin))
            + ':'
            + shlex.quote(str(uv_bin))
            + ':"$PATH"\n'
        )
        path.write_text(content.replace('\n', '\n' + export, 1))
    print(
        'Installed hooks with locked tools and uv on PATH; '
        'shell activation is optional',
    )


# !SECTION
