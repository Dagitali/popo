"""
:mod:`tests.unit.checks.test_u_automation_templates` module.

Exercise template metadata, discovery, and repository boundaries.
"""

import io
import json
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from popo.checks.automation import validate
from popo.config.automation import AutomationConfig
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestTemplateContracts:
    """Validate template metadata, discovery, references, and boundaries."""

    @pytest.mark.parametrize(
        'metadata,message',
        [
            ('{', 'line 1 column 2'),
            ('[]', 'template metadata must be a mapping'),
            ('{}', 'template metadata needs name'),
            (
                '{"name":"CI","description":"CI","categories":false}',
                'categories must be an array of strings',
            ),
            (
                '{"name":"CI","description":"CI","filePatterns":["["]}',
                'unterminated character set',
            ),
        ],
    )
    def test_bad_metadata(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        metadata: str,
        message: str,
    ) -> None:
        """
        Verify bad metadata.

        Verify invalid template metadata fails full checking but passes
        pins-only mode.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        metadata : str
            Metadata text selected for the parsing or validation scenario.
        message : str
            Diagnostic substring identifying the rejected metadata contract.
        """
        write_file('templates/ci.yml', 'name: CI')
        write_file('templates/ci.properties.json', metadata)
        config = AutomationConfig(
            tmp_path,
            workflow_globs=(),
            template_globs=('templates/*.yml',),
        )
        before = snapshot_files(tmp_path)
        failures = validate(config)
        assert len(failures) == 1
        assert failures[0].startswith(f'{tmp_path / 'templates/ci.yml'}: ')
        assert message in failures[0]
        assert validate(config, pins_only=True) == []
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('name', ['CI', 'Café', '日本語'])
    def test_metadata_uses_utf8_with_ascii_default(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        monkeypatch: pytest.MonkeyPatch,
        name: str,
    ) -> None:
        """
        Read Unicode metadata independently of the default text encoding.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        monkeypatch : pytest.MonkeyPatch
            Pytest fixture restoring patched attributes and environment values.
        name : str
            Name selected for the policy or declaration scenario.
        """
        write_file('templates/ci.yml', 'name: CI')
        write_file(
            'templates/ci.properties.json',
            json.dumps({'name': name, 'description': name}, ensure_ascii=False),
        )
        config = AutomationConfig(
            tmp_path,
            workflow_globs=(),
            template_globs=('templates/*.yml',),
        )

        def text_encoding(
            encoding: str | None,
            stacklevel: int = 2,
        ) -> str:
            """
            Simulate an ASCII default while honoring explicit text encodings.

            Parameters
            ----------
            encoding : str | None
                Explicit text encoding, or None to use the reader default.
            stacklevel : int
                Caller stack level accepted for text-encoding compatibility.

            Returns
            -------
            str
                Explicit encoding when provided; otherwise the simulated ASCII
                default.
            """
            return 'ascii' if encoding is None else encoding

        before = snapshot_files(tmp_path)
        with monkeypatch.context() as patcher:
            patcher.setattr(io, 'text_encoding', text_encoding)
            assert validate(config) == []
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('operation', ['glob', 'is_file'])
    @pytest.mark.parametrize('error', [PermissionError, ValueError])
    @pytest.mark.parametrize('pins_only', [False, True])
    def test_orphan_metadata_failures_keep_later_findings(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        monkeypatch: pytest.MonkeyPatch,
        operation: str,
        error: type[Exception],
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
        monkeypatch : pytest.MonkeyPatch
            Pytest fixture restoring patched attributes and environment values.
        operation : str
            Filesystem or adapter operation selected for failure injection.
        error : type[Exception]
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
        extra = write_file('first/z-later.properties.json', '{}')
        config = AutomationConfig(
            tmp_path,
            workflow_globs=(),
            template_globs=('first/*.yml', 'second/*.yml'),
        )
        first = tmp_path / 'first'
        original_glob = Path.glob
        original_is_file = Path.is_file

        def glob(
            path: Path,
            pattern: str,
        ) -> Iterator[Path]:
            """
            Yield real matches and inject the selected discovery failure.

            Parameters
            ----------
            path : Path
                Input path inspected by the operation.
            pattern : str
                Glob or literal selection passed to the operation.

            Yields
            ------
            Path
                Real matching paths yielded before any injected discovery
                error.

            Raises
            ------
            OSError, ValueError
                If the configured discovery operation fails; earlier matches
                may already have been yielded.
            """
            yield from original_glob(path, pattern)
            if operation == 'glob' and path == first and pattern == '*.properties.json':
                raise error('PRIVATE DISCOVERY DETAILS')

        def is_file(
            path: Path,
        ) -> bool:
            """
            Inspect real file status and inject the selected inspection.

            Inspect real file status and inject the selected inspection
            failure.

            Parameters
            ----------
            path : Path
                Input path inspected by the operation.

            Returns
            -------
            bool
                Real file status for inputs not selected for failure injection.

            Raises
            ------
            OSError, ValueError
                If the selected inspection operation fails.
            """
            if operation == 'is_file' and path == first / 'orphan.yml':
                raise error('PRIVATE INSPECTION DETAILS')
            return original_is_file(path)

        expected = []
        if not pins_only:
            expected = (
                [f'{first}: cannot discover template metadata']
                if operation == 'glob'
                else [
                    f'{first / 'orphan.properties.json'}: '
                    'cannot inspect template companion',
                    f'{extra}: orphan template metadata',
                ]
            )
            expected.append(
                f'{tmp_path / 'second/orphan.properties.json'}: '
                'orphan template metadata',
            )
        before = snapshot_files(tmp_path)
        with monkeypatch.context() as patcher:
            patcher.setattr(Path, 'glob', glob)
            patcher.setattr(Path, 'is_file', is_file)
            assert validate(config, pins_only=pins_only) == expected
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'reference,template,ok',
        [
            ('example/library/.github/workflows/target.yml@RELEASE_SHA', True, True),
            ('example/library/.github/workflows/target.yml@RELEASE_SHA', False, False),
            ('example/library/.github/workflows/target.yml@main', True, False),
            ('other/library/action@RELEASE_SHA', True, False),
            ('example/library/missing.yml@RELEASE_SHA', True, False),
            ('upstream/action@' + 'a' * 40, True, True),
        ],
    )
    @pytest.mark.parametrize(
        'pins_only',
        [False, True],
        ids=['contracts', 'pins'],
    )
    def test_placeholder_scope(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        reference: str,
        template: bool,
        ok: bool,
        pins_only: bool,
    ) -> None:
        """
        Verify placeholder scope.

        Verify placeholder exemptions depend on template scope and existing
        self targets.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        reference : str
            Automation uses value selected for the pin or target-resolution
            scenario.
        template : bool
            Whether the caller is discovered as a template rather than an
            ordinary
            workflow.
        pins_only : bool
            Whether to check only immutable references.
        ok : bool
            Whether the parameterized scenario should return no validation
            failures.
        """
        write_file('.github/workflows/target.yml', 'on: {workflow_call: null}')
        path = write_file('templates/ci.yml', f'jobs: {{call: {{uses: {reference}}}}}')
        write_file('templates/ci.properties.json', '{"name":"CI","description":"CI"}')
        before = path.read_bytes()
        config = AutomationConfig(
            tmp_path,
            template_globs=('templates/*.yml',) if template else (),
            workflow_globs=('.github/workflows/*.yml',)
            if template
            else ('templates/*.yml',),
            local_repositories=('example/library',),
            template_placeholder_refs=('RELEASE_SHA',),
        )
        assert (validate(config, pins_only=pins_only) == []) is ok
        assert path.read_bytes() == before

    @pytest.mark.parametrize(
        ('files', 'message'),
        [
            pytest.param({}, 'no automation files match', id='unmatched-glob'),
            pytest.param(
                {'templates/ci.yml': 'name: CI'},
                'ci.properties.json',
                id='missing-companion',
            ),
            pytest.param(
                {
                    'templates/ci.yml': 'name: CI',
                    'templates/ci.properties.json': '{"name":"CI","description":"CI"}',
                    'templates/other.properties.json': '{}',
                },
                'orphan template metadata',
                id='orphan-companion',
            ),
        ],
    )
    def test_template_discovery(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        files: dict[str, str],
        message: str,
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
        message : str
            Expected discovery diagnostic.
        """
        for path, content in files.items():
            write_file(path, content)
        config = AutomationConfig(
            tmp_path,
            workflow_globs=(),
            template_globs=('templates/*.yml',),
        )
        failures = validate(config)
        assert len(failures) == 1
        assert message in failures[0]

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
