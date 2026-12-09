"""
:mod:`tests.unit.test_u_cli` module.

Unit tests for :mod:`popo.cli`.

Notes
-----
Verify dispatch and configuration failures without executing checkers.
"""

from pathlib import Path
from unittest.mock import Mock

import pytest

from popo import cli
from popo._parser import create_parser
from popo.config import ConfigurationError
from popo.reporting import CheckResult

# SECTION: TESTS


class TestCliDispatch:
    """Keep command status, reporting, and the parser compatibility export."""

    def test_parser_export_is_the_argument_builder(self) -> None:
        """Preserve the established CLI parser construction entry point."""
        assert cli.create_parser is create_parser

    @pytest.mark.parametrize(
        'failures,status,output',
        (
            ((), 0, 'PASS: fixture documentation passed\n'),
            (('fixture diagnostic',), 1, 'FAIL: fixture diagnostic\n'),
        ),
    )
    def test_native_result_status_and_streams(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        failures: tuple[str, ...],
        status: int,
        output: str,
    ) -> None:
        """
        Dispatch once and report the adapter result without filesystem reads.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer root passed to argument parsing and the mocked adapter.
        monkeypatch : pytest.MonkeyPatch
            Restore native dispatch after the scenario.
        capsys : pytest.CaptureFixture[str]
            Capture standard output and error independently.
        failures : tuple[str, ...]
            Adapter diagnostics supplied independently of checker execution.
        status : int
            Expected public command status.
        output : str
            Complete expected text report, including the final newline.
        """
        invoke = Mock(
            return_value=CheckResult(
                'check-docs',
                failures,
                'fixture documentation passed',
            ),
        )
        monkeypatch.setattr(cli, '_invoke', invoke)
        assert cli.main(['check-docs', '--root', str(tmp_path)]) == status
        invoke.assert_called_once()
        args = invoke.call_args.args[0]
        assert args.command == 'check-docs'
        assert args.root == tmp_path
        captured = capsys.readouterr()
        assert captured.out == output
        assert captured.err == ''
        assert list(tmp_path.iterdir()) == []

    def test_configuration_failure_is_a_reported_result(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Convert an owned configuration error to status one and a text report.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer root passed to the mocked native adapter.
        monkeypatch : pytest.MonkeyPatch
            Restore dispatch after injecting a configuration failure.
        capsys : pytest.CaptureFixture[str]
            Capture standard output and error independently.
        """
        invoke = Mock(side_effect=ConfigurationError('invalid fixture policy'))
        monkeypatch.setattr(cli, '_invoke', invoke)
        assert cli.main(['check-docs', '--root', str(tmp_path)]) == 1
        invoke.assert_called_once()
        captured = capsys.readouterr()
        assert captured.out == 'FAIL: configuration: invalid fixture policy\n'
        assert captured.err == ''


# !SECTION
