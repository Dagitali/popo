"""
:mod:`tests.unit.checks.test_u_upstream_sources` module.

Unit tests for :mod:`popo.checks._upstream_sources`.

Notes
-----
Verify immutable Git-object provenance using synthetic local repositories only.
"""

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.checks.upstream import validate
from popo.config.upstream import load_upstream_config
from tests.support.files import snapshot_files
from tests.support.inventory import git

# SECTION: CONSTANTS


INVALID_MAPPING = (
    'upstream sources: mapping must select a declared repository and local path'
)
SOURCE_REQUIRED = (
    'copies/upstream.json: files/0: '
    'exactly one explicit local upstream source is required'
)


# !SECTION


# SECTION: TESTS


class TestUpstreamSources:
    """Keep unavailable, mutable, or mismatched upstream evidence failing."""

    @pytest.mark.parametrize(
        'scenario,expected',
        (
            ('valid', ()),
            (
                'hash',
                (
                    'local customization requires review',
                    'upstream SHA-256 mismatch at the immutable revision',
                ),
            ),
            ('missing', ('local upstream object verification failed',)),
            ('unreleased', ('source verification requires an immutable revision',)),
            ('tag', ('local upstream object verification failed',)),
            ('tag-valid', ()),
            ('tag-wrong', ('upstream tag does not resolve to the declared commit',)),
            (
                'tag-object',
                ('upstream revision does not identify the declared commit',),
            ),
            ('symlink', ('upstream source is not an ordinary Git blob',)),
            ('missing-blob', ('local upstream object verification failed',)),
            ('executable', ()),
            ('worktree', ()),
            ('staged', ()),
        ),
    )
    def test_local_git_objects(
        self,
        upstream_consumer: Path,
        symlink: Callable[[Path, Path], None],
        scenario: str,
        expected: tuple[str, ...],
    ) -> None:
        """
        Compare committed upstream bytes without fetching or checking out.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Consumer and isolated synthetic upstream directory owner.
        symlink : collections.abc.Callable[[pathlib.Path, pathlib.Path], None]
            Capability-aware creator for the dangling upstream-link case.
        scenario : str
            Valid evidence or deliberately inconsistent source declaration.
        expected : tuple[str, ...]
            Exact ordered findings, independent of the source mutations.

        Raises
        ------
        OSError, UnicodeError, subprocess.SubprocessError
            Fixture Git setup cannot start, decode its output, complete
            successfully, or finish within thirty seconds per command.

        Notes
        -----
        Shared Git setup runs only within the synthetic upstream repository,
        returning stripped UTF-8 stdout. Fixture identity, disabled signing
        and hooks, and removal of
        inherited GIT_ overrides keep setup separate from the checkout under
        test; system/global configuration is also excluded. No fetch or
        checkout is performed. Tags explicitly disable signing.

        Committed executable blobs are valid. Changed worktree and staged
        bytes must not replace the declared immutable object's contents.
        Validation preserves consumer and Git metadata bytes and link text.
        """
        source = upstream_consumer / 'source'
        source.mkdir()
        (source / 'tool.txt').write_bytes(b'original\n')

        git(source, 'init')
        if scenario == 'symlink':
            (source / 'tool.txt').unlink()
            symlink(source / 'tool.txt', Path('missing'))
        git(source, 'add', '.')
        if scenario == 'executable':
            git(source, 'update-index', '--chmod=+x', 'tool.txt')
        git(source, 'commit', '-m', 'Synthetic source evidence')
        revision = git(source, 'rev-parse', 'HEAD')
        git(
            source,
            '-c',
            'tag.gpgsign=false',
            'tag',
            '-a',
            'v1.0.0',
            '-m',
            'Synthetic tag',
        )
        manifest = upstream_consumer / 'copies/upstream.json'
        record = json.loads(manifest.read_text(encoding='utf-8'))
        record['upstream'].update(state='pinned', revision=revision)
        if scenario == 'hash':
            record['files'][0]['upstreamSha256'] = hashlib.sha256(b'wrong').hexdigest()
        elif scenario == 'missing':
            record['upstream']['revision'] = 'a' * 40
        elif scenario == 'unreleased':
            record['upstream'].update(state='unreleased', revision=None)
        elif scenario == 'tag-object':
            record['upstream']['revision'] = git(
                source,
                'rev-parse',
                'refs/tags/v1.0.0',
            )
        elif scenario in ('tag-valid', 'tag-wrong'):
            record['upstream'].update(state='tagged', tag='v1.0.0')
            if scenario == 'tag-wrong':
                git(source, 'commit', '--allow-empty', '-m', 'Another source revision')
                record['upstream']['revision'] = git(source, 'rev-parse', 'HEAD')
        elif scenario == 'tag':
            record['upstream'].update(state='tagged', tag='v9.9.9')
        elif scenario == 'missing-blob':
            record['files'][0]['upstreamPath'] = 'missing.txt'
        elif scenario in ('worktree', 'staged'):
            (source / 'tool.txt').write_bytes(b'PRIVATE changed bytes')
            if scenario == 'staged':
                git(source, 'add', 'tool.txt')
        manifest.write_text(json.dumps(record), encoding='utf-8')
        before = snapshot_files(upstream_consumer)
        findings = validate(
            load_upstream_config(upstream_consumer),
            sources=[f'https://github.com/example/tools={source}'],
        )
        assert findings == [
            f'copies/upstream.json: files/0: {message}' for message in expected
        ]
        assert snapshot_files(upstream_consumer) == before
        if scenario == 'symlink':
            assert (source / 'tool.txt').is_symlink()
            assert (source / 'tool.txt').readlink() == Path('missing')
        assert str(source) not in '\n'.join(findings)

    @pytest.mark.parametrize(
        'mappings,expected',
        (
            pytest.param(
                ('https://github.com/other/repository={root}',),
                (SOURCE_REQUIRED, INVALID_MAPPING),
                id='unknown-repository',
            ),
            pytest.param(
                ('https://github.com/example/tools={root}',) * 2,
                (SOURCE_REQUIRED,),
                id='duplicate',
            ),
            pytest.param(
                ('https://github.com/example/tools=',),
                (SOURCE_REQUIRED, INVALID_MAPPING),
                id='empty-path',
            ),
            pytest.param(
                ('PRIVATE malformed mapping',),
                (SOURCE_REQUIRED, INVALID_MAPPING),
                id='malformed',
            ),
            pytest.param((), (), id='verification-not-requested'),
        ),
    )
    def test_source_mapping_preconditions_skip_git(
        self,
        upstream_consumer: Path,
        mappings: tuple[str, ...],
        expected: tuple[str, ...],
    ) -> None:
        """
        Reject ambiguous mappings before Git and keep verification opt-in.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Consumer with a schema-valid copied-file manifest.
        mappings : tuple[str, ...]
            Explicit source mappings; root placeholders use this fixture.
        expected : tuple[str, ...]
            Complete ordered file and mapping-policy findings.

        Notes
        -----
        No repository setup is needed: mapping rejection must precede Git
        object reads. An empty mapping sequence leaves source verification
        disabled. Malformed mapping text must not appear in diagnostics.
        """
        manifest = upstream_consumer / 'copies/upstream.json'
        record = json.loads(manifest.read_text(encoding='utf-8'))
        record['upstream'].update(state='pinned', revision='a' * 40)
        manifest.write_text(json.dumps(record), encoding='utf-8')
        before = snapshot_files(upstream_consumer)
        with patch(
            'popo.checks._upstream_sources.subprocess.check_output',
            side_effect=AssertionError('Git must not execute'),
        ) as git_read:
            findings = validate(
                load_upstream_config(upstream_consumer),
                sources=[
                    mapping.format(root=upstream_consumer) for mapping in mappings
                ],
            )
        git_read.assert_not_called()
        assert findings == list(expected)
        assert snapshot_files(upstream_consumer) == before


# !SECTION
