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

Unit tests for :mod:`popo.checks.actionlint`.

Notes
-----
Unit coverage for the temporary actionlint source view.
"""

import subprocess
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, call, patch

import pytest

from popo.checks.actionlint import run
from tests.support.files import FileWriter, snapshot_files

# SECTION: FIXTURES


@pytest.fixture(
    name='linter_repository',
    params=('actionlint.yml', 'actionlint.yaml'),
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

    @pytest.mark.parametrize(
        'status',
        (0, 17, -9, None),
        ids=('success', 'tool-failure', 'signal-status', 'launch-failure'),
    )
    def test_implicit_configuration_and_cleanup(
        self,
        linter_repository: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        status: int | None,
    ) -> None:
        """
        Copy implicit configuration once and clean every temporary view.

        Preserve tool return codes and clean up on success, tool failure, or
        process startup failure. Inspect the live view before returning or
        raising; duplicate workflow arguments must not duplicate copied files.

        Parameters
        ----------
        linter_repository : Path
            Isolated automation repository for the actionlint scenario.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        monkeypatch : pytest.MonkeyPatch
            Pytest fixture restoring patched attributes and environment values.
        status : int or None
            Exact simulated tool return code, or None for a fresh launch error.
        """
        before = snapshot_files(tmp_path)
        if status is not None:
            # Unrelated consumer files must never enter the compatibility view.
            (tmp_path / 'private.txt').write_text('consumer data', encoding='utf-8')
        error = OSError('fixture launch failure') if status is None else None
        paths = ['ci.yml'] if error is not None else ['ci.yml', 'ci.yml']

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
                Simulated actionlint process with the selected tool status.

            Raises
            ------
            OSError
                The selected launch failure propagates after inspecting the
                temporary source view.
            """
            mirror = Path(str(options['cwd']))
            assert mirror != tmp_path
            assert snapshot_files(mirror) == before
            assert (mirror / linter_repository.relative_to(tmp_path)).is_file()
            assert arguments == ['actionlint', *paths]
            if error is not None:
                raise error
            assert status is not None
            return subprocess.CompletedProcess(arguments, status, '', '')

        original = snapshot_files(tmp_path)
        runner = Mock(side_effect=inspect_view)
        monkeypatch.setattr(subprocess, 'run', runner)
        with (
            pytest.raises(
                OSError,
                match='^fixture launch failure$',
                check=lambda raised: raised is error,
            )
            if error is not None
            else nullcontext(),
        ):
            assert run(tmp_path, paths, 'actionlint') == status
        mirror = runner.call_args.kwargs['cwd']
        runner.assert_called_once_with(
            ['actionlint', *paths],
            cwd=mirror,
            capture_output=True,
            text=True,
            check=False,
        )
        assert not Path(mirror).exists()
        assert snapshot_files(tmp_path) == original

    def test_validation_and_normalization_share_single_source_reads(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Read shared and cyclic targets once from the same snapshot.

        A scoped spy preserves native text decoding and its encoding/error
        arguments. Exact UTF-8 calls count each
        selected source once and reject repeated or unexpected snapshot reads;
        original decoded contents remain available to normalization.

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

        def inspect_view(
            arguments: list[str],
            **options: object,
        ) -> subprocess.CompletedProcess[str]:
            """
            Inspect normalized temporary sources and simulate actionlint
            success.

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

        runner = Mock(side_effect=inspect_view)
        monkeypatch.setattr(subprocess, 'run', runner)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as reads:
            assert run(tmp_path, ['ci.yml', 'ci.yml']) == 0
        runner.assert_called_once()
        assert not Path(runner.call_args.kwargs['cwd']).exists()
        assert reads.call_args_list == [
            call(workflow, encoding='utf-8'),
            call(action, encoding='utf-8'),
        ]
        assert snapshot_files(tmp_path) == before


# !SECTION
