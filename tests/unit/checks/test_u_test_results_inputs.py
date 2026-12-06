"""
:mod:`tests.unit.checks.test_u_test_results_inputs` module.

Exercise confined result selection, explicit overrides, and private
diagnostics.
"""

import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.checks.test_results import validate
from popo.config.test_results import TestResultsConfig as ResultConfig
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestDirectResultConfiguration:
    """Fail safely when direct callers bypass loader and CLI guarantees."""

    def test_conflicting_overrides_fail_before_discovery(
        self,
        tmp_path: Path,
        native_result_config: ResultConfig,
    ) -> None:
        """
        Do not inspect artifacts when root and summary overrides conflict.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        native_result_config : ResultConfig
            Isolated test-result policy and report-writing helpers.
        """
        before = snapshot_files(tmp_path)
        with (
            patch.object(Path, 'resolve', autospec=True) as resolve,
            patch.object(Path, 'read_text', autospec=True) as read,
            patch('popo.checks.test_results.discover', autospec=True) as discover,
        ):
            assert validate(
                native_result_config,
                tmp_path,
                tmp_path / 'missing.json',
            ) == [
                'choose either a result root or a single summary',
            ]
        resolve.assert_not_called()
        read.assert_not_called()
        discover.assert_not_called()
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('selection', ('default', 'root', 'summary'))
    @pytest.mark.parametrize('error_type', (OSError, ValueError))
    def test_root_resolution_errors_are_redacted(
        self,
        tmp_path: Path,
        native_result_config: ResultConfig,
        error_type: type[Exception],
        selection: str,
    ) -> None:
        """
        Report unusable artifact roots without disclosing exception text.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        native_result_config : ResultConfig
            Isolated test-result policy and report-writing helpers.
        error_type : type[Exception]
            Exception class injected into the inspected operation.
        selection : str
            Default root, explicit artifact root or explicit summary path.
        """
        root = tmp_path / 'artifacts' if selection == 'root' else None
        summary = tmp_path / 'summary.json' if selection == 'summary' else None
        selected = (
            summary.absolute().parent
            if summary is not None
            else root or native_result_config.inputs.root
        )
        before = snapshot_files(tmp_path)
        with (
            patch.object(
                Path,
                'resolve',
                autospec=True,
                side_effect=error_type('PRIVATE'),
            ) as resolve,
            patch.object(Path, 'read_text', autospec=True) as read,
            patch('popo.checks.test_results.discover', autospec=True) as discover,
        ):
            assert validate(native_result_config, root, summary) == [
                'cannot resolve selected result root',
            ]
        resolve.assert_called_once_with(selected)
        read.assert_not_called()
        discover.assert_not_called()
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('valid_json', (False, True))
    def test_unsupported_adapter_preserves_json_error_precedence(
        self,
        tmp_path: Path,
        native_result_config: ResultConfig,
        valid_json: bool,
    ) -> None:
        """
        Reject unknown adapters without hiding malformed JSON evidence.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        native_result_config : ResultConfig
            Isolated test-result policy and report-writing helpers.
        valid_json : bool
            Whether the report contains syntactically valid JSON.
        """
        (tmp_path / 'report.json').write_text(
            '{}' if valid_json else '{PRIVATE',
            encoding='utf-8',
        )
        config = replace(native_result_config, adapter='unknown')
        expected = (
            'unsupported test-result adapter'
            if valid_json
            else 'invalid test-result JSON'
        )
        before = snapshot_files(tmp_path)
        assert validate(config) == [f'report.json: {expected}']
        assert snapshot_files(tmp_path) == before


class TestResultInputs:
    """Keep artifact selection explicit, confined and read-only."""

    @pytest.mark.parametrize(
        'bad_report,expected',
        [
            pytest.param({}, ('malformed native test counts',), id='malformed'),
            pytest.param(
                {
                    'totalTestCount': 1,
                    'passedTests': 0,
                    'failedTests': 1,
                    'skippedTests': 0,
                },
                (
                    'minimum-passed acceptance threshold not satisfied',
                    'maximum-failed acceptance threshold not satisfied',
                ),
                id='failed',
            ),
        ],
    )
    def test_all_selected_reports_must_pass(
        self,
        tmp_path: Path,
        native_result_config: ResultConfig,
        passing_result_summary: dict[str, object],
        bad_report: dict[str, int],
        expected: tuple[str, ...],
    ) -> None:
        """
        A clean sibling cannot hide malformed or failed result evidence.

        Parameters
        ----------
        tmp_path : Path
            Pytest-managed directory containing only disposable consumer
            inputs.
        native_result_config : ResultConfig
            Fresh loaded policy selecting JSON reports in this consumer root.
        passing_result_summary : dict[str, object]
            Fresh accepted native-summary mapping, isolated per scenario.
        bad_report : dict[str, int]
            Malformed or internally consistent failed summary beside a pass.
        expected : tuple[str, ...]
            Complete bad-report findings, in their expected order.
        """
        (tmp_path / 'good.json').write_text(
            json.dumps(passing_result_summary),
            encoding='utf-8',
        )
        (tmp_path / 'bad.json').write_text(json.dumps(bad_report), encoding='utf-8')
        before = snapshot_files(tmp_path)
        assert validate(native_result_config) == [
            f'bad.json: {message}' for message in expected
        ]
        assert snapshot_files(tmp_path) == before

    def test_single_summary_is_literal_and_does_not_read_siblings(
        self,
        tmp_path: Path,
        native_result_config: ResultConfig,
        passing_result_summary: dict[str, object],
        write_file: FileWriter,
    ) -> None:
        """
        Escape filename glob characters and honor only the explicit report.

        Parameters
        ----------
        tmp_path : Path
            Pytest-managed directory containing only disposable consumer
            inputs.
        native_result_config : ResultConfig
            Fresh loaded policy selecting JSON reports in this consumer root.
        passing_result_summary : dict[str, object]
            Fresh accepted native-summary mapping, isolated per scenario.
        write_file : FileWriter
            Shared UTF-8 writer creating report fixtures.
        """
        selected = write_file('summary[1].json', json.dumps(passing_result_summary))
        write_file('summary1.json', 'PRIVATE invalid JSON')
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            assert validate(native_result_config, summary=selected) == []
        read.assert_called_once_with(selected, encoding='utf-8')
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'case',
        ('missing', 'invalid-json', 'invalid-utf8', 'escaped'),
    )
    @pytest.mark.parametrize('selection', ('default', 'root'))
    def test_unusable_evidence_fails_closed(
        self,
        tmp_path: Path,
        native_result_config: ResultConfig,
        symlink: Callable[[Path, Path], None],
        case: str,
        selection: str,
    ) -> None:
        """
        Reject missing, malformed or escaping evidence.

        Parameters
        ----------
        tmp_path : Path
            Pytest-managed directory containing only disposable consumer
            inputs.
        native_result_config : ResultConfig
            Fresh loaded policy selecting JSON reports in this consumer root.
        symlink : collections.abc.Callable[[pathlib.Path, pathlib.Path], None]
            Capability-aware link creator that preserves unexpected errors.
        case : str
            Independent missing, malformed, unreadable or escaping input
            scenario.
        selection : str
            Use the configured root or override the parent configuration root.
        """
        root = tmp_path / 'results'
        root.mkdir()
        config = native_result_config
        if selection == 'default':
            config = replace(config, inputs=replace(config.inputs, root=root))
        path = root / 'summary.json'
        if case == 'invalid-json':
            path.write_text('{PRIVATE', encoding='utf-8')
        elif case == 'invalid-utf8':
            path.write_bytes(b'\xff')
        elif case == 'escaped':
            outside = tmp_path / 'outside.json'
            outside.write_bytes(b'\xffPRIVATE report')
            symlink(path, outside)
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            findings = validate(config, root=root if selection == 'root' else None)
        if case in ('missing', 'escaped'):
            read.assert_not_called()
        else:
            read.assert_called_once_with(path, encoding='utf-8')
        expected = {
            'missing': ['no inputs match: *.json'],
            'invalid-json': ['summary.json: invalid test-result JSON'],
            'invalid-utf8': ['summary.json: cannot read UTF-8 input'],
            'escaped': [
                'summary.json: input escapes selected root',
                'no inputs match: *.json',
            ],
        }
        assert findings == expected[case]
        assert 'PRIVATE' not in str(findings)
        assert snapshot_files(tmp_path) == before


# !SECTION
