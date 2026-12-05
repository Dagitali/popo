"""
:mod:`tests.unit.config.test_u_apple_ci` module.

Validate explicit Apple CI rules and authoritative standalone configuration.
"""

from pathlib import Path

import pytest

from popo.config import ConfigurationError
from popo.config.apple_ci import load_apple_ci_config
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: TESTS


@pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
class TestAppleCIConfiguration:
    """Reject invalid paths, selector namespaces, and group references."""

    @pytest.mark.parametrize(
        ('before', 'after', 'message'),
        [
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
        ],
    )
    def test_invalid_config(
        self,
        apple_ci_consumer: Path,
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
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        write_file : FileWriter
            Writer rooted in the same temporary consumer.
        filename : str
            Standalone or embedded authoritative policy source.
        before : str
            Original text to locate in consumer policy or declarations before
            mutation.
        after : str
            Replacement declaration text selecting the rejection case.
        message : str
            Complete configuration diagnostic for the selected invalid rule.
        """
        content = (apple_ci_consumer / 'pyproject.toml').read_text(encoding='utf-8')
        assert before in content
        PolicyWriter(write_file, filename)(content.replace(before, after))
        files_before = snapshot_files(apple_ci_consumer)
        with pytest.raises(ConfigurationError) as raised:
            load_apple_ci_config(apple_ci_consumer)
        assert str(raised.value) == message
        assert snapshot_files(apple_ci_consumer) == files_before


class TestAppleCIStandalonePrecedence:
    """Keep standalone configuration authoritative without merging."""

    def test_standalone_precedence(
        self,
        apple_ci_consumer: Path,
    ) -> None:
        """
        Standalone configuration replaces embedded policy without merging.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        """
        (apple_ci_consumer / 'popo.toml').write_text(
            '[apple-ci-policy]\nunknown = true',
            encoding='utf-8',
        )
        before = snapshot_files(apple_ci_consumer)
        with pytest.raises(ConfigurationError) as raised:
            load_apple_ci_config(apple_ci_consumer)
        assert str(raised.value) == 'apple-ci-policy: invalid contract settings'
        assert snapshot_files(apple_ci_consumer) == before


# !SECTION
