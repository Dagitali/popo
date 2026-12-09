"""
:mod:`tests.unit.checks.test_u_python_boundaries` module.

Unit tests for :mod:`popo.checks.python_boundaries`.

Notes
-----
Exercise offline Python imports, aliases and consumer-selected layers.
"""

from pathlib import Path

import pytest

from popo.checks.python_boundaries import validate
from popo.config.python_boundaries import load_python_boundaries_config
from tests.support.files import FileWriter, snapshot_files
from tests.support.python_boundaries import PythonBoundaryCase

# SECTION: TESTS


class TestPythonBoundaries:
    """Keep module analysis deterministic, confined and non-executing."""

    def test_imports_and_symbols(
        self,
        python_boundary_case: PythonBoundaryCase,
    ) -> None:
        """
        Resolve relative imports and aliases without evaluating source.

        Parameters
        ----------
        python_boundary_case : PythonBoundaryCase
            Isolated Python consumer and complete expected ordered findings.
        """
        root = python_boundary_case.root
        before = snapshot_files(root)
        assert validate(load_python_boundaries_config(root)) == list(
            python_boundary_case.findings,
        )
        assert snapshot_files(root) == before

    @pytest.mark.parametrize('package', ('pkg', 'src/pkg'))
    def test_package_relative_import(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        package: str,
    ) -> None:
        """
        Resolve an initializer's relative import within its own package.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            UTF-8 fixture writer creating the package's parent directories.
        package : str
            Flat or src-layout directory containing the package initializer.
        """
        write_file(f'{package}/__init__.py', 'from . import ui')
        write_file(f'{package}/ui.py', '')
        write_file(
            'popo.toml',
            '[[python-boundaries.layers]]\nname="core"\n'
            f'include=["{package}/__init__.py"]\nforbidden-layers=["ui"]\n'
            '[[python-boundaries.layers]]\nname="ui"\n'
            f'include=["{package}/ui.py"]',
        )
        before = snapshot_files(tmp_path)
        assert validate(load_python_boundaries_config(tmp_path)) == [
            f'{package}/__init__.py:1: core: forbidden layer import pkg.ui',
        ]
        assert snapshot_files(tmp_path) == before


class TestPythonModuleOwnership:
    """Distinguish a src-layout directory from a module named src.py."""

    @pytest.mark.parametrize(
        'owner,module',
        (
            ('src.py', 'src'),
            ('pkg/module.py', 'pkg.module'),
            ('src/pkg/module.py', 'pkg.module'),
            ('pkg/__init__.py', 'pkg'),
            ('src/pkg/__init__.py', 'pkg'),
        ),
    )
    def test_path_based_layer_targets(
        self,
        tmp_path: Path,
        owner: str,
        module: str,
    ) -> None:
        """
        Reject imports from each owned module without executing its code.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        owner : str
            Repository-relative Python file supplying the forbidden module.
        module : str
            Expected dotted import target, independent of path conversion.
        """
        path = tmp_path / owner
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('raise RuntimeError("must not execute")', encoding='utf-8')
        (tmp_path / 'consumer.py').write_text(f'import {module}', encoding='utf-8')
        (tmp_path / 'popo.toml').write_text(
            '[[python-boundaries.layers]]\nname="consumer"\n'
            'include=["consumer.py"]\nforbidden-layers=["owner"]\n'
            '[[python-boundaries.layers]]\nname="owner"\n'
            f'include=["{owner}"]',
            encoding='utf-8',
        )
        before = snapshot_files(tmp_path)
        assert validate(load_python_boundaries_config(tmp_path)) == [
            f'consumer.py:1: consumer: forbidden layer import {module}',
        ]
        assert snapshot_files(tmp_path) == before


# !SECTION
