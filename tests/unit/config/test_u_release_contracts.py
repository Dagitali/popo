"""
:mod:`tests.unit.config.test_u_release_contracts` module.

Verify opt-in release-evidence and artifact-report configuration contracts.
"""

from pathlib import Path
from typing import Literal

import pytest

from popo.config import ConfigurationError
from popo.config.release_contracts import load_release_config
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: TESTS


class TestReleaseConfiguration:
    """Verify strict embedded and standalone release policies."""

    @pytest.mark.parametrize('domain', ('release-evidence', 'apple-artifact'))
    @pytest.mark.parametrize('text', ('', '[{domain}]\nunknown = true\n'))
    def test_missing_unknown_and_standalone_policy(
        self,
        release_consumer: Path,
        domain: Literal['release-evidence', 'apple-artifact'],
        text: str,
    ) -> None:
        """
        Standalone configuration takes precedence without an implicit merge.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        domain : str
            Consumer-owned release-evidence or apple-artifact policy domain.
        text : str
            Consumer policy text selecting the missing, malformed, or
            standalone configuration case.
        """
        standalone = release_consumer / 'popo.toml'
        standalone.write_text(text.format(domain=domain), encoding='utf-8')
        before = snapshot_files(release_consumer)
        with pytest.raises(ConfigurationError) as raised:
            load_release_config(release_consumer, domain)
        assert str(raised.value) == (
            f'{domain}: invalid contract settings'
            if text
            else f'{domain} must be a TOML table'
        )
        assert snapshot_files(release_consumer) == before

    @pytest.mark.parametrize('domain', ('release-evidence', 'apple-artifact'))
    @pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
    def test_nonfinite_policy_values(
        self,
        release_consumer: Path,
        write_file: FileWriter,
        filename: str,
        domain: Literal['release-evidence', 'apple-artifact'],
    ) -> None:
        """
        Reject TOML non-finite numbers even inside nested literal rules.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        write_file : FileWriter
            UTF-8 writer rooted in the isolated consumer directory.
        filename : str
            Selected standalone or embedded consumer-policy source.
        domain : str
            Consumer-owned release-evidence or apple-artifact policy domain.
        """
        policy = release_consumer / 'pyproject.toml'
        contents = policy.read_text(encoding='utf-8')
        if domain == 'apple-artifact':
            marker = 'CFBundleIdentifier = "com.example.app"'
            assert marker in contents
            contents = contents.replace(marker, marker + ', nested = {value = nan}')
        else:
            contents += '\n[tool.popo.release-evidence.extra]\nvalue = nan\n'
        PolicyWriter(write_file, filename)(contents)
        before = snapshot_files(release_consumer)
        message = {
            'release-evidence': 'release-evidence: invalid contract settings',
            'apple-artifact': 'apple-artifact: policy requires finite JSON values',
        }[domain]
        with pytest.raises(ConfigurationError) as raised:
            load_release_config(release_consumer, domain)
        assert str(raised.value) == message
        assert snapshot_files(release_consumer) == before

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
            (
                'apple-artifact',
                'variant = "cloud"',
                'variant = "local"',
                'apple-artifact: duplicate platform/variant profile',
            ),
        ),
    )
    @pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
    def test_strict_configuration(
        self,
        release_consumer: Path,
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
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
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
        policy = release_consumer / 'pyproject.toml'
        contents = policy.read_text(encoding='utf-8')
        assert old in contents
        PolicyWriter(write_file, filename)(contents.replace(old, new))
        before = snapshot_files(release_consumer)
        with pytest.raises(ConfigurationError) as raised:
            load_release_config(release_consumer, domain)
        assert str(raised.value) == message
        assert snapshot_files(release_consumer) == before


# !SECTION
