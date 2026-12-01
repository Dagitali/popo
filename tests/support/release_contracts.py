"""
:mod:`tests.support.release_contracts` module.

Provide disposable consumer records, source repositories, and artifact reports.
"""

import json
import plistlib
import subprocess
from pathlib import Path
from typing import Any

import pytest

from popo.checks.release_evidence import fingerprint
from popo.config.release_contracts import load_release_config

# SECTION: CONSTANTS


POLICY = """[tool.popo]
checks = ["check-release-evidence", "check-apple-artifact"]
[tool.popo.profiles.release-preview]
checks = ["check-release-evidence", "check-apple-artifact"]
[tool.popo.release-evidence]
gates = ["build", "sync"]
variants = {local = ["sync"], cloud = []}
legacy-variant = "cloud"
records = ["Evidence/*.json"]
sources = ["Sources"]
artifact-reject = ["placeholder", "TODO"]
identity = {appName = "Example", minimumOS = {iOS = "27.0", macOS = "27.0"}}
[tool.popo.apple-artifact]
reports = ["Reports/*.json"]
team = "ABCDEFGHIJ"
info = {expected = {CFBundleIdentifier = "com.example.app"}}
entitlements = {not-equal = {"get-task-allow" = true}}
[[tool.popo.apple-artifact.profiles]]
platform = "MacOSX"
variant = "local"
info = {expected = {LSMinimumSystemVersion = "27.0", StorageMode = "local"}}
entitlements = {expected = {"app-sandbox" = true}, forbidden = ["cloud-services"]}
[[tool.popo.apple-artifact.profiles]]
platform = "MacOSX"
variant = "cloud"
info = {expected = {LSMinimumSystemVersion = "27.0", StorageMode = "cloud"}}
entitlements = {contains = {"cloud-services" = ["CloudKit"]}}
"""


# !SECTION


# SECTION: FUNCTIONS


def artifact() -> dict[str, Any]:
    """
    Return a synthetic local Mac report with explicit signing claims.

    Returns
    -------
    dict[str, Any]
        Report claims for offline validation, not actual signature evidence.
    """
    return {
        'schemaVersion': 1,
        'variant': 'local',
        'signature': {'verified': True, 'adhoc': False, 'teamIdentifier': 'ABCDEFGHIJ'},
        'info': {
            'CFBundleIdentifier': 'com.example.app',
            'CFBundleSupportedPlatforms': ['MacOSX'],
            'LSMinimumSystemVersion': '27.0',
            'StorageMode': 'local',
        },
        'entitlements': {'app-sandbox': True},
    }


def evidence(
    digest: str,
    *,
    schema: int = 3,
    variant: str = 'local',
) -> dict[str, Any]:
    """
    Return a ready record with a consumer-authorized local sync waiver.

    Parameters
    ----------
    digest : str
        Exact source digest used by modern records and passing gates.
    schema : int, optional
        Historical or source-bound schema version.
    variant : str, optional
        Explicit schema-v3 deployment variant.

    Returns
    -------
    dict[str, Any]
        Independent valid historical or modern evidence record.
    """
    record: dict[str, Any] = {
        'schemaVersion': schema,
        'appName': 'Example',
        'version': '1.2.0',
        'build': 7,
        'status': 'ready',
        'minimumOS': {'iOS': '27.0', 'macOS': '27.0'},
        'evidence': {},
    }
    if schema >= 2:
        record['sourceDigest'] = digest
    if schema == 3:
        record['storageMode'] = variant
    for gate in ('build', 'sync'):
        waived = schema == 3 and variant == 'local' and gate == 'sync'
        item = {
            'status': 'not_applicable' if waived else 'passed',
            'artifact': None if waived else 'artifacts/build.zip',
            'build': None if waived else 7,
            'recordedAt': None if waived else '2026-11-30T10:00:00Z',
            'notes': 'Synthetic fixture evidence.',
        }
        if schema >= 2:
            item['sourceDigest'] = None if waived else digest
        record['evidence'][gate] = item
    return record


def git(
    root: Path,
    *arguments: str,
) -> bytes:
    """
    Run bounded Git fixture operations without hooks or signing.

    Parameters
    ----------
    root : pathlib.Path
        Disposable repository root owned by pytest.
    *arguments : str
        Explicit fixture operation and tokens.

    Returns
    -------
    bytes
        Captured standard output from the fixture command.

    Raises
    ------
    subprocess.SubprocessError, OSError
        Fixture Git setup fails or exceeds its deadline.
    """
    return subprocess.check_output(
        [
            'git',
            '-C',
            str(root),
            '-c',
            'core.hooksPath=/dev/null',
            '-c',
            'commit.gpgsign=false',
            '-c',
            'user.name=Fixture',
            '-c',
            'user.email=fixture@example.invalid',
            *arguments,
        ],
        timeout=30,
        stderr=subprocess.DEVNULL,
    )


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='artifact_inputs')
def artifact_inputs_fixture(release_consumer: Path) -> Path:
    """
    Capture synthetic plist and signature observations without native tools.

    Parameters
    ----------
    release_consumer : pathlib.Path
        Disposable configured root shared with the report tests.

    Returns
    -------
    pathlib.Path
        Explicit input directory with three ordinary captured files.
    """
    root = release_consumer / 'Captured'
    root.mkdir()
    report = artifact()
    (root / 'Info.plist').write_bytes(plistlib.dumps(report['info']))
    (root / 'entitlements.plist').write_bytes(plistlib.dumps(report['entitlements']))
    (root / 'signature.txt').write_text('TeamIdentifier=ABCDEFGHIJ\n')
    return root


@pytest.fixture(name='release_consumer')
def release_consumer_fixture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Path:
    """
    Create a committed source tree and independent JSON report inputs.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Disposable pytest directory.
    monkeypatch : pytest.MonkeyPatch
        Restore inherited Git settings after the fixture scope.

    Returns
    -------
    pathlib.Path
        Root governed by strict opt-in consumer policy.
    """
    import os

    for name in list(os.environ):
        if name.startswith('GIT_'):
            monkeypatch.delenv(name)
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', os.devnull)
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    (tmp_path / 'pyproject.toml').write_text(POLICY)
    (tmp_path / 'Sources').mkdir()
    (tmp_path / 'Sources/input.txt').write_bytes(b'example\n')
    git(tmp_path, 'init', '-q')
    git(tmp_path, 'add', 'Sources')
    git(tmp_path, 'commit', '-qm', 'fixture')
    digest = fingerprint(load_release_config(tmp_path, 'release-evidence'))
    (tmp_path / 'Evidence').mkdir()
    (tmp_path / 'Evidence/candidate.json').write_text(json.dumps(evidence(digest)))
    (tmp_path / 'Reports').mkdir()
    (tmp_path / 'Reports/export.json').write_text(json.dumps(artifact()))
    return tmp_path


# !SECTION
