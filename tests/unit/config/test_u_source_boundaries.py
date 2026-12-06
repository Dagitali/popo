"""
:mod:`tests.unit.config.test_u_source_boundaries` module.

Reject malformed Python/Swift architecture configuration before inspection.
"""

from pathlib import Path

import pytest

from popo.config._common import ConfigurationError
from popo.config.source_boundaries import (
    load_boundaries_config,
)
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: TESTS


@pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
class TestBoundaryPolicy:
    """
    Keep graph references, imports and paths consumer-owned and bounded.

    Apply common policy contracts independently of language syntax.
    """

    @pytest.mark.parametrize('language', ('python', 'swift'))
    @pytest.mark.parametrize(
        'settings,message',
        (
            ('', 'DOMAIN.layers must be a nonempty array'),
            ('layers=[]', 'DOMAIN.layers must be a nonempty array'),
            ('unknown=true', 'unknown DOMAIN setting'),
            (
                '[[DOMAIN.layers]]\nname="core"\ninclude=["source"]\n'
                'allowed-import=["UnexpectedTypo"]',
                'unknown boundary layer setting',
            ),
            (
                '[[DOMAIN.layers]]\nname="bad name"\ninclude=["*.SOURCE"]',
                'Boundary layer name must be a literal identifier',
            ),
            (
                '[[DOMAIN.layers]]\nname="core"\ninclude=["../*.SOURCE"]',
                'layer.include must stay inside the selected root',
            ),
            (
                '[[DOMAIN.layers]]\nname="core"\ninclude=["*.SOURCE"]\n'
                'forbidden-layers=["unknown"]',
                'forbidden-layers requires other known layer names',
            ),
            (
                '[[DOMAIN.layers]]\nname="core"\ninclude=["*.SOURCE"]\n'
                'forbidden-layers=["core"]',
                'forbidden-layers requires other known layer names',
            ),
            (
                '[[DOMAIN.layers]]\nname="core"\ninclude=["*.SOURCE"]\n'
                '[[DOMAIN.layers]]\nname="core"\ninclude=["*.SOURCE"]',
                'duplicate Boundary layer name',
            ),
        ),
    )
    def test_invalid_policy(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        language: str,
        settings: str,
        message: str,
    ) -> None:
        """
        Reject invalid names, unknown/self references and escaping globs.

        Misspelled layer rules must fail instead of silently weakening policy.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Pytest-managed directory containing only disposable consumer
            inputs.
        write_file : FileWriter
            Shared UTF-8 writer creating the isolated consumer policy.
        filename : str
            Selected standalone or embedded policy source.
        language : str
            Python or Swift policy namespace, independent of source syntax.
        settings : str
            TOML settings deliberately violating loader contracts.
        message : str
            Expected diagnostic identifying the violated policy contract.
        """
        domain = f'{language}-boundaries'
        suffix = 'py' if language == 'python' else 'swift'
        settings = settings.replace('DOMAIN', f'tool.popo.{domain}').replace(
            'SOURCE',
            suffix,
        )
        PolicyWriter(write_file, filename, table=domain)(settings)
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_boundaries_config(tmp_path, domain)
        assert str(raised.value) == message.replace('DOMAIN', domain)
        assert snapshot_files(tmp_path) == before


# !SECTION
