"""
:mod:`tests.unit.config.test_u_source_boundaries` module.

Unit tests for :mod:`popo.config.source_boundaries`.

Notes
-----
Reject malformed Python/Swift architecture configuration before inspection.
"""

from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.config import ConfigurationError
from popo.config.python_boundaries import load_python_boundaries_config
from popo.config.source_boundaries import (
    BoundaryConfig,
    BoundaryLayer,
    load_boundaries_config,
)
from popo.config.source_checks import SourceCheckConfig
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

    @pytest.mark.parametrize(
        'domain,suffix,loader',
        (
            ('python-boundaries', 'py', load_python_boundaries_config),
            ('swift-boundaries', 'swift', load_swift_boundaries_config),
        ),
        ids=('python', 'swift'),
    )
    @pytest.mark.parametrize('field', ('allowed-imports', 'forbidden-symbols'))
    @pytest.mark.parametrize('identifier', ('Module', '_module2'))
    def test_unqualified_identifiers_preserve_complete_layers(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        domain: str,
        suffix: str,
        loader: Callable[[Path], BoundaryConfig],
        field: str,
        identifier: str,
    ) -> None:
        """
        Share unqualified-name acceptance while deferring source inspection.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer root without language source files.
        write_file : FileWriter
            UTF-8 writer creating only the selected consumer policy.
        filename : str
            Standalone or embedded policy source.
        domain : str
            Independently specified Python or Swift policy namespace.
        suffix : str
            Language-specific source suffix retained in the input selection.
        loader : collections.abc.Callable[[pathlib.Path], BoundaryConfig]
            Native language loader exercising the shared boundary contract.
        field : str
            Import allowlist or forbidden-symbol field receiving the name.
        identifier : str
            Common valid name, including leading underscore and later digits.

        Notes
        -----
        Omitted import allowlists remain None, while omitted symbol and layer
        restrictions remain empty tuples. Compare complete models, open only
        the selected policy once, and preserve all fixture bytes. Qualified
        name acceptance remains a separate language-specific contract.
        """
        policy = PolicyWriter(write_file, filename)(
            f'[[tool.popo.{domain}.layers]]\n'
            f'name="core"\ninclude=["*.{suffix}"]\n{field}=["{identifier}"]',
        )
        before = snapshot_files(tmp_path)
        with patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened:
            config = loader(tmp_path)
        assert config == BoundaryConfig(
            root=tmp_path.resolve(),
            layers=(
                BoundaryLayer(
                    name='core',
                    inputs=SourceCheckConfig(
                        tmp_path.resolve(),
                        domain,
                        (f'*.{suffix}',),
                        (),
                        {},
                    ),
                    allowed_imports=(identifier,)
                    if field == 'allowed-imports'
                    else None,
                    forbidden_layers=(),
                    forbidden_symbols=(identifier,)
                    if field == 'forbidden-symbols'
                    else (),
                ),
            ),
        )
        assert [args[0].resolve() for args, _ in opened.call_args_list] == [
            policy.resolve(),
        ]
        assert snapshot_files(tmp_path) == before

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
