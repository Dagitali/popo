"""
:mod:`tests.integration.test_i_release_contracts` module.

Verify public evidence/report CLI selection, redaction, and source binding.
"""

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from popo.cli import main
from tests.support.files import snapshot_files

# SECTION: TESTS


@pytest.mark.parametrize(
    'command',
    ('check-release-evidence', 'check-apple-artifact', 'check-all'),
)
@pytest.mark.parametrize('output', ('text', 'json'))
def test_readonly_cli(
    release_consumer: Path,
    capsys: pytest.CaptureFixture[str],
    command: str,
    output: str,
) -> None:
    """Validate independent reports without source or report writes."""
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
    release_consumer: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Bind readiness to exact clean selected sources and explicit identity."""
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
def test_invalid_expected_evidence(release_consumer: Path, flags: list[str]) -> None:
    """Fail closed for incomplete readiness requests and unsafe input paths."""
    assert (
        main(['check-release-evidence', '--root', str(release_consumer), *flags]) == 1
    )


@pytest.mark.parametrize(
    'command,flag',
    (
        ('check-release-evidence', '--record'),
        ('check-apple-artifact', '--report'),
    ),
)
def test_explicit_reports_do_not_fall_back(
    release_consumer: Path,
    command: str,
    flag: str,
    symlink: Callable[[Path, Path], None],
) -> None:
    """Do not silently replace a missing or linked explicitly selected input."""
    assert main([command, '--root', str(release_consumer), flag, 'missing.json']) == 1
    link = release_consumer / 'linked.json'
    symlink(link, release_consumer / 'Reports/export.json')
    assert main([command, '--root', str(release_consumer), flag, 'linked.json']) == 1


def test_profiles_and_artifact_variants(
    release_consumer: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Use standard explicit profiles and reject wrong expected artifact modes."""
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
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    release_consumer: Path,
) -> None:
    """Keep source inspection failures at standard status one without raw errors."""
    empty = tmp_path / 'unconfigured'
    empty.mkdir()
    assert main(['release-source-fingerprint', '--root', str(empty)]) == 1
    (release_consumer / 'Sources/input.txt').unlink()
    # A tracked deletion is still fingerprintable, unlike an absent repository.
    assert main(['release-source-fingerprint', '--root', str(release_consumer)]) == 0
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
def test_cli_usage_exits_two(command: str, arguments: list[str]) -> None:
    """Reject malformed usage and unsupported writes before validation."""
    with pytest.raises(SystemExit) as result:
        main([command, *arguments])
    assert result.value.code == 2


# !SECTION
