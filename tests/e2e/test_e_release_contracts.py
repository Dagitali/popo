"""
:mod:`tests.e2e.test_e_release_contracts` module.

End-to-end tests for installed release evidence, artifact checks, and
fingerprinting.

Notes
-----
Exercise release contracts and fingerprinting in isolated wheel/sdist installs.
"""

import json
from pathlib import Path

import pytest

from tests.support.installation import Installation

# SECTION: TESTS


@pytest.mark.parametrize('module', (False, True))
class TestInstalledReleaseContracts:
    """Verify installed drafts, captured reports, and source binding."""

    def test_installed_draft(
        self,
        installation: Installation,
        release_consumer: Path,
        module: bool,
    ) -> None:
        """
        Expose pending drafts through both installed artifact entry points.

        Parameters
        ----------
        installation : Installation
            Clean wheel/sdist installation runner with isolated imports and
            installed entry points.
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        module : bool
            Run through python -m popo when true, otherwise use the installed
            console script.
        """
        args = [
            'release-evidence-draft',
            '--root',
            str(release_consumer),
            '--version',
            '1.2.0',
            '--build',
            '7',
            '--variant',
            'cloud',
            '--source-digest',
            'b' * 64,
        ]
        result = installation.run(*args, module=module)
        assert result.returncode == 0, result.stderr
        record = json.loads(result.stdout)
        assert record['schemaVersion'] == 3
        assert record['status'] == 'draft'
        assert all(gate['status'] == 'pending' for gate in record['evidence'].values())
        args[-1] = 'PRIVATE invalid digest'
        result = installation.run(*args, module=module)
        assert result.returncode == 1
        assert result.stdout == ''
        assert 'PRIVATE' not in result.stderr

    def test_installed_artifact_report(
        self,
        installation: Installation,
        artifact_inputs: Path,
        module: bool,
    ) -> None:
        """
        Expose supplied-claim normalization from both installed distributions.

        Parameters
        ----------
        installation : Installation
            Clean wheel/sdist installation runner with isolated imports and
            installed entry points.
        artifact_inputs : pathlib.Path
            Synthetic captured plist and signing-detail files beneath an
            isolated consumer root.
        module : bool
            Run through python -m popo when true, otherwise use the installed
            console script.
        """
        args = [
            'apple-artifact-report',
            '--root',
            str(artifact_inputs.parent),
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
        result = installation.run(*args, module=module)
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)['signature']['verified'] is True
        result = installation.run(*args, '--team', 'PRIVATE', module=module)
        assert result.returncode == 1
        assert result.stdout == ''
        assert 'PRIVATE' not in result.stderr

    @pytest.mark.parametrize(
        'command',
        (
            'check-release-evidence',
            'check-apple-artifact',
            'release-source-fingerprint',
        ),
    )
    def test_installed_release_contracts(
        self,
        installation: Installation,
        release_consumer: Path,
        module: bool,
        command: str,
    ) -> None:
        """
        Require packaged runtime modules and public entry points outside the
        source.

        Parameters
        ----------
        installation : Installation
            Disposable wheel or sdist installation.
        release_consumer : pathlib.Path
            Independent reports and committed source selection.
        module : bool
            Select the module entry point instead of the console script.
        command : str
            Public read-only command to inspect.
        """
        args = [command, '--root', str(release_consumer), '--format', 'json']
        if command == 'check-release-evidence':
            args += [
                '--record',
                'Evidence/candidate.json',
                '--version',
                '1.2.0',
                '--build',
                '7',
                '--variant',
                'local',
                '--match-source',
                '--require-ready',
            ]
        result = installation.run(*args, module=module)
        assert result.returncode == 0, result.stdout + result.stderr
        document = json.loads(result.stdout)
        if command == 'release-source-fingerprint':
            assert document['algorithm'] == 'git-worktree-v1'
            assert len(document['sourceDigest']) == 64
        else:
            assert document['passed'] is True
        (release_consumer / 'Sources/input.txt').write_text('PRIVATE PAYLOAD')
        evidence = release_consumer / 'Evidence/candidate.json'
        evidence.write_text('PRIVATE PAYLOAD')
        (release_consumer / 'Reports/export.json').write_text('PRIVATE PAYLOAD')
        if command == 'release-source-fingerprint':
            args.append('--require-committed')
        result = installation.run(*args, module=module)
        assert result.returncode == 1
        assert 'PRIVATE PAYLOAD' not in result.stdout + result.stderr


# !SECTION
