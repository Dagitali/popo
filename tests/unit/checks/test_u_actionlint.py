# tests/unit/checks/test_u_actionlint.py
# popo
#
# Responsibilities
# - Verify parsed-value normalization preserves scripts and YAML anchors.
# - Reject invalid invocations without tool execution or consumer-file changes.
#
# Maintainer Notes
# - Keep adaptation independent of tool installation and hosted execution.

"""
:mod:`tests.unit.checks.test_u_actionlint` module.

Unit tests for :mod:`popo.checks.actionlint`.

Notes
-----
Test offline selection and parsed-value actionlint source normalization.
"""

from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from popo.checks.actionlint import _normalize, run
from popo.config.automation import AutomationConfig
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestActionlintFailures:
    """Reject invalid invocations before launching any external validator."""

    @pytest.mark.parametrize(
        'paths,command,message',
        (
            pytest.param(
                [],
                'actionlint',
                'no workflows selected for actionlint',
                id='no-workflows',
            ),
            pytest.param(
                ['ci.yml'],
                '',
                'actionlint command must not be empty',
                id='empty-command',
            ),
            pytest.param(
                ['ci.yml'],
                ' \t\n',
                'actionlint command must not be empty',
                id='whitespace-command',
            ),
            pytest.param(
                [],
                '',
                'no workflows selected for actionlint',
                id='selection-before-command',
            ),
        ),
    )
    def test_invalid_selection(
        self,
        tmp_path: Path,
        paths: list[str],
        command: str,
        message: str,
        write_file: FileWriter,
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
            Complete owned diagnostic for invalid selection or command text.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        """
        write_file('ci.yml', 'on: push')
        before = snapshot_files(tmp_path)
        with (
            patch(
                'popo.checks.actionlint.subprocess.run',
                autospec=True,
                side_effect=AssertionError('Invalid input must not launch a tool'),
            ) as runner,
            pytest.raises(ValueError) as error,
        ):
            run(tmp_path, paths, command)
        assert str(error.value) == message
        runner.assert_not_called()
        assert snapshot_files(tmp_path) == before


class TestActionlintNormalization:
    """Preserve source spans and parsed values during normalization."""

    @pytest.mark.parametrize('count', (2, 32))
    @pytest.mark.parametrize('newline', ('\n', '\r\n'), ids=('lf', 'crlf'))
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
            Number of action references with identical replacement targets.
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
        'source,expected',
        (
            pytest.param(
                'uses: "$/actions/test"\n',
                'uses: "./actions/test"\n',
                id='double-quoted',
            ),
            pytest.param(
                'uses: $/actions/test\n',
                'uses: "./actions/test"\n',
                id='plain',
            ),
            pytest.param(
                "uses: '$/actions/test'\n",
                'uses: "./actions/test"\n',
                id='single-quoted',
            ),
            pytest.param(
                'ref: &self $/actions/test\nuses: *self\n',
                'ref: &self "./actions/test"\nuses: *self\n',
                id='alias',
            ),
            pytest.param(
                'uses: >-\n  $/actions/test\n',
                'uses: "./actions/test"\n\n',
                id='folded-scalar',
            ),
        ),
    )
    def test_normalization_uses_yaml_values(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        source: str,
        expected: str,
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
        expected : str
            Complete normalized prefix, retaining anchors and block line
            positions before the unchanged script.
        """
        write_file('actions/test/action.yml', 'name: Test')
        script = 'run: |\n  uses: $/actions/test\n'
        before = snapshot_files(tmp_path)
        normalized = _normalize(source + script, AutomationConfig(tmp_path))
        assert normalized == expected + script
        data = yaml.safe_load(normalized)
        assert data['uses'] == './actions/test'
        assert data['run'] == 'uses: $/actions/test\n'
        assert snapshot_files(tmp_path) == before


# !SECTION
