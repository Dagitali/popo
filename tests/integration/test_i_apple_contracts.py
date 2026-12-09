"""
:mod:`tests.integration.test_i_apple_contracts` module.

Integration tests for Apple project and resource CLI contracts.

Notes
-----
Verify contract CLI dispatch, check selection, JSON, privacy, and exit status.
"""

import json
from pathlib import Path

import pytest

from popo.cli import main
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestAppleContractCLI:
    """Verify project/resource dispatch, artifact selection, and source
    drift."""

    @pytest.mark.parametrize(
        'command',
        ('check-apple-project', 'check-apple-resources', 'check-all'),
    )
    @pytest.mark.parametrize('output', ('text', 'json'))
    def test_read_only_cli_and_drift(
        self,
        apple_consumer: Path,
        capsys: pytest.CaptureFixture[str],
        command: str,
        output: str,
    ) -> None:
        """
        Use standard reports and reject drift through direct and aggregate
        calls.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Configured synthetic source and app fixture.
        capsys : pytest.CaptureFixture[str]
            Captured public CLI streams.
        command : str
            Direct contract or aggregate command.
        output : str
            Requested shared report format.
        """
        arguments = [command, '--root', str(apple_consumer), '--format', output]
        before = snapshot_files(apple_consumer)
        assert main(arguments) == 0
        if output == 'json':
            assert json.loads(capsys.readouterr().out)['passed']
        else:
            capsys.readouterr()
        assert snapshot_files(apple_consumer) == before
        (apple_consumer / 'Example.xcodeproj/project.pbxproj').write_text(
            'private malformed data',
        )
        (apple_consumer / 'Assets/Icon.appiconset/icon.png').write_bytes(
            b'private malformed data',
        )
        assert main(arguments) == 1
        assert 'private malformed data' not in capsys.readouterr().out

    def test_explicit_artifact_variant_and_profile(
        self,
        apple_consumer: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Keep artifact inputs explicit and profiles separate from native tools.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Synthetic consumer with a local-mode packaged app.
        capsys : pytest.CaptureFixture[str]
            Captured CLI streams.
        """
        base = [
            'check-apple-resources',
            '--root',
            str(apple_consumer),
            '--app',
            str(apple_consumer / 'artifacts/Example.app'),
        ]
        assert main([*base, '--variant', 'local']) == 0
        assert main([*base, '--variant', 'cloud']) == 1
        assert main([*base, '--variant', 'unknown']) == 1
        assert (
            main(
                [
                    'check-apple-resources',
                    '--root',
                    str(apple_consumer),
                    '--variant',
                    'local',
                ],
            )
            == 1
        )
        assert (
            main(['check-all', '--root', str(apple_consumer), '--profile', 'apple'])
            == 0
        )
        capsys.readouterr()
        assert (
            main(
                [
                    'explain',
                    '--root',
                    str(apple_consumer),
                    '--profile',
                    'apple',
                    '--format',
                    'json',
                ],
            )
            == 0
        )
        assert json.loads(capsys.readouterr().out)['checks'] == [
            'check-apple-project',
            'check-apple-resources',
        ]


# !SECTION
