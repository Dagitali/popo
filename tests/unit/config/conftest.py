"""
:mod:`tests.unit.config.conftest` module.

Shared pytest fixtures and configuration for configuration unit-test
expectations.

Notes
-----
Share independent complete expectations for configuration loader suites.
"""

from pathlib import Path

import pytest

from popo.config import DependencyConfig, ProjectConfig, PythonPolicyConfig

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
