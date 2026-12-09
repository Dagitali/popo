"""
:mod:`tests.unit.config.test_u_apple_ci` module.

Unit tests for :mod:`popo.config.apple_ci`.

Notes
-----
Validate explicit Apple CI rules and authoritative standalone configuration.
"""

from pathlib import Path
from unittest.mock import patch

import pytest

from popo.config import ConfigurationError
from popo.config.apple_ci import AppleCIConfig, load_apple_ci_config
from tests.support.apple_ci import CONFIG
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: TESTS


@pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
class TestAppleCIConfiguration:
    """
    Preserve CI rules and reject invalid paths, selector namespaces, and
    group references without native inputs.
    """

    @pytest.mark.parametrize(
        'before,after,message',
        (
            (
                'policy = "ci.toml"',
                'policy = "../ci.toml"',
                'apple-ci-policy: invalid contract settings',
            ),
            (
                'policy = "ci.toml"',
                'policy = "/ci.toml"',
                'apple-ci-policy: invalid contract settings',
            ),
            (
                'policy = "ci.toml"',
                'policy = "C:/ci.toml"',
                'apple-ci-policy: invalid contract settings',
            ),
            (
                'policy = "ci.toml"',
                'unknown = "ci.toml"',
                'apple-ci-policy: invalid contract settings',
            ),
            (
                'allow-runtime = false',
                'allow-runtime = "false"',
                'apple-ci-policy: invalid contract settings',
            ),
            (
                'allow-runtime = false',
                'allow-runtime = 1',
                'apple-ci-policy: invalid contract settings',
            ),
            (
                'generic-selectors = ["host", "sdk"]',
                'generic-selectors = ["missing"]',
                'apple-ci-policy: invalid selector references',
            ),
            (
                'compact = "iOS"',
                'host = "iOS"',
                'apple-ci-policy: invalid selector references',
            ),
            (
                'compact = "iOS"',
                '"bad:profile" = "iOS"',
                'apple-ci-policy: invalid contract settings',
            ),
            (
                'compact = "iOS"',
                '"bad\\n" = "iOS"',
                'apple-ci-policy: invalid contract settings',
            ),
        ),
    )
    def test_invalid_config(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        before: str,
        after: str,
        message: str,
    ) -> None:
        """
        Reject unsafe paths, unknown fields, wrong types, and alias collisions.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Fresh consumer with explicit Apple CI groups and declaration
            paths; referenced version and declaration files remain absent.
        write_file : FileWriter
            Writer rooted in the same temporary consumer.
        filename : str
            Standalone or embedded authoritative policy source.
        before : str
            Original text to locate in consumer policy before mutation.
        after : str
            Replacement declaration text selecting the rejection case.
        message : str
            Complete configuration diagnostic for the selected invalid rule.
        """
        assert CONFIG.count(before) == 1
        policy = PolicyWriter(write_file, filename)(CONFIG.replace(before, after, 1))
        files_before = snapshot_files(tmp_path)
        with (
            patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened,
            pytest.raises(ConfigurationError) as raised,
        ):
            load_apple_ci_config(tmp_path)
        assert str(raised.value) == message
        assert [args[0].resolve() for args, _ in opened.call_args_list] == [
            policy.resolve(),
        ]
        assert snapshot_files(tmp_path) == files_before

    def test_complete_policy_defers_declaration_reads(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
    ) -> None:
        """
        Preserve all matrix rules without reading native declaration inputs.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer root without a CI declaration or Swift version file.
        write_file : FileWriter
            UTF-8 writer creating only the selected consumer policy.
        filename : str
            Standalone or embedded authoritative policy source.

        Notes
        -----
        Compare a complete independent model, including optional expanded
        coverage and both runtime preferences. Only the policy may be opened,
        and fixture bytes remain unchanged.
        """
        policy = PolicyWriter(write_file, filename)(CONFIG)
        before = snapshot_files(tmp_path)
        with patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened:
            config = load_apple_ci_config(tmp_path)
        assert config == AppleCIConfig(
            root=tmp_path.resolve(),
            rules={
                'policy': 'ci.toml',
                'swift-version-file': '.swift-version',
                'generic-selectors': {
                    'host': {'platform': 'macOS', 'profile': 'host'},
                    'sdk': {'platform': 'iOS', 'profile': 'generic'},
                },
                'simulator-profiles': {
                    'compact': 'iOS',
                    'tablet': 'iOS',
                    'dual': 'iOS',
                },
                'groups': {
                    'compile': {
                        'coverage': 'compile',
                        'generic-selectors': ['host', 'sdk'],
                        'allow-runtime': False,
                    },
                    'verify': {
                        'coverage': 'daily',
                        'expanded-coverage': 'compatibility',
                        'generic-selectors': ['host'],
                        'allow-runtime': True,
                    },
                },
            },
        )
        assert all(
            type(group['allow-runtime']) is bool
            for group in config.rules['groups'].values()
        )
        assert [args[0].resolve() for args, _ in opened.call_args_list] == [
            policy.resolve(),
        ]
        assert snapshot_files(tmp_path) == before


class TestAppleCIStandalonePrecedence:
    """Keep standalone configuration authoritative without merging."""

    def test_standalone_precedence(
        self,
        tmp_path: Path,
        write_file: FileWriter,
    ) -> None:
        """
        Standalone configuration replaces embedded policy without merging.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Fresh consumer with explicit Apple CI groups and declaration
            paths, without native declaration or compiler version inputs.
        write_file : FileWriter
            UTF-8 writer creating valid embedded and invalid standalone policy.
        """
        PolicyWriter(write_file, 'pyproject.toml')(CONFIG)
        standalone = PolicyWriter(write_file, 'popo.toml', table='apple-ci-policy')(
            'unknown = true',
        )
        before = snapshot_files(tmp_path)
        with (
            patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened,
            pytest.raises(ConfigurationError) as raised,
        ):
            load_apple_ci_config(tmp_path)
        assert str(raised.value) == 'apple-ci-policy: invalid contract settings'
        assert [args[0].resolve() for args, _ in opened.call_args_list] == [
            standalone.resolve(),
        ]
        assert snapshot_files(tmp_path) == before


# !SECTION
