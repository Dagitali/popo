"""
:mod:`tests.unit.checks.test_u_automation_template_discovery` module.

Verify template discovery, companion boundaries, and independent findings.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Literal

import pytest

from popo.checks.automation import validate
from popo.config.automation import AutomationConfig
from tests.support.discovery import DiscoveryFault
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestTemplateDiscovery:
    """Keep discovery failures independent of metadata and reference checks."""

    @pytest.mark.parametrize(
        'operation,diagnostics',
        (
            (
                'glob',
                (
                    ('first', 'cannot discover template metadata'),
                    ('second/orphan.properties.json', 'orphan template metadata'),
                ),
            ),
            (
                'is_file',
                (
                    (
                        'first/orphan.properties.json',
                        'cannot inspect template companion',
                    ),
                    ('first/z-later.properties.json', 'orphan template metadata'),
                    ('second/orphan.properties.json', 'orphan template metadata'),
                ),
            ),
        ),
    )
    @pytest.mark.parametrize('error', [PermissionError, ValueError])
    @pytest.mark.parametrize('pins_only', [False, True])
    def test_orphan_metadata_failures_keep_later_findings(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        operation: Literal['glob', 'is_file'],
        diagnostics: tuple[tuple[str, str], ...],
        error: type[OSError | ValueError],
        pins_only: bool,
    ) -> None:
        """
        Keep independent metadata findings and the pins-only bypass.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        operation : {'glob', 'is_file'}
            Filesystem or adapter operation selected for failure injection.
        diagnostics : tuple[tuple[str, str], ...]
            Ordered root-relative paths and exact owned rejection messages,
            independent of the selected fault injector.
        error : type[OSError] or type[ValueError]
            Error value or exception class injected by the scenario.
        pins_only : bool
            Whether only reference pins are checked.
        """
        for directory in ('first', 'second'):
            write_file(f'{directory}/ci.yml', 'on: push')
            write_file(
                f'{directory}/ci.properties.json',
                '{"name":"CI","description":"CI"}',
            )
            write_file(f'{directory}/orphan.properties.json', '{}')
        write_file('first/z-later.properties.json', '{}')
        config = AutomationConfig(
            tmp_path,
            workflow_globs=(),
            template_globs=('first/*.yml', 'second/*.yml'),
        )
        first = tmp_path / 'first'

        expected = (
            []
            if pins_only
            else [f'{tmp_path / path}: {message}' for path, message in diagnostics]
        )
        before = snapshot_files(tmp_path)
        fault = DiscoveryFault(
            operation,
            first if operation == 'glob' else first / 'orphan.yml',
            error,
            '*.properties.json',
        )
        with fault.patched():
            assert validate(config, pins_only=pins_only) == expected
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        ('files', 'location', 'message', 'owned'),
        [
            pytest.param(
                {},
                None,
                'no automation files match: templates/*.yml',
                True,
                id='unmatched-glob',
            ),
            pytest.param(
                {'templates/ci.yml': 'name: CI'},
                'templates/ci.yml',
                'ci.properties.json',
                False,
                id='missing-companion',
            ),
            pytest.param(
                {
                    'templates/ci.yml': 'name: CI',
                    'templates/ci.properties.json': '{"name":"CI","description":"CI"}',
                    'templates/other.properties.json': '{}',
                },
                'templates/other.properties.json',
                'orphan template metadata',
                True,
                id='orphan-companion',
            ),
        ],
    )
    def test_template_discovery(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        files: dict[str, str],
        location: str | None,
        message: str,
        owned: bool,
    ) -> None:
        """
        Verify template discovery.

        Diagnose unmatched templates and missing or orphan companions
        separately.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        files : dict[str, str]
            Relative paths and contents for this independent discovery
            scenario.
        location : str or None
            Root-relative diagnostic owner, or None for a global glob failure.
        message : str
            Expected discovery diagnostic.
        owned : bool
            Whether to require the entire owned diagnostic; missing-file OS
            messages retain platform-specific wording and the companion name.
        """
        for path, content in files.items():
            write_file(path, content)
        config = AutomationConfig(
            tmp_path,
            workflow_globs=(),
            template_globs=('templates/*.yml',),
        )
        before = snapshot_files(tmp_path)
        failures = validate(config)
        prefix = f'{tmp_path / location}: ' if location else ''
        if owned:
            assert failures == [prefix + message]
        else:
            assert len(failures) == 1
            assert failures[0].startswith(prefix)
            assert message in failures[0]
        assert snapshot_files(tmp_path) == before

    def test_template_symlink_escape(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        symlink: Callable[[Path, Path], None],
    ) -> None:
        """
        Reject templates resolving outside the consumer root.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        symlink : collections.abc.Callable
            Platform-aware creator for temporary symbolic links.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        """
        outside = write_file('outside/ci.yml', 'name: CI')
        root = tmp_path / 'templates'
        root.mkdir()
        symlink(root / 'link.yml', outside)
        config = AutomationConfig(root, workflow_globs=(), template_globs=('*.yml',))
        link = root / 'link.yml'
        before = snapshot_files(tmp_path)
        assert validate(config) == [f'{link}: path escapes repository: {link}']
        assert snapshot_files(tmp_path) == before


# !SECTION
