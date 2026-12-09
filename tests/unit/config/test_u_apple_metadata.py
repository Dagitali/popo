"""
:mod:`tests.unit.config.test_u_apple_metadata` module.

Unit tests for :mod:`popo.config.apple_metadata`.

Notes
-----
Reject malformed Apple metadata policies independently of native file reads.

Reject ambiguous optional expectations, key patterns and discovery selectors.
"""

from pathlib import Path
from unittest.mock import patch

import pytest

from popo.config import ConfigurationError
from popo.config.apple_metadata import load_apple_metadata_config
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: CONSTANTS


RULE = """[[tool.popo.apple-metadata.rules]]
id = "local"
kind = "plist"
path = "Config/Local.plist"
absent = ["Secret"]
"""
COVERAGE = """[[tool.popo.apple-metadata.coverage]]
id = "local-scope"
include = ["Config/Local*.plist"]
rule-ids = ["local"]
"""


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='write_policy', params=('popo.toml', 'pyproject.toml'))
def write_policy_fixture(
    request: pytest.FixtureRequest,
    write_file: FileWriter,
) -> PolicyWriter:
    """
    Write metadata policy under either supported consumer namespace.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Standalone or embedded policy source selected for this scenario.
    write_file : FileWriter
        UTF-8 writer rooted in the isolated consumer directory.

    Returns
    -------
    PolicyWriter
        Writer preserving literal values while transforming table headers,
        without reading configuration or native metadata inputs.
    """
    return PolicyWriter(write_file, str(request.param))


# !SECTION


# SECTION: TESTS


class TestAppleMetadataCoverageConfiguration:
    """Reject unsafe discovery selectors and ambiguous coverage references."""

    def test_invalid_coverage_collection_is_rejected(
        self,
        tmp_path: Path,
        write_policy: PolicyWriter,
    ) -> None:
        """
        Reject a table where a coverage array is required.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable consumer root.
        write_policy : PolicyWriter
            Writer selecting standalone or embedded policy independently.
        """
        write_policy(
            '[tool.popo.apple-metadata]\ncoverage = {}\n' + RULE,
        )
        original = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_apple_metadata_config(tmp_path)
        assert str(raised.value) == 'apple-metadata: coverage must be a list'
        assert snapshot_files(tmp_path) == original

    @pytest.mark.parametrize(
        'before,after,message',
        (
            ('id = "local-scope"', 'id = "local"', 'invalid or duplicate coverage id'),
            ('id = "local-scope"', 'id = 1', 'invalid or duplicate coverage id'),
            (
                'id = "local-scope"',
                'id = "invalid id"',
                'invalid or duplicate coverage id',
            ),
            (
                'rule-ids = ["local"]',
                'rule-ids = ["unknown"]',
                'coverage needs patterns and plist rules',
            ),
            (
                'rule-ids = ["local"]',
                'rule-ids = []',
                'coverage needs patterns and plist rules',
            ),
            (
                'include = ["Config/Local*.plist"]',
                'include = []',
                'coverage needs patterns and plist rules',
            ),
            (
                'include = ["Config/Local*.plist"]',
                'include = ["../*.plist"]',
                'requires a confined literal path',
            ),
            (
                'include = ["Config/Local*.plist"]',
                'include = ["/Config/*.plist"]',
                'requires a confined literal path',
            ),
            (
                'include = ["Config/Local*.plist"]',
                'include = ["Config/**/*.plist"]',
                'coverage needs literal directories and filename globs',
            ),
            (
                'include = ["Config/Local*.plist"]',
                'include = ["*/Local.plist"]',
                'coverage needs literal directories and filename globs',
            ),
            (
                'include = ["Config/Local*.plist"]',
                'include = ["Config/./*.plist"]',
                'requires a confined literal path',
            ),
            (
                'include = ["Config/Local*.plist"]',
                'unknown = true',
                'invalid coverage settings',
            ),
        ),
    )
    def test_invalid_file_coverage_is_rejected(
        self,
        tmp_path: Path,
        write_policy: PolicyWriter,
        before: str,
        after: str,
        message: str,
    ) -> None:
        """
        Reject unconfined discovery, unknown references and reused identifiers.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable consumer root.
        write_policy : PolicyWriter
            Writer selecting standalone or embedded policy independently.
        before, after : str
            Independent coverage mutation.
        message : str
            Exact diagnostic detail following the Apple-metadata prefix.
        """
        assert COVERAGE.count(before) == 1
        write_policy(
            RULE + COVERAGE.replace(before, after, 1),
        )
        original = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_apple_metadata_config(tmp_path)
        assert str(raised.value) == f'apple-metadata: {message}'
        assert snapshot_files(tmp_path) == original


class TestAppleMetadataRuleAssertions:
    """Keep new contracts opt-in and reject unsafe or contradictory policy."""

    @pytest.mark.parametrize(
        'extra,message',
        (
            ('optional-expected = []', 'unsupported optional values'),
            ('optional-expected = {Value = inf}', 'unsupported optional values'),
            (
                'optional-expected = {Secret = "value"}',
                'contradictory key requirements',
            ),
            (
                'expected = {Value = "a"}\noptional-expected = {Value = "a"}',
                'contradictory key requirements',
            ),
            ('required-anywhere = ["Secret"]', 'contradictory key requirements'),
            ('required-anywhere = [1]', 'expected a list of nonblank strings'),
            ('absent-patterns = ["["]', 'invalid key pattern'),
            ('absent-patterns = [" "]', 'expected a list of nonblank strings'),
            (
                'absent-patterns = ["Value"]\nexpected = {Value = "value"}',
                'contradictory key requirements',
            ),
            (
                'absent-patterns = ["Value"]\nrequired-anywhere = ["Value"]',
                'contradictory key requirements',
            ),
            (
                'absent-patterns = ["Value"]\noptional-expected = {Value = "v"}',
                'contradictory key requirements',
            ),
        ),
    )
    def test_invalid_extensions_are_rejected(
        self,
        tmp_path: Path,
        write_policy: PolicyWriter,
        extra: str,
        message: str,
    ) -> None:
        """
        Reject invalid values, regular expressions and conflicting assertions.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable consumer root.
        write_policy : PolicyWriter
            Writer selecting standalone or embedded policy independently.
        extra : str
            Malformed or contradictory rule fields.
        message : str
            Exact diagnostic detail following the Apple-metadata prefix.
        """
        write_policy(RULE + extra)
        original = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_apple_metadata_config(tmp_path)
        assert str(raised.value) == f'apple-metadata: {message}'
        assert snapshot_files(tmp_path) == original

    @pytest.mark.parametrize(
        'value,expected',
        (
            pytest.param('false', False, id='false'),
            pytest.param('0', 0, id='zero'),
            pytest.param('[]', [], id='array'),
            pytest.param('{Enabled = true}', {'Enabled': True}, id='table'),
            pytest.param('true', True, id='true'),
            pytest.param('""', '', id='empty-string'),
            pytest.param('1.5', 1.5, id='finite-float'),
            pytest.param('[{Enabled = false}]', [{'Enabled': False}], id='nested'),
        ),
    )
    def test_optional_plist_values_remain_typed(
        self,
        tmp_path: Path,
        write_policy: PolicyWriter,
        value: str,
        expected: object,
    ) -> None:
        """
        Load typed optional plist expectations without reading metadata.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable consumer root.
        write_policy : PolicyWriter
            Writer selecting standalone or embedded policy independently.
        value : str
            Supported native value represented in TOML.
        expected : object
            Independent decoded value, including its exact native type.
        """
        policy = write_policy(
            RULE + f'optional-expected = {{Value = {value}}}\n' + COVERAGE,
        )
        original = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            config = load_apple_metadata_config(tmp_path)
        read.assert_called_once_with(policy, encoding='utf-8')
        assert config.rules[0].optional_expected == {'Value': expected}
        assert type(config.rules[0].optional_expected['Value']) is type(expected)
        assert config.coverage[0].rule_ids == ('local',)
        assert snapshot_files(tmp_path) == original


class TestAppleMetadataSelectionConfiguration:
    """Keep all-configuration selection separate from named selectors."""

    @pytest.mark.parametrize(
        'fields',
        (
            'target = "Example"',
            'configurations = ["Debug"]',
            'optional-expected = {Value = false}',
        ),
    )
    def test_invalid_global_selection_is_rejected(
        self,
        tmp_path: Path,
        write_policy: PolicyWriter,
        fields: str,
    ) -> None:
        """
        Keep all-configuration selection independent of named lists.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable consumer root.
        write_policy : PolicyWriter
            Writer selecting standalone or embedded policy independently.
        fields : str
            Invalid global selector or non-string setting expectation.
        """
        assert RULE.count('kind = "plist"') == 1
        policy = RULE.replace('kind = "plist"', 'kind = "xcode"', 1)
        write_policy(
            policy + 'scope = "all-configurations"\n' + fields,
        )
        original = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_apple_metadata_config(tmp_path)
        assert str(raised.value) == (
            'apple-metadata: xcode needs target, configurations and string values'
        )
        assert snapshot_files(tmp_path) == original


# !SECTION
