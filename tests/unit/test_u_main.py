"""
:mod:`tests.unit.test_u_main` module.

Unit tests for :mod:`popo.__main__`.

Notes
-----
Verify module execution delegates once and preserves CLI exit behavior.
"""

import runpy
from unittest.mock import Mock

import pytest

from popo import cli

# SECTION: TESTS


class TestModuleEntryPoint:
    """Keep python-module execution consistent with the CLI callable."""

    @pytest.mark.parametrize('status', (0, 1, 7))
    def test_cli_status_becomes_process_exit(
        self,
        monkeypatch: pytest.MonkeyPatch,
        status: int,
    ) -> None:
        """
        Forward the exact CLI status through SystemExit without extra calls.

        Parameters
        ----------
        monkeypatch : pytest.MonkeyPatch
            Restore the CLI callable after isolated module execution.
        status : int
            CLI return status, including a nonstandard downstream status.
        """
        main = Mock(return_value=status)
        monkeypatch.setattr(cli, 'main', main)
        with pytest.raises(SystemExit) as raised:
            runpy.run_module('popo.__main__', run_name='__main__')
        assert raised.value.code == status
        main.assert_called_once_with()

    def test_cli_exception_propagates(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """
        Preserve unexpected CLI failures instead of inventing an exit status.

        Parameters
        ----------
        monkeypatch : pytest.MonkeyPatch
            Restore the CLI callable after isolated module execution.
        """
        error = RuntimeError('fixture failure')
        main = Mock(side_effect=error)
        monkeypatch.setattr(cli, 'main', main)
        with pytest.raises(RuntimeError) as raised:
            runpy.run_module('popo.__main__', run_name='__main__')
        assert raised.value is error
        main.assert_called_once_with()


# !SECTION
