"""
:mod:`tests.integration.test_i_apple_ci` module.

Exercise public matrix output, check profiles, redaction, and exit semantics.
"""

import json
from pathlib import Path

import pytest

from popo.cli import main
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestAppleCICLI:
    """Verify matrix reporting, policy failures, and command usage."""

    def test_unknown_argument(self, apple_ci_consumer: Path) -> None:
        """
        Keep usage errors distinct from validation failure statuses.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        """
        with pytest.raises(SystemExit) as result:
            main(
                [
                    'apple-ci-matrix',
                    '--root',
                    str(apple_ci_consumer),
                    '--format',
                    'text',
                ],
            )
        assert result.value.code == 2

    @pytest.mark.parametrize('command', ('apple-ci-matrix', 'check-apple-ci-policy'))
    @pytest.mark.parametrize('contents', (b'PRIVATE CONTENT !!!', b'\xff'))
    def test_config_errors_are_redacted(
        self,
        apple_ci_consumer: Path,
        capsys: pytest.CaptureFixture[str],
        command: str,
        contents: bytes,
    ) -> None:
        """
        Contain malformed configuration and decoding failures at the CLI.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        command : str
            Public CLI command selected by the scenario.
        contents : bytes
            Raw replacement input used to exercise parsing, size, or decoding
            boundaries.
        """
        (apple_ci_consumer / 'pyproject.toml').write_bytes(contents)
        assert main([command, '--root', str(apple_ci_consumer)]) == 1
        result = capsys.readouterr()
        assert str(apple_ci_consumer) not in result.out + result.err
        assert 'PRIVATE CONTENT' not in result.out + result.err

    @pytest.mark.parametrize(
        'command',
        ('check-apple-ci-policy', 'check-all', 'apple-ci-matrix'),
    )
    @pytest.mark.parametrize('expanded', (False, True))
    def test_public_cli(
        self,
        apple_ci_consumer: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
        command: str,
        expanded: bool,
    ) -> None:
        """
        Resolve via public commands without native tools or GitHub output
        writes.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        monkeypatch : pytest.MonkeyPatch
            Restore temporary process, environment, or adapter overrides after
            the case.
        command : str
            Public CLI command selected by the scenario.
        expanded : bool
            Select configured expanded coverage instead of ordinary coverage.
        """
        monkeypatch.setenv('PATH', '')
        output = apple_ci_consumer / 'github-output'
        monkeypatch.setenv('GITHUB_OUTPUT', str(output))
        before = snapshot_files(apple_ci_consumer)
        args = [command, '--root', str(apple_ci_consumer)]
        if command == 'apple-ci-matrix':
            args += ['--expanded'] if expanded else []
        else:
            args += ['--format', 'json']
            if command == 'check-all':
                args += ['--profile', 'ci-preview']
        assert main(args) == 0
        result = json.loads(capsys.readouterr().out)
        assert (
            ('matrices' in result) if command == 'apple-ci-matrix' else result['passed']
        )
        assert snapshot_files(apple_ci_consumer) == before
        (apple_ci_consumer / 'ci.toml').write_text('PRIVATE CONTENT')
        assert main(args) == 1
        captured = capsys.readouterr()
        assert 'PRIVATE CONTENT' not in captured.out + captured.err
        assert str(apple_ci_consumer) not in captured.out + captured.err
        if command == 'apple-ci-matrix':
            assert captured.out == ''


# !SECTION
