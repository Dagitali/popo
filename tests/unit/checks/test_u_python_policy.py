"""
:mod:`tests.unit.checks.test_u_python_policy` module.

Test Python-version consistency and explicit runtime declarations.
"""

from dataclasses import replace
from pathlib import Path

import pytest

from popo.checks.python_policy import validate
from popo.config import PythonPolicyConfig
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestPythonPolicy:
    """
    Validate policy consistency and supported workflow version declarations.

    Notes
    -----
    Start from consistent temporary policy files, then vary one declaration or
    configuration field. Supply explicit checker-runtime versions to keep
    results independent of the interpreter executing the tests.
    """

    @pytest.mark.parametrize(
        'dimension',
        ['python-version', 'python'],
    )
    @pytest.mark.parametrize(
        'version',
        ['3.14', '3.12', 'banana'],
    )
    def test_block_matrix_versions(
        self,
        python_policy: PythonPolicyConfig,
        write_file: FileWriter,
        dimension: str,
        version: str,
    ) -> None:
        """
        Resolve every block-list item, including quoted values with comments.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consistent policy inputs, isolated from the real checkout.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        dimension : str
            Workflow matrix key used to resolve the setup-python version
            expression.
        version : str
            Candidate interpreter or workflow version selected for policy
            validation.
        """
        path = write_file(
            '.github/workflows/ci.yml',
            'jobs:\n  check:\n    strategy:\n      matrix:\n'
            f'        {dimension}:\n'
            '          - "3.13" # minimum\n'
            f"          - '{version}' # candidate\n"
            '    steps:\n'
            f'      - uses: actions/setup-python@{'a' * 40}\n'
            '        with:\n'
            f'          python-version: ${{{{ matrix.{dimension} }}}}\n',
        )
        assert validate(python_policy, running_version='3.13') == (
            []
            if version == '3.14'
            else [f'{path}: unsupported Python version {version!r}']
        )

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
        config = replace(python_policy, **{field: tmp_path / 'missing'})
        before = snapshot_files(tmp_path)
        missing = tmp_path / 'missing'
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

    @pytest.mark.parametrize(
        'declaration',
        [
            '',
            'python-version: ${{ env.MISSING }}',
            'python-version: ${{ matrix.missing }}',
        ],
        ids=['absent', 'unknown-environment', 'unknown-matrix'],
    )
    def test_setup_requires_resolvable_version(
        self,
        python_policy: PythonPolicyConfig,
        write_file: FileWriter,
        declaration: str,
    ) -> None:
        """
        Verify setup-python requires a resolvable explicit version declaration.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consistent policy inputs, isolated from the real checkout.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        declaration : str
            Workflow version declaration or expression selected for resolution.
        """
        path = write_file(
            '.github/workflows/ci.yml',
            f'uses: actions/setup-python@{'a' * 40}\n{declaration}',
        )
        reference = declaration.removeprefix('python-version: ')
        message = (
            f'unsupported Python version {reference!r}'
            if declaration
            else 'setup-python requires an explicit version'
        )
        assert validate(python_policy, running_version='3.13') == [f'{path}: {message}']

    @pytest.mark.parametrize(
        'declaration',
        [
            pytest.param('python-version: "3.13"', id='literal'),
            pytest.param("python-version: '3.14' # supported", id='comment'),
            pytest.param(
                'env:\n  PYTHON_VERSION: "3.13"\n'
                'python-version: ${{ env.PYTHON_VERSION }}',
                id='environment',
            ),
            pytest.param(
                "python-version: ['3.13', '3.14']\n"
                'python-version: ${{ matrix.python-version }}',
                id='matrix',
            ),
        ],
    )
    def test_supported_declarations(
        self,
        python_policy: PythonPolicyConfig,
        write_file: FileWriter,
        declaration: str,
    ) -> None:
        """
        Verify supported literal, environment, and matrix declarations.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consistent policy inputs, isolated from the real checkout.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        declaration : str
            Workflow version declaration or expression selected for resolution.
        """
        write_file(
            '.github/workflows/ci.yml',
            f'uses: actions/setup-python@{'a' * 40}\n{declaration}\n',
        )
        assert validate(python_policy, running_version='3.13') == []

    @pytest.mark.parametrize('version', ['3.12', 'banana'])
    def test_unsupported_workflow_version(
        self,
        python_policy: PythonPolicyConfig,
        write_file: FileWriter,
        version: str,
    ) -> None:
        """
        Verify unsupported workflow version.

        Verify invalid or unsupported workflow versions produce an exact
        diagnostic.

        Parameters
        ----------
        python_policy : PythonPolicyConfig
            Consistent policy inputs, isolated from the real checkout.
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        version : str
            Candidate interpreter or workflow version selected for policy
            validation.
        """
        path = write_file('.github/workflows/ci.yml', f'python-version: "{version}"\n')
        assert validate(python_policy, running_version='3.13') == [
            f'{path}: unsupported Python version {version!r}',
        ]


# !SECTION
