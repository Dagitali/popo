"""
:mod:`tests.unit.config.test_u_swift_policy` module.

Unit tests for :mod:`popo.config.swift_policy`.

Notes
-----
Validate explicit Swift policy independently of Python package metadata.
"""

from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.config import ConfigurationError
from popo.config._common import read_popo
from popo.config.selection import load_plan
from popo.config.swift_policy import (
    SwiftPolicyConfig,
    load_swift_policy_config,
    parse_swift_policy,
    parse_version,
)
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: CONSTANTS


SWIFT_POLICY = """[tool.popo.swift-policy]
compiler-versions = ["6.1.2", "6.2.0"]
preferred-version = "6.1.2"
tools-version = "5.9"
workflow-globs = [".github/workflows/ci.yml"]
"""
REQUIRED_SETTINGS_MESSAGE = (
    'Swift policy requires compilers, workflows and a boolean CI preference'
)


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='expected_swift_policy')
def expected_swift_policy_fixture(
    swift_policy_file: Path,
) -> SwiftPolicyConfig:
    """
    Specify the complete expected model without invoking a parser or loader.

    Parameters
    ----------
    swift_policy_file : Path
        Selected standalone or embedded consumer policy file.

    Returns
    -------
    SwiftPolicyConfig
        Independent compiler, preference, path and CI-policy expectations.
    """
    root = swift_policy_file.parent.resolve()
    return SwiftPolicyConfig(
        root=root,
        compiler_versions=('6.1.2', '6.2.0'),
        preferred_version='6.1.2',
        tools_version='5.9',
        manifest=root / 'Package.swift',
        version_file=root / '.swift-version',
        workflow_globs=('.github/workflows/ci.yml',),
        workflow_version_key='swift-version',
        require_preferred_in_ci=True,
    )


@pytest.fixture(name='swift_policy_file', params=('popo.toml', 'pyproject.toml'))
def swift_policy_file_fixture(
    request: pytest.FixtureRequest,
    write_file: FileWriter,
) -> Path:
    """
    Create only Swift policy, without native declarations or Python defaults.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Selected standalone or embedded policy source.
    write_file : FileWriter
        UTF-8 writer rooted in the isolated consumer directory.

    Returns
    -------
    Path
        Policy file with no manifest, version file or workflow beside it.
    """
    return PolicyWriter(write_file, str(request.param))(SWIFT_POLICY)


# !SECTION


# SECTION: TESTS


class TestSwiftPolicyConfiguration:
    """Reject ambiguous versions, unsafe paths and inconsistent preferences."""

    @pytest.mark.parametrize(
        'old,new,message',
        (
            pytest.param(
                '[tool.popo.swift-policy]',
                '[tool.popo.other]',
                'swift-policy must be a TOML table',
                id='missing-table',
            ),
            pytest.param(
                'tools-version = "5.9"',
                'tools-version = "snapshot"',
                'Swift policy requires stable numeric versions',
                id='unstable-tools',
            ),
            pytest.param(
                'compiler-versions = ["6.1.2", "6.2.0"]',
                'compiler-versions = []',
                REQUIRED_SETTINGS_MESSAGE,
                id='empty-compilers',
            ),
            pytest.param(
                'compiler-versions = ["6.1.2", "6.2.0"]',
                'compiler-versions = ["6.1", "6.1.0", "6.1.2"]',
                'Swift compiler versions, preference and tools minimum conflict',
                id='duplicate-compilers',
            ),
            pytest.param(
                'preferred-version = "6.1.2"',
                'preferred-version = "6.3.0"',
                'Swift compiler versions, preference and tools minimum conflict',
                id='unsupported-preference',
            ),
            pytest.param(
                'tools-version = "5.9"',
                'tools-version = "7.0"',
                'Swift compiler versions, preference and tools minimum conflict',
                id='incompatible-tools',
            ),
            pytest.param(
                'workflow-globs = [".github/workflows/ci.yml"]',
                'workflow-globs = []',
                REQUIRED_SETTINGS_MESSAGE,
                id='empty-workflows',
            ),
            pytest.param(
                'workflow-globs = [".github/workflows/ci.yml"]',
                'workflow-globs = ["../ci.yml"]',
                'Swift policy paths must stay inside root',
                id='escaping-workflow',
            ),
            pytest.param(
                'tools-version = "5.9"',
                'tools-version = "5.9"\nmanifest="/Package.swift"',
                'Swift policy paths must stay inside root',
                id='absolute-manifest',
            ),
            pytest.param(
                'tools-version = "5.9"',
                'tools-version = "5.9"\nversion-file="../version"',
                'Swift policy paths must stay inside root',
                id='escaping-version-file',
            ),
            pytest.param(
                'tools-version = "5.9"',
                'tools-version = "5.9"\nrequire-preferred-in-ci=1',
                REQUIRED_SETTINGS_MESSAGE,
                id='nonboolean-preference',
            ),
            pytest.param(
                'tools-version = "5.9"',
                'tools-version = "5.9"\nworkflow-version-key="bad key"',
                'workflow-version-key must be a literal identifier',
                id='invalid-input-key',
            ),
            pytest.param(
                'tools-version = "5.9"',
                'tools-version = "5.9"\nunknown=true',
                'unknown swift-policy setting',
                id='unknown-setting',
            ),
        ),
    )
    def test_invalid_configuration(
        self,
        swift_policy_file: Path,
        old: str,
        new: str,
        message: str,
    ) -> None:
        """
        Reject each mutation for its intended error without changing files.

        Parameters
        ----------
        swift_policy_file : Path
            Isolated standalone or embedded policy without native inputs.
        old : str
            Original value replaced by the scenario.
        new : str
            Replacement value supplied by the scenario.
        message : str
            Complete expected diagnostic for the selected policy violation.
        """
        path = swift_policy_file
        root = path.parent
        text = SWIFT_POLICY
        assert text.count(old) == 1
        PolicyWriter(FileWriter(root), path.name)(text.replace(old, new, 1))
        before = snapshot_files(root)
        with pytest.raises(ConfigurationError) as raised:
            load_swift_policy_config(root)
        assert str(raised.value) == message
        assert snapshot_files(root) == before

    def test_parse_without_reading_inputs(
        self,
        swift_policy_file: Path,
        expected_swift_policy: SwiftPolicyConfig,
    ) -> None:
        """
        Parse preloaded settings without reading configuration or inputs.

        Parameters
        ----------
        swift_policy_file : Path
            Isolated standalone or embedded policy without native inputs.
        expected_swift_policy : SwiftPolicyConfig
            Complete independently specified model, never loaded from disk.
        """
        root = swift_policy_file.parent.resolve()
        settings = read_popo(root)
        original = deepcopy(settings)
        before = snapshot_files(root)
        with patch.object(
            Path,
            'open',
            side_effect=AssertionError('unexpected file read'),
        ) as reader:
            assert parse_swift_policy(root, settings) == expected_swift_policy
        reader.assert_not_called()
        assert settings == original
        assert snapshot_files(root) == before

    def test_policy_sources(
        self,
        swift_policy_file: Path,
        expected_swift_policy: SwiftPolicyConfig,
    ) -> None:
        """
        Verify policy sources.

        Parameters
        ----------
        swift_policy_file : Path
            Standalone or Python-embedded consumer policy selected by pytest.
        expected_swift_policy : SwiftPolicyConfig
            Complete independent model for the selected consumer root.
        """
        root = swift_policy_file.parent.resolve()
        before = snapshot_files(root)
        with patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened:
            config = load_swift_policy_config(root)
        assert config == expected_swift_policy
        assert [args[0].resolve() for args, _ in opened.call_args_list] == [
            swift_policy_file.resolve(),
        ]
        assert parse_swift_policy(root, read_popo(root)) == expected_swift_policy
        assert 'check-swift-policy' in load_plan(root).checks
        assert snapshot_files(root) == before


class TestSwiftVersionSyntax:
    """Normalize stable ASCII versions independently of policy file loading."""

    @pytest.mark.parametrize(
        'version,expected',
        (
            ('6.1', (6, 1, 0)),
            ('6.1.0', (6, 1, 0)),
            (' \t6.1\n', (6, 1, 0)),
            ('0.0', (0, 0, 0)),
            ('12.34.56', (12, 34, 56)),
            *(
                (version, None)
                for version in (
                    '6.1-SNAPSHOT',
                    '6',
                    '06.1',
                    '>=6.0',
                    '6.0.0.1',
                    '',
                    '6.١',
                    '6.1+build',
                    '6.1-rc.1',
                )
            ),
        ),
    )
    def test_version_syntax(
        self,
        version: str,
        expected: tuple[int, int, int] | None,
    ) -> None:
        """
        Normalize stable ASCII versions and reject unsupported syntax.

        Parameters
        ----------
        version : str
            Version value supplied to the parser or policy comparison.
        expected : tuple[int, int, int] | None
            Expected result for the selected parameterized scenario.
        """
        if expected is None:
            message = 'expected stable Swift major.minor[.patch] version'
            with pytest.raises(ValueError) as raised:
                parse_version(version)
            assert str(raised.value) == message
        else:
            assert parse_version(version) == expected


# !SECTION
