"""
:mod:`tests.integration.test_i_artifact_report` module.

Integration tests for offline artifact-report CLI behavior.

Notes
-----
Exercise offline report CLI boundaries and redacted failures.
"""

import json
import subprocess
from pathlib import Path

import pytest

from popo.cli import main
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter
from tests.support.release_contracts import artifact

# SECTION: TESTS


class TestArtifactReportCLI:
    """Keep offline artifact reports read-only and verification explicit."""

    @pytest.mark.parametrize('standalone', (False, True))
    def test_report_is_readonly(
        self,
        artifact_inputs: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        standalone: bool,
    ) -> None:
        """
        Read supplied files without native tools, writes, or configuration
        merging.

        Parameters
        ----------
        artifact_inputs : pathlib.Path
            Synthetic captured plist and signing-detail files beneath an
            isolated consumer root.
        monkeypatch : pytest.MonkeyPatch
            Restore temporary process, environment, or adapter overrides after
            the case.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        standalone : bool
            Use authoritative popo.toml settings instead of embedded
            pyproject.toml policy.
        """
        root = artifact_inputs.parent
        if standalone:
            policy = (root / 'pyproject.toml').read_text()
            PolicyWriter(FileWriter(root), 'popo.toml')(policy)
            (root / 'pyproject.toml').write_text('PRIVATE invalid TOML')
        before = snapshot_files(root)

        def forbidden(*args: object, **kwargs: object) -> None:
            """
            Reject any native or Git subprocess during offline reporting.

            Parameters
            ----------
            *args : object
                Positional subprocess arguments intercepted by this
                always-failing guard.
            **kwargs : object
                Keyword subprocess options intercepted by this always-failing
                guard.

            Raises
            ------
            pytest.fail.Exception
                Always raised when an offline command attempts a subprocess.
            """
            pytest.fail('Offline report must not launch processes')

        monkeypatch.setattr(subprocess, 'Popen', forbidden)
        args = [
            'apple-artifact-report',
            '--root',
            str(root),
            '--input-root',
            str(artifact_inputs),
            '--info',
            'Info.plist',
            '--entitlements',
            'entitlements.plist',
            '--signature-details',
            'signature.txt',
            '--variant',
            'local',
            '--signature-verified',
        ]
        assert main(args) == 0
        output = capsys.readouterr()
        assert json.loads(output.out) == artifact()
        assert output.err == ''
        assert snapshot_files(root) == before
        (artifact_inputs / 'Info.plist').write_bytes(
            b'<?xml version="1.0"?><plist><dict><PRIVATE>',
        )
        assert main(args) == 1
        output = capsys.readouterr()
        assert output.out == ''
        assert 'PRIVATE' not in output.err
        assert str(root) not in output.err
        (artifact_inputs / 'Info.plist').unlink()
        assert main(args) == 1
        assert capsys.readouterr().out == ''

    def test_verification_claim_is_explicit(
        self,
        artifact_inputs: Path,
    ) -> None:
        """
        Reject missing verification assertion with argument-usage status two.

        Parameters
        ----------
        artifact_inputs : pathlib.Path
            Synthetic captured plist and signing-detail files beneath an
            isolated consumer root.
        """
        args = [
            'apple-artifact-report',
            '--root',
            str(artifact_inputs.parent),
            '--info',
            'Captured/Info.plist',
            '--entitlements',
            'Captured/entitlements.plist',
            '--signature-details',
            'Captured/signature.txt',
            '--variant',
            'local',
        ]
        with pytest.raises(SystemExit) as error:
            main(args)
        assert error.value.code == 2
        assert main([*args, '--signature-verified']) == 0


# !SECTION
