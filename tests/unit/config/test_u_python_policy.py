"""
:mod:`tests.unit.config.test_u_python_policy` module.

Verify independent Python policy loading and scoped-mode opt-in.
"""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Literal
from unittest.mock import patch

import pytest

from popo.config import ConfigurationError, ProjectConfig, load_config
from popo.config.python_policy import PythonPolicyConfig, load_python_policy_config
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: CONSTANTS


PARSER_TYPE_ERROR = 'workflow-parser must be a non-empty string'
PARSER_VALUE_ERROR = 'workflow-parser must be text or scoped'


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='expected_python_policy')
def expected_python_policy_fixture(
    expected_project_config: ProjectConfig,
) -> PythonPolicyConfig:
    """
    Specify complete Python defaults independently of either loader.

    Parameters
    ----------
    expected_project_config : ProjectConfig
        Independent defaults for the isolated consumer root, supplied without
        invoking either loader. This suite supplies explicit compatibility
        metadata rather than relying on the empty-consumer requirement.

    Returns
    -------
    PythonPolicyConfig
        Expected metadata, local declarations, tooling and workflow settings.
    """
    return replace(
        expected_project_config.python_policy,
        requires_python='>=3.13,<3.15',
    )


@pytest.fixture(name='policy_root')
def policy_root_fixture(
    tmp_path: Path,
    write_file: FileWriter,
    filename: str,
    mode: str | None,
) -> Path:
    """
    Write independent Python metadata and standalone or embedded policy.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Per-test temporary directory supplied by pytest.
    write_file : FileWriter
        Fixture writing UTF-8 files beneath the temporary consumer root.
    filename : str
        Standalone or embedded consumer-policy filename.
    mode : str or None
        Raw TOML workflow-parser value, or None to omit the setting.

    Returns
    -------
    pathlib.Path
        Consumer root containing explicit Python compatibility metadata and
        the selected policy source, without loading or validating settings.
    """
    setting = '' if mode is None else f'workflow-parser={mode}'
    metadata = '[project]\nrequires-python=">=3.13,<3.15"\n'
    if filename == 'popo.toml':
        write_file('pyproject.toml', metadata)
    PolicyWriter(write_file, filename)(
        (metadata if filename == 'pyproject.toml' else '')
        + '[tool.popo.python-policy]\n'
        + setting,
    )
    return tmp_path


# !SECTION


# SECTION: TESTS


@pytest.mark.parametrize(
    'loader',
    (
        pytest.param(load_python_policy_config, id='independent-loader'),
        pytest.param(load_config, id='aggregate-loader'),
    ),
)
@pytest.mark.parametrize(
    'filename',
    ('popo.toml', 'pyproject.toml'),
    ids=('standalone', 'embedded'),
)
class TestPythonPolicyConfiguration:
    """Preserve aggregate defaults while validating the optional parser."""

    @pytest.mark.parametrize(
        'mode,message',
        (
            pytest.param('"unknown"', PARSER_VALUE_ERROR, id='unknown-parser'),
            pytest.param('""', PARSER_TYPE_ERROR, id='empty-string'),
            pytest.param('false', PARSER_TYPE_ERROR, id='boolean'),
            pytest.param('1', PARSER_TYPE_ERROR, id='integer'),
            pytest.param('[]', PARSER_TYPE_ERROR, id='array'),
            pytest.param('{}', PARSER_TYPE_ERROR, id='table'),
            pytest.param('" text "', PARSER_VALUE_ERROR, id='padded-parser'),
            pytest.param('"scoped\\n"', PARSER_VALUE_ERROR, id='multiline-parser'),
        ),
    )
    def test_invalid_workflow_parser_is_rejected(
        self,
        policy_root: Path,
        loader: Callable[[Path], object],
        message: str,
    ) -> None:
        """
        Reject malformed parser settings independently through both loaders.

        Parameters
        ----------
        policy_root : pathlib.Path
            Fresh standalone or embedded policy with an invalid parser value.
        loader : collections.abc.Callable[[pathlib.Path], object]
            Independent Python-policy or aggregate loader under test.
        message : str
            Exact diagnostic distinguishing invalid types from parser values.
        """
        before = snapshot_files(policy_root)
        with pytest.raises(ConfigurationError) as raised:
            loader(policy_root)
        assert str(raised.value) == message
        assert snapshot_files(policy_root) == before

    @pytest.mark.parametrize(
        'mode,expected',
        (
            pytest.param(None, 'text', id='default-parser'),
            pytest.param('"text"', 'text', id='text-parser'),
            pytest.param('"scoped"', 'scoped', id='scoped-parser'),
        ),
    )
    def test_workflow_parser_selection(
        self,
        policy_root: Path,
        filename: str,
        loader: Callable[[Path], PythonPolicyConfig | ProjectConfig],
        expected_python_policy: PythonPolicyConfig,
        expected: Literal['text', 'scoped'],
    ) -> None:
        """
        Keep both loaders aligned across policy sources without mutation.

        Parameters
        ----------
        policy_root : pathlib.Path
            Fresh standalone or embedded policy with a valid parser setting.
        filename : str
            Selected standalone or embedded policy source.
        loader : collections.abc.Callable
            Independent Python-policy or aggregate project loader under test.
        expected_python_policy : PythonPolicyConfig
            Complete independent model for metadata and tooling defaults.
        expected : {'text', 'scoped'}
            Workflow parser selected explicitly or supplied by the default.

        Notes
        -----
        Each loader reads the selected policy before reading dependency
        metadata for defaults. Embedded policy and metadata share a path but
        remain two ordered UTF-8 reads. No other file may be read, and all
        consumer bytes remain unchanged.
        """
        before = snapshot_files(policy_root)
        model = replace(expected_python_policy, workflow_parser=expected)
        with patch.object(
            Path,
            'open',
            autospec=True,
            side_effect=Path.open,
        ) as opened:
            loaded = loader(policy_root)
        assert (
            loaded.python_policy if isinstance(loaded, ProjectConfig) else loaded
        ) == model
        assert [
            (args[0].resolve(), options.get('mode'), options.get('encoding'))
            for args, options in opened.call_args_list
        ] == [
            ((policy_root / filename).resolve(), 'r', 'utf-8'),
            ((policy_root / 'pyproject.toml').resolve(), 'r', 'utf-8'),
        ]
        assert snapshot_files(policy_root) == before


# !SECTION
