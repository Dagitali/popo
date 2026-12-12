"""
:mod:`tests.unit.checks.test_u_docs_anchors` module.

Unit tests for :mod:`popo.checks.docs`.

Notes
-----
Test heading allocation, explicit HTML anchors, and per-run fragment caches.
"""

from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import pytest
from markdown_it import MarkdownIt

from popo.checks import docs
from popo.checks.docs import validate
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestGitHubHeadingSpaces:
    """Match GitHub's space-preserving slugs without accepting missing IDs."""

    @pytest.mark.parametrize(
        'heading,slug,collapsed',
        (
            ('Build — 2026-12-12', 'build--2026-12-12', 'build-2026-12-12'),
            ('Build  Matrix', 'build--matrix', 'build-matrix'),
            ('Build & Verify', 'build--verify', 'build-verify'),
            ('[Build](guide.md) — `Matrix`', 'build--matrix', 'build-matrix'),
        ),
    )
    @pytest.mark.parametrize('invalid', (False, True))
    def test_repeated_spaces_are_preserved(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        heading: str,
        slug: str,
        collapsed: str,
        invalid: bool,
    ) -> None:
        """Accept GitHub fragments and reject their collapsed alternatives.

        Parameters
        ----------
        tmp_path : Path
            Isolated repository containing the test Markdown files.
        write_file : FileWriter
            UTF-8 fixture writer beneath the isolated repository.
        heading : str
            Visible text or inline markup with repeated surviving spaces.
        slug : str
            GitHub-compatible fragment preserving each surviving space.
        collapsed : str
            Missing fragment produced by incorrectly collapsing space runs.
        invalid : bool
            Select the missing fragment instead of the valid destination.
        """
        target = collapsed if invalid else slug
        path = write_file('README.md', f'## {heading}\n\n[Jump](#{target})\n')
        write_file('guide.md', '# Guide\n')
        before = snapshot_files(tmp_path)
        expected = [f'{path}:3: anchor does not exist: #{target}'] if invalid else []
        assert validate(tmp_path) == expected
        assert snapshot_files(tmp_path) == before

    def test_punctuation_and_literal_spaces_share_duplicate_counters(
        self,
        tmp_path: Path,
        write_file: FileWriter,
    ) -> None:
        """Allocate duplicate suffixes after preserving separator spaces.

        Parameters
        ----------
        tmp_path : Path
            Isolated repository containing colliding and distinct headings.
        write_file : FileWriter
            UTF-8 fixture writer beneath the isolated repository.
        """
        headings = ('Build — Matrix', 'Build  Matrix', 'Build--Matrix', 'Build Matrix')
        slugs = ('build--matrix', 'build--matrix-1', 'build--matrix-2', 'build-matrix')
        path = write_file(
            'README.md',
            '\n'.join(
                [
                    *(f'## {heading}' for heading in headings),
                    *(f'[Jump](#{slug})' for slug in slugs),
                ]
            ),
        )
        before = snapshot_files(tmp_path)
        assert docs._anchors(path) == set(slugs)
        assert validate(tmp_path) == []
        assert snapshot_files(tmp_path) == before


class TestHeadingSlugCollisions:
    """Allocate unique heading suffixes without affecting explicit anchors."""

    @pytest.mark.parametrize(
        'headings,expected,anchors',
        (
            pytest.param(
                ('Echo', 'Echo', 'Echo 1', 'Echo-1', 'Echo'),
                ('echo', 'echo-1', 'echo-1-1', 'echo-1-2', 'echo-2'),
                (),
                id='generated-collisions',
            ),
            pytest.param(
                ('Foxtrot-1', 'Foxtrot', 'Foxtrot'),
                ('foxtrot-1', 'foxtrot', 'foxtrot-2'),
                (),
                id='natural-suffix-first',
            ),
            pytest.param(
                ('A-1', 'A-2', 'A', 'A', 'A'),
                ('a-1', 'a-2', 'a', 'a-3', 'a-4'),
                (),
                id='multiple-natural-suffixes',
            ),
            pytest.param(
                ('Echo', 'Echo'),
                ('echo', 'echo-1'),
                ('echo-1',),
                id='explicit-anchor-independent',
            ),
            pytest.param(
                ('Echo', 'Echo'),
                ('echo', 'echo-1'),
                ('Custom-ID',),
                id='distinct-explicit-anchor',
            ),
        ),
    )
    def test_generated_suffixes_reserve_heading_names(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        headings: tuple[str, ...],
        expected: tuple[str, ...],
        anchors: tuple[str, ...],
    ) -> None:
        """
        Resolve heading collisions without reserving explicit anchor names.

        Keep HTML anchors separate from heading suffix allocation. Generated
        or natural heading IDs must remain usable as local link destinations.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        headings : tuple[str, ...]
            Heading sequence used to exercise generated anchor collisions.
        expected : tuple[str, ...]
            Expected heading IDs and active local-link destinations.
        anchors : tuple[str, ...]
            HTML anchor IDs declared before headings; these do not reserve
            generated heading suffixes.
        """
        path = write_file(
            'README.md',
            '\n'.join(
                [
                    *(f'<a id="{anchor}"></a>' for anchor in anchors),
                    *(f'# {heading}' for heading in headings),
                    *(f'[Heading](#{slug})' for slug in expected),
                    *(f'[Explicit](#{anchor.lower()})' for anchor in anchors),
                ],
            ),
        )
        before = snapshot_files(tmp_path)
        assert docs._anchors(path) == set(expected) | {a.lower() for a in anchors}
        assert validate(tmp_path) == []
        assert snapshot_files(tmp_path) == before


class TestMarkdownAnchors:
    """
    Verify canonical target caching and case-insensitive Markdown suffixes.
    """

    @pytest.mark.parametrize('multiple_sources', (False, True))
    @pytest.mark.parametrize(
        'targets,symlink_name',
        (
            pytest.param(('guide.md', './guide.md'), None, id='dot-path'),
            pytest.param(('guide.md', 'guid%65.md'), None, id='encoded-path'),
            pytest.param(('guide.md', 'linked.md'), 'linked.md', id='symlink'),
        ),
    )
    def test_anchor_cache_is_shared_within_but_not_between_checks(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        symlink: Callable[[Path, Path], None],
        targets: tuple[str, str],
        symlink_name: str | None,
        multiple_sources: bool,
    ) -> None:
        """
        Reuse resolved targets during a run, then reread them after edits.

        Use a fresh spy for each check: scan the canonical target once per
        invocation, including an unchanged second run and a later edit. Alias
        and source counts do not change that contract.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        symlink : collections.abc.Callable[[Path, Path], None]
            Platform-aware link creator; unsupported operations skip.
        targets : tuple[str, str]
            Independent spellings resolving to the same Markdown target.
        symlink_name : str or None
            Optional fixture link required by the selected alias spelling.
        multiple_sources : bool
            Include a second source using a parent-relative link to the guide.
        """
        sources: dict[str, tuple[str, ...]] = {'README.md': targets}
        if multiple_sources:
            sources['docs/usage.md'] = ('../guide.md',)
        documents = [
            (
                write_file(
                    filename,
                    '\n'.join(f'[Guide]({target}#intro)' for target in aliases),
                ),
                aliases,
            )
            for filename, aliases in sources.items()
        ]
        guide = write_file('guide.md', '# Intro\n')
        if symlink_name is not None:
            symlink(tmp_path / symlink_name, guide)
        missing = tuple(
            f'{source}:{line}: anchor does not exist: {target}#intro'
            for source, aliases in sorted(documents)
            for line, target in enumerate(aliases, start=1)
        )
        # Unchanged content must not reuse anchors across validation calls.
        for replacement, expected in ((None, ()), (None, ()), ('# Renamed\n', missing)):
            if replacement is not None:
                write_file('guide.md', replacement)
            before = snapshot_files(tmp_path)
            with (
                patch.object(docs, '_anchors', wraps=docs._anchors) as anchors,
                patch.object(
                    MarkdownIt,
                    'parse',
                    autospec=True,
                    side_effect=MarkdownIt.parse,
                ) as parse,
            ):
                assert validate(tmp_path) == list(expected)
            anchors.assert_called_once_with(guide.resolve())
            parse.assert_called_once()
            assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('extension', ('md', 'MD', 'Md', 'mD'))
    @pytest.mark.parametrize(
        'fragment,exists',
        (('intro', True), ('missing', False)),
    )
    def test_uppercase_markdown_extension_keeps_fragment_validation(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        extension: str,
        fragment: str,
        exists: bool,
    ) -> None:
        """
        Verify uppercase markdown extension keeps fragment validation.

        Verify uppercase Markdown extensions still receive heading-anchor
        checks.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        extension : str
            Markdown suffix with independently selected letter casing.
        fragment : str
            Explicit existing or missing target heading slug.
        exists : bool
            Independent expectation for whether the fragment resolves.
        """
        target = f'guide.{extension}#{fragment}'
        readme = write_file('README.md', f'[Guide]({target})\n')
        write_file(f'guide.{extension}', '# Intro\n')
        before = snapshot_files(tmp_path)
        assert validate(tmp_path) == (
            [] if exists else [f'{readme}:1: anchor does not exist: {target}']
        )
        assert snapshot_files(tmp_path) == before


# !SECTION
