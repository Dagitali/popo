"""
:mod:`tests.unit.config.test_u_apple_metadata_policy` module.

Reject unsafe selectors, contradictory keys and unsupported metadata values.
"""

from pathlib import Path

import pytest

from popo.config import ConfigurationError
from popo.config.apple_metadata import load_apple_metadata_config
from tests.support.apple_metadata import POLICY
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestAppleMetadataConfiguration:
    """Check explicit selectors, typed expectations and rule requirements."""

    @pytest.mark.parametrize(
        ('content', 'message'),
        (
            pytest.param(
                '[tool.popo.apple-metadata]\nrules=[]',
                'apple-metadata: requires nonempty rules',
                id='empty-rules',
            ),
            pytest.param(
                '[[tool.popo.apple-metadata.rules]]\n'
                'id="empty"\nkind="plist"\npath="Info.plist"',
                'apple-metadata: empty rule requirements',
                id='empty-requirements',
            ),
        ),
    )
    def test_empty_rules_or_requirements_are_rejected(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        content: str,
        message: str,
    ) -> None:
        """
        Reject policies with no rules or rules with no assertions to perform.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated consumer root without native metadata files.
        write_file : FileWriter
            UTF-8 writer creating only the malformed policy.
        content : str
            Explicit empty rule collection or otherwise valid empty plist rule.
        message : str
            Exact loader diagnostic identifying the missing requirements.
        """
        write_file('pyproject.toml', content)
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_apple_metadata_config(tmp_path)
        assert str(raised.value) == message
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'before,after,message',
        (
            pytest.param(
                'kind = "plist"',
                'kind = "json"',
                'kind must be plist or xcode',
                id='invalid-kind',
            ),
            pytest.param(
                'id = "privacy"',
                'id = "invalid id"',
                'invalid rule id',
                id='invalid-id',
            ),
            pytest.param(
                'id = "identity"',
                'id = "privacy"',
                'duplicate rule id',
                id='duplicate-id',
            ),
            pytest.param(
                'path = "Info.plist"',
                'path = "../Info.plist"',
                'requires a confined literal path',
                id='parent-path',
            ),
            pytest.param(
                'path = "Info.plist"',
                'path = "/Info.plist"',
                'requires a confined literal path',
                id='absolute-path',
            ),
            pytest.param(
                'path = "Info.plist"',
                'path = "./Info.plist"',
                'requires a confined literal path',
                id='dot-path',
            ),
            pytest.param(
                'path = "Info.plist"',
                'path = ""',
                'requires a confined literal path',
                id='empty-path',
            ),
            pytest.param(
                'path = "Info.plist"',
                'path = 1',
                'requires a confined literal path',
                id='nonstring-path',
            ),
            pytest.param(
                'absent = ["PrivateKey"]',
                'unknown = true',
                'unknown rule setting',
                id='unknown-setting',
            ),
            pytest.param(
                'absent = ["PrivateKey"]',
                'absent = [1]',
                'expected a list of nonblank strings',
                id='nonstring-list-member',
            ),
            pytest.param(
                'absent = ["PrivateKey"]',
                'absent = ["a", "a"]',
                'duplicate list entry',
                id='duplicate-list-member',
            ),
            pytest.param(
                'absent = ["PrivateKey"]',
                'absent = ["ITSAppUsesNonExemptEncryption"]',
                'contradictory key requirements',
                id='contradictory-keys',
            ),
            pytest.param(
                'absent = ["PrivateKey"]',
                'target = "not-allowed"',
                'plist rules cannot select targets',
                id='plist-target',
            ),
            pytest.param(
                'target = "Example"',
                'scope = "invalid"',
                'invalid xcode scope',
                id='invalid-scope',
            ),
            pytest.param(
                'target = "Example"',
                'scope = "project"\ntarget = "Example"',
                'xcode needs target, configurations and string values',
                id='project-scope-target',
            ),
            pytest.param(
                'target = "Example"',
                'target = 1',
                'target must be a string',
                id='nonstring-target',
            ),
            pytest.param(
                'target = "Example"',
                'target = ""',
                'xcode needs target, configurations and string values',
                id='empty-target',
            ),
            pytest.param(
                'target = "Example"\nconfigurations = ["Debug", "Release"]',
                'target = "Example"\nconfigurations = []',
                'xcode needs target, configurations and string values',
                id='empty-configurations',
            ),
            pytest.param(
                'PRODUCT_BUNDLE_IDENTIFIER = "com.example.app"',
                'S = false',
                'xcode needs target, configurations and string values',
                id='nonstring-xcode-value',
            ),
            pytest.param(
                'ITSAppUsesNonExemptEncryption = false',
                'Value = inf',
                'unsupported expected values',
                id='nonfinite-value',
            ),
            pytest.param(
                'ITSAppUsesNonExemptEncryption = false',
                'Value = 2026-11-03',
                'unsupported expected values',
                id='date-value',
            ),
        ),
    )
    def test_invalid_policy_is_rejected(
        self,
        tmp_path: Path,
        before: str,
        after: str,
        message: str,
    ) -> None:
        """
        Reject unsafe selectors, contradictory keys and unsupported values.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable policy root.
        before, after : str
            Literal mutation isolating one invalid policy field.
        message : str
            Exact diagnostic detail following the Apple-metadata prefix.
        """
        assert POLICY.count(before) == 1
        (tmp_path / 'pyproject.toml').write_text(
            POLICY.replace(before, after, 1),
            encoding='utf-8',
        )
        original = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_apple_metadata_config(tmp_path)
        assert str(raised.value) == f'apple-metadata: {message}'
        assert snapshot_files(tmp_path) == original


# !SECTION
