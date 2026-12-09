"""
:mod:`tests.unit.config.test_u_apple_release` module.

Unit tests for :mod:`popo.config.apple_release`.

Notes
-----
Reject unsafe or ambiguous release policy before native inputs are read.
"""

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.config import ConfigurationError
from popo.config.apple_release import AppleReleaseConfig, load_apple_release_config
from tests.support.apple_release import POLICY
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: TESTS


@pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
class TestAppleReleaseConfiguration:
    """Keep consumer selectors explicit and independently configurable."""

    @pytest.mark.parametrize(
        'before,after,message',
        (
            pytest.param(
                POLICY,
                '',
                'apple-release must be a TOML table',
                id='missing',
            ),
            pytest.param(
                '',
                'unknown=true\n',
                'apple-release: unknown setting',
                id='unknown',
            ),
            pytest.param(
                'Example.xcodeproj/project.pbxproj',
                '../PRIVATE',
                'apple-release.project: requires a confined literal path',
                id='path',
            ),
            pytest.param(
                'target = "Example"',
                'target = ""',
                'target must be a non-empty string',
                id='target',
            ),
            pytest.param(
                '["Debug", "Release"]',
                '[]',
                'apple-release: requires configurations',
                id='empty',
            ),
            pytest.param(
                '["Debug", "Release"]',
                '["Debug", "Debug"]',
                'apple-release.configurations contains duplicates',
                id='duplicate',
            ),
            pytest.param(
                '["Debug", "Release"]',
                'true',
                'apple-release.configurations must be an array of nonempty strings',
                id='config-type',
            ),
            pytest.param(
                '',
                'tag-prefix=" PRIVATE "\n',
                'apple-release: invalid tag-prefix',
                id='prefix',
            ),
            pytest.param(
                '',
                'product-type=false\n',
                'product-type must be a non-empty string',
                id='product',
            ),
        ),
    )
    def test_invalid_configuration_fails_before_input_reads(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        before: str,
        after: str,
        message: str,
    ) -> None:
        """
        Reject malformed selection, path and tag convention settings.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Policy root with no project files.
        write_file : FileWriter
            UTF-8 writer creating only the selected consumer policy.
        filename : str
            Standalone or embedded policy source exercised independently.
        before : str
            Unique policy fragment to replace; empty appends a setting.
        after : str
            Independent invalid replacement or appended setting.
        message : str
            Exact diagnostic identifying the intended failure.
        """
        if before:
            assert POLICY.count(before) == 1
            text = POLICY.replace(before, after, 1)
        else:
            text = POLICY + after
        policy = PolicyWriter(write_file, filename)(text)
        snapshot = snapshot_files(tmp_path)
        with (
            patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened,
            pytest.raises(ConfigurationError) as raised,
        ):
            load_apple_release_config(tmp_path)
        assert str(raised.value) == message
        assert [args[0].resolve() for args, _ in opened.call_args_list] == [
            policy.resolve(),
        ]
        assert snapshot_files(tmp_path) == snapshot

    @pytest.mark.parametrize('prefix', (None, '', 'release/'))
    @pytest.mark.parametrize('product_type', (None, 'com.example.tool.popo.product'))
    def test_policy_preserves_explicit_selectors(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        prefix: str | None,
        product_type: str | None,
    ) -> None:
        """
        Load complete selectors and retain explicit tag/product conventions.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer policy root independent of Python project metadata.
        write_file : FileWriter
            UTF-8 writer creating only the selected consumer policy.
        filename : str
            Standalone or embedded policy source exercised independently.
        prefix : str or None
            Explicit empty/literal prefix, or None to retain the default.
        product_type : str or None
            Explicit consumer product type, or None for application defaults.

        Notes
        -----
        Accept standard standalone configuration and an empty tag prefix.
        Both namespaces must preserve literal field values and load without
        reading native project metadata.
        """
        settings = {'tag-prefix': prefix, 'product-type': product_type}
        text = POLICY + '\n'.join(
            f'{key}={json.dumps(value)}'
            for key, value in settings.items()
            if value is not None
        )
        policy = PolicyWriter(write_file, filename)(text)
        snapshot = snapshot_files(tmp_path)
        with patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened:
            config = load_apple_release_config(tmp_path)
        assert config == AppleReleaseConfig(
            project='Example.xcodeproj/project.pbxproj',
            target='Example',
            configurations=('Debug', 'Release'),
            product_type='com.apple.product-type.application'
            if product_type is None
            else product_type,
            tag_prefix='v' if prefix is None else prefix,
        )
        assert [args[0].resolve() for args, _ in opened.call_args_list] == [
            policy.resolve(),
        ]
        assert snapshot_files(tmp_path) == snapshot


# !SECTION
