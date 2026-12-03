"""
:mod:`tests.integration.test_i_upstream` module.

Exercise upstream command selection, JSON reporting, and aggregate failures.
"""

import json
from pathlib import Path

import pytest

from popo.cli import main
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestUpstreamCLI:
    """Verify generic reports and profiles through the public parser."""

    @pytest.mark.parametrize('command', ('check-upstream-manifests', 'check-all'))
    @pytest.mark.parametrize('report', ('text', 'json'))
    def test_public_dispatch_and_drift(
        self,
        upstream_consumer: Path,
        capsys: pytest.CaptureFixture[str],
        command: str,
        report: str,
    ) -> None:
        """
        Keep success, failure, reporting, and read-only contracts consistent.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Disposable consumer with explicit upstream policy.
        capsys : pytest.CaptureFixture[str]
            Captured public output streams.
        command : str
            Direct or aggregate entry point.
        report : str
            Text or structured report format.
        """
        arguments = [command, '--root', str(upstream_consumer), '--format', report]
        before = snapshot_files(upstream_consumer)
        assert main(arguments) == 0
        output = capsys.readouterr().out
        if report == 'json':
            assert json.loads(output)
        assert snapshot_files(upstream_consumer) == before
        (upstream_consumer / 'copies/tool.txt').write_text('PRIVATE LEDGER')
        assert main(arguments) == 1
        output = capsys.readouterr()
        assert 'PRIVATE LEDGER' not in output.out + output.err
        assert 'SHA-256 mismatch' in output.out + output.err

    @pytest.mark.parametrize('operation', ('validate', 'status', 'check', 'diff'))
    @pytest.mark.parametrize('report', ('text', 'json'))
    def test_nested_operations(
        self,
        upstream_consumer: Path,
        capsys: pytest.CaptureFixture[str],
        operation: str,
        report: str,
    ) -> None:
        """
        Keep metadata, drift, privacy, and reporting contracts distinct.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Disposable configured consumer.
        capsys : pytest.CaptureFixture[str]
            Captured CLI streams.
        operation : str
            Requested read-only governance operation.
        report : str
            Shared text or JSON report format.
        """
        arguments = [
            'upstream',
            operation,
            '--root',
            str(upstream_consumer),
            '--format',
            report,
        ]
        assert main(arguments) == 0
        capsys.readouterr()
        (upstream_consumer / 'copies/tool.txt').write_text('PRIVATE LEDGER')
        before = snapshot_files(upstream_consumer)
        assert main(arguments) == (0 if operation == 'validate' else 1)
        output = capsys.readouterr()
        assert 'PRIVATE LEDGER' not in output.out + output.err
        if operation == 'diff':
            assert 'expected' in output.out and 'observed' in output.out
        if report == 'json':
            assert json.loads(output.out)['command'] == f'upstream {operation}'
        assert snapshot_files(upstream_consumer) == before
        (upstream_consumer / 'copies/upstream.json').write_text('{}')
        assert main(arguments) == 1

    def test_profile_selection(
        self,
        upstream_consumer: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Select governance explicitly without running unrelated checks.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Disposable consumer with a dedicated governance profile.
        capsys : pytest.CaptureFixture[str]
            Captured explanation and check output.
        """
        with (upstream_consumer / 'popo.toml').open('a') as stream:
            stream.write(
                '\n[profiles.governance]\nchecks=["check-upstream-manifests"]\n',
            )
        assert (
            main(
                [
                    'explain',
                    '--root',
                    str(upstream_consumer),
                    '--profile',
                    'governance',
                ],
            )
            == 0
        )
        assert 'check-upstream-manifests' in capsys.readouterr().out
        assert (
            main(
                [
                    'check-all',
                    '--root',
                    str(upstream_consumer),
                    '--profile',
                    'governance',
                ],
            )
            == 0
        )


# !SECTION
