"""
:mod:`tests.unit.checks.test_u_python_policy_inputs` module.

Unit tests for :mod:`popo.checks.python_policy`.

Notes
-----
Test Python-policy input boundaries, snapshots, and diagnostic order.
"""

import tomllib
from dataclasses import replace
from pathlib import Path
from typing import Literal
from unittest.mock import call, patch

import pytest

from popo.checks.python_policy import _workflow_observations, validate
from popo.config import PythonPolicyConfig
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestPythonPolicyInputBoundaries:
    """Validate each declaration and inspect shared metadata consistently."""

    @pytest.mark.parametrize('parser', ('text', 'scoped'))
    def test_diagnostic_stage_and_workflow_order(
        self,
        python_policy: PythonPolicyConfig,
        write_file: FileWriter,
        parser: Literal['text', 'scoped'],
    ) -> None:
        """
        Preserve runtime, local and per-workflow diagnostic order.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consumer-owned expectations used by the operation.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        parser : Literal['text', 'scoped']
            Parser implementation or workflow reader mode under test.
        """
        python_policy.python_version_file.write_text('3.12', encoding='utf-8')
        first = write_file(
            '.github/workflows/a.yml',
            'jobs:\n  build:\n    steps:\n      - with:\n'
            '          python-version: "3.12"\n',
        )
        middle = write_file(
            '.github/workflows/ci.yml',
            'name: actions/setup-python@fixture\njobs: {}\n',
        )
        last = write_file(
            '.github/workflows/z.yml',
            'jobs:\n  build:\n    steps:\n      - with:\n'
            '          python-version: "banana"\n',
        )
        config = replace(python_policy, workflow_parser=parser)
        before = snapshot_files(python_policy.metadata.parent)
        assert validate(config, running_version='3.12') == [
            'checker runtime: Python >=3.13,<3.15 is required; received 3.12',
            f"{python_policy.python_version_file}: expected '3.13'",
            f"{first}: unsupported Python version '3.12'",
            f'{middle}: '
            + (
                'setup-python requires an explicit version'
                if parser == 'text'
                else 'no explicit python-version declarations'
            ),
            f"{last}: unsupported Python version 'banana'",
        ]
        assert snapshot_files(python_policy.metadata.parent) == before

    @pytest.mark.parametrize('parser', ('text', 'scoped'))
    @pytest.mark.parametrize('initial', ('valid', 'malformed', 'missing'))
    def test_shared_metadata_is_read_once_and_refreshed(
        self,
        python_policy: PythonPolicyConfig,
        parser: Literal['text', 'scoped'],
        initial: Literal['valid', 'malformed', 'missing'],
    ) -> None:
        """
        Share package/mypy/Ruff metadata within a run and refresh later reads.

        Missing or malformed shared metadata produces one complete diagnostic.
        Later validations observe edited or repaired metadata instead of
        retaining process-wide successes or failures. Each run uses a fresh
        read spy, preserves inspected bytes, and continues independent version
        and workflow checks after a metadata failure. Scoped parsing retains
        its finding for the fixture's legacy root-level version declaration.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consumer-owned expectations with shared package/Ruff metadata.
        parser : {'text', 'scoped'}
            Workflow reader whose metadata/read-order contract is checked.
        initial : {'valid', 'malformed', 'missing'}
            Initial metadata state, followed by drift for a valid document or
            repair for a malformed/missing document.
        """
        config = replace(python_policy, workflow_parser=parser)
        contents = config.metadata.read_text(encoding='utf-8')
        marker = f'target-version = "{config.ruff_target_version}"'
        assert contents.count(marker) == 1
        paths = (
            config.metadata,
            config.python_version_file,
            config.workflow_directory / 'ci.yml',
        )
        workflow_findings = (
            [f'{paths[-1]}: no explicit python-version declarations']
            if parser == 'scoped'
            else []
        )
        data: str | None
        if initial == 'missing':
            data = None
            expected = [f'Python-policy file does not exist: {config.metadata}']
        elif initial == 'malformed':
            data = '['
            with pytest.raises(tomllib.TOMLDecodeError) as error:
                tomllib.loads(data)
            expected = [f'{config.metadata}: invalid TOML: {error.value}']
        else:
            data, expected = contents, []
        for text, findings in (
            (data, expected),
            (
                contents.replace(marker, 'target-version = "py314"')
                if initial == 'valid'
                else contents,
                [
                    f'{config.metadata}: Ruff target-version must equal '
                    f'{config.ruff_target_version!r}',
                ]
                if initial == 'valid'
                else [],
            ),
        ):
            if text is None:
                config.metadata.unlink()
            else:
                config.metadata.write_text(text, encoding='utf-8')
            before = snapshot_files(config.metadata.parent)
            with patch.object(
                Path,
                'read_text',
                autospec=True,
                side_effect=Path.read_text,
            ) as reads:
                assert validate(config, running_version='3.13') == [
                    *findings,
                    *workflow_findings,
                ]
            assert reads.call_args_list == [
                call(path, encoding='utf-8')
                for path in (paths if text is not None else paths[1:])
            ]
            assert snapshot_files(config.metadata.parent) == before

    @pytest.mark.parametrize(
        'unresolved_first',
        (False, True),
        ids=('after-valid', 'before-valid'),
    )
    def test_unresolved_reference_cannot_hide_behind_valid_version(
        self,
        python_policy: PythonPolicyConfig,
        write_file: FileWriter,
        unresolved_python_reference: str,
        unresolved_first: bool,
    ) -> None:
        """
        Reject unresolved declarations even when another version is supported.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consumer-owned expectations used by the operation.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        unresolved_python_reference : str
            Unresolved workflow expression supplied by the fixture.
        unresolved_first : bool
            Whether an unresolved version precedes a valid declaration.
        """
        declarations = [
            'python-version: "3.13"',
            f'python-version: {unresolved_python_reference}',
        ]
        if unresolved_first:
            declarations.reverse()
        path = write_file(
            '.github/workflows/ci.yml',
            (f'uses: actions/setup-python@{'a' * 40}\n' + '\n'.join(declarations)),
        )
        before = snapshot_files(python_policy.metadata.parent)
        assert validate(python_policy, running_version='3.13') == [
            f'{path}: unsupported Python version {unresolved_python_reference!r}',
        ]
        assert snapshot_files(python_policy.metadata.parent) == before

    @pytest.mark.parametrize('parser', ('text', 'scoped'))
    @pytest.mark.parametrize(
        'content,error_type',
        ((None, FileNotFoundError), (b'PRIVATE\xff', UnicodeDecodeError)),
        ids=('missing', 'undecodable'),
    )
    def test_workflow_read_failures_preserve_reader_contracts(
        self,
        tmp_path: Path,
        parser: Literal['text', 'scoped'],
        content: bytes | None,
        error_type: type[OSError | UnicodeError],
    ) -> None:
        """
        Preserve legacy exceptions and scoped diagnostics without writes.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable directory holding only the selected workflow input.
        parser : {'text', 'scoped'}
            Reader whose documented error contract is being exercised.
        content : bytes or None
            Undecodable bytes, or None to leave the workflow missing.
        error_type : type[OSError] or type[UnicodeError]
            Native exception that must propagate from the legacy reader.

        Notes
        -----
        Scoped observation converts read/decode failures to one sanitized
        finding and no observations. Legacy text mode propagates the native
        failure; neither mode rewrites input bytes or creates missing files.
        """
        path = tmp_path / 'ci.yml'
        if content is not None:
            path.write_bytes(content)
        before = snapshot_files(tmp_path)
        if parser == 'text':
            with pytest.raises(error_type):
                _workflow_observations(path, parser)
        else:
            assert _workflow_observations(path, parser) == (
                (),
                ['cannot read a valid workflow version declaration'],
            )
        assert snapshot_files(tmp_path) == before


# !SECTION
