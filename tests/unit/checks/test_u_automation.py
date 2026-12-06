"""
:mod:`tests.unit.checks.test_u_automation` module.

Exercise portable, read-only automation discovery.
"""

from dataclasses import replace
from pathlib import Path
from typing import Literal

import pytest

from popo.checks.automation import validate
from popo.config.automation import AutomationConfig, load_automation_config
from tests.support.discovery import DiscoveryFault
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestAutomationDiscovery:
    """Validate discovery configuration and generic YAML handling."""

    @pytest.mark.parametrize(
        ('source', 'message'),
        [
            ('name: one\nname: two', 'duplicate YAML key'),
            ('[', 'while parsing'),
            ('[]', 'document must be a mapping'),
            ('1: value', 'keys must be strings'),
            ('uses: false', 'uses must be a string'),
            ('uses: upstream/action@main', 'full commit SHA'),
            ('uses: ./missing', 'missing local automation target'),
            ('uses: ./../outside.yml', 'path escapes repository'),
        ],
    )
    def test_bad_documents(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        source: str,
        message: str,
    ) -> None:
        """
        Verify bad documents.

        Verify invalid YAML, references, and targets produce one file
        diagnostic.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        source : str
            YAML document text selected for the validation scenario.
        message : str
            Expected substring in the single invalid-document diagnostic.
        """
        write_file('.github/workflows/ci.yml', source)
        failures = validate(AutomationConfig(tmp_path))
        assert len(failures) == 1
        assert message in failures[0]

    @pytest.mark.parametrize('operation', ['glob', 'is_file'])
    @pytest.mark.parametrize('error', [PermissionError, ValueError])
    @pytest.mark.parametrize('pins_only', [False, True])
    @pytest.mark.parametrize('later_name', ('later.yml', 'independent/broken.yml'))
    def test_discovery_failure_keeps_independent_findings(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        operation: Literal['glob', 'is_file'],
        error: type[OSError | ValueError],
        pins_only: bool,
        later_name: str,
    ) -> None:
        """
        Keep independent findings after a discovery failure.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        operation : {'glob', 'is_file'}
            Filesystem or adapter operation selected for failure injection.
        error : type[OSError] or type[ValueError]
            Error value or exception class injected by the scenario.
        pins_only : bool
            Whether only reference pins are checked.
        later_name : str
            Independent input, including a same-basename collision trap.
        """
        write_file('broken.yml', 'on: push')
        later = write_file(later_name, 'uses: upstream/action@main')
        config = AutomationConfig(tmp_path, workflow_globs=('broken.yml', later_name))
        before = snapshot_files(tmp_path)

        fault = DiscoveryFault(
            operation,
            tmp_path if operation == 'glob' else tmp_path / 'broken.yml',
            error,
            'broken.yml',
        )
        with fault.patched():
            assert validate(config, pins_only=pins_only) == [
                'cannot discover automation files: broken.yml',
                f'{later}: remote action must use a full commit SHA: '
                'upstream/action@main',
            ]
        assert snapshot_files(tmp_path) == before

    def test_optional_configuration(
        self,
        tmp_path: Path,
        write_file: FileWriter,
    ) -> None:
        """
        Verify optional configuration.

        Verify automation opt-in and an explicit empty discovery list are
        honored.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        """
        assert not load_automation_config(tmp_path).configured
        write_file('pyproject.toml', '[tool.popo.automation]\nworkflow-globs = []')
        config = load_automation_config(tmp_path)
        assert config.configured
        assert validate(config) == []

    def test_overlapping_categories_fail(
        self,
        tmp_path: Path,
        write_file: FileWriter,
    ) -> None:
        """
        Verify conflicting discovery categories produce a diagnostic.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        """
        write_file('ci.yml', 'uses: upstream/action@main')
        config = AutomationConfig(
            tmp_path,
            workflow_globs=('ci.yml',),
            yaml_globs=('*.yml',),
        )
        assert any(
            'conflicting automation categories' in item for item in validate(config)
        )

    def test_yaml_only_and_recursive_alias(
        self,
        tmp_path: Path,
        write_file: FileWriter,
    ) -> None:
        """
        Verify yaml only and recursive alias.

        Verify generic YAML skips pin checks and recursive aliases terminate
        traversal.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        """
        write_file('form.yml', 'form: &form {uses: arbitrary, nested: *form}')
        config = AutomationConfig(tmp_path, workflow_globs=(), yaml_globs=('form.yml',))
        assert validate(config) == []
        assert validate(replace(config, workflow_globs=('form.yml',), yaml_globs=()))


# !SECTION
