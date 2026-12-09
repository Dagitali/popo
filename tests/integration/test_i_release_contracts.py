"""
:mod:`tests.integration.test_i_release_contracts` module.

Integration tests for release evidence, artifact checks, and fingerprint CLI
commands.

Notes
-----
Verify public evidence/report CLI selection, redaction, and source binding.
"""

import json
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from popo.cli import main
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: TESTS


class TestReleaseContractCLI:
    """Verify evidence/report dispatch, readiness, selection, and usage."""

    @pytest.mark.parametrize(
        'command',
        ('check-release-evidence', 'check-apple-artifact', 'check-all'),
    )
    @pytest.mark.parametrize('output', ('text', 'json'))
    def test_readonly_cli(
        self,
        release_consumer: Path,
        capsys: pytest.CaptureFixture[str],
        command: str,
        output: str,
    ) -> None:
        """
        Validate independent reports without source or report writes.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        command : str
            Public CLI command selected by the scenario.
        output : str
            Requested public text or JSON reporting format.
        """
        before = snapshot_files(release_consumer)
        args = [command, '--root', str(release_consumer), '--format', output]
        assert main(args) == 0
        result = capsys.readouterr()
        if output == 'json':
            assert json.loads(result.out)['passed'] is True
        assert snapshot_files(release_consumer) == before
        (release_consumer / 'Evidence/candidate.json').write_text('PRIVATE PAYLOAD')
        (release_consumer / 'Reports/export.json').write_text('PRIVATE PAYLOAD')
        assert main(args) == 1
        result = capsys.readouterr()
        assert 'PRIVATE PAYLOAD' not in result.out + result.err
        assert str(release_consumer) not in result.out + result.err

    def test_fingerprint_and_readiness(
        self,
        release_consumer: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Bind readiness to exact clean selected sources and explicit identity.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        """
        base = ['--root', str(release_consumer)]
        assert main(['release-source-fingerprint', *base, '--format', 'json']) == 0
        result = json.loads(capsys.readouterr().out)
        record = json.loads((release_consumer / 'Evidence/candidate.json').read_text())
        assert result == {
            'algorithm': 'git-worktree-v1',
            'sourceDigest': record['sourceDigest'],
        }
        args = [
            'check-release-evidence',
            *base,
            '--record',
            'Evidence/candidate.json',
            '--version',
            '1.2.0',
            '--build',
            '7',
            '--variant',
            'local',
            '--require-ready',
            '--match-source',
        ]
        assert main(args) == 0
        (release_consumer / 'Sources/input.txt').write_text('changed source')
        assert main(args) == 1
        assert main(['release-source-fingerprint', *base, '--require-committed']) == 1
        capsys.readouterr()
        assert main(['release-source-fingerprint', *base]) == 0
        assert len(capsys.readouterr().out.strip()) == 64

    @pytest.mark.parametrize(
        'flags',
        (
            ['--require-ready'],
            ['--version', 'invalid'],
            ['--build', '0'],
            ['--variant', 'unknown'],
            ['--record', '../outside.json'],
            ['--record', '/absolute/private.json'],
        ),
    )
    def test_invalid_expected_evidence(
        self,
        release_consumer: Path,
        flags: list[str],
    ) -> None:
        """
        Fail closed for incomplete readiness requests and unsafe input paths.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        flags : list[str]
            Caller-supplied evidence selection or readiness flags under test.
        """
        assert (
            main(['check-release-evidence', '--root', str(release_consumer), *flags])
            == 1
        )

    @pytest.mark.parametrize(
        'command,flag',
        (
            ('check-release-evidence', '--record'),
            ('check-apple-artifact', '--report'),
        ),
    )
    def test_explicit_reports_do_not_fall_back(
        self,
        release_consumer: Path,
        command: str,
        flag: str,
        symlink: Callable[[Path, Path], None],
    ) -> None:
        """
        Do not silently replace a missing or linked explicitly selected input.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        command : str
            Public CLI command selected by the scenario.
        flag : str
            Explicit record/report selection option for the selected public
            command.
        symlink : collections.abc.Callable[[Path, Path], None]
            Platform-aware creator for caller-owned fixture paths; unsupported
            link operations skip.
        """
        assert (
            main([command, '--root', str(release_consumer), flag, 'missing.json']) == 1
        )
        link = release_consumer / 'linked.json'
        symlink(link, release_consumer / 'Reports/export.json')
        assert (
            main([command, '--root', str(release_consumer), flag, 'linked.json']) == 1
        )

    def test_profiles_and_artifact_variants(
        self,
        release_consumer: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Use standard explicit profiles and reject wrong expected artifact
        modes.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        """
        base = ['--root', str(release_consumer)]
        assert main(['explain', *base, '--profile', 'release-preview']) == 0
        capsys.readouterr()
        assert main(['check-all', *base, '--profile', 'release-preview']) == 0
        assert (
            main(
                [
                    'check-apple-artifact',
                    *base,
                    '--report',
                    'Reports/export.json',
                    '--variant',
                    'cloud',
                ],
            )
            == 1
        )
        assert main(['check-apple-artifact', *base, '--variant', 'unknown']) == 1

    def test_missing_configuration_and_git_are_redacted(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        release_consumer: Path,
    ) -> None:
        """
        Keep source inspection failures at standard status one without raw
        errors.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Per-test temporary directory containing only caller-owned fixture
            inputs.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        """
        empty = tmp_path / 'unconfigured'
        empty.mkdir()
        assert main(['release-source-fingerprint', '--root', str(empty)]) == 1
        (release_consumer / 'Sources/input.txt').unlink()
        # A tracked deletion is still fingerprintable, unlike an absent repository.
        assert (
            main(['release-source-fingerprint', '--root', str(release_consumer)]) == 0
        )
        result = capsys.readouterr()
        assert str(tmp_path) not in result.err

    @pytest.mark.parametrize(
        'command,arguments',
        (
            ('check-release-evidence', ['--build', 'not-an-integer']),
            ('check-apple-artifact', ['--unknown']),
            ('release-source-fingerprint', ['--output', 'must-not-write.json']),
        ),
    )
    def test_cli_usage_exits_two(self, command: str, arguments: list[str]) -> None:
        """
        Reject malformed usage and unsupported writes before validation.

        Parameters
        ----------
        command : str
            Public CLI command selected by the scenario.
        arguments : list[str]
            Additional CLI tokens, including malformed or unsupported usage
            under test.
        """
        with pytest.raises(SystemExit) as result:
            main([command, *arguments])
        assert result.value.code == 2


class TestReleaseEvidenceDraftCLI:
    """Verify explicit draft inputs without stored-record or process access."""

    @pytest.mark.parametrize('standalone', (False, True))
    def test_draft_cli_is_readonly(
        self,
        release_consumer: Path,
        capsys: pytest.CaptureFixture[str],
        standalone: bool,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Emit draft JSON without Git, native tools, or stored-record reads.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        standalone : bool
            Use authoritative popo.toml settings instead of embedded
            pyproject.toml policy.
        monkeypatch : pytest.MonkeyPatch
            Restore temporary process, environment, or adapter overrides after
            the case.
        """

        def forbidden(*args: object, **kwargs: object) -> None:
            """
            Reject any attempted Git or native process invocation.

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
            pytest.fail('Draft reporting must not start subprocesses')

        monkeypatch.setattr(subprocess, 'Popen', forbidden)
        if standalone:
            policy = (release_consumer / 'pyproject.toml').read_text()
            PolicyWriter(FileWriter(release_consumer), 'popo.toml')(policy)
            (release_consumer / 'pyproject.toml').write_text('PRIVATE invalid TOML')
        (release_consumer / 'Evidence/candidate.json').write_text(
            'PRIVATE invalid record',
        )
        before = snapshot_files(release_consumer)
        args = [
            'release-evidence-draft',
            '--root',
            str(release_consumer),
            '--version',
            '1.2.0',
            '--build',
            '7',
            '--variant',
            'local',
            '--source-digest',
            'a' * 64,
        ]
        assert main(args) == 0
        output = capsys.readouterr()
        record = json.loads(output.out)
        assert record['status'] == 'draft'
        assert record['evidence']['sync']['status'] == 'not_applicable'
        assert record['evidence']['build']['status'] == 'pending'
        assert output.err == ''
        args[-1] = 'PRIVATE invalid digest'
        assert main(args) == 1
        output = capsys.readouterr()
        assert output.out == ''
        assert 'PRIVATE' not in output.err
        assert str(release_consumer) not in output.err
        assert snapshot_files(release_consumer) == before

    def test_draft_requires_explicit_inputs(
        self,
        release_consumer: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Reject incomplete arguments as usage errors without a report.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        """
        with pytest.raises(SystemExit) as error:
            main(['release-evidence-draft', '--root', str(release_consumer)])
        assert error.value.code == 2
        assert capsys.readouterr().out == ''


class TestReleaseFingerprintCli:
    """Keep source-inspection failures redacted at the public CLI boundary."""

    def test_git_and_selection_failures_are_redacted(
        self,
        release_consumer: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Keep raw Git diagnostics and absolute paths out of source reports.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        """
        (release_consumer / '.git').rename(release_consumer / 'git-metadata')
        before = snapshot_files(release_consumer)
        assert (
            main(['release-source-fingerprint', '--root', str(release_consumer)]) == 1
        )
        output = capsys.readouterr()
        assert output.out == ''
        assert output.err == (
            'error: release-source-fingerprint: invalid configuration or sources\n'
        )
        assert snapshot_files(release_consumer) == before


# !SECTION
