"""
:mod:`tests.unit.checks.test_u_docs_style` module.

Unit tests for :mod:`popo.checks.docs_style`.

Notes
-----
CommonMark title and opt-in reference-style regressions.
"""

import subprocess
from pathlib import Path

import pytest

from popo.checks.docs_style import heading_errors, validate

# SECTION: PROTECTED FUNCTIONS


def _project(
    root: Path,
) -> Path:
    """
    Create a temporary consumer with an explicit reviewed policy.

    Parameters
    ----------
    root : pathlib.Path
        Temporary consumer directory initialized by the helper.

    Returns
    -------
    pathlib.Path
        Temporary consumer containing the policy and files under test.
    """
    subprocess.run(['git', 'init', '--quiet', str(root)], check=True)
    (root / 'pyproject.toml').write_text(
        '[tool.popo.docs-style]\ntitle-case=true\n'
        'brands=["dbt"]\nreference-order=true\nreference-footer=true\n',
    )
    return root


# !SECTION


# SECTION: TESTS


class TestDocsStyle:
    """Exercise observable contracts and rejection boundaries."""

    @pytest.mark.parametrize(
        ('text', 'expected'),
        [
            ('## [Quick Start](getting-started.md)\n', []),
            ('## [quick start](GETTING-STARTED.md)\n', [1]),
            ('## [Quick Start][guide]\n\n[guide]: getting-started.md\n', []),
            ('Quick [Start](getting-started.md)\n====\n', []),
            ('## Read**iness** Checks\n', []),
            ('## Data and `dbt`\n', []),
            ('---\n# lowercase heading\n', [2]),
            ('---\ntitle: lower metadata\n---\n# Valid Heading\n', []),
            ('```\n```python\n# a comment inside the fence\n```\n', []),
            ('> ## [Quick Start](lower-target.md)\n', []),
        ],
    )
    def test_commonmark_heading_text(
        self,
        text: str,
        expected: list[int],
    ) -> None:
        """
        Check visible heading text while preserving CommonMark semantics.

        Parameters
        ----------
        text : str
            CommonMark input whose visible heading text is checked.
        expected : list[int]
            One-based heading lines expected to violate Title Case.
        """
        assert heading_errors(text, brands={'dbt'}) == expected

    def test_no_policy_does_not_require_git(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Leave unconfigured repositories independent of Git discovery.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated directory supplied by pytest for this scenario.
        """
        assert validate(tmp_path) == []

    @pytest.mark.parametrize(
        'content,valid',
        [
            ('# Good Heading\n\n[one]: a.md\n[two]: b.md\n', True),
            (
                '---\ntitle: lower\n[metadata]: z.md\n---\n'
                '# Good Heading\n\n[real]: a.md\n',
                True,
            ),
            ('# bad Heading\n', False),
            ('[two]: b.md\n[one]: a.md\n', False),
            ('[one]: a.md\nText below footer\n', False),
            ('[One]: a.md\n[one]: a.md\n', False),
            ('# Good Heading\n\n```md\n[one]: a.md\nprose\n```\n', True),
        ],
    )
    def test_style_is_opt_in_tracked_and_read_only(
        self,
        tmp_path: Path,
        content: str,
        valid: bool,
    ) -> None:
        """
        Apply configured style to tracked files without modifying their bytes.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated directory supplied by pytest for this scenario.
        content : str
            Tracked Markdown bytes supplied to the policy checker.
        valid : bool
            Whether the supplied document satisfies the configured style.
        """
        root = _project(tmp_path)
        document = root / 'README.md'
        document.write_text(content)
        subprocess.run(['git', '-C', str(root), 'add', 'README.md'], check=True)
        before = document.read_bytes()
        assert (validate(root) == []) == valid
        assert document.read_bytes() == before


# !SECTION
