"""
:mod:`tests.unit.checks.test_u_automation_template_discovery` module.

Unit tests for :mod:`popo.checks.automation`.

Notes
-----
Verify template discovery, companion boundaries, and independent findings.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Literal
from unittest.mock import patch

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
    @pytest.mark.parametrize('error', (PermissionError, ValueError))
    @pytest.mark.parametrize('pins_only', (False, True))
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
        'files,location,message',
        (
            pytest.param(
                {},
                None,
                'no automation files match: templates/*.yml',
                id='unmatched-glob',
            ),
            pytest.param(
                {'templates/ci.yml': 'name: CI'},
                'templates/ci.yml',
                None,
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
                id='orphan-companion',
            ),
        ),
    )
    def test_template_discovery(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        files: dict[str, str],
        location: str | None,
        message: str | None,
    ) -> None:
        """
        Distinguish unmatched templates and missing/orphan companions.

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
        message : str or None
            Complete owned diagnostic, or None to compare the full native
            missing-companion error with an independent UTF-8 read oracle.
        """
        for path, content in files.items():
            write_file(path, content)
        config = AutomationConfig(
            tmp_path,
            workflow_globs=(),
            template_globs=('templates/*.yml',),
        )
        before = snapshot_files(tmp_path)
        if message is None:
            assert location is not None
            companion = (tmp_path / location).with_suffix('.properties.json')
            with pytest.raises(FileNotFoundError) as raised:
                companion.read_text(encoding='utf-8')
            message = str(raised.value)
        prefix = f'{tmp_path / location}: ' if location else ''
        assert validate(config) == [prefix + message]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('pins_only', (False, True), ids=('full', 'pins'))
    @pytest.mark.parametrize(
        'target_exists,diagnostic',
        (
            (True, '{link}: path escapes repository: {link}'),
            (False, 'no automation files match: *.yml'),
        ),
    )
    def test_template_symlink_boundaries(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        symlink: Callable[[Path, Path], None],
        target_exists: bool,
        diagnostic: str,
        pins_only: bool,
    ) -> None:
        """
        Reject templates resolving outside the consumer root before reading.

        Existing escaping targets fail containment; dangling links are excluded
        by file-only discovery and retain the unmatched-glob finding. Full and
        pins-only validation leave both kinds of target unopened.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        symlink : collections.abc.Callable
            Platform-aware creator for temporary symbolic links.
        target_exists : bool
            Create the external target, or retain a dangling file symlink.
        diagnostic : str
            Complete expected finding with an optional link-path placeholder.
        pins_only : bool
            Check reference pins while retaining discovery and containment.
        """
        outside = tmp_path / 'outside/ci.yml'
        if target_exists:
            write_file('outside/ci.yml', 'name: CI')
        root = tmp_path / 'templates'
        root.mkdir()
        symlink(root / 'link.yml', outside)
        config = AutomationConfig(root, workflow_globs=(), template_globs=('*.yml',))
        link = root / 'link.yml'
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'open',
            side_effect=AssertionError('escaping template must remain unread'),
        ) as opened:
            assert validate(config, pins_only=pins_only) == [
                diagnostic.format(link=link),
            ]
        opened.assert_not_called()
        assert link.is_symlink() and link.readlink() == outside
        assert outside.exists() is target_exists
        assert snapshot_files(tmp_path) == before


# !SECTION
