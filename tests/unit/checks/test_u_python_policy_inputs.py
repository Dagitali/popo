"""
:mod:`tests.unit.checks.test_u_python_policy_inputs` module.

Test Python-policy input boundaries, snapshots, and diagnostic order.
"""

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

    @pytest.mark.parametrize('parser', ['text', 'scoped'])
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

    @pytest.mark.parametrize('missing', [False, True], ids=['malformed', 'missing'])
    def test_shared_metadata_failure_is_reported_once(
        self,
        python_policy: PythonPolicyConfig,
        missing: bool,
    ) -> None:
        """
        Avoid duplicate diagnostics for one package/Ruff metadata input.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consumer-owned expectations used by the operation.
        missing : bool
            Whether the selected input or policy field is absent.
        """
        if missing:
            python_policy.metadata.unlink()
        else:
            python_policy.metadata.write_text('[', encoding='utf-8')
        before = snapshot_files(python_policy.metadata.parent)
        failures = validate(python_policy, running_version='3.13')
        if missing:
            assert failures == [
                f'Python-policy file does not exist: {python_policy.metadata}',
            ]
        else:
            assert len(failures) == 1
            assert failures[0].startswith(f'{python_policy.metadata}: invalid TOML: ')
        assert snapshot_files(python_policy.metadata.parent) == before

    def test_shared_metadata_is_read_once(
        self,
        python_policy: PythonPolicyConfig,
    ) -> None:
        """
        Use one observation for package, mypy and embedded Ruff settings.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consumer-owned expectations used by the operation.

        Notes
        -----
        Later validations observe edited metadata instead of retaining a
        process-wide parse cache. Each run preserves the inspected bytes.
        """
        contents = python_policy.metadata.read_text(encoding='utf-8')
        marker = f'target-version = "{python_policy.ruff_target_version}"'
        assert marker in contents
        expected_reads = [
            call(path, encoding='utf-8')
            for path in (
                python_policy.metadata,
                python_policy.python_version_file,
                python_policy.workflow_directory / 'ci.yml',
            )
        ]
        before = snapshot_files(python_policy.metadata.parent)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as reads:
            assert validate(python_policy, running_version='3.13') == []
            assert reads.call_args_list == expected_reads
            assert snapshot_files(python_policy.metadata.parent) == before
            python_policy.metadata.write_text(
                contents.replace(marker, 'target-version = "py314"'),
                encoding='utf-8',
            )
            before = snapshot_files(python_policy.metadata.parent)
            reads.reset_mock()
            assert validate(python_policy, running_version='3.13') == [
                f'{python_policy.metadata}: Ruff target-version must equal '
                f'{python_policy.ruff_target_version!r}',
            ]
            assert reads.call_args_list == expected_reads
        assert snapshot_files(python_policy.metadata.parent) == before

    @pytest.mark.parametrize(
        'unresolved_first',
        [False, True],
        ids=['after-valid', 'before-valid'],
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
