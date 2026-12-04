"""
:mod:`tests.unit.config.test_u_project` module.

Test project loader defaults, overrides, exports, and domain validation.
"""

from collections.abc import Callable
from dataclasses import replace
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
from tests.support.policies import PolicyWriter

# SECTION: TYPE ALIASES


type ConfigLoader = Callable[[Path], ProjectConfig | AutomationConfig]


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='expected_project_config')
def expected_project_config_fixture(
    tmp_path: Path,
) -> ProjectConfig:
    """
    Specify independent complete defaults for an empty consumer repository.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Temporary root supplied to the loader under test.

    Returns
    -------
    ProjectConfig
        Fresh dependency and Python-policy expectations without loader calls.
    """
    root = tmp_path.resolve()
    return ProjectConfig(
        root=root,
        dependencies=DependencyConfig(
            metadata=root / 'pyproject.toml',
            requirements=root / 'requirements/lowest.txt',
            mode='minimum-constraints',
        ),
        python_policy=PythonPolicyConfig(
            metadata=root / 'pyproject.toml',
            requires_python='>=3.13',
            python_version='3.13',
            python_version_file=root / '.python-version',
            ruff_config=root / 'pyproject.toml',
            ruff_target_version='py313',
            mypy_python_version='3.13',
            workflow_directory=root / '.github/workflows',
            workflow_parser='text',
        ),
    )


# !SECTION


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
        expected_project_config: ProjectConfig,
    ) -> None:
        """
        Verify an empty repository receives resolved portable policy defaults.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        expected_project_config : ProjectConfig
            Independent complete portable defaults.
        """
        before = snapshot_files(tmp_path)
        assert load_config(tmp_path) == expected_project_config
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
    def test_explicit_overrides(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        expected_project_config: ProjectConfig,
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
        filename : str
            Standalone or embedded consumer policy filename.
        expected_project_config : ProjectConfig
            Complete defaults with unchanged fields retained explicitly.
        """
        metadata = '[project]\nrequires-python = ">=3.12"\ndependencies = []\n'
        if filename == 'popo.toml':
            write_file('pyproject.toml', metadata)
        PolicyWriter(write_file, filename)(
            (metadata if filename == 'pyproject.toml' else '')
            + '[tool.popo.dependencies]\n'
            'metadata = "custom.toml"\nrequirements = "pins.txt"\nmode = "exact"\n'
            '[tool.popo.python-policy]\npython-version = "3.14"\n'
            'ruff-config = "ruff.toml"\nworkflow-directory = "automation"',
        )
        write_file('requirements/lowest.txt', 'demo==1')
        before = snapshot_files(tmp_path)
        root = expected_project_config.root
        assert load_config(tmp_path) == replace(
            expected_project_config,
            dependencies=DependencyConfig(
                root / 'custom.toml',
                root / 'pins.txt',
                'exact',
            ),
            python_policy=replace(
                expected_project_config.python_policy,
                metadata=root / 'custom.toml',
                python_version='3.14',
                ruff_target_version='py314',
                mypy_python_version='3.14',
                ruff_config=root / 'ruff.toml',
                workflow_directory=root / 'automation',
            ),
        )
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
        loader: ConfigLoader,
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

    @pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
    @pytest.mark.parametrize('loader', (load_config, load_automation_config))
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
        filename: str,
        loader: ConfigLoader,
        expected_project_config: ProjectConfig,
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
        filename : str
            Standalone or embedded consumer policy filename.
        loader : ConfigLoader
            Project or automation loader independently exercising each case.
        expected_project_config : ProjectConfig
            Complete independent model for accepted project configuration.
        content : str
            Independent consumer policy selecting the domain-isolation case.
        project_error, automation_error : str or None
            Complete diagnostic for a rejected loader, or None for acceptance.
        """
        PolicyWriter(write_file, filename)(content)
        before = snapshot_files(tmp_path)
        outcomes: dict[ConfigLoader, ProjectConfig | AutomationConfig | str] = {
            load_config: (
                expected_project_config if project_error is None else project_error
            ),
            load_automation_config: (
                AutomationConfig(root=tmp_path.resolve(), configured=True)
                if automation_error is None
                else automation_error
            ),
        }
        expected = outcomes[loader]
        if isinstance(expected, str):
            with pytest.raises(ConfigurationError) as error:
                loader(tmp_path)
            assert str(error.value) == expected
        else:
            assert loader(tmp_path) == expected
        assert snapshot_files(tmp_path) == before


# !SECTION
