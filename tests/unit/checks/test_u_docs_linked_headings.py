"""Cover visible text, references and duplicate anchors in linked headings."""

from pathlib import Path
from unittest.mock import patch

import pytest

from popo.checks import docs
from popo.checks.docs import validate


class TestLinkedHeadingAnchors:
    """Verify visible heading labels and document-local reference isolation."""

    def test_destinations_do_not_create_spurious_heading_anchors(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Reject the previous incorrect destination-containing anchor.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated repository directory.
        """
        (tmp_path / 'README.md').write_text(
            '[Wrong](#quick-startguidemd)\n\n## [Quick Start](guide.md)\n',
        )
        (tmp_path / 'guide.md').write_text('# Guide\n')
        findings = validate(tmp_path)
        assert len(findings) == 1
        assert 'anchor does not exist: #quick-startguidemd' in findings[0]

    def test_linked_and_plain_duplicates_share_counter(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Count rendered duplicate headings together.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated repository directory.
        """
        (tmp_path / 'README.md').write_text(
            '[One](#quick-start) [Two](#quick-start-1)\n\n'
            '## Quick Start\n## [Quick Start](guide.md)\n',
        )
        (tmp_path / 'guide.md').write_text('# Guide\n')
        assert validate(tmp_path) == []

    @pytest.mark.parametrize(
        'heading',
        [
            '[Quick Start](guide.md)',
            '[Quick Start][guide]',
            '![Quick Start](logo.png)',
            '[Quick *Start*](guide.md)',
            '[Quick Start](https://example.invalid/a_(b))',
            'Quick Start',
        ],
    )
    def test_linked_heading_uses_visible_text(
        self,
        tmp_path: Path,
        heading: str,
    ) -> None:
        """
        Accept a real anchor without counting a link's destination.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated repository directory.
        heading : str
            Inline heading markup expected to render as Quick Start.
        """
        readme = tmp_path / 'README.md'
        readme.write_text(
            '[Jump](#quick-start)\n\n## ' + heading + '\n\n[guide]: guide.md\n',
        )
        (tmp_path / 'guide.md').write_text('# Guide\n')
        (tmp_path / 'logo.png').write_bytes(b'fixture')
        before = readme.read_bytes()
        assert validate(tmp_path) == []
        assert readme.read_bytes() == before

    @pytest.mark.parametrize('reverse', (False, True))
    def test_parser_reuse_keeps_document_references_isolated(
        self,
        tmp_path: Path,
        reverse: bool,
    ) -> None:
        """
        Reuse one parser per document without leaking reference definitions.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated repository directory containing independent documents.
        reverse : bool
            Reverse inspection order to expose process-global reference state.
        """
        documents = [
            ('first.md', '[First Label][shared]', 'first-label'),
            ('second.md', '![Second Label][shared]', 'second-label'),
        ]
        if reverse:
            documents.reverse()
        with patch.object(docs, 'MarkdownIt', wraps=docs.MarkdownIt) as parsers:
            for filename, heading, slug in documents:
                path = tmp_path / filename
                path.write_text(
                    f'## {heading}\n## {heading}\n'
                    f'## Missing [shared]\n## [Other][first-only]\n\n'
                    f'[shared]: {filename}\n'
                    + ('[first-only]: first.md\n' if filename == 'first.md' else ''),
                )
                before = path.read_bytes()
                assert docs._anchors(path) == {
                    slug,
                    f'{slug}-1',
                    'missing-shared',
                    'other' if filename == 'first.md' else 'otherfirst-only',
                }
                assert path.read_bytes() == before
            assert parsers.call_count == len(documents)
