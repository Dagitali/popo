"""
:mod:`tests.unit.test_u_init` module.

Unit tests for :mod:`popo`.

Notes
-----
Verify installed version metadata, source fallback, and lookup failures.
"""

import runpy
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from unittest.mock import Mock

import pytest

# SECTION: TESTS


class TestSourceVersion:
    """
    Verify safe defaults when optional installation data is absent.

    Notes
    -----
    Version lookup is patched for source execution and restored after each
    scenario; no package installation is required.
    """

    @pytest.mark.parametrize(
        'declared,expected',
        (
            pytest.param(None, '0.1.0', id='uninstalled-fallback'),
            pytest.param('1.2.3', '1.2.3', id='installed-stable'),
            pytest.param('1.2.3rc1', '1.2.3rc1', id='installed-prerelease'),
            pytest.param('1.2.3.dev7+local', '1.2.3.dev7+local', id='installed-local'),
        ),
    )
    def test_distribution_version(
        self,
        repository_root: Path,
        monkeypatch: pytest.MonkeyPatch,
        declared: str | None,
        expected: str,
    ) -> None:
        """
        Preserve installed metadata and the explicit source-import fallback.

        Parameters
        ----------
        repository_root : pathlib.Path
            Checkout containing canonical project files.
        monkeypatch : pytest.MonkeyPatch
            Restore environment, attributes, and working directory.
        declared : str or None
            Synthetic installed version, or None for absent metadata.
        expected : str
            Complete exported version, including prerelease/local suffixes.

        Notes
        -----
        Verify absent distribution metadata uses the source-import fallback.
        That fallback supports imports; it is not release or tag evidence.
        """
        version = Mock(
            return_value=declared,
            side_effect=PackageNotFoundError('popo') if declared is None else None,
        )
        monkeypatch.setattr('importlib.metadata.version', version)
        namespace = runpy.run_path(str(repository_root / 'src/popo/__init__.py'))
        assert namespace['__version__'] == expected
        assert namespace['__all__'] == ['__version__']
        version.assert_called_once_with('popo')

    @pytest.mark.parametrize('error_type', (PermissionError, RuntimeError))
    def test_metadata_errors_propagate(
        self,
        repository_root: Path,
        monkeypatch: pytest.MonkeyPatch,
        error_type: type[Exception],
    ) -> None:
        """
        Propagate unexpected lookup errors instead of inventing a version.

        Parameters
        ----------
        repository_root : Path
            Checkout containing the public package initializer.
        monkeypatch : pytest.MonkeyPatch
            Restore the original installed-metadata lookup after the case.
        error_type : type[Exception]
            Read or lookup failure unrelated to absent distribution metadata.
        """
        error = error_type('metadata lookup failed')
        version = Mock(side_effect=error)
        monkeypatch.setattr('importlib.metadata.version', version)
        with pytest.raises(error_type, check=lambda raised: raised is error):
            runpy.run_path(str(repository_root / 'src/popo/__init__.py'))
        version.assert_called_once_with('popo')


# !SECTION
