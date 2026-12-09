"""
:mod:`tests.integration.test_i_apple_ci` module.

Integration tests for Apple CI policy checking and matrix CLI output.

Notes
-----
Exercise public matrix output, check profiles, redaction, and exit semantics.
"""

import json
import subprocess
from pathlib import Path
from unittest.mock import Mock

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
        'command,expanded',
        (
            pytest.param('check-apple-ci-policy', None, id='individual'),
            pytest.param('check-all', None, id='profile'),
            pytest.param('apple-ci-matrix', False, id='ordinary-matrix'),
            pytest.param('apple-ci-matrix', True, id='expanded-matrix'),
        ),
    )
    def test_public_cli(
        self,
        apple_ci_consumer: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
        command: str,
        expanded: bool | None,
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
        expanded : bool or None
            Select configured expanded coverage instead of ordinary coverage;
            None identifies a native check without a matrix expansion option.

        Notes
        -----
        Compare complete versions, ordered matrix rows and native reports.
        A successful call precedes damaged declarations so repeated dispatch
        must reread its inputs. Every invocation preserves all consumer bytes,
        leaves GitHub output absent and starts no subprocesses.
        """
        launcher = Mock(side_effect=AssertionError('Apple CI must not launch tools'))
        monkeypatch.setattr(subprocess, 'Popen', launcher)
        output = apple_ci_consumer / 'github-output'
        monkeypatch.setenv('GITHUB_OUTPUT', str(output))
        args = [command, '--root', str(apple_ci_consumer)]
        if command == 'apple-ci-matrix':
            if expanded:
                args.append('--expanded')
        else:
            args += ['--format', 'json']
            if command == 'check-all':
                args += ['--profile', 'ci-preview']
        for valid in (True, False):
            if not valid:
                (apple_ci_consumer / 'ci.toml').write_text('PRIVATE CONTENT')
            before = snapshot_files(apple_ci_consumer)
            assert main(args) == int(not valid)
            captured = capsys.readouterr()
            assert 'PRIVATE CONTENT' not in captured.out + captured.err
            assert str(apple_ci_consumer) not in captured.out + captured.err
            launcher.assert_not_called()
            assert not output.exists()
            assert snapshot_files(apple_ci_consumer) == before
            if command == 'apple-ci-matrix' and not valid:
                assert captured.out == ''
                assert captured.err == (
                    'error: apple-ci-matrix: invalid configuration or declarations\n'
                )
                continue
            assert captured.err == ''
            if command == 'apple-ci-matrix':
                host = ('macOS', 'host', '')
                matrices = {
                    'compile': (host, ('iOS', 'generic', '')),
                    'verify': (
                        ('iOS', 'compact', '26.0' if expanded else '26.2'),
                        *((('iOS', 'dual', '26.1'),) if expanded else ()),
                        ('iOS', 'tablet', '26.2'),
                        host,
                    ),
                }
                assert json.loads(captured.out) == {
                    'versions': {
                        'minimum-macos-version': '26.0.1',
                        'xcode-version': '26.2',
                        'swift-version': '6.2.1',
                    },
                    'matrices': {
                        group: [
                            dict(zip(('platform', 'profile', 'os'), row, strict=True))
                            for row in rows
                        ]
                        for group, rows in matrices.items()
                    },
                }
            else:
                assert json.loads(captured.out) == {
                    'schema_version': 1,
                    'command': command,
                    'passed': valid,
                    'checks': [
                        {
                            'check': 'check-apple-ci-policy',
                            'passed': valid,
                            'diagnostics': []
                            if valid
                            else [
                                {
                                    'severity': 'error',
                                    'message': 'apple-ci-policy: invalid or '
                                    'unreadable CI declarations',
                                },
                            ],
                            'summary': 'configured Apple CI policy passed'
                            if valid
                            else '',
                        },
                    ],
                }


# !SECTION
