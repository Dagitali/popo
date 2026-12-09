"""
:mod:`tests.unit.checks.test_u_source_documentation_guides` module.

Unit tests for :mod:`popo.checks._source_documentation`.

Notes
-----
Verify exact selected-path matching and read-only source-guide diagnostics.
"""

from pathlib import Path
from typing import Literal
from unittest.mock import patch

import pytest

from popo.checks._source_documentation import guide_findings
from popo.config.source_checks import SourceCheckConfig
from tests.support.files import snapshot_files
from tests.support.source_checks import SourceCase

# SECTION: TESTS


class TestSourceGuides:
    """Keep guide matching independent of native source syntax and contents."""

    @pytest.mark.parametrize(
        'selected,entries,missing,failure',
        (
            pytest.param(
                ('a/source', 'b/source'),
                ('unrelated', 'a/source', 'b/source', 'later'),
                (),
                None,
                id='all-present',
            ),
            pytest.param(
                ('nested/source',),
                ('source', 'other/nested/source', 'nested/source.extra'),
                ('nested/source',),
                None,
                id='exact-paths',
            ),
            pytest.param(
                ('z/source', 'a/source', 'z/source'),
                ('a/source', 'unrelated', 'a/source'),
                ('z/source', 'z/source'),
                None,
                id='duplicate-missing',
            ),
            pytest.param(('a/source',), (), ('a/source',), None, id='empty-guide'),
            pytest.param((), ('unrelated',), (), None, id='no-inputs'),
            *(
                pytest.param((name,), (name,), (), None, id=label)
                for name, label in (
                    ('nested/café', 'unicode-path'),
                    ('two words/source', 'space-in-path'),
                )
            ),
            pytest.param(
                ('a/[source].py',),
                ('a/s.py',),
                ('a/[source].py',),
                None,
                id='regex-like-path-is-literal',
            ),
            *(
                pytest.param(
                    None if selected else (),
                    None,
                    (),
                    failure,
                    id=f'{failure}-{'selected-source' if selected else 'no-sources'}',
                )
                for failure in ('missing', 'directory', 'decode', 'permission')
                for selected in (False, True)
            ),
        ),
    )
    def test_guide_entries_and_read_failures_preserve_selection(
        self,
        tmp_path: Path,
        source_case: SourceCase,
        selected: tuple[str, ...] | None,
        entries: tuple[str, ...] | None,
        missing: tuple[str, ...],
        failure: Literal['missing', 'directory', 'decode', 'permission'] | None,
    ) -> None:
        """
        Match exact guide spans and report read failures without source reads.

        Empty selections still require a readable guide. Preserve selection
        order and duplicates in missing-entry diagnostics. Readable-guide cases
        create no source files; failing-guide cases may select an undecodable
        source guard, which must remain unread. Every case reads only the guide
        once and preserves all consumer bytes.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated consumer root for a readable or failing guide.
        source_case : SourceCase
            Python or Swift domain supplied by the shared language fixture.
        selected : tuple[str, ...] or None
            Ordered relative paths, including intentional duplicate selections;
            None selects the native source guard in an unreadable-guide case.
        entries : tuple[str, ...] or None
            Backticked paths mixed with unrelated entries, or None for an
            unreadable guide. Matching keeps Unicode, spaces, and regex-like
            characters literal.
        missing : tuple[str, ...]
            Missing paths in required diagnostic order, retaining duplicates.
        failure : {'missing', 'directory', 'decode', 'permission'} or None
            Guide failure to arrange, or None for a readable guide.
        """
        guide = tmp_path / 'Guide.md'
        if entries is not None:
            guide.write_text(
                '\n'.join(f'`{entry}`' for entry in entries),
                encoding='utf-8',
            )
        elif failure == 'directory':
            guide.mkdir()
        elif failure != 'missing':
            guide.write_bytes(b'PRIVATE\xff' if failure == 'decode' else b'PRIVATE')
        names = (source_case.filename,) if selected is None else selected
        paths = [tmp_path / name for name in names]
        if failure is not None:
            for path in paths:
                path.write_bytes(b'PRIVATE SOURCE\xff')
        config = SourceCheckConfig(
            tmp_path,
            source_case.domain,
            (),
            (),
            {'source-guide': 'Guide.md'},
        )
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=PermissionError('PRIVATE READ')
            if failure == 'permission'
            else Path.read_text,
        ) as reader:
            assert guide_findings(config, paths) == (
                ['Guide.md: cannot read UTF-8 input']
                if failure is not None
                else [f'{name}: missing source-guide entry' for name in missing]
            )
        reader.assert_called_once_with(guide, encoding='utf-8')
        assert snapshot_files(tmp_path) == before


# !SECTION
