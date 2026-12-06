"""
:mod:`tests.unit.checks.test_u_automation_templates` module.

Exercise template metadata and narrowly scoped reference placeholders.
"""

import io
import json
from pathlib import Path

import pytest

from popo.checks.automation import validate
from popo.config.automation import AutomationConfig
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestTemplateContracts:
    """Validate metadata and scoped template reference boundaries."""

    @pytest.mark.parametrize('pins_only', (False, True), ids=('contracts', 'pins'))
    @pytest.mark.parametrize(
        'metadata,message,owned',
        (
            pytest.param('{', 'line 1 column 2', False, id='malformed-json'),
            pytest.param('[]', 'template metadata must be a mapping', True, id='array'),
            pytest.param('{}', 'template metadata needs name', True, id='missing-name'),
            pytest.param(
                '{"name":"CI"}',
                'template metadata needs description',
                True,
                id='missing-description',
            ),
            pytest.param(
                '{"name":false,"description":"CI"}',
                'template metadata needs name',
                True,
                id='non-string-name',
            ),
            pytest.param(
                '{"name":"CI","description":"CI","categories":false}',
                'categories must be an array of strings',
                True,
                id='category-type',
            ),
            pytest.param(
                '{"name":"CI","description":"CI","categories":[1]}',
                'categories must be an array of strings',
                True,
                id='category-member',
            ),
            pytest.param(
                '{"name":"CI","description":"CI","filePatterns":[1]}',
                'filePatterns must be an array of strings',
                True,
                id='pattern-member',
            ),
            pytest.param(
                '{"name":"CI","description":"CI","filePatterns":["["]}',
                'unterminated character set',
                False,
                id='invalid-regex',
            ),
        ),
    )
    def test_bad_metadata(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        metadata: str,
        message: str,
        owned: bool,
        pins_only: bool,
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
            Diagnostic identifying the rejected metadata contract.
        owned : bool
            Whether the checker owns the complete message; JSON/regex parser
            details retain runtime-specific wording beyond a stable substring.
        pins_only : bool
            Whether metadata validation is bypassed for reference-pin checking.
        """
        path = write_file('templates/ci.yml', 'name: CI')
        write_file('templates/ci.properties.json', metadata)
        config = AutomationConfig(
            tmp_path,
            workflow_globs=(),
            template_globs=('templates/*.yml',),
        )
        before = snapshot_files(tmp_path)
        failures = validate(config, pins_only=pins_only)
        if pins_only:
            assert failures == []
        elif owned:
            assert failures == [f'{path}: {message}']
        else:
            assert len(failures) == 1
            assert failures[0].startswith(f'{path}: ')
            assert message in failures[0]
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

    @pytest.mark.parametrize(
        'reference,template,reason',
        [
            ('example/library/.github/workflows/target.yml@RELEASE_SHA', True, None),
            (
                'example/library/.github/workflows/target.yml@RELEASE_SHA',
                False,
                'remote action must use a full commit SHA',
            ),
            (
                'example/library/.github/workflows/target.yml@main',
                True,
                'remote action must use a full commit SHA',
            ),
            (
                'other/library/action@RELEASE_SHA',
                True,
                'remote action must use a full commit SHA',
            ),
            (
                'example/library/missing.yml@RELEASE_SHA',
                True,
                'missing local automation target',
            ),
            ('upstream/action@' + 'a' * 40, True, None),
            (
                'example/library-extra/.github/workflows/target.yml@RELEASE_SHA',
                True,
                'remote action must use a full commit SHA',
            ),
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
        reason: str | None,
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
            ordinary workflow.
        pins_only : bool
            Whether to check only immutable references.
        reason : str or None
            Exact owned rejection reason preceding the supplied reference, or
            None for accepted placeholders and immutable external pins.
        """
        write_file('.github/workflows/target.yml', 'on: {workflow_call: null}')
        path = write_file('templates/ci.yml', f'jobs: {{call: {{uses: {reference}}}}}')
        write_file('templates/ci.properties.json', '{"name":"CI","description":"CI"}')
        config = AutomationConfig(
            tmp_path,
            template_globs=('templates/*.yml',) if template else (),
            workflow_globs=('.github/workflows/*.yml',)
            if template
            else ('templates/*.yml',),
            local_repositories=('example/library',),
            template_placeholder_refs=('RELEASE_SHA',),
        )
        before = snapshot_files(tmp_path)
        assert validate(config, pins_only=pins_only) == (
            [] if reason is None else [f'{path}: {reason}: {reference}']
        )
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('pins_only', (False, True), ids=('contracts', 'pins'))
    def test_placeholder_target_requires_a_callable_workflow(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        pins_only: bool,
    ) -> None:
        """
        Inspect callable workflow contracts only during full validation.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated consumer containing one template and its local target.
        write_file : FileWriter
            UTF-8 writer creating the template, metadata, and target inputs.
        pins_only : bool
            Whether valid placeholder pins bypass target contract inspection.
        """
        reference = 'example/library/.github/workflows/target.yml@RELEASE_SHA'
        write_file('.github/workflows/target.yml', 'on: {push: null}')
        path = write_file('templates/ci.yml', f'jobs: {{call: {{uses: {reference}}}}}')
        write_file('templates/ci.properties.json', '{"name":"CI","description":"CI"}')
        config = AutomationConfig(
            tmp_path,
            workflow_globs=(),
            template_globs=('templates/*.yml',),
            local_repositories=('example/library',),
            template_placeholder_refs=('RELEASE_SHA',),
        )
        before = snapshot_files(tmp_path)
        assert validate(config, pins_only=pins_only) == (
            [] if pins_only else [f'{path}: target lacks workflow_call: {reference}']
        )
        assert snapshot_files(tmp_path) == before


# !SECTION
