"""
:mod:`tests.unit.checks.test_u_python_policy_workflows` module.

Test scoped Python workflow declarations and observation provenance.
"""

from dataclasses import replace
from pathlib import Path
from typing import Literal

import pytest

from popo.checks.python_policy import _workflow_observations, validate
from popo.config import PythonPolicyConfig
from tests.support.files import snapshot_files

# SECTION: TESTS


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
        observations, failures = _workflow_observations(path, 'text')
        assert failures == []
        assert tuple(item.value for item in observations) == (value,)


# !SECTION
