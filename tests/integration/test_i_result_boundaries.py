"""
:mod:`tests.integration.test_i_result_boundaries` module.

Exercise result and architecture commands through public CLI selection.
"""

import json
from pathlib import Path
from typing import Self
from unittest.mock import Mock

import pytest

from popo.cli import main
from tests.support.files import snapshot_files
from tests.support.python_boundaries import PythonBoundaryCase

# SECTION: TESTS


class TestValidationCommands:
    """Verify profiles, redaction and aggregate failure continuation."""

    @pytest.mark.parametrize(
        'command',
        (
            'check-test-results',
            'check-swift-boundaries',
            'check-python-boundaries',
            'check-python-source',
            'check-swift-source',
            'check-logs',
        ),
    )
    def test_absent_configuration_fails(
        self: Self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        command: str,
    ) -> None:
        """
        Do not silently infer policy when the selected domain is absent.

        Parameters
        ----------
        tmp_path : Path
            Pytest-managed directory containing only disposable consumer
            inputs.
        capsys : pytest.CaptureFixture[str]
            Pytest fixture capturing public CLI text or JSON output.
        command : str
            Explicit public validator selected for this consumer scenario.
        """
        before = snapshot_files(tmp_path)
        assert main([command, '--root', str(tmp_path), '--format', 'json']) == 1
        output = capsys.readouterr()
        assert output.err == ''
        report = json.loads(output.out)
        assert report['command'] == command
        assert report['passed'] is False
        assert len(report['checks']) == 1
        check = report['checks'][0]
        assert check['check'] == command
        assert check['passed'] is False
        assert len(check['diagnostics']) == 1
        diagnostic = check['diagnostics'][0]
        assert diagnostic['severity'] == 'error'
        assert 'configuration:' in diagnostic['message']
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'policy,expected',
        [
            pytest.param(
                'checks=["check-test-results","check-swift-boundaries"]\n'
                '[test-results]\nadapter="unknown"\ninclude=["*.json"]',
                (
                    (
                        'check-test-results',
                        'configuration: test-results.adapter must be xcode-summary',
                    ),
                    (
                        'check-swift-boundaries',
                        'configuration: swift-boundaries must be a TOML table',
                    ),
                ),
                id='result-and-boundary',
            ),
            pytest.param(
                'checks=["check-python-source","check-logs"]\n'
                '[python-source]\ninclude=[]\n'
                '[logs]\ninclude=["*.log"]\npatterns={warning="WARNING"}',
                (
                    (
                        'check-python-source',
                        'configuration: python-source.include must not be empty',
                    ),
                    ('check-logs', 'no inputs match: *.log'),
                ),
                id='source-and-logs',
            ),
        ],
    )
    def test_aggregate_continues_after_domain_configuration_failure(
        self: Self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        policy: str,
        expected: tuple[tuple[str, str], ...],
    ) -> None:
        """
        One malformed domain cannot hide other selected diagnostics.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Pytest-managed directory containing only disposable consumer
            inputs.
        capsys : pytest.CaptureFixture[str]
            Pytest fixture capturing public CLI text or JSON output.
        policy : str
            Explicit aggregate selection with an invalid first domain.
        expected : tuple[tuple[str, str], ...]
            Selected commands and their complete failure messages, in order.
        """
        (tmp_path / 'popo.toml').write_text(policy, encoding='utf-8')
        before = snapshot_files(tmp_path)
        assert main(['check-all', '--root', str(tmp_path), '--format', 'json']) == 1
        output = capsys.readouterr()
        assert output.err == ''
        assert json.loads(output.out) == {
            'schema_version': 1,
            'command': 'check-all',
            'passed': False,
            'checks': [
                {
                    'check': command,
                    'passed': False,
                    'diagnostics': [{'severity': 'error', 'message': message}],
                    'summary': '',
                }
                for command, message in expected
            ],
        }
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'options',
        [
            pytest.param(
                ('--summary', 'one.json', '--results-root', '.'),
                id='summary-first',
            ),
            pytest.param(
                ('--results-root', '.', '--summary', 'one.json'),
                id='root-first',
            ),
        ],
    )
    def test_artifact_overrides_are_mutually_exclusive(
        self: Self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        options: tuple[str, ...],
    ) -> None:
        """
        Reject ambiguous input requests before reading policy or artifacts.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        monkeypatch : pytest.MonkeyPatch
            Pytest fixture restoring patched attributes and environment values.
        capsys : pytest.CaptureFixture[str]
            Pytest fixture capturing standard output and error streams.
        options : tuple[str, ...]
            Additional arguments passed to the operation.
        """
        reader = Mock(side_effect=AssertionError('unexpected input read'))
        monkeypatch.setattr(Path, 'read_text', reader)
        monkeypatch.setattr(Path, 'read_bytes', reader)
        with pytest.raises(SystemExit, check=lambda error: error.code == 2):
            main(['check-test-results', '--root', str(tmp_path), *options])
        reader.assert_not_called()
        output = capsys.readouterr()
        assert output.out == ''
        assert 'not allowed with argument' in output.err
        assert '--summary' in output.err
        assert '--results-root' in output.err

    @pytest.mark.parametrize(
        ('source', 'message'),
        (
            pytest.param('struct Rule {}', None, id='allowed'),
            pytest.param(
                'let dependency: Screen',
                'Core.swift:1: core: forbidden symbol Screen',
                id='forbidden-reference',
            ),
        ),
    )
    def test_boundary_profile_and_negative_reference(
        self: Self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        source: str,
        message: str | None,
    ) -> None:
        """
        Run allowed and forbidden profile graphs independently without writes.

        Parameters
        ----------
        tmp_path : Path
            Pytest-managed directory containing only disposable consumer
            inputs.
        capsys : pytest.CaptureFixture[str]
            Pytest fixture capturing public CLI text or JSON output.
        source : str
            Core declaration with or without a forbidden UI reference.
        message : str | None
            Complete boundary finding, or None for an allowed graph.
        """
        (tmp_path / 'popo.toml').write_text(
            '[profiles.layers]\nchecks=["check-swift-boundaries"]\n'
            '[swift-boundaries]\n'
            '[[swift-boundaries.layers]]\nname="core"\ninclude=["Core.swift"]\n'
            'forbidden-layers=["ui"]\n'
            '[[swift-boundaries.layers]]\nname="ui"\ninclude=["UI.swift"]',
            encoding='utf-8',
        )
        (tmp_path / 'Core.swift').write_text(source, encoding='utf-8')
        (tmp_path / 'UI.swift').write_text('struct Screen {}', encoding='utf-8')
        before = snapshot_files(tmp_path)
        args = [
            'check-all',
            '--profile',
            'layers',
            '--root',
            str(tmp_path),
            '--format',
            'json',
        ]
        failed = message is not None
        assert main(args) == int(failed)
        output = capsys.readouterr()
        assert output.err == ''
        assert json.loads(output.out) == {
            'schema_version': 1,
            'command': 'check-all',
            'passed': not failed,
            'checks': [
                {
                    'check': 'check-swift-boundaries',
                    'passed': not failed,
                    'diagnostics': (
                        []
                        if message is None
                        else [
                            {'severity': 'error', 'message': message},
                        ]
                    ),
                    'summary': '' if failed else 'configured Swift boundaries passed',
                },
            ],
        }
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('command', ('check-python-boundaries', 'check-all'))
    def test_python_boundary_selection_and_reporting(
        self,
        python_boundary_case: PythonBoundaryCase,
        capsys: pytest.CaptureFixture[str],
        command: str,
    ) -> None:
        """
        Report the native boundary outcome through direct/aggregate JSON.

        Parameters
        ----------
        python_boundary_case : PythonBoundaryCase
            Isolated Python consumer and complete expected ordered findings.
        capsys : pytest.CaptureFixture[str]
            Pytest fixture capturing standard output and error streams.
        command : str
            Command selected for invocation in the scenario.
        """
        root = python_boundary_case.root
        passed = not python_boundary_case.findings
        before = snapshot_files(root)
        assert main([command, '--root', str(root), '--format', 'json']) == int(
            not passed,
        )
        output = capsys.readouterr()
        assert output.err == ''
        assert json.loads(output.out) == {
            'schema_version': 1,
            'command': command,
            'passed': passed,
            'checks': [
                {
                    'check': 'check-python-boundaries',
                    'passed': passed,
                    'diagnostics': [
                        {'severity': 'error', 'message': message}
                        for message in python_boundary_case.findings
                    ],
                    'summary': 'configured Python boundaries passed' if passed else '',
                },
            ],
        }
        assert snapshot_files(root) == before

    def test_results_use_explicit_artifacts_and_json_reporting(
        self: Self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        One selected report overrides sibling discovery and stays read-only.

        Parameters
        ----------
        tmp_path : Path
            Pytest-managed directory containing only disposable consumer
            inputs.
        capsys : pytest.CaptureFixture[str]
            Pytest fixture capturing public CLI text or JSON output.
        """
        consumer = tmp_path / 'consumer'
        artifacts = tmp_path / 'artifacts'
        consumer.mkdir()
        artifacts.mkdir()
        (consumer / 'popo.toml').write_text(
            '[test-results]\nadapter="xcode-summary"\ninclude=["*.json"]',
        )
        report = artifacts / 'summary.json'
        report.write_text(
            json.dumps(
                {
                    'totalTestCount': 1,
                    'passedTests': 1,
                    'failedTests': 0,
                    'skippedTests': 0,
                },
            ),
        )
        (artifacts / 'unselected.json').write_text('PRIVATE invalid content')
        before = snapshot_files(tmp_path)
        arguments = [
            'check-test-results',
            '--root',
            str(consumer),
            '--summary',
            str(report),
            '--format',
            'json',
        ]
        assert main(arguments) == 0
        assert json.loads(capsys.readouterr().out)['passed']
        assert snapshot_files(tmp_path) == before
        report.write_text('{PRIVATE invalid JSON')
        assert main(arguments) == 1
        output = capsys.readouterr().out
        assert 'PRIVATE' not in output
        assert not json.loads(output)['passed']


# !SECTION
