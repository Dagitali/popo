"""
:mod:`tests.unit.config.test_u_source_checks_python_source` module.

Unit tests for :mod:`popo.config.source_checks`.

Notes
-----
Reject invalid Python source settings independently of source inspection.
"""

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.config import ConfigurationError
from popo.config.source_checks import SourceCheckConfig, load_source_check
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: CONSTANTS


EXPECTED_SETTINGS: tuple[tuple[str, object], ...] = (
    ('documentation-width', 79),
    ('max-file-lines', 1000),
    ('parameter-lines', False),
    ('parameter-docs', False),
    ('return-docs', False),
    ('raises-docs', False),
    ('file-overviews', False),
    ('declaration-docs', False),
    ('source-guide', ''),
    ('annotations', False),
    ('alphabetical-methods', False),
)


# !SECTION


# SECTION: TESTS


@pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
class TestPythonSourceConfiguration:
    """Validate Python rule switches and limits before inspecting inputs."""

    @pytest.mark.parametrize(
        'settings,message',
        (
            *(
                pytest.param(
                    f'{setting} = {value}',
                    f'python-source.{setting}: invalid setting type',
                    id=f'{setting}-{label}',
                )
                for setting, default in EXPECTED_SETTINGS
                if type(default) is bool
                for label, value in (
                    ('integer', '1'),
                    ('zero-integer', '0'),
                    ('string', '"true"'),
                )
            ),
            *(
                pytest.param(
                    f'{setting} = {value}',
                    f'python-source.{setting}: {message}',
                    id=f'{setting}-{label}',
                )
                for setting, default in EXPECTED_SETTINGS
                if type(default) is int
                for label, value, message in (
                    ('boolean', 'true', 'invalid setting type'),
                    ('zero', '0', 'expected a positive integer'),
                    ('negative', '-1', 'expected a positive integer'),
                )
            ),
            pytest.param(
                'unknown = true',
                "python-source: unknown settings: ['unknown']",
                id='unknown-setting',
            ),
            pytest.param(
                'source-guide = "../guide.md"',
                'source-guide must stay inside root',
                id='escaping-guide',
            ),
        ),
    )
    def test_invalid_configuration(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        settings: str,
        message: str,
    ) -> None:
        """
        Reject invalid configuration with exact setting-specific diagnostics.

        All boolean switches reject integers, including zero, and strings.
        Both integer limits reject booleans and nonpositive values. Cases
        come from independent defaults so each declared field is exercised.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Shared UTF-8 writer creating the isolated consumer policy.
        filename : str
            Selected standalone or embedded consumer-policy source.
        settings : str
            Consumer policy text inserted into the scenario.
        message : str
            Complete expected diagnostic for the selected invalid setting.
        """
        PolicyWriter(write_file, filename, table='python-source')(
            'include = ["*.py"]\n' + settings,
        )
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_source_check(tmp_path, 'python-source')
        assert str(raised.value) == message
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'setting,value',
        (
            *(
                (setting, value)
                for setting, default in EXPECTED_SETTINGS
                if type(default) is bool
                for value in (False, True)
            ),
            ('documentation-width', 1),
            ('documentation-width', 79),
            ('max-file-lines', 1),
            ('max-file-lines', 1000),
            ('source-guide', ''),
            ('source-guide', 'docs/guide.md'),
            ('source-guide', 'docs/é😀.md'),
        ),
    )
    def test_valid_settings_preserve_defaults_and_types(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        setting: str,
        value: object,
    ) -> None:
        """
        Retain explicit values and independent defaults without reading source.

        Every boolean switch exercises both values from the independent
        defaults table, including switches left implicit by other cases.

        Parameters
        ----------
        tmp_path : Path
            Policy root without Python inputs or a documentation guide.
        write_file : FileWriter
            UTF-8 writer creating only the selected consumer policy.
        filename : str
            Selected standalone or embedded consumer-policy source.
        setting : str
            Python rule, positive limit or optional relative guide path.
        value : object
            Explicit boolean, positive integer or literal guide spelling.
        """
        policy = PolicyWriter(write_file, filename, table='python-source')(
            f'include = ["*.py"]\n{setting}={json.dumps(value, ensure_ascii=False)}',
        )
        before = snapshot_files(tmp_path)
        with patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened:
            config = load_source_check(tmp_path, 'python-source')
        expected = dict(EXPECTED_SETTINGS) | {setting: value}
        assert config == SourceCheckConfig(
            tmp_path.resolve(),
            'python-source',
            ('*.py',),
            (),
            expected,
        )
        assert {key: type(item) for key, item in config.settings.items()} == {
            key: type(item) for key, item in expected.items()
        }
        assert [args[0].resolve() for args, _ in opened.call_args_list] == [
            policy.resolve(),
        ]
        assert snapshot_files(tmp_path) == before


# !SECTION
