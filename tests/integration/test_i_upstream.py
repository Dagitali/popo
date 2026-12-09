"""
:mod:`tests.integration.test_i_upstream` module.

Integration tests for upstream governance CLI dispatch and reporting.

Notes
-----
Exercise upstream command selection, JSON reporting, and aggregate failures.
"""

import hashlib
import json
from pathlib import Path

import pytest

from popo.cli import main
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestUpstreamCLI:
    """Verify generic reports and profiles through the public parser."""

    @pytest.mark.parametrize(
        'command',
        (
            ('check-upstream-manifests',),
            ('check-all',),
            ('upstream', 'validate'),
            ('upstream', 'status'),
            ('upstream', 'check'),
            ('upstream', 'diff'),
        ),
        ids=('individual', 'aggregate', 'validate', 'status', 'check', 'diff'),
    )
    @pytest.mark.parametrize('report', ('text', 'json'))
    @pytest.mark.parametrize('state', ('baseline', 'drift', 'invalid-manifest'))
    def test_public_dispatch_and_drift(
        self,
        upstream_consumer: Path,
        capsys: pytest.CaptureFixture[str],
        command: tuple[str, ...],
        report: str,
        state: str,
    ) -> None:
        """
        Keep success, failure, reporting, and read-only contracts consistent.

        Keep metadata, drift, privacy, and reporting contracts distinct.
        Each state starts with an independent consumer. Mutations follow a
        successful invocation so later calls must reread edited inputs.
        Malformed manifests remain invalid even after copied bytes drift,
        while metadata-only validation deliberately accepts checksum drift.
        Diff output includes expected and observed digests without exposing
        private file contents.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Disposable configured consumer with explicit upstream policy.
        capsys : pytest.CaptureFixture[str]
            Captured public CLI output streams.
        command : tuple[str, ...]
            Direct or aggregate entry point, or the requested read-only
            governance operation.
        report : str
            Shared text or structured JSON report format.
        state : str
            Valid baseline, checksum drift, or a malformed manifest combined
            with checksum drift, selected independently for every command.
        """
        arguments = [*command, '--root', str(upstream_consumer), '--format', report]
        if state != 'baseline':
            before = snapshot_files(upstream_consumer)
            assert main(arguments) == 0
            capsys.readouterr()
            assert snapshot_files(upstream_consumer) == before
            (upstream_consumer / 'copies/tool.txt').write_bytes(b'PRIVATE LEDGER')
        if state == 'invalid-manifest':
            (upstream_consumer / 'copies/upstream.json').write_text('{}')
        metadata_only = command == ('upstream', 'validate')
        diagnostics = []
        if state == 'invalid-manifest':
            diagnostics = [
                'copies/upstream.json: invalid upstream manifest v2 schema '
                '(or unsupported version)',
                'copies/tool.txt: copied file is not covered by an upstream manifest',
            ]
        elif state == 'drift' and not metadata_only:
            message = 'copies/upstream.json: files/0: local SHA-256 mismatch'
            if command == ('upstream', 'diff'):
                expected = hashlib.sha256(b'original\n').hexdigest()
                observed = hashlib.sha256(b'PRIVATE LEDGER').hexdigest()
                message += f'; expected {expected}; observed {observed}'
            diagnostics = [message]
        passed = not diagnostics
        summary = (
            'upstream schema, provenance, paths, and customization reviews passed'
            if metadata_only
            else 'upstream manifests, local checksums, and customization reviews passed'
        )
        before = snapshot_files(upstream_consumer)
        assert main(arguments) == int(not passed)
        output = capsys.readouterr()
        assert output.err == ''
        assert 'PRIVATE LEDGER' not in output.out
        assert str(upstream_consumer) not in output.out
        if report == 'json':
            label = ' '.join(command)
            assert json.loads(output.out) == {
                'schema_version': 1,
                'command': label,
                'passed': passed,
                'checks': [
                    {
                        'check': 'check-upstream-manifests'
                        if command == ('check-all',)
                        else label,
                        'passed': passed,
                        'diagnostics': [
                            {'severity': 'error', 'message': message}
                            for message in diagnostics
                        ],
                        'summary': summary if passed else '',
                    },
                ],
            }
        elif diagnostics:
            assert output.out == ''.join(
                f'FAIL: {message}\n' for message in diagnostics
            )
        else:
            text_summary = (
                'all configured repository checks passed'
                if command == ('check-all',)
                else summary
            )
            assert output.out == f'PASS: {text_summary}\n'
        assert snapshot_files(upstream_consumer) == before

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
