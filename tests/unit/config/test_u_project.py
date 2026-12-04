"""
:mod:`tests.unit.config.test_u_project` module.

Test project loader defaults, overrides, exports, and domain validation.
"""

from collections.abc import Callable
from pathlib import Path

import pytest

from popo.config import (
    AutomationConfig,
    ConfigurationError,
    DependencyConfig,
    ProjectConfig,
    PythonPolicyConfig,
    load_automation_config,
    load_config,
)
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestProjectLoaderContracts:
    """
    Cover layout defaults, explicit overrides, and invalid project metadata.

    Notes
    -----
    Load configuration from temporary repositories to exercise layout
    discovery, overrides, defaults, facade exports, and domain-specific error
    handling. No consumer policy files are created outside the test fixtures.
    """

    def test_empty_repository_defaults(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Verify an empty repository receives resolved portable policy defaults.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        """
        before = snapshot_files(tmp_path)
        config = load_config(tmp_path)
        assert config.root == tmp_path.resolve()
        assert config.dependencies.requirements == tmp_path / 'requirements/lowest.txt'
        assert config.python_policy.requires_python == '>=3.13'
        assert snapshot_files(tmp_path) == before

    def test_explicit_overrides(
        self,
        tmp_path: Path,
        write_file: FileWriter,
    ) -> None:
        """
        Verify explicit overrides.

        Verify consumer settings override discovered paths and derived Python
        defaults.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        """
        write_file(
            'pyproject.toml',
            '[project]\nrequires-python = ">=3.12"\ndependencies = []\n'
            '[tool.popo.dependencies]\n'
            'metadata = "custom.toml"\nrequirements = "pins.txt"\nmode = "exact"\n'
            '[tool.popo.python-policy]\npython-version = "3.14"\n'
            'ruff-config = "ruff.toml"\nworkflow-directory = "automation"',
        )
        write_file('requirements/lowest.txt', 'demo==1')
        before = snapshot_files(tmp_path)
        config = load_config(tmp_path)
        assert config.dependencies == DependencyConfig(
            tmp_path / 'custom.toml',
            tmp_path / 'pins.txt',
            'exact',
        )
        assert config.python_policy.ruff_target_version == 'py314'
        assert config.python_policy.mypy_python_version == '3.14'
        assert config.python_policy.ruff_config == tmp_path / 'ruff.toml'
        assert config.python_policy.workflow_directory == tmp_path / 'automation'
        assert snapshot_files(tmp_path) == before

    def test_exported_models(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Verify configuration facade exports preserve the expected model types.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        """
        before = snapshot_files(tmp_path)
        config = load_config(tmp_path)
        assert isinstance(config, ProjectConfig)
        assert isinstance(config.dependencies, DependencyConfig)
        assert isinstance(config.python_policy, PythonPolicyConfig)
        assert config.dependencies.mode == 'minimum-constraints'
        assert isinstance(load_automation_config(tmp_path), AutomationConfig)
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        ('loader', 'content', 'message'),
        [
            *(
                pytest.param(loader, content, message, id=f'{domain}-{case}')
                for domain, loader in (
                    ('project', load_config),
                    ('automation', load_automation_config),
                )
                for case, content, message in (
                    ('invalid-toml', '[', 'invalid TOML'),
                    ('invalid-tool', 'tool = 1', 'tool must be a TOML table'),
                    (
                        'invalid-popo',
                        '[tool]\npopo = []',
                        'tool.popo must be a TOML table',
                    ),
                )
            ),
            *(
                pytest.param(load_config, content, message, id=case)
                for case, content, message in (
                    (
                        'dependency-table',
                        '[tool.popo]\ndependencies = []',
                        'tool.popo.dependencies must be a TOML table',
                    ),
                    (
                        'dependency-mode',
                        '[tool.popo.dependencies]\nmode = "unknown"',
                        'dependency mode must be',
                    ),
                    (
                        'empty-metadata',
                        '[tool.popo.dependencies]\nmetadata = ""',
                        'metadata must be a non-empty string',
                    ),
                    (
                        'python-version',
                        '[tool.popo.python-policy]\npython-version = 313',
                        'python-version must be',
                    ),
                    ('project-table', 'project = []', 'project must be a TOML table'),
                )
            ),
        ],
    )
    def test_loaders_reject_invalid_configuration(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        loader: Callable[[Path], ProjectConfig | AutomationConfig],
        content: str,
        message: str,
    ) -> None:
        """
        Reject shared root errors and project-specific policy errors.

        Both loaders reject malformed root settings. Dependency and Python
        policy failures apply only to the project loader; automation loading
        intentionally ignores those domains.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        loader : collections.abc.Callable
            Project or automation loader under test.
        content : str
            Invalid project configuration supplied to the loader.
        message : str
            Regular expression matching the expected configuration error.
        """
        write_file('pyproject.toml', content)
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError, match=message):
            loader(tmp_path)
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'content,project_error,automation_error',
        [
            pytest.param(
                (
                    '[tool.popo.dependencies]\n'
                    'mode = "invalid"\n'
                    '[tool.popo.python-policy]\n'
                    'python-version = 313\n'
                    '[tool.popo.automation]\n'
                ),
                'dependency mode must be minimum-constraints or exact',
                None,
                id='dependency-error-first',
            ),
            pytest.param(
                (
                    '[tool.popo.python-policy]\n'
                    'python-version = 313\n'
                    '[tool.popo.automation]\n'
                ),
                'python-version must be a non-empty string',
                None,
                id='python-error-isolated',
            ),
            pytest.param(
                (
                    '[tool.popo.dependencies]\n'
                    'unknown = true\n'
                    '[tool.popo.python-policy]\n'
                    'unknown = true\n'
                    '[tool.popo.automation]\n'
                    'unknown = true\n'
                ),
                None,
                'unknown tool.popo.automation setting',
                id='unknown-keys-by-domain',
            ),
        ],
    )
    def test_loaders_validate_only_their_domains(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        content: str,
        project_error: str | None,
        automation_error: str | None,
    ) -> None:
        """
        Verify loader validation and unknown-key handling stay domain-specific.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        content : str
            Independent consumer policy selecting the domain-isolation case.
        project_error, automation_error : str or None
            Complete diagnostic for a rejected loader, or None for acceptance.
        """
        write_file('pyproject.toml', content)
        before = snapshot_files(tmp_path)
        if automation_error is None:
            assert load_automation_config(tmp_path).configured
        else:
            with pytest.raises(ConfigurationError) as error:
                load_automation_config(tmp_path)
            assert str(error.value) == automation_error
        if project_error is None:
            assert load_config(tmp_path).python_policy.python_version == '3.13'
        else:
            with pytest.raises(ConfigurationError) as error:
                load_config(tmp_path)
            assert str(error.value) == project_error
        assert snapshot_files(tmp_path) == before


# !SECTION
