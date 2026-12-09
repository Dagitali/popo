"""
:mod:`tests.unit.test_u_commands` module.

Unit tests for :mod:`popo._commands`.

Notes
-----
Verify offline adapters preserve caller options and avoid output side effects.
"""

from argparse import Namespace
from pathlib import Path
from unittest.mock import Mock

import pytest

from popo import _commands

# SECTION: CONSTANTS


CHECK_SUMMARY = 'upstream manifests, local checksums, and customization reviews passed'
VALIDATE_SUMMARY = (
    'upstream schema, provenance, paths, and customization reviews passed'
)


# !SECTION


# SECTION: TESTS


class TestNativeCommandAdapters:
    """Keep adapter selection and validator arguments separate from CLI I/O."""

    @pytest.mark.parametrize(
        'operation,verify_bytes,show_diff,summary',
        (
            (None, True, False, CHECK_SUMMARY),
            ('check', True, False, CHECK_SUMMARY),
            ('validate', False, False, VALIDATE_SUMMARY),
            ('diff', True, True, CHECK_SUMMARY),
        ),
    )
    def test_upstream_operation_options(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        operation: str | None,
        verify_bytes: bool,
        show_diff: bool,
        summary: str,
    ) -> None:
        """
        Distinguish schema validation, checksum checks, and digest diff output.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Explicit consumer boundary passed unchanged to policy loading.
        monkeypatch : pytest.MonkeyPatch
            Restore loader and validator callables after the scenario.
        capsys : pytest.CaptureFixture[str]
            Detect output from adapters that should only return results.
        operation : str or None
            Nested upstream operation, or None for default native dispatch.
        verify_bytes : bool
            Expected local-checksum verification flag.
        show_diff : bool
            Expected public digest comparison flag.
        summary : str
            Exact success-only summary for this operation.
        """
        config = object()
        failures = ['fixture finding']
        loader = Mock(return_value=config)
        validator = Mock(return_value=failures)
        monkeypatch.setattr(_commands, 'load_upstream_config', loader)
        monkeypatch.setattr('popo._commands.upstream.validate', validator)
        args = Namespace(root=tmp_path, upstream_source=['example=checkout'])
        if operation is not None:
            args.upstream_operation = operation
        handler = _commands.NATIVE_HANDLERS['check-upstream-manifests']
        assert handler(args) == (failures, summary)
        loader.assert_called_once_with(tmp_path)
        validator.assert_called_once_with(
            config,
            sources=['example=checkout'],
            verify_bytes=verify_bytes,
            show_diff=show_diff,
        )
        captured = capsys.readouterr()
        assert captured.out == captured.err == ''
        assert list(tmp_path.iterdir()) == []

    @pytest.mark.parametrize('explicit', (False, True))
    def test_actions_directory_resolution(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        explicit: bool,
    ) -> None:
        """
        Resolve default discovery at the root and explicit paths at the CWD.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Working directory distinct from the configured consumer root.
        monkeypatch : pytest.MonkeyPatch
            Restore the working directory and pin validator after the case.
        explicit : bool
            Whether a caller overrides the default automation directory.
        """
        monkeypatch.chdir(tmp_path)
        validator = Mock(return_value=[])
        monkeypatch.setattr('popo._commands.actions.validate', validator)
        args = Namespace(root=tmp_path / 'consumer')
        if explicit:
            args.automation_directory = Path('automation')
        expected = tmp_path / ('automation' if explicit else 'consumer/.github')
        handler = _commands.NATIVE_HANDLERS['check-github-actions-pins']
        assert handler(args) == ([], 'remote actions are immutably pinned')
        validator.assert_called_once_with(expected)
        assert list(tmp_path.iterdir()) == []


# !SECTION
