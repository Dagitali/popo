"""
:mod:`tests.unit.config.test_u_release_contracts` module.

Unit tests for :mod:`popo.config.release_contracts`.

Notes
-----
Verify opt-in release-evidence and artifact-report configuration contracts.
"""

from pathlib import Path
from typing import Literal
from unittest.mock import patch

import pytest

from popo.config import ConfigurationError
from popo.config.release_contracts import load_release_config
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter
from tests.support.release_contracts import POLICY

# SECTION: TESTS


class TestReleaseConfiguration:
    """
    Verify strict embedded and standalone release policies.

    Notes
    -----
    Configuration loading needs only policy files. Committed synthetic source
    trees and independent JSON reports remain checker-fixture responsibilities;
    these cases retain valid embedded fallback policy without creating them.
    """

    @pytest.mark.parametrize('domain', ('release-evidence', 'apple-artifact'))
    @pytest.mark.parametrize('text', ('', '[{domain}]\nunknown = true\n'))
    def test_missing_unknown_and_standalone_policy(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        domain: Literal['release-evidence', 'apple-artifact'],
        text: str,
    ) -> None:
        """
        Standalone configuration takes precedence without an implicit merge.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer root with explicit evidence and artifact policy, without
            a source repository or JSON reports.
        write_file : FileWriter
            UTF-8 writer creating only the selected policy and fallback.
        domain : str
            Consumer-owned release-evidence or apple-artifact policy domain.
        text : str
            Consumer policy text selecting the missing, malformed, or
            standalone configuration case.
        """
        write_file('pyproject.toml', POLICY)
        standalone = write_file('popo.toml', text.format(domain=domain))
        before = snapshot_files(tmp_path)
        with (
            patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened,
            pytest.raises(ConfigurationError) as raised,
        ):
            load_release_config(tmp_path, domain)
        assert str(raised.value) == (
            f'{domain}: invalid contract settings'
            if text
            else f'{domain} must be a TOML table'
        )
        assert [args[0].resolve() for args, _ in opened.call_args_list] == [
            standalone.resolve(),
        ]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('domain', ('release-evidence', 'apple-artifact'))
    @pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
    def test_nonfinite_policy_values(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        domain: Literal['release-evidence', 'apple-artifact'],
    ) -> None:
        """
        Reject TOML non-finite numbers even inside nested literal rules.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer root with explicit evidence and artifact policy, without
            a source repository or JSON reports.
        write_file : FileWriter
            UTF-8 writer rooted in the isolated consumer directory.
        filename : str
            Selected standalone or embedded consumer-policy source.
        domain : str
            Consumer-owned release-evidence or apple-artifact policy domain.
        """
        write_file('pyproject.toml', POLICY)
        contents = POLICY
        if domain == 'apple-artifact':
            marker = 'CFBundleIdentifier = "com.example.app"'
            assert contents.count(marker) == 1
            contents = contents.replace(marker, marker + ', nested = {value = nan}', 1)
        else:
            contents += '\n[tool.popo.release-evidence.extra]\nvalue = nan\n'
        policy = PolicyWriter(write_file, filename)(contents)
        before = snapshot_files(tmp_path)
        message = {
            'release-evidence': 'release-evidence: invalid contract settings',
            'apple-artifact': 'apple-artifact: policy requires finite JSON values',
        }[domain]
        with (
            patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened,
            pytest.raises(ConfigurationError) as raised,
        ):
            load_release_config(tmp_path, domain)
        assert str(raised.value) == message
        assert [args[0].resolve() for args, _ in opened.call_args_list] == [
            policy.resolve(),
        ]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'domain,old,new,message',
        (
            (
                'release-evidence',
                'legacy-variant = "cloud"',
                'legacy-variant = "missing"',
                'release-evidence: invalid variant gates',
            ),
            (
                'release-evidence',
                '["sync"]',
                '["unknown"]',
                'release-evidence: invalid variant gates',
            ),
            (
                'release-evidence',
                'sources = ["Sources"]',
                'sources = ["../outside"]',
                'release-evidence: invalid contract settings',
            ),
            (
                'release-evidence',
                'artifact-reject = ["placeholder", "TODO"]',
                'artifact-reject = ["["]',
                'release-evidence: invalid rejection pattern',
            ),
            (
                'apple-artifact',
                'team = "ABCDEFGHIJ"',
                'team = "invalid"',
                'apple-artifact: invalid contract settings',
            ),
            (
                'apple-artifact',
                'reports = ["Reports/*.json"]',
                'reports = []',
                'apple-artifact: invalid contract settings',
            ),
            pytest.param(
                'apple-artifact',
                '\nvariant = "cloud"\n',
                '\nvariant = "local"\n',
                'apple-artifact: duplicate platform/variant profile',
                id='duplicate-platform-variant',
            ),
        ),
    )
    @pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
    def test_strict_configuration(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        domain: Literal['release-evidence', 'apple-artifact'],
        old: str,
        new: str,
        message: str,
    ) -> None:
        """
        Reject unsafe paths, invalid variant references, and duplicate
        profiles.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer root with explicit evidence and artifact policy, without
            a source repository or JSON reports.
        write_file : FileWriter
            UTF-8 writer rooted in the isolated consumer directory.
        filename : str
            Selected standalone or embedded consumer-policy source.
        domain : str
            Consumer-owned release-evidence or apple-artifact policy domain.
        old : str
            Original consumer policy text selected for mutation.
        new : str
            Replacement policy text exercising strict configuration validation.
        message : str
            Complete diagnostic for the intended contract violation.
        """
        write_file('pyproject.toml', POLICY)
        assert POLICY.count(old) == 1
        policy = PolicyWriter(write_file, filename)(POLICY.replace(old, new, 1))
        before = snapshot_files(tmp_path)
        with (
            patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened,
            pytest.raises(ConfigurationError) as raised,
        ):
            load_release_config(tmp_path, domain)
        assert str(raised.value) == message
        assert [args[0].resolve() for args, _ in opened.call_args_list] == [
            policy.resolve(),
        ]
        assert snapshot_files(tmp_path) == before


# !SECTION
