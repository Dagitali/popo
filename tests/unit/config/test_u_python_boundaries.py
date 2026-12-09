"""
:mod:`tests.unit.config.test_u_python_boundaries` module.

Unit tests for :mod:`popo.config.python_boundaries`.

Notes
-----
Verify Python-specific qualified import and symbol configuration.
"""

from pathlib import Path

import pytest

from popo.config.python_boundaries import load_python_boundaries_config
from popo.config.source_boundaries import (
    BoundaryConfig,
    BoundaryLayer,
)
from popo.config.source_checks import SourceCheckConfig
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: TESTS


@pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
class TestBoundaryPolicy:
    """
    Keep graph references, imports and paths consumer-owned and bounded.

    Apply common policy contracts independently of language syntax.
    """

    @pytest.mark.parametrize('field', ('allowed-imports', 'forbidden-symbols'))
    def test_python_identifiers_allow_qualified_names(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        field: str,
    ) -> None:
        """
        Preserve qualified Python module and symbol names without imports.

        Parameters
        ----------
        tmp_path : Path
            Policy root without Python sources to inspect or execute.
        write_file : FileWriter
            UTF-8 writer creating the selected consumer policy.
        filename : str
            Selected standalone or embedded policy source.
        field : str
            Import allowlist or explicit forbidden-symbol selection.
        """
        PolicyWriter(write_file, filename)(
            '[[tool.popo.python-boundaries.layers]]\n'
            f'name="core"\ninclude=["*.py"]\n{field}=["project.core"]',
        )
        before = snapshot_files(tmp_path)
        assert load_python_boundaries_config(tmp_path) == BoundaryConfig(
            root=tmp_path.resolve(),
            layers=(
                BoundaryLayer(
                    name='core',
                    inputs=SourceCheckConfig(
                        tmp_path.resolve(),
                        'python-boundaries',
                        ('*.py',),
                        (),
                        {},
                    ),
                    allowed_imports=('project.core',)
                    if field == 'allowed-imports'
                    else None,
                    forbidden_layers=(),
                    forbidden_symbols=('project.core',)
                    if field == 'forbidden-symbols'
                    else (),
                ),
            ),
        )
        assert snapshot_files(tmp_path) == before


# !SECTION
