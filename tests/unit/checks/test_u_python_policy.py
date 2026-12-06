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

# SECTION: TESTS


class TestPythonPolicy:
    """Validate local tool settings and checker-runtime policy contracts."""

    @pytest.mark.parametrize(
        'version,supported',
        [
            ('3.12', False),
            ('3.13', True),
            ('3.14', True),
            ('3.15', False),
            ('4.0', False),
        ],
    )
    def test_checker_runtime_policy(
        self,
        python_policy: PythonPolicyConfig,
        version: str,
        supported: bool,
    ) -> None:
        """
        Accept supported runtimes and report exact out-of-policy diagnostics.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consistent policy inputs, isolated from the real checkout.
        version : str
            Explicit runtime at, within or outside the configured bounds.
        supported : bool
            Whether this runtime belongs to the declared supported range.
        """
        before = snapshot_files(python_policy.metadata.parent)
        assert validate(python_policy, running_version=version) == (
            []
            if supported
            else [
                f'checker runtime: Python {python_policy.requires_python} is required; '
                f'received {version}',
            ]
        )
        assert snapshot_files(python_policy.metadata.parent) == before

    @pytest.mark.parametrize(
        'running_version',
        (None, ''),
        ids=('none', 'empty'),
    )
    @pytest.mark.parametrize(
        'active_version,supported',
        [((3, 12), False), ((3, 13), True), ((3, 14), True)],
    )
    def test_default_runtime_uses_checker_interpreter(
        self,
        python_policy: PythonPolicyConfig,
        running_version: str | None,
        active_version: tuple[int, int],
        supported: bool,
    ) -> None:
        """
        Resolve absent and empty runtime overrides without using the host.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consistent consumer policy and local declaration inputs.
        running_version : str or None
            Absent or empty override selecting the checker interpreter.
        active_version : tuple[int, int]
            Simulated interpreter major and minor version.
        supported : bool
            Whether the simulated interpreter satisfies the consumer policy.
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
                    f'is required; received {major}.{minor}',
                ]
            )
        assert snapshot_files(python_policy.metadata.parent) == before

    @pytest.mark.parametrize(
        ('path', 'content', 'messages'),
        [
            pytest.param(path, content, messages, id=f'{path}-{content}-{label}')
            for path, content, label, messages in (
                ('pyproject.toml', '[', 'invalid TOML', None),
                (
                    'pyproject.toml',
                    'project = []\ntool = []',
                    'project.requires-python',
                    (
                        "project.requires-python must equal '>=3.13,<3.15'",
                        "tool.mypy.python_version must equal '3.13'",
                        "Ruff target-version must equal 'py313'",
                    ),
                ),
                ('.python-version', '3.12', "expected '3.13'", ("expected '3.13'",)),
            )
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
        Verify inconsistent files.

        Verify changed policy inputs produce the expected inconsistency
        diagnostic.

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
        Verify invalid specifier.

        Verify an invalid configured Python requirement becomes a policy
        diagnostic.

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
        config = replace(
            python_policy,
            metadata=missing if field == 'metadata' else python_policy.metadata,
            ruff_config=missing
            if field == 'ruff_config'
            else python_policy.ruff_config,
            python_version_file=(
                missing
                if field == 'python_version_file'
                else python_policy.python_version_file
            ),
            workflow_directory=(
                missing
                if field == 'workflow_directory'
                else python_policy.workflow_directory
            ),
        )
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
        Verify separate ruff configuration.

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
