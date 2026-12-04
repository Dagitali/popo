"""
:mod:`tests.unit.config.test_u_project_discovery` module.

Test dependency layout priority and derived Python-policy defaults.
"""

from dataclasses import replace
from pathlib import Path

import pytest

from popo.config import (
    DependencyConfig,
    DependencyMode,
    ProjectConfig,
    load_config,
)
from popo.config.dependencies import parse_dependencies
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: TESTS


class TestProjectDiscovery:
    """
    Verify dependency selection and Python defaults without input mutation.
    """

    @pytest.mark.parametrize(
        'metadata,requirements,mode,uninspected',
        [
            (
                'pyproject.toml',
                'requirements/lowest.txt',
                'minimum-constraints',
                ('requirements.txt', 'infra/pyproject.toml', 'infra/requirements.txt'),
            ),
            (
                'pyproject.toml',
                'requirements.txt',
                'exact',
                ('infra/pyproject.toml', 'infra/requirements.txt'),
            ),
            (
                'infra/pyproject.toml',
                'infra/requirements.txt',
                'exact',
                ('requirements/lowest.txt', 'requirements.txt'),
            ),
        ],
        ids=('minimum-first', 'root-exact-before-infra', 'missing-root-metadata'),
    )
    def test_dependency_discovery_skips_unneeded_probes(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        write_file: FileWriter,
        metadata: str,
        requirements: str,
        mode: DependencyMode,
        uninspected: tuple[str, ...],
    ) -> None:
        """
        Stop after a complete layout and skip companions of missing metadata.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated consumer root containing one complete dependency layout.
        monkeypatch : pytest.MonkeyPatch
            Restore the filesystem probe after the scenario.
        write_file : FileWriter
            Writer creating the selected metadata and requirements inputs.
        metadata : str
            Repository-relative metadata path of the selected layout.
        requirements : str
            Repository-relative requirements path of the selected layout.
        mode : DependencyMode
            Comparison mode established by that layout.
        uninspected : tuple[str, ...]
            Unneeded paths whose inspection would raise a private error.
        """
        write_file(metadata, 'intentionally not parsed during discovery')
        write_file(requirements, 'intentionally not parsed during discovery')
        before = snapshot_files(tmp_path)
        original = Path.is_file
        blocked = {tmp_path / name for name in uninspected}

        def is_file(
            path: Path,
        ) -> bool:
            """
            Reject unneeded probes while retaining real file-existence checks.

            Parameters
            ----------
            path : pathlib.Path
                Candidate path inspected by dependency discovery.

            Returns
            -------
            bool
                Original filesystem observation for a permitted path.

            Raises
            ------
            PermissionError
                If discovery inspects a path excluded by the scenario.
            """
            if path in blocked:
                raise PermissionError('PRIVATE UNNEEDED INPUT')
            return original(path)

        with monkeypatch.context() as patch:
            patch.setattr(Path, 'is_file', is_file)
            config = parse_dependencies(tmp_path, {})
        assert config == DependencyConfig(
            tmp_path / metadata,
            tmp_path / requirements,
            mode,
        )
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        ('metadata', 'requirements', 'mode', 'shadowed'),
        [
            ('infra/pyproject.toml', 'infra/requirements.txt', 'exact', ()),
            ('pyproject.toml', 'requirements.txt', 'exact', ()),
            ('pyproject.toml', 'requirements/lowest.txt', 'minimum-constraints', ()),
            (
                'pyproject.toml',
                'requirements.txt',
                'exact',
                ('infra/pyproject.toml', 'infra/requirements.txt'),
            ),
            (
                'pyproject.toml',
                'requirements/lowest.txt',
                'minimum-constraints',
                ('requirements.txt',),
            ),
            (
                'pyproject.toml',
                'requirements/lowest.txt',
                'minimum-constraints',
                ('infra/pyproject.toml', 'infra/requirements.txt'),
            ),
            (
                'pyproject.toml',
                'requirements/lowest.txt',
                'minimum-constraints',
                ('requirements.txt', 'infra/pyproject.toml', 'infra/requirements.txt'),
            ),
            (
                'infra/pyproject.toml',
                'infra/requirements.txt',
                'exact',
                ('pyproject.toml',),
            ),
        ],
    )
    def test_detects_layout(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        expected_project_config: ProjectConfig,
        metadata: str,
        requirements: str,
        mode: DependencyMode,
        shadowed: tuple[str, ...],
    ) -> None:
        """
        Verify discovered dependency files, precedence and comparison mode.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        expected_project_config : ProjectConfig
            Independent complete project defaults with layout paths replaced.
        metadata : str
            Expected repository-relative metadata file discovered for the
            layout.
        requirements : str
            Expected repository-relative requirements file discovered for the
            layout.
        mode : DependencyMode
            Dependency comparison policy selected for the scenario.
        shadowed : tuple[str, ...]
            Lower-priority or incomplete candidate files that must not win.
        """
        write_file(metadata, '[project]\nrequires-python = ">=3.13"\ndependencies = []')
        write_file(requirements, '')
        for name in shadowed:
            write_file(
                name,
                '[project]\nrequires-python=">=3.14"\ndependencies=[]'
                if name.endswith('.toml')
                else '',
            )
        before = snapshot_files(tmp_path)
        root = expected_project_config.root
        assert load_config(tmp_path) == replace(
            expected_project_config,
            dependencies=DependencyConfig(root / metadata, root / requirements, mode),
            python_policy=replace(
                expected_project_config.python_policy,
                metadata=root / metadata,
                ruff_config=root / metadata,
            ),
        )
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
    @pytest.mark.parametrize(
        'metadata',
        (
            pytest.param('[', id='invalid-toml'),
            pytest.param('[project]\nrequires-python=313', id='integer-specifier'),
            pytest.param('[project]\nrequires-python=false', id='boolean-specifier'),
            pytest.param('[project]\nrequires-python=[]', id='array-specifier'),
            pytest.param('[project]\nrequires-python={}', id='table-specifier'),
            pytest.param('', id='missing-project'),
            pytest.param('[project]', id='missing-specifier'),
        ),
    )
    def test_invalid_consumer_metadata_uses_policy_default(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        expected_project_config: ProjectConfig,
        metadata: str,
    ) -> None:
        """
        Verify invalid selected metadata falls back to Python-policy defaults.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        filename : str
            Standalone or embedded policy, separate from selected metadata.
        expected_project_config : ProjectConfig
            Complete portable defaults before selecting the infra layout.
        metadata : str
            Metadata text selected for the parsing or validation scenario.
        """
        PolicyWriter(write_file, filename)('')
        write_file('infra/pyproject.toml', metadata)
        write_file('infra/requirements.txt', '')
        before = snapshot_files(tmp_path)
        root = expected_project_config.root
        metadata_path = root / 'infra/pyproject.toml'
        assert load_config(tmp_path) == replace(
            expected_project_config,
            dependencies=DependencyConfig(
                metadata_path,
                root / 'infra/requirements.txt',
                'exact',
            ),
            python_policy=replace(
                expected_project_config.python_policy,
                metadata=metadata_path,
                ruff_config=metadata_path,
            ),
        )
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
    def test_python_defaults_follow_dependency_metadata(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        expected_project_config: ProjectConfig,
    ) -> None:
        """
        Verify python defaults follow dependency metadata.

        Verify default Python requirements and Ruff paths follow dependency
        metadata.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        filename : str
            Standalone or embedded consumer policy filename.
        expected_project_config : ProjectConfig
            Complete independent defaults retaining unchanged policy fields.
        """
        PolicyWriter(write_file, filename)(
            '[tool.popo.dependencies]\nmetadata = "dependencies.toml"\n'
            '[tool.popo.python-policy]\nmetadata = "python.toml"\n',
        )
        write_file('dependencies.toml', '[project]\nrequires-python = ">=3.14"')
        write_file('python.toml', '[project]\nrequires-python = ">=3.13"')
        before = snapshot_files(tmp_path)
        root = expected_project_config.root
        assert load_config(tmp_path) == replace(
            expected_project_config,
            dependencies=replace(
                expected_project_config.dependencies,
                metadata=root / 'dependencies.toml',
            ),
            python_policy=replace(
                expected_project_config.python_policy,
                metadata=root / 'python.toml',
                ruff_config=root / 'dependencies.toml',
                requires_python='>=3.14',
            ),
        )
        assert snapshot_files(tmp_path) == before


# !SECTION
