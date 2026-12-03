# test_u_safety.py
# Deterministic static safety regressions; never install npm dependencies.
"""
:mod:`tests.unit.checks.test_u_safety` module.

Exercise workflow trust boundaries and bounded approval exceptions.
"""

from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest

from popo.checks.safety import validate
from popo.config.safety import SafetyConfig, SafetyException
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestWorkflowSafety:
    """Test event shapes, dangerous scripts, and bounded exceptions."""

    def test_exception_does_not_allow_head_checkout(
        self,
        tmp_path: Path,
        write_file: FileWriter,
    ) -> None:
        """
        Reject direct untrusted checkout despite a trigger exception.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        """
        write_file(
            'ci.yml',
            'on: pull_request_target\njobs: {ci: {steps: '
            '[{uses: "actions/checkout@revision", '
            'with: {ref: "${{ github.event.pull_request.head.sha }}"}}]}}',
        )
        config = SafetyConfig(
            tmp_path,
            workflows=('ci.yml',),
            exceptions=(
                SafetyException(
                    'ci.yml',
                    'pull_request_target',
                    'team',
                    'review',
                    'owner',
                    date(2026, 10, 8),
                ),
            ),
        )
        assert validate(config, today=date(2026, 10, 7)) == [
            'ci.yml: privileged checkout of pull-request head',
        ]

    @pytest.mark.parametrize('trigger', ('pull_request_target', 'workflow_run'))
    @pytest.mark.parametrize(
        'present,expiry,states',
        [
            (True, date(2026, 10, 7), ()),
            (True, date(2026, 10, 6), ('expired',)),
            (False, date(2026, 10, 8), ('unused',)),
            (False, date(2026, 10, 6), ('unused', 'expired')),
        ],
    )
    def test_exception_lifecycle(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        trigger: str,
        present: bool,
        expiry: date,
        states: tuple[str, ...],
    ) -> None:
        """
        Retire stale exceptions and reject expired reviews.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        trigger : str
            Workflow trigger selected for the safety scenario.
        present : bool
            Whether the selected input or evidence field exists.
        expiry : date
            Calendar date used as the approval expiry boundary.
        states : tuple[str, ...]
            Expected ordered audit states.
        """
        write_file('ci.yml', f'on: {trigger if present else 'push'}')
        config = SafetyConfig(
            tmp_path,
            workflows=('ci.yml',),
            exceptions=(
                SafetyException(
                    'ci.yml',
                    trigger,
                    'team',
                    'review',
                    'owner',
                    expiry,
                ),
            ),
        )
        before = snapshot_files(tmp_path)
        assert validate(config, today=date(2026, 10, 7)) == [
            f'ci.yml: {state} {trigger} exception' for state in states
        ]
        assert snapshot_files(tmp_path) == before

    def test_missing_pattern(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Fail closed when configured workflow discovery matches nothing.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        """
        assert validate(SafetyConfig(tmp_path, workflows=('*.yml',))) == [
            'no safety workflows match: *.yml',
        ]

    def test_symlink_escape(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        symlink: Callable[[Path, Path], None],
    ) -> None:
        """
        Reject workflow symlinks that resolve outside the consumer root.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        symlink : Callable[[Path, Path], None]
            Platform-aware fixture creating a symbolic link or skipping
            support.
        """
        outside = write_file('outside.yml', 'on: push')
        root = tmp_path / 'consumer'
        root.mkdir()
        symlink(root / 'ci.yml', outside)
        before = snapshot_files(tmp_path)
        assert validate(SafetyConfig(root, workflows=('ci.yml',))) == [
            'ci.yml: path escapes repository: ci.yml',
        ]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'source,messages',
        [
            pytest.param(source, messages, id=f'{source}-{label}')
            for source, label, messages in (
                ('on: pull_request', '', ()),
                ('[]', 'workflow must be a mapping', ('workflow must be a mapping',)),
                (
                    'on: [push, pull_request_target]',
                    'needs exception',
                    ('privileged trigger pull_request_target needs exception',),
                ),
                (
                    'on: {workflow_run: {workflows: [CI]}}',
                    'needs exception',
                    ('privileged trigger workflow_run needs exception',),
                ),
                (
                    'on: pull_request_target',
                    'needs exception',
                    ('privileged trigger pull_request_target needs exception',),
                ),
                (
                    'on: pull_request\non: push',
                    'duplicate',
                    ('duplicate YAML key: on',),
                ),
                ('on: [', '', None),
                (
                    'on: null',
                    'on must',
                    ('workflow on must be a string, list, or mapping',),
                ),
                (
                    'on: [false]',
                    'event list',
                    ('workflow event list must contain strings',),
                ),
                (
                    'on: push\njobs: {ci: {steps: '
                    '[{run: "echo ${{ github.event.issue.title }}"}]}}',
                    'interpolated',
                    ('event data interpolated directly into run',),
                ),
                (
                    'on: push\njobs: {ci: {steps: [{run: "echo $TITLE", '
                    'env: {TITLE: "${{ github.event.issue.title }}"}}]}}',
                    '',
                    (),
                ),
                (
                    'on: workflow_call\njobs: {ci: {steps: '
                    '[{run: "${{ inputs.command }}"}]}}',
                    '',
                    (),
                ),
            )
        ],
    )
    def test_workflows(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        source: str,
        messages: tuple[str, ...] | None,
    ) -> None:
        """
        Inspect parsed workflows without executing their commands.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        source : str
            Decoded input text to inspect without executing it.
        messages : tuple[str, ...] or None
            Expected ordered error messages or scenario diagnostics. None
            selects a native YAML parser failure instead of policy findings.
        """
        path = write_file('ci.yml', source)
        original = path.read_bytes()
        failures = validate(SafetyConfig(tmp_path, workflows=('ci.yml',)))
        if messages is None:
            assert len(failures) == 1
            assert failures[0].startswith('ci.yml: while parsing ')
        else:
            assert failures == [f'ci.yml: {message}' for message in messages]
        assert path.read_bytes() == original


# !SECTION
