"""
:mod:`tests.unit.checks.test_u_dependency_inputs` module.

Test dependency metadata, missing inputs, and ordered parser failures.
"""

import re
from pathlib import Path

import pytest

from popo.checks.dependencies import validate
from popo.config import DependencyConfig, DependencyMode
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


@pytest.mark.parametrize('mode', ['exact', 'minimum-constraints'])
class TestDependencyInputs:
    """
    Verify input boundaries independently under each comparison policy.

    Notes
    -----
    Select each comparison policy with independent temporary inputs. The mode
    parameter supplies the selected dependency comparison policy directly.
    """

    def test_commented_directive_retains_line_number(
        self,
        write_file: FileWriter,
        mode: DependencyMode,
    ) -> None:
        """
        Comments must not enable installer directives or hide their location.

        Parameters
        ----------
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        mode : DependencyMode
            Dependency comparison policy selected for the scenario.
        """
        metadata = write_file('pyproject.toml', '[project]\ndependencies = []')
        requirements = write_file(
            'requirements.txt',
            '# heading\n-r other.txt # include\n',
        )
        assert validate(DependencyConfig(metadata, requirements, mode)) == [
            f"{requirements}:2: installer directives are not supported: '-r other.txt'",
        ]

    @pytest.mark.parametrize(
        ('content', 'message'),
        [
            ('[', 'invalid TOML'),
            ('[project]\ndependencies = 42', 'must be a string array'),
            ('[project]\ndependencies = [42]', 'must be a string array'),
        ],
    )
    def test_malformed_metadata(
        self,
        write_file: FileWriter,
        content: str,
        message: str,
        mode: DependencyMode,
    ) -> None:
        """
        Verify invalid dependency metadata produces the expected diagnostic.

        Parameters
        ----------
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        content : str
            Malformed TOML or dependency-array contents to reject.
        message : str
            Expected diagnostic substring for malformed metadata.
        mode : DependencyMode
            Dependency comparison policy selected for the scenario.
        """
        config = DependencyConfig(
            write_file('pyproject.toml', content),
            write_file('requirements.txt', ''),
            mode,
        )
        before = snapshot_files(config.metadata.parent)
        failures = validate(config)
        assert len(failures) == 1
        if content == '[':
            prefix = f'{config.metadata}: {message}: '
            assert re.fullmatch(re.escape(prefix) + r'[\s\S]+', failures[0])
        else:
            assert failures == [f'{config.metadata}: project.dependencies {message}']
        assert snapshot_files(config.metadata.parent) == before

    @pytest.mark.parametrize('project', ['1', '"metadata"', '[]', 'false'])
    def test_malformed_project_table(
        self,
        write_file: FileWriter,
        project: str,
        mode: DependencyMode,
    ) -> None:
        """
        Report malformed project tables instead of crashing during lookup.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        project : str
            Malformed project value inserted into the consumer metadata.
        mode : DependencyMode
            Dependency comparison mode selected for the scenario.
        """
        metadata = write_file('pyproject.toml', f'project = {project}')
        requirements = write_file('requirements.txt', '')
        before = snapshot_files(metadata.parent)
        assert validate(DependencyConfig(metadata, requirements, mode)) == [
            f'{metadata}: project must be a TOML table',
        ]
        assert snapshot_files(metadata.parent) == before

    @pytest.mark.parametrize('structural', [False, True])
    def test_metadata_failures_preserve_validation_order(
        self,
        write_file: FileWriter,
        mode: DependencyMode,
        structural: bool,
    ) -> None:
        """
        Keep metadata and installer failure ordering stable.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        mode : DependencyMode
            Dependency comparison mode selected for the scenario.
        structural : bool
            Whether the scenario uses structural declaration syntax.
        """
        metadata = write_file(
            'pyproject.toml',
            '[project]\ndependencies = '
            + ('42' if structural else '["not a requirement"]'),
        )
        requirements = write_file('requirements.txt', '-r other.txt\ninvalid???')
        before = snapshot_files(metadata.parent)
        failures = validate(DependencyConfig(metadata, requirements, mode))
        if structural:
            assert failures == [
                f'{metadata}: project.dependencies must be a string array',
            ]
        else:
            patterns = [
                re.escape(f"{metadata}: invalid requirement 'not a requirement': ")
                + r'[\s\S]+',
                re.escape(
                    f'{requirements}:1: installer directives are not supported: '
                    "'-r other.txt'",
                ),
                re.escape(f"{requirements}: invalid requirement 'invalid???': ")
                + r'[\s\S]+',
            ]
            assert len(failures) == len(patterns)
            for pattern, failure in zip(patterns, failures, strict=True):
                assert re.fullmatch(pattern, failure)
        assert snapshot_files(metadata.parent) == before

    @pytest.mark.parametrize(
        'missing',
        [
            ('pyproject.toml',),
            ('requirements.txt',),
            ('pyproject.toml', 'requirements.txt'),
        ],
        ids=('metadata', 'requirements', 'both'),
    )
    def test_missing_files(
        self,
        tmp_path: Path,
        mode: DependencyMode,
        missing: tuple[str, ...],
    ) -> None:
        """
        Verify missing files.

        Verify absent dependency metadata and constraints each produce a
        diagnostic.

        An undecodable existing partner must not be read before missing-input
        checks finish. Validation preserves all existing input bytes.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        mode : DependencyMode
            Dependency comparison policy selected for the scenario.
        missing : tuple[str, ...]
            Metadata, requirements or both filenames deliberately left absent.
        """
        paths = (tmp_path / 'pyproject.toml', tmp_path / 'requirements.txt')
        for path in paths:
            if path.name not in missing:
                path.write_bytes(b'\xffPRIVATE input')
        before = snapshot_files(tmp_path)
        assert validate(DependencyConfig(*paths, mode)) == [
            f'dependency-policy file does not exist: {path}'
            for path in paths
            if path.name in missing
        ]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('filename', ['pyproject.toml', 'requirements.txt'])
    def test_undecodable_inputs(
        self,
        write_file: FileWriter,
        mode: DependencyMode,
        filename: str,
    ) -> None:
        """
        Propagate UTF-8 failures without rewriting either dependency input.

        Parameters
        ----------
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        mode : DependencyMode
            Dependency comparison policy selected for the scenario.
        filename : str
            Existing metadata or requirements file given invalid UTF-8 bytes.
        """
        metadata = write_file('pyproject.toml', '[project]\ndependencies = []')
        requirements = write_file('requirements.txt', '')
        (metadata.parent / filename).write_bytes(b'\xffPRIVATE input')
        before = snapshot_files(metadata.parent)
        with pytest.raises(UnicodeDecodeError):
            validate(DependencyConfig(metadata, requirements, mode))
        assert snapshot_files(metadata.parent) == before


# !SECTION
