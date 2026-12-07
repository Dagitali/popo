"""
:mod:`tests.unit.checks.test_u_automation_templates` module.

Exercise template metadata and narrowly scoped reference placeholders.
"""

import io
import json
import re
from pathlib import Path
from typing import Literal
from unittest.mock import call, patch

import pytest

from popo.checks.automation import validate
from popo.config.automation import AutomationConfig
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestTemplateContracts:
    """Validate metadata and scoped template reference boundaries."""

    @pytest.mark.parametrize('pins_only', (False, True), ids=('contracts', 'pins'))
    @pytest.mark.parametrize(
        ('metadata', 'message', 'parser'),
        (
            pytest.param('{', None, 'json', id='malformed-json'),
            pytest.param('[]', 'template metadata must be a mapping', None, id='array'),
            pytest.param('{}', 'template metadata needs name', None, id='missing-name'),
            pytest.param(
                '{"name":"CI"}',
                'template metadata needs description',
                None,
                id='missing-description',
            ),
            pytest.param(
                '{"name":false,"description":"CI"}',
                'template metadata needs name',
                None,
                id='non-string-name',
            ),
            pytest.param(
                '{"name":"CI","description":"CI","categories":false}',
                'categories must be an array of strings',
                None,
                id='category-type',
            ),
            pytest.param(
                '{"name":"CI","description":"CI","categories":[1]}',
                'categories must be an array of strings',
                None,
                id='category-member',
            ),
            pytest.param(
                '{"name":"CI","description":"CI","filePatterns":[1]}',
                'filePatterns must be an array of strings',
                None,
                id='pattern-member',
            ),
            pytest.param(
                '{"name":"CI","description":"CI","filePatterns":["["]}',
                None,
                'regex',
                id='invalid-regex',
            ),
            *(
                pytest.param(
                    json.dumps({'name': name, 'description': name}, ensure_ascii=False),
                    None,
                    None,
                    id=f'utf8-{name}',
                )
                for name in ('CI', 'Café', '日本語')
            ),
        ),
    )
    def test_metadata_contract_and_encoding(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        metadata: str,
        message: str | None,
        parser: Literal['json', 'regex'] | None,
        pins_only: bool,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Validate metadata and explicit UTF-8 under an ASCII default.

        Invalid metadata fails full checking but passes pins-only mode. Accept
        ASCII, accented Latin, and Japanese names without relying on the
        process default encoding. Native JSON/regex errors retain their full
        runtime-specific wording through independent parser error oracles.
        Read YAML once; read metadata once in full mode and skip it for pins.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        metadata : str
            Valid UTF-8 metadata or an invalid parsing/structural input.
        message : str or None
            Complete owned diagnostic, or None for valid metadata or native
            parser errors.
        parser : {'json', 'regex'} or None
            Independent parser for native error details; None uses message.
        pins_only : bool
            Whether metadata validation is bypassed for reference-pin checking.
        monkeypatch : pytest.MonkeyPatch
            Restore the simulated text-encoding default after each scenario.
        """
        path = write_file('templates/ci.yml', 'name: CI')
        metadata_path = write_file('templates/ci.properties.json', metadata)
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

        if parser == 'json':
            with pytest.raises(json.JSONDecodeError) as json_error:
                json.loads(metadata)
            message = str(json_error.value)
        elif parser == 'regex':
            with pytest.raises(re.PatternError) as regex_error:
                re.compile(json.loads(metadata)['filePatterns'][0])
            message = str(regex_error.value)
        before = snapshot_files(tmp_path)
        with (
            monkeypatch.context() as patcher,
            patch.object(
                Path,
                'read_text',
                autospec=True,
                side_effect=Path.read_text,
            ) as read,
        ):
            patcher.setattr(io, 'text_encoding', text_encoding)
            assert validate(config, pins_only=pins_only) == (
                [] if pins_only or message is None else [f'{path}: {message}']
            )
        assert read.call_args_list == [
            call(source, encoding='utf-8')
            for source in ((path,) if pins_only else (path, metadata_path))
        ]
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
