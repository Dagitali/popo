"""
:mod:`tests.unit.checks.test_u_docs_syntax` module.

Unit tests for :mod:`popo.checks.docs`.

Notes
-----
Cover explicit anchors, code fences, inline code and comment boundaries.
"""

from pathlib import Path

import pytest

from popo.checks import docs
from popo.checks.docs import validate
from tests.support.files import FileWriter, snapshot_files

# SECTION: CONSTANTS


EXPLICIT_ANCHOR_TEMPLATES = (
    pytest.param('<a id="{name}"></a>', id='id-double-quotes'),
    pytest.param("<a id='{name}'></a>", id='id-single-quotes'),
    pytest.param('<a name="{name}"></a>', id='name-double-quotes'),
    pytest.param("<a name='{name}'></a>", id='name-single-quotes'),
)


# !SECTION


# SECTION: TESTS


class TestMarkdownSyntax:
    """
    Preserve visible anchors and physical Markdown diagnostic locations.

    Cover explicit anchors, code fences, inline code and comment boundaries.
    """

    @pytest.mark.parametrize('anchor', EXPLICIT_ANCHOR_TEMPLATES)
    @pytest.mark.parametrize(
        'template,name,line',
        (
            pytest.param(
                '{anchor}\n[Old](#legacy)\n[old]: #legacy\n',
                'legacy',
                None,
                id='visible',
            ),
            pytest.param(
                '```html\n{anchor}\n```\n[x]: #hidden\n',
                'hidden',
                4,
                id='backtick-example',
            ),
            pytest.param(
                '~~~html\n{anchor}\n~~~\n[x]: #hidden\n',
                'hidden',
                4,
                id='tilde-example',
            ),
            pytest.param(
                '<!--\n{anchor}\n-->\n[x]: #hidden\n',
                'hidden',
                4,
                id='multiline-comment',
            ),
            pytest.param(
                '<!-- {anchor} -->\n[x]: #hidden\n',
                'hidden',
                2,
                id='inline-comment',
            ),
        ),
    )
    def test_explicit_anchor_visibility(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        anchor: str,
        template: str,
        name: str,
        line: int | None,
    ) -> None:
        """
        Accept maintained HTML anchors while excluding code/comment examples.

        Visible HTML id/name attributes satisfy inline and reference links.
        Fenced or commented declarations cannot supply active link targets.
        Preserve physical diagnostic locations and every consumer input byte.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        anchor : str
            HTML id/name template; {name} receives the case's anchor ID.
        template : str
            Source context wrapping {anchor} before the active references.
        name : str
            Explicit anchor ID shared by the declaration and link destination.
        line : int or None
            One-based rejection location, or None for a visible valid target.
        """
        declaration = anchor.format(name=name)
        readme = write_file('README.md', template.format(anchor=declaration))
        before = snapshot_files(tmp_path)
        assert validate(tmp_path) == (
            [] if line is None else [f'{readme}:{line}: anchor does not exist: #{name}']
        )
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'content',
        (
            pytest.param(
                '````markdown\n~~~\n```\n# Hidden\n# Public\n````\n# Public\n',
                id='backtick-mismatches',
            ),
            pytest.param(
                '~~~~markdown\n```\n~~~\n# Hidden\n# Public\n~~~~\n# Public\n',
                id='tilde-mismatches',
            ),
            pytest.param(
                '~~~html\n# Hidden\n# Public\n~~~~  \n# Public\n',
                id='longer-closing-fence',
            ),
        ),
    )
    def test_fenced_headings_do_not_create_or_number_anchors(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        content: str,
    ) -> None:
        """
        Use the same fence rules for link scanning and heading discovery.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        content : str
            Hidden/Public headings inside a fence, then an active Public one.
        """
        readme = write_file(
            'README.md',
            '[Public](guide.md#public)\n[Hidden](guide.md#hidden)\n',
        )
        guide = write_file(
            'guide.md',
            content,
        )
        before = snapshot_files(tmp_path)
        assert docs._anchors(guide) == {'public'}
        assert validate(tmp_path) == [
            f'{readme}:2: anchor does not exist: guide.md#hidden',
        ]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'content,line,message',
        (
            *(
                pytest.param(content, line, 'undefined reference: missing', id=label)
                for content, line, label in (
                    (
                        '<!--\n[Example][hidden]\n-->\n[Real][missing]',
                        4,
                        'multiline-comment',
                    ),
                    (
                        '<!-- [Example][hidden] -->\n[Real][missing]',
                        2,
                        'inline-comment',
                    ),
                    (
                        'prefix <!--\n[Example][hidden]\n--> [Real][missing]',
                        3,
                        'comment-with-prefix',
                    ),
                )
            ),
            *(
                pytest.param(
                    f'{block}\n[Real](missing.md)\n',
                    line,
                    'local target does not exist: missing.md',
                    id=label,
                )
                for block, line, label in (
                    ('```markdown\n[Example](missing.md)\n```', 4, 'backticks'),
                    ('~~~markdown\n[Example](missing.md)\n~~~', 4, 'tildes'),
                    (
                        '```markdown\n[example]: missing.md\n```',
                        4,
                        'reference-definition',
                    ),
                    ('```\n~~~\n[Example](missing.md)\n```', 5, 'mixed'),
                    ('````\n```\n[Example](missing.md)\n````', 5, 'shorter'),
                    ('```\n```python\n[Example](missing.md)\n```', 5, 'info-string'),
                    ('   ```markdown\n[Example](missing.md)\n  ````  ', 4, 'indented'),
                    (
                        '```html\n<!-- literal comment opener\n```',
                        4,
                        'fenced-comment-delimiter',
                    ),
                    (
                        '`<!--` is a literal comment opener.',
                        2,
                        'inline-comment-delimiter',
                    ),
                )
            ),
        ),
    )
    def test_masked_examples_preserve_diagnostic_line_numbers(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        content: str,
        line: int,
        message: str,
    ) -> None:
        """
        Keep active links on original lines after code/comment masking.

        Only a matching, sufficiently long closing fence ends an example.
        Reference definitions inside fenced examples are ignored; HTML comments
        retain physical line positions, including surrounding visible text.
        Literal comment delimiters in fenced/inline code leave real links
        unmasked.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Synthetic consumer root for isolated Markdown inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        content : str
            Fenced, inline-code, or comment examples followed by an active
            broken link or undefined reference.
        line : int
            Independent one-based physical position of the active diagnostic.
        message : str
            Complete expected diagnostic suffix, without a source-file prefix.
        """
        readme = write_file('README.md', content)
        before = snapshot_files(tmp_path)
        assert validate(tmp_path) == [f'{readme}:{line}: {message}']
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'fence',
        ('```', '~~~', '```markdown', '~~~html', '````', '~~~~'),
    )
    def test_unclosed_fence_extends_to_end_of_file(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        fence: str,
    ) -> None:
        """
        Do not interpret unfinished code examples as active links.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        fence : str
            Opening code fence deliberately left without a matching close.
        """
        write_file('README.md', f'{fence}\n[Example](missing.md)\n')
        before = snapshot_files(tmp_path)
        assert validate(tmp_path) == []
        assert snapshot_files(tmp_path) == before


# !SECTION
