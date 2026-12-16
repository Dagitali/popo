"""
:mod:`tests.unit.test_u_hook_install` module.

Unit tests for :mod:`popo.hook_install`.

Notes
-----
Explicit hook setup preserves selected environments under GUI Git.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from popo import hook_install as hooks

# SECTION: TESTS


class TestHookInstall:
    """Exercise observable contracts and rejection boundaries."""

    def test_hooks_require_uv_before_installation(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Reject missing uv before replacing any installed hooks.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated directory supplied by pytest for this scenario.
        monkeypatch : pytest.MonkeyPatch
            Scoped replacements for environment, interpreter and subprocess
            state.
        """
        monkeypatch.setattr(sys, 'prefix', str(tmp_path / 'environment'))
        monkeypatch.setattr(shutil, 'which', lambda name: None)
        monkeypatch.setattr(
            hooks.subprocess,
            'run',
            lambda *a, **k: pytest.fail('Hook installation must wait for uv discovery'),
        )
        with pytest.raises(RuntimeError, match='uv'):
            hooks.install(tmp_path)

    def test_hooks_use_installing_environment(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Preserve quoted tool paths and run hooks with the OS-default PATH.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated directory supplied by pytest for this scenario.
        monkeypatch : pytest.MonkeyPatch
            Scoped replacements for environment, interpreter and subprocess
            state.
        """
        root = tmp_path / 'project'
        directory = root / '.git/hooks'
        directory.mkdir(parents=True)
        for name in ('pre-commit', 'pre-push'):
            (directory / name).write_text(
                '#!/usr/bin/env bash\nprintf "%s\\n" "$VIRTUAL_ENV" "${PATH%%:*}"\n'
                'uv --version\n',
            )
        selected = tmp_path / 'alternate environment'
        uv_bin = tmp_path / "uv tools' bin"
        uv_bin.mkdir()
        uv = uv_bin / 'uv'
        uv.write_text('#!/bin/sh\nprintf "%s\\n" "captured uv"\n')
        uv.chmod(0o755)
        monkeypatch.setattr(sys, 'prefix', str(selected))
        monkeypatch.setattr(sys, 'executable', str(selected / 'bin/python'))
        monkeypatch.setattr(shutil, 'which', lambda name: str(uv))
        execute = subprocess.run
        monkeypatch.setattr(hooks.subprocess, 'run', lambda *a, **k: None)
        monkeypatch.setattr(
            hooks.subprocess,
            'check_output',
            lambda *a, **k: str(directory),
        )
        hooks.install(root)
        for name in ('pre-commit', 'pre-push'):
            result = execute(
                ['bash', str(directory / name)],
                env={'PATH': os.defpath},
                capture_output=True,
                text=True,
                check=True,
            )
            assert result.stdout.splitlines() == [
                str(selected),
                str(selected / 'bin'),
                'captured uv',
            ]


# !SECTION
