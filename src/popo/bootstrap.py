"""
:mod:`popo.bootstrap` module.

Validate a fresh source clone and ordinary Git hooks without credentials.
"""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from markdown_it import MarkdownIt
from markdown_it.utils import EnvType

from .checks.file_manifest import confined

# SECTION: PROTECTED FUNCTIONS


def _mark_probe(
    path: Path,
    environment: str,
) -> None:
    """
    Insert a disposable commit probe before a Markdown reference footer.

    Parameters
    ----------
    path : pathlib.Path
        Selected Markdown file in the disposable clone.
    environment : str
        Environment name included in the probe.

    Raises
    ------
    OSError, UnicodeError
        The probe cannot be read or written.
    """
    text = path.read_text()
    lines = text.splitlines(keepends=True)
    references: EnvType = {}
    MarkdownIt('commonmark').parse(text, references)
    starts = [
        definition['map'][0] for definition in references.get('references', {}).values()
    ]
    offset = min(starts) if starts else len(lines)
    lines.insert(offset, '\nBootstrap hook verification: ' + environment + '.\n\n')
    path.write_text(''.join(lines))


# !SECTION


# SECTION: FUNCTIONS


def verify(
    root: Path,
    *,
    git_pins: dict[str, tuple[str, str]],
    commit_probe: str = 'CHANGELOG.md',
    immutable_inputs: tuple[str, ...] = ('uv.lock', 'pyproject.toml'),
) -> None:
    """
    Install a clean checkout, run the offline gate and commit via real hooks.

    Parameters
    ----------
    root : pathlib.Path
        Consumer Git repository; only its committed HEAD is cloned.
    git_pins : dict[str, tuple[str, str]]
        Named public HTTPS repositories and immutable commits to verify.
    commit_probe : str, optional
        Relative tracked Markdown file used for disposable hook commits.
    immutable_inputs : tuple[str, ...], optional
        Files whose bytes must survive setup, validation and hook commits.

    Raises
    ------
    RuntimeError
        If tooling, a public source revision or immutable input checks
        fail.
    subprocess.CalledProcessError
        If cloning, setup, quality checks or a hook-protected commit fails.
    """
    uv = shutil.which('uv')
    if uv is None:
        raise RuntimeError('Install uv before bootstrap verification')
    env = {
        key: value
        for key, value in os.environ.items()
        if key
        not in (
            'VIRTUAL_ENV',
            'UV_PROJECT_ENVIRONMENT',
            'GH_TOKEN',
            'GITHUB_TOKEN',
            'GIT_ASKPASS',
            'SSH_ASKPASS',
        )
    }
    env.update(
        {
            'PATH': str(Path(uv).parent) + os.pathsep + '/usr/bin:/bin',
            'GIT_CONFIG_GLOBAL': os.devnull,
            'GIT_CONFIG_NOSYSTEM': '1',
            'GIT_TERMINAL_PROMPT': '0',
            'GIT_CONFIG_COUNT': '1',
            'GIT_CONFIG_KEY_0': 'credential.helper',
            'GIT_CONFIG_VALUE_0': '',
        },
    )
    root = root.resolve()
    confined(root, commit_probe)
    for repository, revision in git_pins.values():
        if not re.fullmatch(r'[0-9a-f]{40}', revision):
            raise RuntimeError('Require immutable source commits')
        with tempfile.TemporaryDirectory(prefix='source-reference-') as source:
            subprocess.run(
                ['git', 'init', '--bare', '--quiet', source],
                env=env,
                check=True,
            )
            subprocess.run(
                [
                    'git',
                    '-C',
                    source,
                    'fetch',
                    '--depth=1',
                    '--no-tags',
                    repository,
                    revision,
                ],
                env=env,
                check=True,
            )
            actual = subprocess.check_output(
                ['git', '-C', source, 'rev-parse', 'FETCH_HEAD'],
                env=env,
                text=True,
            ).strip()
            if actual != revision:
                raise RuntimeError(
                    'Anonymous source revision verification failed',
                )
    with tempfile.TemporaryDirectory(prefix='repository-bootstrap-') as directory:
        checkout = Path(directory) / 'demo'
        subprocess.run(
            ['git', 'clone', '--no-local', str(root), str(checkout)],
            env=env,
            check=True,
        )
        baseline = {
            name: confined(checkout, name).read_bytes() for name in immutable_inputs
        }
        for environment in (checkout / '.venv', Path(directory) / 'alternate-env'):
            options = [f'VENV_DIR={environment}']
            selected_env = {
                **env,
                'VIRTUAL_ENV': str(environment),
                'PATH': str(environment / 'bin') + os.pathsep + env['PATH'],
            }
            for command in (
                ['make', 'install', *options],
                ['make', 'hooks', *options],
                ['make', 'check', *options],
                [
                    str(environment / 'bin/python'),
                    '-m',
                    'pre_commit',
                    'run',
                    '--all-files',
                ],
            ):
                command_env = (
                    env
                    if command[:2] in (['make', 'install'], ['make', 'hooks'])
                    else selected_env
                )
                subprocess.run(command, cwd=checkout, env=command_env, check=True)
            if any(
                confined(checkout, name).read_bytes() != value
                for name, value in baseline.items()
            ):
                raise RuntimeError(
                    'Validation changed project metadata or lockfile',
                )
            _mark_probe(confined(checkout, commit_probe), environment.name)
            subprocess.run(
                ['git', 'add', commit_probe],
                cwd=checkout,
                env=env,
                check=True,
            )
            # GUI Git processes may inherit neither the tool environment nor
            # uv's path.
            hook_env = {**env, 'PATH': os.defpath}
            subprocess.run(
                [
                    'git',
                    '-c',
                    'user.name=Bootstrap Test',
                    '-c',
                    'user.email=bootstrap@example.invalid',
                    'commit',
                    '-m',
                    'test: verify installed hooks in ' + environment.name,
                ],
                cwd=checkout,
                env=hook_env,
                check=True,
            )
            if any(
                confined(checkout, name).read_bytes() != value
                for name, value in baseline.items()
            ):
                raise RuntimeError('Hook commit changed metadata or lockfile')
    print('PASS: public source pins, locked setup and GUI-safe hooks')


# !SECTION
