"""
:mod:`tests.unit.checks.test_u_docs` module.

Unit tests for :mod:`popo.checks.docs`.

Notes
-----
Test local Markdown targets, heading anchors, and ignored build output.

Cover local target resolution, discovery and containment offline.

The Markdown suites collectively cover local link resolution without accessing
external sites.

Create local fixtures for headings, references, code fences, discovery
exclusions, and containment rules. Symlink scenarios skip when the platform
cannot create them; external destinations are not fetched.
"""

from pathlib import Path
from unittest.mock import patch

import pytest

from popo.checks.docs import validate
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestMarkdownLinks:
    """Cover local target resolution, discovery and containment offline."""

    @pytest.mark.parametrize(
        'link,message',
        (
            ('missing.md', 'local target does not exist'),
            ('#absent', 'anchor does not exist'),
        ),
    )
    def test_broken_links(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        link: str,
        message: str,
    ) -> None:
        """
        Verify broken links.

        Verify missing local files and anchors retain their source line in
        diagnostics.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        link : str
            Markdown link text or destination selected for the scenario.
        message : str
            Expected diagnostic text for the missing local file or anchor.
        """
        readme = write_file('README.md', f'[Missing]({link})\n')
        before = snapshot_files(tmp_path)
        assert validate(tmp_path) == [f'{readme}:1: {message}: {link}']
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'link',
        ('[templates](templates/)', '[templates]: templates/'),
    )
    def test_directory_links_without_a_readme(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        link: str,
    ) -> None:
        """
        Verify plain directory links pass without requiring a README target.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        link : str
            Markdown link text or destination selected for the scenario.
        """
        write_file('templates/bug.yml', 'name: Bug\n')
        write_file('README.md', link)
        before = snapshot_files(tmp_path)
        assert validate(tmp_path) == []
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'target',
        (
            'http://[broken',
            '//[broken',
            'https://example.com／path',
            'bad%00.md',
            'bad%00.md#intro',
        ),
    )
    @pytest.mark.parametrize('kind', ('link', 'image', 'reference'))
    def test_invalid_destination_keeps_later_findings(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        target: str,
        kind: str,
    ) -> None:
        """
        Report invalid URLs/paths and continue checking later links.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        target : str
            Invalid Markdown link, image, or definition destination.
        kind : str
            Markdown link, image, or reference-definition form.
        """
        line = (
            f'[bad]: {target}'
            if kind == 'reference'
            else f'{'!' if kind == 'image' else ''}[bad]({target})'
        )
        source = write_file('README.md', line + '\n[missing](missing.md)\n')
        before = snapshot_files(tmp_path)
        assert validate(tmp_path) == [
            f'{source}:1: invalid link target: {target}',
            f'{source}:2: local target does not exist: missing.md',
        ]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'link,target,content',
        (
            ('docs/guide.md#getting-started', 'docs/guide.md', '# Getting Started\n'),
            ('my%20guide.md#intro-1', 'my guide.md', '# Intro\n# Intro\n'),
            ('docs', 'docs/README.md', '# Guide'),
            ('docs/#guide', 'docs/README.md', '# Guide'),
            ('<guide.md>', 'guide.md', '# Guide'),
            ('guide.md "Guide title"', 'guide.md', '# Guide'),
            (
                'guide.md#public',
                'guide.md',
                '```\n# Hidden\n```\n~~~\n# Hidden\n~~~\n# Public',
            ),
        ),
    )
    def test_local_targets(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        link: str,
        target: str,
        content: str,
    ) -> None:
        """
        Verify supported local destinations and fragments resolve successfully.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        link : str
            Markdown link text or destination selected for the scenario.
        target : str
            Relative file path created to satisfy the Markdown link.
        content : str
            Target-file contents used to resolve the link and any fragment.
        """
        write_file('README.md', f'[Guide]({link})\n[External](HTTPS://example.com)')
        write_file(target, content)
        before = snapshot_files(tmp_path)
        assert validate(tmp_path) == []
        assert snapshot_files(tmp_path) == before

    def test_mixed_reference_and_inline_findings_preserve_order(
        self,
        tmp_path: Path,
        write_file: FileWriter,
    ) -> None:
        """
        Keep reference-use findings before ordered link/image destinations.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        """
        source = write_file(
            'README.md',
            '[Missing][unknown] [Collapsed][] [Known][defined] '
            '[A](missing-a.txt) ![Image](missing-image.png) [B](missing-b.txt)\n'
            '[defined]: missing-definition.txt\n',
        )
        before = snapshot_files(tmp_path)
        assert validate(tmp_path) == [
            f'{source}:1: undefined reference: unknown',
            f'{source}:1: undefined reference: Collapsed',
            f'{source}:1: local target does not exist: missing-a.txt',
            f'{source}:1: local target does not exist: missing-image.png',
            f'{source}:1: local target does not exist: missing-b.txt',
            f'{source}:2: local target does not exist: missing-definition.txt',
        ]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'filename,fragment,data',
        (
            *(
                pytest.param(filename, 'section', data, id=f'{filename}-{label}')
                for filename in ('manual.pdf', 'page.html', 'image.png')
                for data, label in (
                    (b'\xff\xfe\x00', 'binary'),
                    (b'# section\n', 'text'),
                )
            ),
            *(
                pytest.param(filename, fragment, None, id=filename)
                for filename, fragment in (
                    ('missing.pdf', 'page=2'),
                    ('missing.html', 'section'),
                    ('missing.png', 'section'),
                )
            ),
        ),
    )
    def test_non_markdown_fragments_require_files_without_decoding(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        fragment: str,
        data: bytes | None,
    ) -> None:
        """
        Require non-Markdown targets without interpreting their fragments.

        Check file existence without treating arbitrary formats as Markdown.
        Binary bytes and valid UTF-8 resembling a heading both remain unopened;
        missing files still produce a complete source-located diagnostic.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        filename : str
            Non-Markdown filename, present only when data is supplied.
        fragment : str
            Format-specific fragment whose existence is not inspected.
        data : bytes or None
            Binary data or UTF-8 resembling a Markdown heading, or None to
            leave the local target missing.
        """
        if data is not None:
            (tmp_path / filename).write_bytes(data)
        target = f'{filename}#{fragment}'
        readme = write_file('README.md', f'[Target]({target})\n')
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'open',
            autospec=True,
            side_effect=Path.open,
        ) as opened:
            assert validate(tmp_path) == (
                []
                if data is not None
                else [f'{readme}:1: local target does not exist: {target}']
            )
        assert [call.args[0] for call in opened.call_args_list] == [readme]
        assert snapshot_files(tmp_path) == before


class TestTitledDestinations:
    """Normalize supported titles and wrappers before local path checks."""

    @pytest.mark.parametrize('image', (False, True), ids=('link', 'image'))
    @pytest.mark.parametrize('present', (False, True), ids=('missing', 'present'))
    @pytest.mark.parametrize(
        'destination',
        ('guide.md', 'guide.md#intro', 'my guide.md#intro'),
    )
    def test_titled_angle_destinations(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        image: bool,
        present: bool,
        destination: str,
    ) -> None:
        """
        Resolve wrapped paths/fragments and report normalized failures.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        image : bool
            Whether the Markdown destination belongs to an image.
        present : bool
            Whether the local target file exists.
        destination : str
            Markdown destination supplied to link or image validation.
        """
        readme = write_file(
            'README.md',
            f'{'!' if image else ''}[Guide](<{destination}> "Guide title")\n',
        )
        if present:
            write_file(destination.partition('#')[0], '# Intro\n')
        before = snapshot_files(tmp_path)
        assert validate(tmp_path) == (
            []
            if present
            else [f'{readme}:1: local target does not exist: {destination}']
        )
        assert snapshot_files(tmp_path) == before


# !SECTION
