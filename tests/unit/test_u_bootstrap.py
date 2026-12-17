"""
:mod:`tests.unit.test_u_bootstrap` module.

Unit tests for :mod:`popo.bootstrap`.

Notes
-----
Bootstrap orchestration is explicit, credential-free and immutable.
"""

import os
from pathlib import Path

import pytest

from popo import bootstrap

# SECTION: TESTS


class TestBootstrap:
    """Exercise disposable commits and both environment selections."""

    @pytest.mark.parametrize('mutate', [False, True])
    def test_environments_and_metadata(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        mutate: bool,
    ) -> None:
        """
        Reject hook-induced metadata drift while exercising both environments.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated directory supplied by pytest for this scenario.
        monkeypatch : pytest.MonkeyPatch
            Scoped replacements for environment, interpreter and subprocess
            state.
        mutate : bool
            Whether the simulated hook commit changes an immutable input.
        """
        root = tmp_path / 'source'
        root.mkdir()
        calls = []
        monkeypatch.setattr(bootstrap.shutil, 'which', lambda _: '/tools/uv')
        monkeypatch.setenv('GITHUB_TOKEN', 'not-forwarded')

        def execute(
            args: list[str],
            *,
            env: dict[str, str],
            check: bool,
            cwd: Path | None = None,
        ) -> None:
            """
            Inspect a delegated operation and preserve its reporting contract.

            Parameters
            ----------
            args : list[str]
                Subprocess command whose ordering and isolated environment
                are inspected.
            env : dict[str, str]
                Child-process environment whose credential exclusion is
                inspected.
            check : bool
                Success flag accepted to mirror the subprocess interface.
            cwd : pathlib.Path | None, optional
                Disposable checkout selected for the delegated operation,
                if any.
            """
            assert 'GITHUB_TOKEN' not in env
            calls.append((args, env, cwd))
            if args[:2] == ['git', 'clone']:
                checkout = Path(args[-1])
                checkout.mkdir()
                for name in ('pyproject.toml', 'uv.lock', 'CHANGELOG.md'):
                    (checkout / name).write_text('baseline\n')
            if args[0] == 'git' and 'commit' in args:
                assert env['PATH'] == os.defpath
                if mutate:
                    (Path(cwd) / 'uv.lock').write_text('tampered')

        monkeypatch.setattr(bootstrap.subprocess, 'run', execute)
        if mutate:
            with pytest.raises(RuntimeError, match='metadata|lockfile'):
                bootstrap.verify(root, git_pins={})
        else:
            bootstrap.verify(root, git_pins={})
            installs = [a for a, _, _ in calls if a[:2] == ['make', 'install']]
            assert len(installs) == 2
            assert '.venv' in installs[0][2]
            assert 'alternate-env' in installs[1][2]
            assert len([a for a, _, _ in calls if 'commit' in a]) == 2

    def test_mutable_pin_fails_before_fetch(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Reject mutable source revisions before running a Git fetch.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated directory supplied by pytest for this scenario.
        monkeypatch : pytest.MonkeyPatch
            Scoped replacements for environment, interpreter and subprocess
            state.
        """
        monkeypatch.setattr(bootstrap.shutil, 'which', lambda _: '/tools/uv')
        monkeypatch.setattr(
            bootstrap.subprocess,
            'run',
            lambda *a, **k: pytest.fail('Must not fetch'),
        )
        with pytest.raises(RuntimeError, match='immutable'):
            bootstrap.verify(
                tmp_path,
                git_pins={'tool': ('https://example.com/x', 'main')},
            )

    def test_probe_preserves_reference_footer(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Keep the disposable commit probe ahead of Markdown references.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated directory supplied by pytest for this scenario.
        """
        probe = tmp_path / 'CHANGELOG.md'
        probe.write_text('# History\n\n[guide]: guide.md\n')
        bootstrap._mark_probe(probe, 'alternate-env')
        text = probe.read_text()
        assert text.endswith('[guide]: guide.md\n')
        assert text.index('Bootstrap hook verification') < text.index('[guide]:')


# !SECTION
