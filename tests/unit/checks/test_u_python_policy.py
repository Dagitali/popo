"""
:mod:`tests.unit.checks.test_u_python_policy` module.

Test Python-version consistency and explicit runtime declarations.
"""

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from packaging.version import InvalidVersion

from popo.checks import python_policy as policy_checker
from popo.checks.python_policy import validate
from popo.config import PythonPolicyConfig
from tests.support.files import FileWriter, snapshot_files

# SECTION: CONSTANTS


RUNTIME_CASES = (
    ('3.12', False),
    ('3.13', True),
    ('3.14', True),
    ('3.15', False),
    ('4.0', False),
)


# !SECTION


# SECTION: TESTS


class TestPythonPolicy:
    """Validate local tool settings and checker-runtime policy contracts."""

    @pytest.mark.parametrize(
        ('running_version', 'active_version', 'expected_version', 'supported'),
        [
            *(
                pytest.param(
                    version,
                    (4, 0) if supported else (3, 13),
                    version,
                    supported,
                    id=f'explicit-{version}',
                )
                for version, supported in RUNTIME_CASES
            ),
            *(
                pytest.param(
                    override,
                    tuple(map(int, version.split('.'))),
                    version,
                    supported,
                    id=f'{label}-{version}',
                )
                for override, label in ((None, 'none'), ('', 'empty'))
                for version, supported in RUNTIME_CASES
            ),
        ],
    )
    def test_checker_runtime_policy(
        self,
        python_policy: PythonPolicyConfig,
        running_version: str | None,
        active_version: tuple[int, int],
        expected_version: str,
        supported: bool,
    ) -> None:
        """
        Resolve explicit and fallback runtimes independently of the host.

        Accept supported runtimes and report exact out-of-policy diagnostics.
        Absent and empty overrides select the simulated checker interpreter.
        Explicit overrides must win even when the simulated interpreter has
        the opposite policy membership. Preserve every consumer input byte.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consistent consumer policy and local declaration inputs.
        running_version : str or None
            Explicit runtime override, or an absent/empty fallback selector.
        active_version : tuple[int, int]
            Simulated interpreter major and minor version.
        expected_version : str
            Independent runtime selected for the diagnostic, if unsupported.
        supported : bool
            Whether the selected runtime satisfies the consumer policy.
        """
        major, minor = active_version
        system = SimpleNamespace(version_info=SimpleNamespace(major=major, minor=minor))
        before = snapshot_files(python_policy.metadata.parent)
        with patch.object(policy_checker, 'sys', system):
            assert validate(python_policy, running_version=running_version) == (
                []
                if supported
                else [
                    f'checker runtime: Python {python_policy.requires_python} '
                    f'is required; received {expected_version}',
                ]
            )
        assert snapshot_files(python_policy.metadata.parent) == before

    @pytest.mark.parametrize(
        ('path', 'content', 'messages'),
        [
            pytest.param('pyproject.toml', '[', None, id='invalid-toml'),
            pytest.param(
                'pyproject.toml',
                'project = []\ntool = []',
                (
                    "project.requires-python must equal '>=3.13,<3.15'",
                    "tool.mypy.python_version must equal '3.13'",
                    "Ruff target-version must equal 'py313'",
                ),
                id='invalid-project-and-tool-tables',
            ),
            pytest.param(
                '.python-version',
                '3.12',
                ("expected '3.13'",),
                id='wrong-python-version',
            ),
        ],
    )
    def test_inconsistent_files(
        self,
        python_policy: PythonPolicyConfig,
        write_file: FileWriter,
        path: str,
        content: str,
        messages: tuple[str, ...] | None,
    ) -> None:
        """
        Report ordered inconsistencies from changed policy input files.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consistent policy inputs, isolated from the real checkout.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        path : str
            Repository-relative path whose contents are prepared for the
            scenario.
        content : str
            Replacement contents introducing a policy inconsistency or
            malformed configuration.
        messages : tuple[str, ...] or None
            Complete ordered policy diagnostics, or None for a native TOML
            parse failure whose exception wording varies across interpreters.
        """
        source = write_file(path, content)
        before = snapshot_files(python_policy.metadata.parent)
        failures = validate(python_policy, running_version='3.13')
        if messages is None:
            assert len(failures) == 1
            assert failures[0].startswith(f'{source}: invalid TOML: ')
        else:
            assert failures == [f'{source}: {message}' for message in messages]
        assert snapshot_files(python_policy.metadata.parent) == before

    def test_invalid_runtime_propagates_before_input_reads(
        self,
        python_policy: PythonPolicyConfig,
    ) -> None:
        """
        Propagate malformed runtime versions before inspecting consumer files.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Valid policy isolating the caller-supplied runtime failure.
        """
        before = snapshot_files(python_policy.metadata.parent)
        with (
            patch.object(Path, 'read_text', autospec=True) as read,
            patch.object(policy_checker, 'automation_paths', autospec=True) as discover,
            pytest.raises(InvalidVersion),
        ):
            validate(python_policy, running_version='not-a-version')
        read.assert_not_called()
        discover.assert_not_called()
        assert snapshot_files(python_policy.metadata.parent) == before

    def test_invalid_specifier(
        self,
        python_policy: PythonPolicyConfig,
    ) -> None:
        """
        Report an invalid configured Python requirement as a diagnostic.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consistent policy inputs, isolated from the real checkout.
        """
        before = snapshot_files(python_policy.metadata.parent)
        failures = validate(
            replace(python_policy, requires_python='invalid'),
            running_version='3.13',
        )
        assert len(failures) == 1
        assert failures[0].startswith("invalid requires-python policy 'invalid': ")
        assert snapshot_files(python_policy.metadata.parent) == before

    @pytest.mark.parametrize(
        'field',
        ['metadata', 'ruff_config', 'python_version_file', 'workflow_directory'],
    )
    def test_missing_inputs(
        self,
        python_policy: PythonPolicyConfig,
        tmp_path: Path,
        field: str,
    ) -> None:
        """
        Verify each missing Python-policy input is reported.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consistent policy inputs, isolated from the real checkout.
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        field : str
            Configuration path field replaced with a missing input.
        """
        missing = tmp_path / 'missing'
        match field:
            case 'metadata':
                config = replace(python_policy, metadata=missing)
            case 'ruff_config':
                config = replace(python_policy, ruff_config=missing)
            case 'python_version_file':
                config = replace(python_policy, python_version_file=missing)
            case 'workflow_directory':
                config = replace(python_policy, workflow_directory=missing)
            case _:
                pytest.fail(f'Unknown Python-policy input field: {field}')
        before = snapshot_files(tmp_path)
        expected = [
            f'workflow directory does not exist: {missing}'
            if field == 'workflow_directory'
            else f'Python-policy file does not exist: {missing}',
        ]
        if field == 'metadata':
            # Replacing metadata makes the retained Ruff path a separate config.
            expected.append(
                f'{python_policy.ruff_config}: Ruff target-version must equal '
                f'{python_policy.ruff_target_version!r}',
            )
        assert validate(config, running_version='3.13') == expected
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        ('target', 'valid'),
        [('py313', True), ('py312', False)],
    )
    def test_separate_ruff_configuration(
        self,
        python_policy: PythonPolicyConfig,
        write_file: FileWriter,
        target: str,
        valid: bool,
    ) -> None:
        """
        Verify top-level settings in a separate Ruff file match the policy
        target.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consistent policy inputs, isolated from the real checkout.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        target : str
            Ruff target-version text written to the separate configuration
            file.
        valid : bool
            Whether the candidate Ruff target should satisfy the configured
            policy.
        """
        path = write_file('ruff.toml', f'target-version = "{target}"')
        before = snapshot_files(python_policy.metadata.parent)
        assert validate(
            replace(python_policy, ruff_config=path),
            running_version='3.13',
        ) == ([] if valid else [f"{path}: Ruff target-version must equal 'py313'"])
        assert snapshot_files(python_policy.metadata.parent) == before


# !SECTION
