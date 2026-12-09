"""
:mod:`tests.unit.checks.test_u_logs` module.

Unit tests for :mod:`popo.checks.logs`.

Notes
-----
Exercise redacted log diagnostics and artifact boundaries.
"""

from pathlib import Path
from unittest.mock import call, patch

import pytest

from popo.checks import logs
from popo.config.source_checks import load_source_check
from tests.support.files import FileWriter, snapshot_files

# SECTION: FIXTURES


@pytest.fixture(
    name='artifact_root',
    params=(pytest.param(False, id='repository'), pytest.param(True, id='artifact')),
)
def artifact_root_fixture(
    tmp_path: Path,
    request: pytest.FixtureRequest,
) -> Path | None:
    """
    Select default repository discovery or an explicit disposable log root.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Consumer repository shared with the requesting test.
    request : pytest.FixtureRequest
        Whether this case uses a separate artifact directory.

    Returns
    -------
    pathlib.Path or None
        Created artifact directory, or None to exercise the default root.
    """
    if not request.param:
        return None
    root = tmp_path / 'artifacts'
    root.mkdir()
    return root


# !SECTION


# SECTION: TESTS


class TestRedactedLogs:
    """Keep private lines out of both rule findings and read errors."""

    @pytest.mark.parametrize(
        'content,expected',
        (
            pytest.param(
                b'Normal\nInvalid frame dimension: PRIVATE BALANCE\n',
                ('private.log:2: layout',),
                id='redacted-finding',
            ),
            pytest.param(b'Normal\n', (), id='clean'),
            pytest.param(None, ('no inputs match: **/*.log',), id='missing'),
            pytest.param(
                b'PRIVATE\xff',
                ('private.log: cannot read UTF-8 input',),
                id='undecodable',
            ),
        ),
    )
    def test_selected_inputs_remain_read_only_and_redacted(
        self,
        tmp_path: Path,
        artifact_root: Path | None,
        write_file: FileWriter,
        content: bytes | None,
        expected: tuple[str, ...],
    ) -> None:
        """
        Report named findings, clean, missing, and undecodable logs.

        Literal matches report rule names and line numbers without revealing
        private log text. Decode failures also suppress private contents.
        Read each selected file exactly once; validation leaves consumer and
        artifact bytes intact and does not read when discovery finds nothing.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        artifact_root : Path | None
            Explicit artifact directory, or None to use the consumer root.
        write_file : FileWriter
            Shared UTF-8 writer creating the consumer policy.
        content : bytes or None
            Readable or undecodable bytes, or None to leave the log absent.
        expected : tuple[str, ...]
            Exact ordered diagnostics; an empty tuple denotes a clean log.
        """
        write_file(
            'popo.toml',
            '[logs]\ninclude = ["**/*.log"]\n'
            '[logs.patterns]\nlayout = "Invalid frame dimension"',
        )
        artifact = artifact_root or tmp_path
        if content is not None:
            (artifact / 'private.log').write_bytes(content)
        config = load_source_check(tmp_path, 'logs')
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            assert logs.validate(config, artifact_root) == list(expected)
        assert read.call_args_list == (
            [call(artifact / 'private.log', encoding='utf-8')]
            if content is not None
            else []
        )
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'patterns,rules',
        (
            ('warning="WARN", broad="WAR"', ('warning', 'broad')),
            ('broad="WAR", warning="WARN"', ('broad', 'warning')),
        ),
    )
    def test_overlapping_rules_preserve_redacted_order(
        self,
        tmp_path: Path,
        artifact_root: Path | None,
        write_file: FileWriter,
        patterns: str,
        rules: tuple[str, ...],
    ) -> None:
        """
        Report each matching rule once per line, in declaration order.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        artifact_root : Path | None
            Explicit artifact directory, or None to use the consumer root.
        write_file : FileWriter
            Shared UTF-8 writer creating the consumer policy.
        patterns : str
            TOML assignments whose declaration order must be retained.
        rules : tuple[str, ...]
            Independent expected rule names, deliberately not sorted.
        """
        write_file(
            'popo.toml',
            f'[logs]\ninclude=["**/*.log"]\npatterns={{{patterns}}}',
        )
        boundary = artifact_root or tmp_path
        for filename in ('z.log', 'a.log'):
            (boundary / filename).write_text(
                'WARN WARN PRIVATE\nclean\nWARN PRIVATE',
                encoding='utf-8',
            )
        config = load_source_check(tmp_path, 'logs')
        before = snapshot_files(tmp_path)
        assert logs.validate(config, artifact_root) == [
            f'{filename}:{line}: {rule}'
            for filename in ('a.log', 'z.log')
            for line in (1, 3)
            for rule in rules
        ]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('error', (OSError, ValueError))
    def test_root_resolution_failures_are_redacted(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        error: type[OSError | ValueError],
        artifact_root: Path | None,
    ) -> None:
        """
        Report inaccessible input roots without exposing exception details.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Shared UTF-8 writer creating the consumer policy.
        error : type[OSError] or type[ValueError]
            Error value or exception class injected by the scenario.
        artifact_root : Path | None
            Explicit artifact directory, or None to use the consumer root.
        """
        write_file(
            'popo.toml',
            '[logs]\ninclude=["*.log"]\npatterns={warning="WARNING"}',
        )
        config = load_source_check(tmp_path, 'logs')

        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'resolve',
            autospec=True,
            side_effect=error('PRIVATE ROOT'),
        ) as resolve:
            assert logs.validate(config, artifact_root) == [
                'cannot resolve selected input root',
            ]
        resolve.assert_called_once_with(artifact_root or config.root)
        assert snapshot_files(tmp_path) == before


# !SECTION
