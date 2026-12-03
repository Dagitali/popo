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


def test_unknown_argument(apple_ci_consumer: Path) -> None:
    """Keep usage errors distinct from validation failure statuses."""
    with pytest.raises(SystemExit) as result:
        main(['apple-ci-matrix', '--root', str(apple_ci_consumer), '--format', 'text'])
    assert result.value.code == 2


@pytest.mark.parametrize('command', ['apple-ci-matrix', 'check-apple-ci-policy'])
@pytest.mark.parametrize('contents', [b'PRIVATE CONTENT !!!', b'\xff'])
def test_config_errors_are_redacted(
    apple_ci_consumer: Path,
    capsys: pytest.CaptureFixture[str],
    command: str,
    contents: bytes,
) -> None:
    """Contain malformed configuration and decoding failures at the CLI."""
    (apple_ci_consumer / 'pyproject.toml').write_bytes(contents)
    assert main([command, '--root', str(apple_ci_consumer)]) == 1
    result = capsys.readouterr()
    assert str(apple_ci_consumer) not in result.out + result.err
    assert 'PRIVATE CONTENT' not in result.out + result.err


@pytest.mark.parametrize(
    'command',
    ['check-apple-ci-policy', 'check-all', 'apple-ci-matrix'],
)
@pytest.mark.parametrize('expanded', [False, True])
def test_public_cli(
    apple_ci_consumer: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    command: str,
    expanded: bool,
) -> None:
    """
    Resolve via public commands without native tools or GitHub output writes.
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
    assert ('matrices' in result) if command == 'apple-ci-matrix' else result['passed']
    assert snapshot_files(apple_ci_consumer) == before
    (apple_ci_consumer / 'ci.toml').write_text('PRIVATE CONTENT')
    assert main(args) == 1
    captured = capsys.readouterr()
    assert 'PRIVATE CONTENT' not in captured.out + captured.err
    assert str(apple_ci_consumer) not in captured.out + captured.err
    if command == 'apple-ci-matrix':
        assert captured.out == ''


# !SECTION
