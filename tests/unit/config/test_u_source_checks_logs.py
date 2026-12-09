"""
:mod:`tests.unit.config.test_u_source_checks_logs` module.

Unit tests for :mod:`popo.config.source_checks`.

Notes
-----
Reject malformed named log patterns and multiline literal configuration.
"""

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.config import ConfigurationError
from popo.config.source_checks import SourceCheckConfig, load_source_check
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: TESTS


@pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
class TestLogConfiguration:
    """Validate log pattern settings independently of checker execution."""

    @pytest.mark.parametrize(
        'patterns',
        (
            pytest.param('{}', id='empty-table'),
            pytest.param('{ bad = "" }', id='empty-literal'),
            pytest.param('{ "bad\\nID" = "x" }', id='multiline-rule-name'),
            *(
                pytest.param(
                    '{warning='
                    + json.dumps(
                        'WARNING' + separator + ('' if trailing else 'PRIVATE'),
                    )
                    + '}',
                    id=f'{label}-{'trailing' if trailing else 'embedded'}',
                )
                for label, separator in (
                    ('lf', '\n'),
                    ('cr', '\r'),
                    ('crlf', '\r\n'),
                    ('vertical-tab', '\v'),
                    ('form-feed', '\f'),
                    ('file-separator', '\x1c'),
                    ('group-separator', '\x1d'),
                    ('record-separator', '\x1e'),
                    ('next-line', '\x85'),
                    ('line-separator', '\u2028'),
                    ('paragraph-separator', '\u2029'),
                )
                for trailing in (False, True)
            ),
        ),
    )
    def test_invalid_patterns(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        patterns: str,
    ) -> None:
        """
        Reject empty literals, empty rule tables and malformed rule names.

        Literals must fit within one scanned log line. Embedded and trailing
        separators are rejected for every supported line-break spelling.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Shared UTF-8 writer creating the consumer policy.
        filename : str
            Selected standalone or embedded consumer-policy source.
        patterns : str
            Malformed rule tables, names or single-line literal declarations
            encoded as TOML, including embedded and trailing separators.
        """
        PolicyWriter(write_file, filename, table='logs')(
            'include = ["*.log"]\npatterns = ' + patterns,
        )
        before = snapshot_files(tmp_path)
        expected = 'logs.patterns requires named nonempty single-line literals'
        with pytest.raises(ConfigurationError) as raised:
            load_source_check(tmp_path, 'logs')
        assert str(raised.value) == expected
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'literal',
        ('warning[', 'tool.popo.é😀.*[x]\\path', '\twarning\t'),
        ids=('regex-like', 'unicode-and-namespace', 'surrounding-tabs'),
    )
    def test_valid_patterns_remain_literal(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        literal: str,
    ) -> None:
        """
        Preserve single-line literals without stripping or regex compilation.

        Parameters
        ----------
        tmp_path : Path
            Policy root without log artifacts.
        write_file : FileWriter
            UTF-8 writer creating only the selected consumer policy.
        filename : str
            Selected standalone or embedded consumer-policy source.
        literal : str
            Exact Unicode, regex-like or whitespace-bearing log literal.
        """
        policy = PolicyWriter(write_file, filename, table='logs')(
            'include = ["*.log"]\npatterns = {warning='
            + json.dumps(literal, ensure_ascii=False)
            + '}',
        )
        before = snapshot_files(tmp_path)
        with patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened:
            config = load_source_check(tmp_path, 'logs')
        assert config == SourceCheckConfig(
            tmp_path.resolve(),
            'logs',
            ('*.log',),
            (),
            {'patterns': {'warning': literal}},
        )
        assert [args[0].resolve() for args, _ in opened.call_args_list] == [
            policy.resolve(),
        ]
        assert snapshot_files(tmp_path) == before


# !SECTION
