"""
:mod:`tests.integration.test_i_apple_metadata_discovery` module.

Integration tests for Apple metadata CLI discovery and configuration scope.

Notes
-----
Exercise complete source settings and explicit discovery through public CLI.
"""

import json
import plistlib
from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.cli import main
from tests.support.apple_metadata import FAILURE_DETAIL, PROJECT, SUCCESS_DETAIL
from tests.support.files import snapshot_files

# SECTION: CONSTANTS


DISCOVERY_POLICY = """[tool.popo]
checks = ["check-apple-metadata"]
[[tool.popo.apple-metadata.rules]]
id = "deployment"
kind = "xcode"
scope = "all-configurations"
path = "Example.xcodeproj/project.pbxproj"
required-anywhere = ["DEPLOYMENT"]
optional-expected = {DEPLOYMENT = "27.0"}
[[tool.popo.apple-metadata.rules]]
id = "local"
kind = "plist"
path = "Config/Local.plist"
absent-patterns = ["(?i)icloud", "aps-environment"]
optional-expected = {Enabled = false}
[[tool.popo.apple-metadata.coverage]]
id = "local-scope"
include = ["Config/Local*.plist"]
rule-ids = ["local"]
"""


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='metadata_root')
def metadata_root_fixture(
    tmp_path: Path,
) -> Path:
    """
    Create complete opt-in policy and native metadata without Apple tools.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Disposable case directory containing the consumer and outside targets.

    Returns
    -------
    pathlib.Path
        Root with one optional declaration and one explicitly covered plist.
    """
    root = tmp_path / 'consumer'
    root.mkdir()
    (root / 'pyproject.toml').write_text(DISCOVERY_POLICY, encoding='utf-8')
    project = root / 'Example.xcodeproj/project.pbxproj'
    project.parent.mkdir()
    marker = 'MARKETING_VERSION = 1.2.0;'
    assert marker in PROJECT
    project.write_text(
        PROJECT.replace(marker, 'DEPLOYMENT = 27.0;', 1),
        encoding='utf-8',
    )
    folder = root / 'Config'
    folder.mkdir()
    (folder / 'Local.plist').write_bytes(plistlib.dumps({'Enabled': False}))
    return root


# !SECTION


# SECTION: TESTS


class TestAppleMetadataDiscoveryCLI:
    """Keep discovery and all-configuration checks private and read-only."""

    @pytest.mark.parametrize(
        'mutation,identities',
        (
            ('baseline', ()),
            ('optional-absent', ()),
            ('optional-wrong-type', ('local',)),
            ('optional-wrong-value', ('local',)),
            ('case-insensitive-key', ('local',)),
            ('substring-key', ('local',)),
            ('push-key', ('local',)),
            ('uncovered', ('local-scope',)),
            ('directory-match', ('local-scope',)),
            ('empty-discovery', ('local', 'local-scope')),
            ('missing-directory', ('local', 'local-scope')),
            ('wrong-deployment', ('deployment',)),
            ('absent-everywhere', ('deployment',)),
            ('unreferenced-override', ('deployment',)),
            ('no-configurations', ('deployment',)),
            ('malformed-settings', ('deployment',)),
        ),
    )
    def test_public_checks_preserve_scope_and_continue_after_failures(
        self,
        metadata_root: Path,
        capsys: pytest.CaptureFixture[str],
        mutation: str,
        identities: tuple[str, ...],
    ) -> None:
        """
        Validate all declarations, typed optional values and covered filenames.

        Parameters
        ----------
        metadata_root : pathlib.Path
            Independent metadata and complete consumer policy.
        capsys : pytest.CaptureFixture[str]
            Captured public JSON report.
        mutation : str
            Named source mutation or passing baseline.
        identities : tuple[str, ...]
            Expected failing rule IDs in declaration order.
        """
        info = metadata_root / 'Config/Local.plist'
        project = metadata_root / 'Example.xcodeproj/project.pbxproj'
        if mutation.startswith('optional-'):
            values: dict[str, dict[str, bool | int]] = {
                'optional-absent': {},
                'optional-wrong-type': {'Enabled': 0},
                'optional-wrong-value': {'Enabled': True},
            }
            info.write_bytes(plistlib.dumps(values[mutation]))
        elif mutation.endswith('-key'):
            key = {
                'case-insensitive-key': 'com.example.ICLOUD.PRIVATE',
                'substring-key': 'prefixicloudsuffix',
                'push-key': 'com.example.aps-environment.PRIVATE',
            }[mutation]
            info.write_bytes(plistlib.dumps({key: 'PRIVATE'}))
        elif mutation == 'uncovered':
            (info.parent / 'LocalFuture.plist').write_bytes(plistlib.dumps({}))
        elif mutation == 'directory-match':
            (info.parent / 'LocalDirectory.plist').mkdir()
        elif mutation in ('empty-discovery', 'missing-directory'):
            info.unlink()
            if mutation == 'missing-directory':
                info.parent.rmdir()
        elif mutation != 'baseline':
            before, after = {
                'wrong-deployment': ('DEPLOYMENT = 27.0', 'DEPLOYMENT = PRIVATE'),
                'absent-everywhere': ('DEPLOYMENT = 27.0;', ''),
                'unreferenced-override': (
                    'objects = {',
                    'objects = { Extra = { isa = XCBuildConfiguration; '
                    'buildSettings = { DEPLOYMENT = PRIVATE; }; };',
                ),
                'no-configurations': ('isa = XCBuildConfiguration', 'isa = Other'),
                'malformed-settings': ('buildSettings = {', 'missing = {'),
            }[mutation]
            contents = project.read_text(encoding='utf-8')
            assert before in contents
            project.write_text(
                contents.replace(before, after),
                encoding='utf-8',
            )
        original = snapshot_files(metadata_root)
        with patch('subprocess.Popen', side_effect=AssertionError('no native tools')):
            status = main(
                ['check-all', '--root', str(metadata_root), '--format', 'json'],
            )
        output = capsys.readouterr()
        passed = not identities
        assert status == (0 if passed else 1)
        assert output.err == ''
        assert 'PRIVATE' not in output.out
        assert json.loads(output.out) == {
            'schema_version': 1,
            'command': 'check-all',
            'passed': passed,
            'checks': [
                {
                    'check': 'check-apple-metadata',
                    'passed': passed,
                    'diagnostics': [
                        {
                            'severity': 'error',
                            'message': f'{identity}: '
                            + (
                                'metadata discovery or coverage failed'
                                if identity == 'local-scope'
                                else FAILURE_DETAIL
                            ),
                        }
                        for identity in identities
                    ],
                    'summary': SUCCESS_DETAIL if passed else '',
                },
            ],
        }
        assert snapshot_files(metadata_root) == original

    def test_unreadable_discovery_fails_privately(
        self,
        metadata_root: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Report directory read failure without leaking the underlying error.

        Parameters
        ----------
        metadata_root : pathlib.Path
            Otherwise passing consumer metadata.
        capsys : pytest.CaptureFixture[str]
            Captured text diagnostic.
        """
        before = snapshot_files(metadata_root)
        with patch('os.scandir', side_effect=PermissionError('PRIVATE')):
            status = main(['check-apple-metadata', '--root', str(metadata_root)])
        assert status == 1
        output = capsys.readouterr()
        assert output.err == ''
        assert output.out == (
            'FAIL: local-scope: metadata discovery or coverage failed\n'
        )
        assert snapshot_files(metadata_root) == before

    @pytest.mark.parametrize('directory', (False, True))
    def test_unconfined_symlinks_fail_before_discovery_or_read(
        self,
        metadata_root: Path,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        symlink: Callable[[Path, Path], None],
        directory: bool,
    ) -> None:
        """
        Reject escaped selected files and literal discovery directories.

        Parameters
        ----------
        metadata_root : pathlib.Path
            Consumer with explicit filename coverage.
        tmp_path : pathlib.Path
            Disposable case directory containing both consumer and target.
        capsys : pytest.CaptureFixture[str]
            Captured public findings.
        symlink : collections.abc.Callable[[Path, Path], None]
            Platform-aware symlink creator.
        directory : bool
            Replace the parent directory instead of the selected plist.
        """
        outside = tmp_path / 'outside'
        outside.mkdir()
        (outside / 'Local.plist').write_bytes(plistlib.dumps({'Enabled': False}))
        info = metadata_root / 'Config/Local.plist'
        info.unlink()
        link = info
        if directory:
            info.parent.rmdir()
            link = info.parent
        target = outside if directory else outside / 'Local.plist'
        symlink(link, target)
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'open',
            autospec=True,
            side_effect=Path.open,
        ) as opened:
            status = main(['check-apple-metadata', '--root', str(metadata_root)])
        output = capsys.readouterr()
        assert status == 1
        assert output.err == ''
        assert output.out == (
            f'FAIL: local: {FAILURE_DETAIL}\n'
            'FAIL: local-scope: metadata discovery or coverage failed\n'
        )
        assert {call.args[0].resolve() for call in opened.call_args_list} == {
            (metadata_root / 'pyproject.toml').resolve(),
            (metadata_root / 'Example.xcodeproj/project.pbxproj').resolve(),
        }
        assert snapshot_files(tmp_path) == before
        assert link.is_symlink()
        assert link.resolve() == target.resolve()


# !SECTION
