"""
:mod:`tests.unit.checks.test_u_docs_linked_headings` module.

Cover visible text, references and duplicate anchors in linked headings.
"""

from pathlib import Path
from unittest.mock import patch

import pytest
from markdown_it import MarkdownIt

from popo.checks import docs
from popo.checks.docs import validate
from tests.support.files import FileWriter, snapshot_files


class TestLinkedHeadingAnchors:
    """Verify visible heading labels and document-local reference isolation."""

    def test_destinations_do_not_create_spurious_heading_anchors(
        self,
        tmp_path: Path,
        write_file: FileWriter,
    ) -> None:
        """
        Reject the previous incorrect destination-containing anchor.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated repository directory.
        write_file : FileWriter
            UTF-8 writer creating trusted fixture paths beneath the root.
        """
        readme = write_file(
            'README.md',
            '[Wrong](#quick-startguidemd)\n\n## [Quick Start](guide.md)\n',
        )
        write_file('guide.md', '# Guide\n')
        before = snapshot_files(tmp_path)
        assert validate(tmp_path) == [
            f'{readme}:1: anchor does not exist: #quick-startguidemd',
        ]
        assert snapshot_files(tmp_path) == before

    def test_linked_and_plain_duplicates_share_counter(
        self,
        tmp_path: Path,
        write_file: FileWriter,
    ) -> None:
        """
        Count rendered duplicate headings together.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated repository directory.
        write_file : FileWriter
            UTF-8 writer creating trusted fixture paths beneath the root.
        """
        write_file(
            'README.md',
            '[One](#quick-start) [Two](#quick-start-1)\n\n'
            '## Quick Start\n## [Quick Start](guide.md)\n',
        )
        write_file('guide.md', '# Guide\n')
        before = snapshot_files(tmp_path)
        assert validate(tmp_path) == []
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'heading',
        [
            '[Quick Start](guide.md)',
            '[Quick Start][guide]',
            '![Quick Start](logo.png)',
            '[Quick *Start*](guide.md)',
            '[Quick **Start**](guide.md)',
            '[Quick `Start`](guide.md)',
            '[Quick Start](<guide.md> "Guide title")',
            '[Quick Start](<guide.md>)',
            '![Quick Start](<logo.png>)',
            '[Quick Start](https://example.invalid/a_(b))',
            'Quick Start',
        ],
    )
    def test_linked_heading_uses_visible_text(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        heading: str,
    ) -> None:
        """
        Accept a real anchor without counting a link's destination.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated repository directory.
        write_file : FileWriter
            UTF-8 writer creating trusted fixture paths beneath the root.
        heading : str
            Inline heading markup expected to render as Quick Start.
        """
        write_file(
            'README.md',
            '[Jump](#quick-start)\n\n## ' + heading + '\n\n[guide]: guide.md\n',
        )
        write_file('guide.md', '# Guide\n')
        write_file('logo.png', 'fixture')
        before = snapshot_files(tmp_path)
        assert validate(tmp_path) == []
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('reverse', (False, True))
    def test_parser_reuse_keeps_document_references_isolated(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        reverse: bool,
    ) -> None:
        """
        Reuse one parser per document without leaking reference definitions.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated repository directory containing independent documents.
        write_file : FileWriter
            UTF-8 writer creating independent Markdown documents.
        reverse : bool
            Reverse inspection order to expose process-global reference state.
        """
        documents = [
            ('first.md', '[First Label][shared]', 'first-label'),
            ('second.md', '![Second Label][shared]', 'second-label'),
        ]
        if reverse:
            documents.reverse()
        with patch.object(docs, 'MarkdownIt', wraps=MarkdownIt) as parsers:
            for filename, heading, slug in documents:
                path = write_file(
                    filename,
                    f'## {heading}\n## {heading}\n'
                    f'## Missing [shared]\n## [Other][first-only]\n\n'
                    f'[shared]: {filename}\n'
                    + ('[first-only]: first.md\n' if filename == 'first.md' else ''),
                )
                before = snapshot_files(tmp_path)
                assert docs._anchors(path) == {
                    slug,
                    f'{slug}-1',
                    'missing-shared',
                    'other' if filename == 'first.md' else 'otherfirst-only',
                }
                assert snapshot_files(tmp_path) == before
            assert parsers.call_count == len(documents)
