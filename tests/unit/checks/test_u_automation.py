"""
:mod:`tests.unit.checks.test_u_automation` module.

Unit tests for :mod:`popo.checks.automation`.

Notes
-----
Exercise portable, read-only automation discovery.
"""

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

    @pytest.mark.parametrize('pins_only', (False, True), ids=('full', 'pins'))
    @pytest.mark.parametrize(
        'source,message',
        (
            ('name: one\nname: two', 'duplicate YAML key: name'),
            ('[', None),
            ('[]', 'document must be a mapping'),
            ('1: value', 'YAML mapping keys must be strings'),
            ('uses: false', 'uses must be a string'),
            (
                'uses: upstream/action@main',
                'remote action must use a full commit SHA: upstream/action@main',
            ),
            ('uses: ./missing', 'missing local automation target: ./missing'),
            ('uses: ./../outside.yml', 'path escapes repository: {outside}'),
        ),
    )
    def test_bad_documents(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        source: str,
        message: str | None,
        pins_only: bool,
    ) -> None:
        """
        Report malformed YAML, invalid references, and unsafe targets.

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
        message : str or None
            Complete owned diagnostic template, or None for native YAML
            parser wording, whose implementation detail remains flexible.
        pins_only : bool
            Validate only pins while retaining syntax and target checks.
        """
        caller = write_file('.github/workflows/ci.yml', source)
        before = snapshot_files(tmp_path)
        failures = validate(AutomationConfig(tmp_path), pins_only=pins_only)
        if message is None:
            assert len(failures) == 1
            assert failures[0].startswith(f'{caller}: while parsing ')
        else:
            assert failures == [
                f'{caller}: {message.format(outside=tmp_path / '../outside.yml')}',
            ]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('operation', ('glob', 'is_file'))
    @pytest.mark.parametrize('error', (PermissionError, ValueError))
    @pytest.mark.parametrize('pins_only', (False, True))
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
        before = snapshot_files(tmp_path)
        assert not load_automation_config(tmp_path).configured
        assert snapshot_files(tmp_path) == before
        write_file('pyproject.toml', '[tool.popo.automation]\nworkflow-globs = []')
        before = snapshot_files(tmp_path)
        config = load_automation_config(tmp_path)
        assert config.configured
        assert validate(config) == []
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('pins_only', (False, True), ids=('full', 'pins'))
    def test_overlapping_categories_fail(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        pins_only: bool,
    ) -> None:
        """
        Verify conflicting discovery categories produce a diagnostic.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        pins_only : bool
            Retain discovery conflicts and the first category's pin findings.
        """
        source = write_file('ci.yml', 'uses: upstream/action@main')
        config = AutomationConfig(
            tmp_path,
            workflow_globs=('ci.yml',),
            yaml_globs=('*.yml',),
        )
        before = snapshot_files(tmp_path)
        assert validate(config, pins_only=pins_only) == [
            f'{source}: conflicting automation categories',
            f'{source}: remote action must use a full commit SHA: upstream/action@main',
        ]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('workflow', (False, True), ids=('yaml', 'workflow'))
    @pytest.mark.parametrize(
        'source,message',
        (
            pytest.param(
                'form: &form {uses: arbitrary, nested: *form}',
                'remote action must use a full commit SHA: arbitrary',
                id='invalid-reference',
            ),
            pytest.param(
                'form: &form {uses: "docker://alpine:3", nested: *form}\n'
                'later: {uses: upstream/action@main}',
                'remote action must use a full commit SHA: upstream/action@main',
                id='valid-cycle-before-independent-failure',
            ),
        ),
    )
    def test_yaml_only_and_recursive_alias(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        workflow: bool,
        source: str,
        message: str,
    ) -> None:
        """
        Verify generic YAML handling and recursive alias traversal.

        Verify generic YAML skips pin checks and recursive aliases terminate
        traversal.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        workflow : bool
            Apply workflow pin checks or inspect the document as generic YAML.
        source : str
            Recursive mapping with an invalid reference inside or after it.
        message : str
            Exact finding required when workflow pin validation is enabled.

        Notes
        -----
        A valid reference inside the cycle forces traversal to continue through
        the recursive alias before reaching the later invalid reference.
        Generic YAML remains exempt from pin checks in both source shapes.
        """
        path = write_file('form.yml', source)
        config = AutomationConfig(
            tmp_path,
            workflow_globs=('form.yml',) if workflow else (),
            yaml_globs=() if workflow else ('form.yml',),
        )
        before = snapshot_files(tmp_path)
        assert validate(config) == ([f'{path}: {message}'] if workflow else [])
        assert snapshot_files(tmp_path) == before


# !SECTION
