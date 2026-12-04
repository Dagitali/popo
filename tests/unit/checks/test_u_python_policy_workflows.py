"""
:mod:`tests.unit.checks.test_u_python_policy_workflows` module.

Test text/scoped Python workflow declarations and observation provenance.
"""

from dataclasses import replace
from pathlib import Path
from typing import Literal

import pytest

from popo.checks.python_policy import _workflow_observations, validate
from popo.config import PythonPolicyConfig
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestLegacyPythonWorkflows:
    """
    Validate policy consistency and supported workflow version declarations.

    Notes
    -----
    Start from consistent temporary policy files, then vary one declaration or
    configuration field. Supply explicit checker-runtime versions to keep
    results independent of the interpreter executing the tests.
    """

    @pytest.mark.parametrize(
        'dimension',
        ['python-version', 'python'],
    )
    @pytest.mark.parametrize(
        'version',
        ['3.14', '3.12', 'banana'],
    )
    def test_block_matrix_versions(
        self,
        python_policy: PythonPolicyConfig,
        write_file: FileWriter,
        dimension: str,
        version: str,
    ) -> None:
        """
        Resolve every block-list item, including quoted values with comments.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consistent policy inputs, isolated from the real checkout.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        dimension : str
            Workflow matrix key used to resolve the setup-python version
            expression.
        version : str
            Candidate interpreter or workflow version selected for policy
            validation.
        """
        path = write_file(
            '.github/workflows/ci.yml',
            'jobs:\n  check:\n    strategy:\n      matrix:\n'
            f'        {dimension}:\n'
            '          - "3.13" # minimum\n'
            f"          - '{version}' # candidate\n"
            '    steps:\n'
            f'      - uses: actions/setup-python@{'a' * 40}\n'
            '        with:\n'
            f'          python-version: ${{{{ matrix.{dimension} }}}}\n',
        )
        before = snapshot_files(python_policy.metadata.parent)
        assert validate(python_policy, running_version='3.13') == (
            []
            if version == '3.14'
            else [f'{path}: unsupported Python version {version!r}']
        )

        assert snapshot_files(python_policy.metadata.parent) == before

    @pytest.mark.parametrize(
        'declaration',
        [
            '',
            'python-version: ${{ env.MISSING }}',
            'python-version: ${{ matrix.missing }}',
        ],
        ids=['absent', 'unknown-environment', 'unknown-matrix'],
    )
    def test_setup_requires_resolvable_version(
        self,
        python_policy: PythonPolicyConfig,
        write_file: FileWriter,
        declaration: str,
    ) -> None:
        """
        Verify setup-python requires a resolvable explicit version declaration.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consistent policy inputs, isolated from the real checkout.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        declaration : str
            Workflow version declaration or expression selected for resolution.
        """
        path = write_file(
            '.github/workflows/ci.yml',
            f'uses: actions/setup-python@{'a' * 40}\n{declaration}',
        )
        reference = declaration.removeprefix('python-version: ')
        message = (
            f'unsupported Python version {reference!r}'
            if declaration
            else 'setup-python requires an explicit version'
        )
        before = snapshot_files(python_policy.metadata.parent)
        assert validate(python_policy, running_version='3.13') == [f'{path}: {message}']

        assert snapshot_files(python_policy.metadata.parent) == before

    @pytest.mark.parametrize(
        'declaration',
        [
            pytest.param('python-version: "3.13"', id='literal'),
            pytest.param("python-version: '3.14' # supported", id='comment'),
            pytest.param(
                'env:\n  PYTHON_VERSION: "3.13"\n'
                'python-version: ${{ env.PYTHON_VERSION }}',
                id='environment',
            ),
            pytest.param(
                "python-version: ['3.13', '3.14']\n"
                'python-version: ${{ matrix.python-version }}',
                id='matrix',
            ),
        ],
    )
    def test_supported_declarations(
        self,
        python_policy: PythonPolicyConfig,
        write_file: FileWriter,
        declaration: str,
    ) -> None:
        """
        Verify supported literal, environment, and matrix declarations.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consistent policy inputs, isolated from the real checkout.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        declaration : str
            Workflow version declaration or expression selected for resolution.
        """
        write_file(
            '.github/workflows/ci.yml',
            f'uses: actions/setup-python@{'a' * 40}\n{declaration}\n',
        )
        before = snapshot_files(python_policy.metadata.parent)
        assert validate(python_policy, running_version='3.13') == []

        assert snapshot_files(python_policy.metadata.parent) == before

    @pytest.mark.parametrize('version', ['3.12', 'banana'])
    def test_unsupported_workflow_version(
        self,
        python_policy: PythonPolicyConfig,
        write_file: FileWriter,
        version: str,
    ) -> None:
        """
        Verify unsupported workflow version.

        Verify invalid or unsupported workflow versions produce an exact
        diagnostic.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consistent policy inputs, isolated from the real checkout.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        version : str
            Candidate interpreter or workflow version selected for policy
            validation.
        """
        path = write_file('.github/workflows/ci.yml', f'python-version: "{version}"\n')
        before = snapshot_files(python_policy.metadata.parent)
        assert validate(python_policy, running_version='3.13') == [
            f'{path}: unsupported Python version {version!r}',
        ]

        assert snapshot_files(python_policy.metadata.parent) == before


class TestScopedPythonPolicy:
    """Opt into scoped observations without changing legacy text defaults."""

    @pytest.mark.parametrize(
        ('source', 'messages'),
        (
            pytest.param(
                'jobs:\n  build:\n    strategy:\n      matrix:\n'
                '        python: ["3.13", "3.14"]\n'
                '    steps:\n      - with:\n'
                '          python-version: ${{ matrix.python }}\n',
                (),
                id='matrix',
            ),
            pytest.param(
                'jobs: {}',
                ('{workflow}: no explicit python-version declarations',),
                id='missing-declarations',
            ),
            pytest.param(
                None,
                ('no Python policy workflows found',),
                id='missing-workflow',
            ),
        ),
    )
    def test_scoped_workflow_declarations(
        self,
        python_policy: PythonPolicyConfig,
        tmp_path: Path,
        source: str | None,
        messages: tuple[str, ...],
    ) -> None:
        """
        Validate each scoped observation case with independent inputs.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consumer-owned expectations used by the operation.
        tmp_path : pathlib.Path
            Per-test temporary directory supplied by pytest.
        source : str | None
            Workflow text, or None to remove the existing workflow fixture.
        messages : tuple[str, ...]
            Ordered diagnostics, with an optional workflow-path placeholder.
        """
        workflow = python_policy.workflow_directory / 'ci.yml'
        if source is None:
            workflow.unlink()
        else:
            workflow.write_text(source, encoding='utf-8')
        before = snapshot_files(tmp_path)
        assert validate(
            replace(python_policy, workflow_parser='scoped'),
            running_version='3.13',
        ) == [message.format(workflow=workflow) for message in messages]
        assert snapshot_files(tmp_path) == before


class TestWorkflowObservationProvenance:
    """Keep observation provenance independent of Python policy comparison."""

    @pytest.mark.parametrize('parser', ('text', 'scoped'))
    def test_reader_modes_retain_runtime_observations(
        self,
        tmp_path: Path,
        parser: Literal['text', 'scoped'],
    ) -> None:
        """
        Retain source and native selector without executing a workflow.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        parser : Literal['text', 'scoped']
            Parser implementation or workflow reader mode under test.
        """
        path = tmp_path / 'ci.yml'
        path.write_text(
            'jobs:\n  build:\n    steps:\n      - with:\n'
            '          python-version: "3.13"\n',
            encoding='utf-8',
        )
        before = snapshot_files(tmp_path)
        observations, failures = _workflow_observations(path, parser)
        assert failures == []
        assert len(observations) == 1
        observation = observations[0]
        assert observation.source == path
        assert observation.value == '3.13'
        assert observation.kind == 'runtime'
        assert observation.location == (
            'python-version'
            if parser == 'text'
            else 'jobs.build.steps[0].with.python-version'
        )
        assert snapshot_files(tmp_path) == before

    def test_unresolved_legacy_reference_retains_its_value(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Leave unsupported textual values visible to membership checking.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        """
        path = tmp_path / 'ci.yml'
        value = '${{ env.MISSING }}'
        path.write_text(f'python-version: {value}\n', encoding='utf-8')
        before = snapshot_files(tmp_path)
        observations, failures = _workflow_observations(path, 'text')
        assert failures == []
        assert tuple(item.value for item in observations) == (value,)
        assert snapshot_files(tmp_path) == before


# !SECTION
