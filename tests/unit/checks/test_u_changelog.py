"""
:mod:`tests.unit.checks.test_u_changelog` module.

Unit tests for :mod:`popo.checks.changelog`.

Notes
-----
Test release headings, calendar dates, and missing changelog errors.
"""

from pathlib import Path
from unittest.mock import call, patch

import pytest

from popo.checks.changelog import validate
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestChangelog:
    """
    Validate dated semantic releases with precise failure diagnostics.

    Notes
    -----
    Exercise optional version prefixes, real calendar dates, missing files, and
    invalid version syntax using temporary changelog text.
    """

    @pytest.mark.parametrize(
        'content,expected',
        (
            pytest.param(
                None,
                ('changelog does not exist: {path}',),
                id='missing-file',
            ),
            pytest.param('## [1.2.3] - 2026-09-20\n', (), id='dated-release'),
            pytest.param(
                '# Changelog\n',
                ('CHANGELOG.md has no dated section for 1.2.3',),
                id='missing-section',
            ),
            pytest.param(
                '## [1.2.3] - 2026-02-30\n',
                ('CHANGELOG.md has an invalid date for 1.2.3: 2026-02-30',),
                id='impossible-date',
            ),
            pytest.param('## [1.2.3] - 2028-02-29\n', (), id='future-leap-day'),
            pytest.param('## [1.2.3] - 2000-02-29\n', (), id='leap-century'),
            pytest.param(
                '## [1.2.3] - 1900-02-29\n',
                ('CHANGELOG.md has an invalid date for 1.2.3: 1900-02-29',),
                id='non-leap-century',
            ),
            pytest.param(
                '## [1.2.3] - 2026-09-20\n## [1.2.3] - 2026-02-30\n',
                (),
                id='first-valid-heading-wins',
            ),
            pytest.param(
                '## [1.2.3] - 2026-02-30\n## [1.2.3] - 2026-09-20\n',
                ('CHANGELOG.md has an invalid date for 1.2.3: 2026-02-30',),
                id='first-invalid-heading-wins',
            ),
            pytest.param(
                '```markdown\n## [1.2.3] - 2026-09-20\n```\n',
                (),
                id='textual-heading-in-fence',
            ),
            pytest.param(
                '## 1.2.3 - 2026-09-20\n',
                ('CHANGELOG.md has no dated section for 1.2.3',),
                id='brackets-required',
            ),
        ),
    )
    @pytest.mark.parametrize('release', ('1.2.3', 'v1.2.3'))
    def test_release_entries_and_missing_changelog(
        self,
        write_file: FileWriter,
        tmp_path: Path,
        content: str | None,
        expected: tuple[str, ...],
        release: str,
    ) -> None:
        """
        Verify release headings, dates, missing files and version prefixes.

        Missing changelogs produce the complete file diagnostic without being
        read; existing inputs are read exactly once and remain unchanged.

        Parameters
        ----------
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        content : str or None
            File contents selected for the success/failure scenario, or None
            to leave the changelog missing.
        expected : tuple[str, ...]
            Immutable diagnostics with an optional path placeholder; an empty
            tuple means success.
        release : str
            Release-version string supplied to changelog validation.
        """
        path = tmp_path / 'CHANGELOG.md'
        if content is not None:
            write_file('CHANGELOG.md', content)
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            assert validate(path, release) == [
                message.format(path=path) for message in expected
            ]
        assert read.call_args_list == (
            [] if content is None else [call(path, encoding='utf-8')]
        )
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'release',
        ('latest', 'v1.2', '1.2.3rc1', '01.2.3', '1١.2.3', 'v1.2.3１'),
    )
    def test_invalid_release(
        self,
        tmp_path: Path,
        release: str,
    ) -> None:
        """
        Verify invalid release syntax produces one version-format diagnostic.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        release : str
            Release-version string supplied to changelog validation.
        """
        with (
            patch.object(Path, 'is_file', autospec=True) as is_file,
            patch.object(Path, 'read_text', autospec=True) as read,
        ):
            assert validate(tmp_path / 'CHANGELOG.md', release) == [
                'release version must use vMAJOR.MINOR.PATCH or MAJOR.MINOR.PATCH: '
                f'{release!r}',
            ]
        is_file.assert_not_called()
        read.assert_not_called()


# !SECTION
