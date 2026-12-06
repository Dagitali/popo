"""
:mod:`tests.unit.config.test_u_release_contracts` module.

Verify opt-in release-evidence and artifact-report configuration contracts.
"""

from pathlib import Path
from typing import Literal

import pytest

from popo.config import ConfigurationError
from popo.config.release_contracts import load_release_config
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestReleaseConfiguration:
    """Verify strict embedded and standalone release policies."""

    @pytest.mark.parametrize('domain', ('release-evidence', 'apple-artifact'))
    @pytest.mark.parametrize('text', ['', '[{domain}]\nunknown = true\n'])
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
        with pytest.raises(ConfigurationError):
            load_release_config(release_consumer, domain)
        assert snapshot_files(release_consumer) == before

    @pytest.mark.parametrize('domain', ('release-evidence', 'apple-artifact'))
    def test_nonfinite_policy_values(
        self,
        release_consumer: Path,
        domain: Literal['release-evidence', 'apple-artifact'],
    ) -> None:
        """
        Reject TOML non-finite numbers even inside nested literal rules.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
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
        policy.write_text(contents, encoding='utf-8')
        before = snapshot_files(release_consumer)
        with pytest.raises(ConfigurationError):
            load_release_config(release_consumer, domain)
        assert snapshot_files(release_consumer) == before

    @pytest.mark.parametrize(
        'domain,old,new',
        (
            (
                'release-evidence',
                'legacy-variant = "cloud"',
                'legacy-variant = "missing"',
            ),
            ('release-evidence', '["sync"]', '["unknown"]'),
            ('release-evidence', 'sources = ["Sources"]', 'sources = ["../outside"]'),
            (
                'release-evidence',
                'artifact-reject = ["placeholder", "TODO"]',
                'artifact-reject = ["["]',
            ),
            ('apple-artifact', 'team = "ABCDEFGHIJ"', 'team = "invalid"'),
            ('apple-artifact', 'reports = ["Reports/*.json"]', 'reports = []'),
            ('apple-artifact', 'variant = "cloud"', 'variant = "local"'),
        ),
    )
    def test_strict_configuration(
        self,
        release_consumer: Path,
        domain: Literal['release-evidence', 'apple-artifact'],
        old: str,
        new: str,
    ) -> None:
        """
        Reject unsafe paths, invalid variant references, and duplicate
        profiles.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        domain : str
            Consumer-owned release-evidence or apple-artifact policy domain.
        old : str
            Original consumer policy text selected for mutation.
        new : str
            Replacement policy text exercising strict configuration validation.
        """
        policy = release_consumer / 'pyproject.toml'
        contents = policy.read_text(encoding='utf-8')
        assert old in contents
        policy.write_text(contents.replace(old, new), encoding='utf-8')
        before = snapshot_files(release_consumer)
        with pytest.raises(ConfigurationError):
            load_release_config(release_consumer, domain)
        assert snapshot_files(release_consumer) == before


# !SECTION
