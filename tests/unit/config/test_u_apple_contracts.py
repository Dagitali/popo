"""
:mod:`tests.unit.config.test_u_apple_contracts` module.

Unit tests for :mod:`popo.config.apple_contracts`.

Notes
-----
Verify opt-in project and resource policy independently of native inputs.
"""

from pathlib import Path
from typing import Literal

import pytest

from popo.config import ConfigurationError
from popo.config.apple_contracts import AppleContractConfig, load_contract_config
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: CONSTANTS


PROJECT_POLICY = """[tool.popo.apple-project]
project = "Example.xcodeproj/project.pbxproj"
[tool.popo.apple-project.targets]
Example = ["Sources"]
[[tool.popo.apple-project.settings-rules]]
target = "Example"
condition = {setting = "FLAGS", token = "CLOUD_MODE"}
enabled = {StorageMode = "cloud"}
disabled = {StorageMode = "local"}
"""
RESOURCE_POLICY = """[[tool.popo.apple-resources.layered-icons]]
path = "Assets/Brand.icon"
minimum-layers = 2
view-box = "0 0 1 1"
forbidden-elements = ["image", "script"]
"""
POLICIES = {'apple-project': PROJECT_POLICY, 'apple-resources': RESOURCE_POLICY}


# !SECTION


# SECTION: TESTS


@pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
class TestAppleContractConfiguration:
    """Load each contract domain without constructing projects or assets."""

    @pytest.mark.parametrize(
        'domain,old,new,message',
        (
            (
                'apple-project',
                'project = "Example.xcodeproj/project.pbxproj"',
                'project = "../secret"',
                'apple-project: invalid or unsupported contract settings',
            ),
            (
                'apple-project',
                'project = "Example.xcodeproj/project.pbxproj"',
                'project = "C:/secret"',
                'apple-project: invalid or unsupported contract settings',
            ),
            (
                'apple-project',
                '[tool.popo.apple-project]',
                '[tool.popo.apple-project]\nunknown = true',
                'apple-project: invalid or unsupported contract settings',
            ),
            (
                'apple-project',
                'Example = ["Sources"]',
                'Example = []',
                'apple-project: invalid or unsupported contract settings',
            ),
            (
                'apple-project',
                'target = "Example"',
                'target = "Missing"',
                'apple-project: rule refers to an unselected target',
            ),
            (
                'apple-resources',
                'view-box = "0 0 1 1"',
                'view-box = false',
                'apple-resources: invalid or unsupported contract settings',
            ),
        ),
    )
    def test_configuration_is_strict(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        domain: Literal['apple-project', 'apple-resources'],
        old: str,
        new: str,
        message: str,
    ) -> None:
        """
        Reject malformed paths, unknown fields, and unselected targets.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer with only the selected opt-in contract table.
        write_file : FileWriter
            UTF-8 writer creating the selected policy file.
        filename : str
            Standalone or embedded policy source.
        domain : {'apple-project', 'apple-resources'}
            Explicit contract domain, independent of the mutated field text.
        old, new : str
            Exact policy fragment and invalid replacement.
        message : str
            Exact owned configuration diagnostic.
        """
        policy = POLICIES[domain]
        assert policy.count(old) == 1
        PolicyWriter(write_file, filename)(policy.replace(old, new))
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_contract_config(tmp_path, domain)
        assert str(raised.value) == message
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('domain', ('apple-project', 'apple-resources'))
    def test_missing_domain_requires_explicit_opt_in(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        domain: Literal['apple-project', 'apple-resources'],
    ) -> None:
        """
        Reject absent domain tables instead of inferring a native policy.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer with an empty Popo policy and no native inputs.
        write_file : FileWriter
            UTF-8 writer creating the selected policy file.
        filename : str
            Standalone or embedded policy source.
        domain : {'apple-project', 'apple-resources'}
            Explicit contract domain whose configuration is absent.
        """
        PolicyWriter(write_file, filename)('[tool.popo]\n')
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_contract_config(tmp_path, domain)
        assert str(raised.value) == f'{domain} must be a TOML table'
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'domain,expected',
        (
            (
                'apple-project',
                {
                    'project': 'Example.xcodeproj/project.pbxproj',
                    'targets': {'Example': ['Sources']},
                    'settings-rules': [
                        {
                            'target': 'Example',
                            'condition': {'setting': 'FLAGS', 'token': 'CLOUD_MODE'},
                            'enabled': {'StorageMode': 'cloud'},
                            'disabled': {'StorageMode': 'local'},
                        },
                    ],
                },
            ),
            (
                'apple-resources',
                {
                    'layered-icons': [
                        {
                            'path': 'Assets/Brand.icon',
                            'minimum-layers': 2,
                            'view-box': '0 0 1 1',
                            'forbidden-elements': ['image', 'script'],
                        },
                    ],
                },
            ),
        ),
    )
    def test_complete_contract_without_native_inputs(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        domain: Literal['apple-project', 'apple-resources'],
        expected: dict[str, object],
    ) -> None:
        """
        Preserve complete rules while deferring project and asset reads.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Consumer containing only configuration, without native inputs.
        write_file : FileWriter
            UTF-8 writer creating the selected policy file.
        filename : str
            Standalone or embedded policy source.
        domain : {'apple-project', 'apple-resources'}
            Explicit contract domain whose rules are loaded.
        expected : dict[str, object]
            Complete independent rule model with no inferred consumer values.
        """
        PolicyWriter(write_file, filename)(POLICIES[domain])
        before = snapshot_files(tmp_path)
        assert load_contract_config(tmp_path, domain) == AppleContractConfig(
            root=tmp_path.resolve(),
            rules=expected,
        )
        assert snapshot_files(tmp_path) == before


# !SECTION
