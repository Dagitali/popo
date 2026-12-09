# test_u_safety.py
# Deterministic static safety regressions; never install npm dependencies.
"""
:mod:`tests.unit.checks.test_u_safety` module.

Unit tests for :mod:`popo.checks.safety`.

Notes
-----
Exercise workflow trust boundaries and bounded approval exceptions.
"""

from collections.abc import Callable
from datetime import date
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from popo.checks.safety import validate
from popo.config.safety import SafetyConfig, SafetyException
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestWorkflowSafety:
    """Test event shapes, dangerous scripts, and bounded exceptions."""

    @pytest.mark.parametrize(
        'checkout',
        (False, True),
        ids=('no-checkout', 'head-checkout'),
    )
    @pytest.mark.parametrize('trigger', ('pull_request_target', 'workflow_run'))
    @pytest.mark.parametrize(
        'present,expiry,states',
        (
            (True, date(2026, 10, 7), ()),
            (True, date(2026, 10, 8), ()),
            (True, date(2026, 10, 6), ('expired',)),
            (False, date(2026, 10, 8), ('unused',)),
            (False, date(2026, 10, 6), ('unused', 'expired')),
        ),
    )
    def test_exception_lifecycle_never_allows_privileged_checkout(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        trigger: str,
        present: bool,
        expiry: date,
        states: tuple[str, ...],
        checkout: bool,
    ) -> None:
        """
        Retire stale exceptions without approving privileged head checkout.

        Reject expired reviews, including after the trigger disappears. Active
        trigger exceptions never authorize checking out untrusted pull-request
        head data. The expiry date remains inclusive, and checkout findings
        follow expired-review diagnostics when a privileged trigger is present.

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
            Expected ordered audit states before any checkout finding.
        checkout : bool
            Include a direct pull-request-head checkout in the workflow body.
        """
        source = f'on: {trigger if present else 'push'}'
        if checkout:
            source += (
                '\njobs: {ci: {steps: [{uses: "actions/checkout@revision", '
                'with: {ref: "${{ github.event.pull_request.head.sha }}"}}]}}'
            )
        write_file('ci.yml', source)
        exception = SafetyException(
            'ci.yml',
            trigger,
            'team',
            'review',
            'owner',
            expiry,
        )
        config = SafetyConfig(tmp_path, workflows=('ci.yml',), exceptions=(exception,))
        expected = [f'ci.yml: {state} {trigger} exception' for state in states]
        if present and checkout:
            expected.append('ci.yml: privileged checkout of pull-request head')
        before = snapshot_files(tmp_path)
        assert validate(config, today=date(2026, 10, 7)) == expected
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
        before = snapshot_files(tmp_path)
        assert validate(SafetyConfig(tmp_path, workflows=('*.yml',))) == [
            'no safety workflows match: *.yml',
        ]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'data',
        (b'on: push', b'\xffPRIVATE'),
        ids=('readable', 'undecodable'),
    )
    def test_symlink_escape(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        symlink: Callable[[Path, Path], None],
        data: bytes,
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
        data : bytes
            Readable or undecodable target bytes that must remain unopened.
        """
        outside = write_file('outside.yml', '')
        outside.write_bytes(data)
        root = tmp_path / 'consumer'
        root.mkdir()
        symlink(root / 'ci.yml', outside)
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'open',
            autospec=True,
            side_effect=AssertionError('escaping workflow must not be opened'),
        ) as opened:
            assert validate(SafetyConfig(root, workflows=('ci.yml',))) == [
                'ci.yml: path escapes repository: ci.yml',
            ]
        opened.assert_not_called()
        assert (root / 'ci.yml').is_symlink()
        assert (root / 'ci.yml').resolve() == outside
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'source,messages',
        [
            pytest.param(source, messages, id=label)
            for source, label, messages in (
                ('on: pull_request', 'pull-request', ()),
                ('[]', 'non-mapping', ('workflow must be a mapping',)),
                (
                    'on: [push, pull_request_target]',
                    'mixed-privileged-events',
                    ('privileged trigger pull_request_target needs exception',),
                ),
                (
                    'on: {workflow_run: {workflows: [CI]}}',
                    'workflow-run-map',
                    ('privileged trigger workflow_run needs exception',),
                ),
                (
                    'on: pull_request_target',
                    'pull-request-target',
                    ('privileged trigger pull_request_target needs exception',),
                ),
                (
                    'on: pull_request\non: push',
                    'duplicate-events',
                    ('duplicate YAML key: on',),
                ),
                ('on: [', 'invalid-yaml', None),
                (
                    'on: null',
                    'null-events',
                    ('workflow on must be a string, list, or mapping',),
                ),
                (
                    'on: [false]',
                    'non-string-event',
                    ('workflow event list must contain strings',),
                ),
                (
                    'on: push\njobs: {ci: {steps: '
                    '[{run: "echo ${{ github.event.issue.title }}"}]}}',
                    'direct-interpolation',
                    ('event data interpolated directly into run',),
                ),
                (
                    'on: push\njobs: {ci: {steps: [{run: "echo $TITLE", '
                    'env: {TITLE: "${{ github.event.issue.title }}"}}]}}',
                    'environment-indirection',
                    (),
                ),
                (
                    'on: workflow_call\njobs: {ci: {steps: '
                    '[{run: "${{ inputs.command }}"}]}}',
                    'trusted-workflow-input',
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
        write_file('ci.yml', source)
        original = snapshot_files(tmp_path)
        failures = validate(SafetyConfig(tmp_path, workflows=('ci.yml',)))
        if messages is None:
            with pytest.raises(yaml.YAMLError) as error:
                yaml.safe_load(source)
            assert failures == [f'ci.yml: {error.value}']
        else:
            assert failures == [f'ci.yml: {message}' for message in messages]
        assert snapshot_files(tmp_path) == original


# !SECTION
