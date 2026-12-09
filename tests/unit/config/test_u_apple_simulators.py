"""
:mod:`tests.unit.config.test_u_apple_simulators` module.

Unit tests for :mod:`popo.config.apple_simulators`.

Notes
-----
Verify explicit simulator profiles and authoritative standalone policy.
"""

import json
from pathlib import Path
from typing import Literal

import pytest

from popo.config import ConfigurationError
from popo.config.apple_simulators import SimulatorProfile, load_simulator_profiles
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: CONSTANTS


PROFILE_TABLE = 'apple-simulators.profiles.compact'
PROFILE_SETTINGS = """platform = "iOS"
minimum-version = "26.0"
maximum-version-exclusive = "27.0"
name-prefix = "Phone"
contains-any = ["Max", "Plus"]
exclude-prefixes = ["Phone Duo"]
exclude-contains = ["Mini"]
runtime-order = "latest"
"""


# !SECTION


# SECTION: TESTS


@pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
class TestSimulatorProfileConfiguration:
    """Validate complete simulator rules without inventory or native tools."""

    @pytest.mark.parametrize(
        'before,after,cause',
        (
            ('"latest"', '"oldest"', 'invalid simulator profile schema'),
            ('"26.0"', '"26"', 'invalid simulator version'),
            ('"26.0"', '" 26.0"', 'invalid simulator version'),
            ('"27.0"', '"25.0"', 'invalid simulator version range'),
            ('name-prefix', 'unknown-field', 'invalid simulator profile schema'),
            (
                'contains-any = ["Max", "Plus"]',
                'contains-any = ["Max", "Max"]',
                'invalid simulator profile schema',
            ),
            (
                'name-prefix = "Phone"',
                'name-prefix = "PRIVATE\\n"',
                'invalid simulator profile schema',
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
        cause: str,
    ) -> None:
        """
        Reject unknown fields, malformed versions, ranges, and duplicate
        matchers.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated consumer root containing only the selected policy.
        write_file : FileWriter
            UTF-8 writer for trusted policy fixture paths.
        filename : str
            Standalone or embedded consumer policy filename.
        before, after : str
            Unique original setting and its single invalid replacement.
        cause : str
            Exact domain diagnostic retained as the configuration error cause.
        """
        assert PROFILE_SETTINGS.count(before) == 1
        PolicyWriter(write_file, filename, PROFILE_TABLE)(
            PROFILE_SETTINGS.replace(before, after, 1),
        )
        files_before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_simulator_profiles(tmp_path)
        assert str(raised.value) == 'apple-simulators: invalid profile settings'
        assert isinstance(raised.value.__cause__, ConfigurationError)
        assert str(raised.value.__cause__) == cause
        assert snapshot_files(tmp_path) == files_before

    @pytest.mark.parametrize('maximum', (None, '27.0'))
    @pytest.mark.parametrize('order', ('latest', 'name-first'))
    @pytest.mark.parametrize('prefix', ('Phone', 'tool.popo.Phone🚀'))
    def test_complete_profile(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        maximum: str | None,
        order: Literal['latest', 'name-first'],
        prefix: str,
    ) -> None:
        """
        Retain complete matching rules, bounds, ordering, and literal names.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated consumer root containing the configured profile.
        write_file : FileWriter
            UTF-8 writer creating the selected policy.
        filename : str
            Standalone or embedded consumer policy filename.
        maximum : str or None
            Explicit exclusive ceiling, or an unbounded runtime range.
        order : {'latest', 'name-first'}
            Numeric runtime or legacy name-first selection policy.
        prefix : str
            Literal prefix, including namespace-like text and non-BMP Unicode.
        """
        settings = PROFILE_SETTINGS.replace('"latest"', json.dumps(order), 1)
        settings = settings.replace(
            '"Phone"',
            json.dumps(prefix, ensure_ascii=False),
            1,
        )
        if maximum is None:
            settings = settings.replace('maximum-version-exclusive = "27.0"\n', '', 1)
        PolicyWriter(write_file, filename, PROFILE_TABLE)(settings)
        files_before = snapshot_files(tmp_path)
        assert load_simulator_profiles(tmp_path) == {
            'compact': SimulatorProfile(
                platform='iOS',
                minimum=(26, 0, 0),
                maximum=None if maximum is None else (27, 0, 0),
                prefix=prefix,
                contains=('Max', 'Plus'),
                excluded_prefixes=('Phone Duo',),
                excluded_fragments=('Mini',),
                order=order,
            ),
        }
        assert snapshot_files(tmp_path) == files_before


class TestSimulatorPolicyPrecedence:
    """Reject invalid authoritative standalone settings without merging."""

    @pytest.mark.parametrize(
        'standalone',
        (
            pytest.param('', id='empty-policy'),
            pytest.param('unknown = true', id='missing-domain'),
            pytest.param('[apple-simulators]\nprofiles={}', id='empty-profiles'),
            pytest.param('[apple-simulators]\nprofiles=[]', id='invalid-profiles'),
        ),
    )
    def test_standalone_precedence(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        standalone: str,
    ) -> None:
        """
        Do not merge missing or malformed standalone settings with embedded
        policy.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer containing valid embedded and invalid standalone policy.
        write_file : FileWriter
            UTF-8 writer creating both independent policy sources.
        standalone : str
            Missing or malformed standalone settings that must take precedence.
        """
        PolicyWriter(write_file, 'pyproject.toml', PROFILE_TABLE)(PROFILE_SETTINGS)
        write_file('popo.toml', standalone)
        files_before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_simulator_profiles(tmp_path)
        assert str(raised.value) == 'apple-simulators: invalid profile settings'
        assert snapshot_files(tmp_path) == files_before


# !SECTION
