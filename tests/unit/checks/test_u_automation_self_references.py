# tests/unit/checks/test_u_automation_self_references.py
# popo
#
# Responsibilities
# - Verify native self-reference syntax, target safety, and input contracts.
#
# Maintainer Notes
# - Keep consumer trees isolated; do not fetch or execute referenced actions.

"""
:mod:`tests.unit.checks.test_u_automation_self_references` module.

Unit tests for :mod:`popo.checks.automation`.

Notes
-----
Regression coverage for native same-repository automation references.
"""

from collections.abc import Callable
from pathlib import Path
from unittest.mock import call, patch

import pytest

from popo.checks.automation import validate
from popo.config.automation import AutomationConfig
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestSelfReferences:
    """Group isolated regression scenarios for self references."""

    @pytest.mark.parametrize('pins_only', (False, True), ids=('full', 'pins'))
    @pytest.mark.parametrize(
        'reference,inputs,message,contract_only',
        (
            ('$/actions/test', 'required: value', None, False),
            ('$/actions/test/action.yml', 'required: value', None, False),
            (
                '$/actions/test@main',
                'required: value',
                'invalid self-repository reference: $/actions/test@main',
                False,
            ),
            (
                '$/../outside',
                'required: value',
                'invalid self-repository reference: $/../outside',
                False,
            ),
            (
                '$/actions/missing',
                'required: value',
                'missing local automation target: $/actions/missing',
                False,
            ),
            ('$/actions/test', 'unknown: value', "unknown inputs: ['unknown']", True),
            ('$/actions/test', '', 'missing required input: required', True),
            (
                '$/actions/escape',
                'required: value',
                'path escapes repository: {link}',
                False,
            ),
            ('$/', '', 'invalid self-repository reference: $/', False),
        ),
    )
    def test_native_self_contracts(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        symlink: Callable[[Path, Path], None],
        reference: str,
        inputs: str,
        message: str | None,
        contract_only: bool,
        pins_only: bool,
    ) -> None:
        """
        Validate syntax, containment, targets, and supplied action inputs.

        Each case writes only within pytest's temporary tree. An escaping
        symlink targets a sibling of the consumer root, with both owned by
        this test. Validation leaves source and target bytes intact and never
        reads outside the consumer root. Read the caller exactly once; only
        full validation of an existing self target may read its metadata, once.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 consumer files beneath the test directory.
        symlink : Callable[[Path, Path], None]
            Platform-aware fixture creating a symbolic link or skipping
            support.
        reference : str
            Automation reference resolved against the consumer repository.
        inputs : str
            Input selection or declarations supplied to the scenario.
        message : str or None
            Exact diagnostic template, or None for a valid contract.
        contract_only : bool
            Whether the finding applies only during full input validation.
        pins_only : bool
            Check syntax and target safety while skipping input contracts.
        """
        root = tmp_path / 'consumer'
        link = root / 'actions/escape'
        outside = tmp_path / 'outside'
        action = write_file(
            'consumer/actions/test/action.yml',
            'name: Test\ndescription: Test\ninputs:\n'
            '  required: {required: true}\nruns:\n'
            '  using: composite\n  steps: [{run: echo ok, shell: bash}]\n',
        )
        if reference == '$/actions/escape':
            outside.mkdir()
            (outside / 'action.yml').write_bytes(b'\xffPRIVATE outside action')
            symlink(link, outside)
        caller = write_file(
            'consumer/.github/workflows/probe.yml',
            'jobs:\n  probe:\n'
            f'    steps: [{{uses: "{reference}", with: {{{inputs}}}}}]',
        )
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            failures = validate(AutomationConfig(root), pins_only=pins_only)
        assert failures == (
            []
            if message is None or (pins_only and contract_only)
            else [f'{caller}: {message.format(link=link)}']
        )
        sources = [caller]
        if not pins_only and reference in (
            '$/actions/test',
            '$/actions/test/action.yml',
        ):
            sources.append(action)
        assert read.call_args_list == [
            call(source, encoding='utf-8') for source in sources
        ]
        assert snapshot_files(tmp_path) == before
        if reference == '$/actions/escape':
            assert link.is_symlink()
            assert link.readlink() == outside


# !SECTION
