"""
:mod:`tests.unit.checks.test_u_upstream_sources` module.

Verify immutable Git-object provenance using synthetic local repositories only.
"""

import hashlib
import json
import os
import subprocess
from pathlib import Path

import pytest

from popo.checks.upstream import validate
from popo.config.upstream import load_upstream_config

# SECTION: TESTS


class TestUpstreamSources:
    """Keep unavailable, mutable, or mismatched upstream evidence failing."""

    @pytest.mark.parametrize(
        'scenario',
        (
            'valid',
            'hash',
            'missing',
            'unreleased',
            'tag',
            'tag-valid',
            'tag-wrong',
            'tag-object',
            'symlink',
            'mapping',
            'duplicate',
        ),
    )
    def test_local_git_objects(
        self,
        upstream_consumer: Path,
        scenario: str,
    ) -> None:
        """
        Compare upstream bytes at a declared commit without fetching or
        checkout.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Consumer and isolated synthetic upstream directory owner.
        scenario : str
            Valid evidence or deliberately inconsistent source declaration.
        """
        source = upstream_consumer / 'source'
        source.mkdir()
        (source / 'tool.txt').write_bytes(b'original\n')
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith('GIT_')
        }

        def git(*arguments: str) -> str:
            """
            Run bounded Git setup only within the synthetic upstream
            repository.

            Parameters
            ----------
            *arguments : str
                Explicit fixture setup commands, never production
                repository commands.

            Returns
            -------
            str
                Decoded standard output with surrounding whitespace removed.

            Raises
            ------
            OSError, UnicodeError, subprocess.SubprocessError
                Startup, decoding, command failure, or the fifteen-second
                limit fails.

            Notes
            -----
            Fixture identity, disabled signing and hooks, and removal of
            inherited
            GIT_ overrides keep setup separate from the checkout under test.
            """
            return subprocess.check_output(
                [
                    'git',
                    '-c',
                    'user.name=Fixture',
                    '-c',
                    'user.email=fixture@example.invalid',
                    '-c',
                    'commit.gpgsign=false',
                    '-c',
                    'tag.gpgsign=false',
                    '-c',
                    'core.hooksPath=' + str(source / 'absent-hooks'),
                    '-C',
                    str(source),
                    *arguments,
                ],
                env=environment,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=15,
            ).strip()

        git('init')
        if scenario == 'symlink':
            (source / 'tool.txt').unlink()
            (source / 'tool.txt').symlink_to('missing')
        git('add', '.')
        git('commit', '-m', 'Synthetic source evidence')
        revision = git('rev-parse', 'HEAD')
        git('tag', '-a', 'v1.0.0', '-m', 'Synthetic tag')
        manifest = upstream_consumer / 'copies/upstream.json'
        record = json.loads(manifest.read_text())
        record['upstream'].update(state='pinned', revision=revision)
        if scenario == 'hash':
            record['files'][0]['upstreamSha256'] = hashlib.sha256(b'wrong').hexdigest()
        elif scenario == 'missing':
            record['upstream']['revision'] = 'a' * 40
        elif scenario == 'unreleased':
            record['upstream'].update(state='unreleased', revision=None)
        elif scenario == 'tag-object':
            record['upstream']['revision'] = git('rev-parse', 'refs/tags/v1.0.0')
        elif scenario in ('tag-valid', 'tag-wrong'):
            record['upstream'].update(state='tagged', tag='v1.0.0')
            if scenario == 'tag-wrong':
                git('commit', '--allow-empty', '-m', 'Another source revision')
                record['upstream']['revision'] = git('rev-parse', 'HEAD')
        elif scenario == 'tag':
            record['upstream'].update(state='tagged', tag='v9.9.9')
        manifest.write_text(json.dumps(record))
        mapping = 'https://github.com/example/tools=' + str(source)
        sources = [mapping]
        if scenario == 'mapping':
            sources = ['https://github.com/other/repository=' + str(source)]
        elif scenario == 'duplicate':
            sources.append(mapping)
        findings = validate(load_upstream_config(upstream_consumer), sources=sources)
        assert bool(findings) == (scenario not in ('valid', 'tag-valid'))
        assert str(source) not in '\n'.join(findings)


# !SECTION
