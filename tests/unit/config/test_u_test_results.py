"""
:mod:`tests.unit.config.test_u_test_results` module.

Unit tests for :mod:`popo.config.test_results`.

Notes
-----
Reject malformed result policy and preserve explicit acceptance thresholds.
"""

from pathlib import Path

import pytest

from popo.config import ConfigurationError
from popo.config.source_checks import SourceCheckConfig
from popo.config.test_results import TestResultsConfig as ResultConfig
from popo.config.test_results import load_test_results_config
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: CONSTANTS


RESULT_SETTINGS = 'adapter="xcode-summary"\ninclude=["*.json"]'
EXPECTED_THRESHOLDS = (
    ('minimum-tests', 1),
    ('minimum-passed', 1),
    ('maximum-failed', 0),
    ('maximum-skipped', 0),
    ('maximum-warnings', 0),
)


# !SECTION


# SECTION: TESTS


@pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
class TestResultPolicy:
    """Keep adapter selection explicit and counts strongly typed."""

    @pytest.mark.parametrize(
        'settings,message',
        (
            pytest.param(
                '',
                'test-results.adapter must be xcode-summary',
                id='missing-adapter',
            ),
            pytest.param(
                'adapter="unknown"\ninclude=["*.json"]',
                'test-results.adapter must be xcode-summary',
                id='unknown-adapter',
            ),
            pytest.param(
                'adapter="xcode-summary"\ninclude=[]',
                'test-results.include must not be empty',
                id='empty-selection',
            ),
            pytest.param(
                'adapter="xcode-summary"\ninclude=["../*.json"]',
                'test-results.include must stay inside the selected root',
                id='escaping-selection',
            ),
            pytest.param(
                RESULT_SETTINGS + '\nquery="arbitrary"',
                'unknown test-results setting',
                id='unknown-setting',
            ),
            *(
                pytest.param(
                    f'{RESULT_SETTINGS}\n{field}={value}',
                    f'test-results.{field} requires a nonnegative integer',
                    id=f'{field}-{label}',
                )
                for field, _ in EXPECTED_THRESHOLDS
                for label, value in (
                    ('boolean', 'true'),
                    ('false-boolean', 'false'),
                    ('negative', '-1'),
                    ('string', '"1"'),
                    ('float', '1.0'),
                )
            ),
        ),
    )
    def test_invalid_result_policy(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        settings: str,
        message: str,
    ) -> None:
        """
        Reject unknown formats, unsafe selection and unsupported settings.

        Every count rejects boolean, negative, string and float values; valid
        adapter and selection settings isolate each threshold failure.
        False boolean inputs must not silently select default counts.

        Parameters
        ----------
        tmp_path : Path
            Pytest-managed directory containing only disposable consumer
            inputs.
        write_file : FileWriter
            Shared UTF-8 writer creating the isolated consumer policy.
        filename : str
            Selected standalone or embedded policy source.
        settings : str
            TOML settings deliberately violating loader contracts.
        message : str
            Complete diagnostic identifying the intended invalid field.
        """
        PolicyWriter(write_file, filename, table='test-results')(settings)
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_test_results_config(tmp_path)
        assert str(raised.value) == message
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('field', tuple(name for name, _ in EXPECTED_THRESHOLDS))
    @pytest.mark.parametrize('value', (0, 1, 2))
    def test_nonnegative_thresholds_preserve_other_defaults(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        field: str,
        value: int,
    ) -> None:
        """
        Accept zero and positive thresholds without replacing other defaults.

        Counts above one remain supported, and all thresholds retain native
        integer types. Boolean equality with zero or one must not conceal an
        incorrectly converted value in either explicit settings or defaults.

        Parameters
        ----------
        tmp_path : Path
            Isolated policy root without result artifacts.
        write_file : FileWriter
            UTF-8 writer creating only the consumer policy.
        filename : str
            Selected standalone or embedded policy source.
        field : str
            Independently specified acceptance threshold to override.
        value : int
            Explicit nonnegative count, including zero minimums.
        """
        PolicyWriter(write_file, filename, table='test-results')(
            f'{RESULT_SETTINGS}\n{field}={value}',
        )
        before = snapshot_files(tmp_path)
        config = load_test_results_config(tmp_path)
        assert config == ResultConfig(
            inputs=SourceCheckConfig(
                tmp_path.resolve(),
                'test-results',
                ('*.json',),
                (),
                {},
            ),
            adapter='xcode-summary',
            thresholds=dict(EXPECTED_THRESHOLDS) | {field: value},
        )
        assert all(type(count) is int for count in config.thresholds.values())
        assert snapshot_files(tmp_path) == before


# !SECTION
