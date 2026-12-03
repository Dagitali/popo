# tests/unit/checks/test_u_actionlint_view.py
# popo
#
# Responsibilities
# - Verify parsed-value normalization preserves scripts and YAML anchors.
#
# Maintainer Notes
# - Keep adaptation independent of tool installation and hosted execution.

"""
:mod:`tests.unit.checks.test_u_actionlint_view` module.

Unit coverage for the temporary actionlint source view.
"""

import subprocess
from collections import Counter
from pathlib import Path
from unittest.mock import Mock

import pytest

from popo.checks.actionlint import run
from tests.support.files import FileWriter, snapshot_files

# SECTION: FIXTURES


@pytest.fixture(
    name='linter_repository',
    params=['actionlint.yml', 'actionlint.yaml'],
)
def linter_repository_fixture(
    request: pytest.FixtureRequest,
    write_file: FileWriter,
) -> Path:
    """
    Create a workflow and one parameter-selected implicit linter config.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Selected config basename, actionlint.yml or actionlint.yaml.
    write_file : FileWriter
        UTF-8 writer for the test's temporary consumer repository.

    Returns
    -------
    pathlib.Path
        Config file under .github; ci.yml is created in the consumer root.
        Duplicate workflow arguments are supplied by the consuming test, not
        this fixture.

    Raises
    ------
    OSError, UnicodeError
        If fixture files cannot be created or encoded.
    """
    config = write_file(f'.github/{request.param}', 'self-hosted-runner: [custom]')
    write_file(
        'ci.yml',
        'jobs: {check: {steps: [{uses: null}, {uses: "docker://alpine:3"}]}}',
    )
    return config


# !SECTION


# SECTION: TESTS


class TestActionlintSourceView:
    """Verify source selection and implicit config handling without a tool."""

    @pytest.mark.parametrize('status', [0, 17], ids=['success', 'tool-failure'])
    def test_implicit_configuration_and_duplicate_paths(
        self,
        linter_repository: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        status: int,
    ) -> None:
        """
        Copy implicit configuration once and clean the temporary view.

        Parameters
        ----------
        linter_repository : Path
            Isolated automation repository for the actionlint scenario.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        monkeypatch : pytest.MonkeyPatch
            Pytest fixture restoring patched attributes and environment values.
        status : int
            Expected CLI exit status or hosted response state.
        """
        before = snapshot_files(tmp_path)
        # Unrelated consumer files must never enter the compatibility view.
        (tmp_path / 'private.txt').write_text('consumer data', encoding='utf-8')

        def inspect_view(
            arguments: list[str],
            **options: object,
        ) -> subprocess.CompletedProcess[str]:
            """
            Inspect the live mirror before returning the tool's status.

            Parameters
            ----------
            arguments : list[str]
                Command arguments supplied to the process test double.
            **options : object
                Keyword arguments forwarded to the simulated operation.

            Returns
            -------
            subprocess.CompletedProcess[str]
                Simulated successful actionlint process after inspecting its
                source view.
            """
            mirror = Path(str(options['cwd']))
            assert mirror != tmp_path
            assert snapshot_files(mirror) == before
            assert (mirror / linter_repository.relative_to(tmp_path)).is_file()
            assert arguments == ['actionlint', 'ci.yml', 'ci.yml']
            return subprocess.CompletedProcess(arguments, status, '', '')

        original = snapshot_files(tmp_path)
        runner = Mock(side_effect=inspect_view)
        monkeypatch.setattr(subprocess, 'run', runner)
        assert run(tmp_path, ['ci.yml', 'ci.yml'], 'actionlint') == status
        runner.assert_called_once()
        assert not Path(runner.call_args.kwargs['cwd']).exists()
        assert snapshot_files(tmp_path) == original

    @pytest.mark.usefixtures('linter_repository')
    def test_launch_failure_cleans_view(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Clean the temporary view when process startup raises an error.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        monkeypatch : pytest.MonkeyPatch
            Pytest fixture restoring patched attributes and environment values.
        """
        before = snapshot_files(tmp_path)
        error = OSError('fixture launch failure')
        runner = Mock(side_effect=error)
        monkeypatch.setattr(subprocess, 'run', runner)
        with pytest.raises(
            OSError,
            match='fixture launch failure',
            check=lambda raised: raised is error,
        ):
            run(tmp_path, ['ci.yml'], 'actionlint')
        runner.assert_called_once()
        assert not Path(runner.call_args.kwargs['cwd']).exists()
        assert snapshot_files(tmp_path) == before

    def test_validation_and_normalization_share_single_source_reads(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Read shared and cyclic targets once from the same snapshot.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        monkeypatch : pytest.MonkeyPatch
            Pytest fixture restoring patched attributes and environment values.
        """
        workflow = write_file(
            'ci.yml',
            'jobs: {check: {steps: [{uses: "$/actions/check"}, '
            '{uses: "$/actions/check"}]}}',
        )
        action = write_file(
            'actions/check/action.yml',
            'name: Check\nruns: {using: composite, steps: [{uses: "$/actions/check"}]}',
        )
        before = snapshot_files(tmp_path)
        assert all(b'$/actions/check' in content for content in before.values())
        expected = {
            path: content.replace(b'$/actions/check', b'./actions/check')
            for path, content in before.items()
        }
        reads: Counter[Path] = Counter()
        original = Path.read_text

        def inspect_view(
            arguments: list[str],
            **options: object,
        ) -> subprocess.CompletedProcess[str]:
            """
            Inspect normalized temporary sources and simulate successful.

            Inspect normalized temporary sources and simulate successful
            actionlint.

            Parameters
            ----------
            arguments : list[str]
                Command arguments supplied to the process test double.
            **options : object
                Keyword arguments forwarded to the simulated operation.

            Returns
            -------
            subprocess.CompletedProcess[str]
                Simulated successful actionlint process after inspecting its
                source view.
            """
            mirror = Path(str(options['cwd']))
            assert snapshot_files(mirror) == expected
            return subprocess.CompletedProcess(arguments, 0, '', '')

        def read_once(
            path: Path,
            encoding: str | None = None,
            errors: str | None = None,
        ) -> str:
            """
            Count selected source reads and reject repeated snapshot reads.

            Parameters
            ----------
            path : Path
                Input path inspected by the operation.
            encoding : str | None
                Explicit text encoding, or None to use the reader default.
            errors : str | None
                Text decoding error policy, or None for the reader default.

            Returns
            -------
            str
                Original decoded file contents after recording the source read.

            Raises
            ------
            AssertionError
                If a selected source is read more than once.
            """
            if path in (workflow, action):
                reads[path] += 1
                assert reads[path] == 1, 'Source must not be reread after validation'
            return original(path, encoding=encoding, errors=errors)

        runner = Mock(side_effect=inspect_view)
        monkeypatch.setattr(subprocess, 'run', runner)
        with monkeypatch.context() as context:
            context.setattr(Path, 'read_text', read_once)
            assert run(tmp_path, ['ci.yml', 'ci.yml']) == 0
        runner.assert_called_once()
        assert not Path(runner.call_args.kwargs['cwd']).exists()
        assert reads == {workflow: 1, action: 1}
        assert snapshot_files(tmp_path) == before


# !SECTION
