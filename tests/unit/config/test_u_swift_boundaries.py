"""
:mod:`tests.unit.config.test_u_swift_boundaries` module.

Unit tests for :mod:`popo.config.swift_boundaries`.

Notes
-----
Verify Swift-specific import and symbol configuration restrictions.
"""

from pathlib import Path

import pytest

from popo.config._common import ConfigurationError
from popo.config.swift_boundaries import load_swift_boundaries_config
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
    def test_swift_identifiers_reject_qualified_names(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        field: str,
    ) -> None:
        """
        Reject dotted Swift identifiers through the native loader.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Shared UTF-8 writer creating the isolated consumer policy.
        filename : str
            Selected standalone or embedded policy source.
        field : str
            Import allowlist or explicit forbidden-symbol selection.

        Notes
        -----
        Reject dotted Swift modules through the native configuration loader.
        Apply the same identifier contract to explicit symbol restrictions.
        """
        PolicyWriter(write_file, filename)(
            '[[tool.popo.swift-boundaries.layers]]\nname="core"\ninclude=["*.swift"]\n'
            f'{field}=["bad.module"]',
        )
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_swift_boundaries_config(tmp_path)
        assert str(raised.value) == 'Boundary imports and symbols must be identifiers'
        assert snapshot_files(tmp_path) == before


# !SECTION
