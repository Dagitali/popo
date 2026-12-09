"""
:mod:`tests.unit.config.test_u_source_checks` module.

Unit tests for :mod:`popo.config.source_checks`.

Notes
-----
Verify shared selection validation across source and log policy domains.
"""

import json
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

import pytest

from popo.config._common import ConfigurationError
from popo.config.source_checks import load_source_check
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class SourcePolicyWriter:
    """
    Write valid domain defaults with caller-supplied selection overrides.

    Attributes
    ----------
    policy : PolicyWriter
        Selected source and native source/log domain namespace.

    Notes
    -----
    Accept include/exclude overrides without mutating them. Log cases receive
    a valid named literal so selection errors remain independent of
    domain-specific rule validation. Construction performs no I/O.
    """

    policy: PolicyWriter

    def __call__(
        self,
        overrides: Mapping[str, object],
    ) -> Path:
        """
        Serialize selection values with TOML-compatible JSON escaping.

        Parameters
        ----------
        overrides : Mapping[str, object]
            Scalar or array selection values to replace ordered defaults.

        Returns
        -------
        pathlib.Path
            Written standalone or embedded policy; no configuration is
            loaded here.

        Raises
        ------
        TypeError, ValueError
            Fixture values cannot be serialized as JSON.
        OSError, UnicodeError
            Policy directories or UTF-8 contents cannot be written.
        """
        settings = {'include': ('second/*', 'first/*'), **overrides}
        body = '\n'.join(
            f'{key}={json.dumps(value, ensure_ascii=False)}'
            for key, value in settings.items()
        )
        if self.policy.table == 'logs':
            body += '\npatterns={diagnostic="warning"}'
        return self.policy(body)


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='write_policy', params=('popo.toml', 'pyproject.toml'))
def write_policy_fixture(
    request: pytest.FixtureRequest,
    domain: str,
    write_file: FileWriter,
) -> SourcePolicyWriter:
    """
    Write valid domain defaults with caller-supplied selection overrides.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Standalone or embedded policy source selected independently.
    domain : str
        Native source or log domain selected for the scenario.
    write_file : FileWriter
        UTF-8 writer creating the isolated consumer policy.

    Returns
    -------
    SourcePolicyWriter
        Writer accepting include/exclude overrides without mutating them.
        Log cases receive a valid named literal so selection errors remain
        independent of domain-specific rule validation.
    """
    return SourcePolicyWriter(
        PolicyWriter(write_file, str(request.param), table=domain),
    )


# !SECTION


# SECTION: TESTS


@pytest.mark.parametrize('domain', ('python-source', 'swift-source', 'logs'))
class TestSourceSelectionPolicy:
    """Apply common pattern contracts without coupling consumer languages."""

    @pytest.mark.parametrize('setting', ('include', 'exclude'))
    @pytest.mark.parametrize(
        'pattern',
        ('../outside', 'absolute', 'nested/../outside'),
    )
    def test_escaping_patterns_identify_the_setting(
        self,
        tmp_path: Path,
        domain: str,
        write_policy: SourcePolicyWriter,
        setting: str,
        pattern: str,
    ) -> None:
        """
        Reject unsafe includes and excludes with specific setting names.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        domain : str
            Native check domain selected for the scenario.
        write_policy : SourcePolicyWriter
            Shared policy writer preserving domain-specific valid defaults.
        setting : str
            Configuration setting selected for mutation.
        pattern : str
            Glob or literal selection passed to the operation.
        """
        selected = (
            str(tmp_path.parent / 'outside') if pattern == 'absolute' else pattern
        )
        policy = {'include': ['*.py'], 'exclude': []} | {setting: [selected]}
        original = deepcopy(policy)
        write_policy(policy)
        assert policy == original
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_source_check(tmp_path, domain)
        assert (
            str(raised.value)
            == f'{domain}.{setting} must stay inside the selected root'
        )
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'setting,value,message',
        (
            *(
                pytest.param(setting, value, message, id=f'{setting}-{label}')
                for setting in ('include', 'exclude')
                for label, value, message in (
                    ('boolean', False, 'must be an array of nonempty strings'),
                    ('integer', 1, 'must be an array of nonempty strings'),
                    ('scalar', '*.py', 'must be an array of nonempty strings'),
                    ('nonstring', (1,), 'must be an array of nonempty strings'),
                    ('empty', ('',), 'must be an array of nonempty strings'),
                    ('blank', (' ',), 'must be an array of nonempty strings'),
                    ('duplicate', ('same', 'same'), 'contains duplicates'),
                )
            ),
            pytest.param('include', (), 'must not be empty', id='empty-selection'),
        ),
    )
    def test_malformed_patterns_identify_the_setting(
        self,
        tmp_path: Path,
        domain: str,
        write_policy: SourcePolicyWriter,
        setting: str,
        value: object,
        message: str,
    ) -> None:
        """
        Reject malformed arrays and empty selections before domain rules.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated root containing the selected consumer policy.
        domain : str
            Python, Swift or log policy domain under test.
        write_policy : SourcePolicyWriter
            Shared policy writer supplying valid unrelated defaults.
        setting : str
            Include or exclude setting receiving the malformed value.
        value : object
            Invalid scalar or immutable array fixture serialized as TOML.
        message : str
            Exact shared-parser diagnostic after the setting identifier.
        """
        write_policy({setting: value})
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_source_check(tmp_path, domain)
        assert str(raised.value) == f'{domain}.{setting} {message}'
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'filename',
        (None, 'popo.toml', 'pyproject.toml'),
        ids=('absent', 'standalone-empty', 'embedded-empty'),
    )
    def test_missing_policy_is_explicit(
        self,
        tmp_path: Path,
        domain: str,
        write_file: FileWriter,
        filename: str | None,
    ) -> None:
        """
        Reject absent opt-in tables without silently selecting source checks.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer root without a domain table in either policy source.
        domain : str
            Python, Swift or log domain whose explicit policy is required.
        write_file : FileWriter
            UTF-8 writer creating the selected empty policy, when present.
        filename : str or None
            Empty policy source, or None to leave both sources absent.
        """
        if filename is not None:
            write_file(filename, '')
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_source_check(tmp_path, domain)
        assert str(raised.value) == f'{domain} must be a TOML table'
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'exclusions',
        (
            pytest.param(None, id='omitted'),
            pytest.param((), id='explicit-empty'),
            pytest.param(('second/*', 'first/*'), id='ordered-patterns'),
            pytest.param(('second/😀*', 'first/é*'), id='unicode-patterns'),
        ),
    )
    def test_optional_exclusions_preserve_order(
        self,
        tmp_path: Path,
        domain: str,
        write_policy: SourcePolicyWriter,
        exclusions: tuple[str, ...] | None,
    ) -> None:
        """
        Preserve pattern order with omitted, empty or explicit exclusions.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        domain : str
            Native check domain selected for the scenario.
        write_policy : SourcePolicyWriter
            Shared policy writer preserving domain-specific valid defaults.
        exclusions : tuple[str, ...] | None
            Excluded input patterns, or None to use policy defaults.
        """
        write_policy({} if exclusions is None else {'exclude': exclusions})
        before = snapshot_files(tmp_path)
        config = load_source_check(tmp_path, domain)
        assert config.include == ('second/*', 'first/*')
        assert config.exclude == (exclusions or ())
        assert snapshot_files(tmp_path) == before


# !SECTION
