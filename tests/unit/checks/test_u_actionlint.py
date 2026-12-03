# tests/unit/checks/test_u_actionlint.py
# popo
#
# Responsibilities
# - Verify parsed-value normalization preserves scripts and YAML anchors.
#
# Maintainer Notes
# - Keep adaptation independent of tool installation and hosted execution.

"""
:mod:`tests.unit.checks.test_u_actionlint` module.

Unit coverage for the temporary actionlint source view.
"""

import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

from popo.checks.actionlint import _normalize, run
from popo.config.automation import AutomationConfig
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestActionlintFailures:
    """Reject invalid invocations before launching any external validator."""

    @pytest.mark.parametrize(
        ('paths', 'command', 'message'),
        [([], 'actionlint', 'no workflows'), (['ci.yml'], '', 'must not be empty')],
    )
    def test_invalid_selection(
        self,
        tmp_path: Path,
        paths: list[str],
        command: str,
        message: str,
        write_file: FileWriter,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Return precise selection and command errors without execution.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        paths : list[str]
            Input paths supplied to the scenario.
        command : str
            Command selected for invocation in the scenario.
        message : str
            Expected error message or scenario diagnostic.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        monkeypatch : pytest.MonkeyPatch
            Pytest fixture restoring patched attributes and environment values.
        """
        write_file('ci.yml', 'on: push')
        runner = Mock(
            side_effect=AssertionError('Invalid input must not launch a tool'),
        )
        monkeypatch.setattr(subprocess, 'run', runner)
        with pytest.raises(ValueError, match=message):
            run(tmp_path, paths, command)
        runner.assert_not_called()


class TestActionlintNormalization:
    """Group isolated regression scenarios for actionlint."""

    @pytest.mark.parametrize('count', [2, 32])
    @pytest.mark.parametrize('newline', ['\n', '\r\n'], ids=['lf', 'crlf'])
    def test_multiple_references_preserve_original_spans(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        count: int,
        newline: str,
    ) -> None:
        """
        Replace original character spans without changing adjacent text.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        count : int
            Count supplied to the result-validation scenario.
        newline : str
            Line-ending sequence used in the source input.
        """
        write_file('actions/test/action.yml', 'name: Test')
        source = newline.join(
            [
                '# Unicode ü and 日本語 precede replacement offsets.',
                'jobs:',
                '  check:',
                '    steps:',
                *['      - uses: "$/actions/test"'] * count,
                '      - run: echo "$/actions/test"',
                '',
            ],
        )
        write_file('ci.yml', source)
        before = snapshot_files(tmp_path)
        expected = source.replace(
            'uses: "$/actions/test"',
            'uses: "./actions/test"',
        )
        assert _normalize(source, AutomationConfig(tmp_path)) == expected
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'source',
        [
            'uses: "$/actions/test"\n',
            'ref: &self $/actions/test\nuses: *self\n',
            'uses: >-\n  $/actions/test\n',
        ],
    )
    def test_normalization_uses_yaml_values(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        source: str,
    ) -> None:
        """
        Normalize quoted, aliased, and block values without rewriting scripts.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        source : str
            Decoded input text to inspect without executing it.
        """
        write_file('actions/test/action.yml', 'name: Test')
        script = 'run: |\n  uses: $/actions/test\n'
        before = snapshot_files(tmp_path)
        normalized = _normalize(source + script, AutomationConfig(tmp_path))
        data = yaml.safe_load(normalized)
        assert data['uses'] == './actions/test'
        assert data['run'] == 'uses: $/actions/test\n'
        assert script in normalized
        assert snapshot_files(tmp_path) == before


# !SECTION
