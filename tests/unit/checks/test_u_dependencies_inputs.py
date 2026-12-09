"""
:mod:`tests.unit.checks.test_u_dependencies_inputs` module.

Unit tests for :mod:`popo.checks.dependencies`.

Notes
-----
Test dependency metadata, missing inputs, and ordered parser failures.
"""

import tomllib
from pathlib import Path
from unittest.mock import call, patch

import pytest
from packaging.requirements import InvalidRequirement, Requirement

from popo.checks.dependencies import validate
from popo.config import DependencyConfig, DependencyMode
from tests.support.dependencies import DependencyWriter
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


@pytest.mark.parametrize('mode', ('exact', 'minimum-constraints'))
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
        config = DependencyWriter(write_file)(
            '[project]\ndependencies = []',
            '# heading\n-r other.txt # include\n',
            mode,
        )
        before = snapshot_files(config.metadata.parent)
        assert validate(config) == [
            f'{config.requirements}:2: installer directives are not supported: '
            "'-r other.txt'",
        ]
        assert snapshot_files(config.metadata.parent) == before

    @pytest.mark.parametrize(
        'content,message',
        (
            pytest.param('[', None, id='invalid-toml'),
            *(
                pytest.param(
                    f'[project]\ndependencies = {value}',
                    'project.dependencies must be a string array',
                    id=f'dependencies-{name}',
                )
                for name, value in (
                    ('scalar', '42'),
                    ('integer', '[42]'),
                    ('boolean', '[true]'),
                    ('mixed', '["demo>=1,<2", 42]'),
                )
            ),
            *(
                pytest.param(
                    f'project = {value}',
                    'project must be a TOML table',
                    id=f'project-{name}',
                )
                for name, value in (
                    ('integer', '1'),
                    ('string', '"metadata"'),
                    ('array', '[]'),
                    ('boolean', 'false'),
                )
            ),
        ),
    )
    def test_malformed_metadata(
        self,
        write_file: FileWriter,
        content: str,
        message: str | None,
        mode: DependencyMode,
    ) -> None:
        """
        Reject malformed metadata before reading the requirements file.

        Invalid TOML or dependency arrays produce a diagnostic. Malformed
        project tables produce a diagnostic instead of crashing during lookup.
        An undecodable requirements file must remain unread in every case;
        validation preserves both inputs byte for byte.

        Parameters
        ----------
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        content : str
            Malformed TOML, project value, or dependency-array contents.
        message : str or None
            Complete owned diagnostic after the metadata path, or None for a
            native TOML error whose detail varies between Python versions.
            An independent native parser supplies that complete detail.
        mode : DependencyMode
            Dependency comparison policy selected for the scenario.
        """
        config = DependencyWriter(write_file)(content, '', mode)
        config.requirements.write_bytes(b'\xffPRIVATE input')
        before = snapshot_files(config.metadata.parent)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            failures = validate(config)
        assert read.call_args_list == [call(config.metadata, encoding='utf-8')]
        if message is None:
            with pytest.raises(tomllib.TOMLDecodeError) as native:
                tomllib.loads(content)
            message = f'invalid TOML: {native.value}'
        assert failures == [f'{config.metadata}: {message}']
        assert snapshot_files(config.metadata.parent) == before

    def test_metadata_failures_preserve_validation_order(
        self,
        write_file: FileWriter,
        mode: DependencyMode,
    ) -> None:
        """
        Keep requirement-level metadata and installer failure ordering stable.

        Unlike structural metadata failures, invalid requirement declarations
        allow reading the requirements file and collecting its diagnostics.
        Independent native parsers supply complete version-specific details.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        mode : DependencyMode
            Dependency comparison mode selected for the scenario.
        """
        config = DependencyWriter(write_file)(
            '[project]\ndependencies = ["not a requirement"]',
            '-r other.txt\ninvalid???',
            mode,
        )
        before = snapshot_files(config.metadata.parent)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            failures = validate(config)
        assert read.call_args_list == [
            call(config.metadata, encoding='utf-8'),
            call(config.requirements, encoding='utf-8'),
        ]
        details = []
        for declaration in ('not a requirement', 'invalid???'):
            with pytest.raises(InvalidRequirement) as native:
                Requirement(declaration)
            details.append(str(native.value))
        assert failures == [
            f"{config.metadata}: invalid requirement 'not a requirement': {details[0]}",
            f'{config.requirements}:1: installer directives are not supported: '
            "'-r other.txt'",
            f"{config.requirements}: invalid requirement 'invalid???': {details[1]}",
        ]
        assert snapshot_files(config.metadata.parent) == before

    @pytest.mark.parametrize(
        'missing',
        (
            ('pyproject.toml',),
            ('requirements.txt',),
            ('pyproject.toml', 'requirements.txt'),
        ),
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
        with patch.object(
            Path,
            'read_text',
            side_effect=AssertionError('must not read'),
        ) as read:
            assert validate(DependencyConfig(*paths, mode)) == [
                f'dependency-policy file does not exist: {path}'
                for path in paths
                if path.name in missing
            ]
        read.assert_not_called()
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('filename', ('pyproject.toml', 'requirements.txt'))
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
        config = DependencyWriter(write_file)(
            '[project]\ndependencies = []',
            '',
            mode,
        )
        (config.metadata.parent / filename).write_bytes(b'\xffPRIVATE input')
        before = snapshot_files(config.metadata.parent)
        with pytest.raises(UnicodeDecodeError):
            validate(config)
        assert snapshot_files(config.metadata.parent) == before


# !SECTION
