"""Cover visible text, references and duplicate anchors in linked headings."""

from pathlib import Path

import pytest

from popo.checks.docs import validate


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


def test_linked_and_plain_duplicates_share_counter(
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


def test_destinations_do_not_create_spurious_heading_anchors(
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
