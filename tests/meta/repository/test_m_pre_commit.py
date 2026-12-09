"""
:mod:`tests.meta.repository.test_m_pre_commit` module.

Meta tests for repository hook configuration.

Notes
-----
Protect local hook interpreter selection and filename handling.
"""

import re
import tomllib
from collections.abc import Iterator
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
import yaml
from packaging.requirements import Requirement

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class HookConfiguration:
    """
    Select hooks by repository and identity without changing parsed YAML.

    Attributes
    ----------
    document : dict[str, Any]
        Parsed heterogeneous pre-commit document, treated as read-only.
        Remote and local hooks may intentionally reuse an identity.
    """

    document: dict[str, Any]

    def hook(
        self,
        repository: str,
        hook_id: str,
    ) -> dict[str, Any]:
        """
        Require one matching hook across all stanzas for one repository.

        Parameters
        ----------
        repository : str
            Exact configured origin, including local or a remote URL.
        hook_id : str
            Identity selected only within that origin.

        Returns
        -------
        dict[str, Any]
            Original hook mapping; no derived keys are added to the document.

        Raises
        ------
        AssertionError
            The selected identity is absent or duplicated within its origin.
        KeyError, TypeError
            Repository or hook data does not have the expected structure.
        """
        matches: list[dict[str, Any]] = [
            hook
            for group in self.document['repos']
            if group['repo'] == repository
            for hook in group['hooks']
            if hook['id'] == hook_id
        ]
        assert len(matches) == 1, f'{repository}: expected one {hook_id} hook'
        return matches[0]


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(
    name='hook_config',
    scope='module',
)
def hook_config_fixture(
    repository_root: Path,
) -> Iterator[HookConfiguration]:
    """
    Parse hook configuration once and select hooks within their origins.

    Parameters
    ----------
    repository_root : pathlib.Path
        Checkout containing the pre-commit configuration.

    Yields
    ------
    HookConfiguration
        Repository-scoped local/remote hook selection without a mutable index.
        Shared configuration must remain unchanged across consuming tests.

    Raises
    ------
    OSError, UnicodeError, yaml.YAMLError
        If configuration cannot be read or parsed.
    AssertionError
        A consuming test changes the parsed configuration.
    """
    config = yaml.safe_load(
        (repository_root / '.pre-commit-config.yaml').read_text(encoding='utf-8'),
    )
    original = deepcopy(config)
    yield HookConfiguration(config)
    assert config == original, 'hook tests mutated shared configuration'


@pytest.fixture(name='project_metadata', scope='module')
def project_metadata_fixture(
    repository_root: Path,
) -> Iterator[dict[str, Any]]:
    """
    Parse canonical package and tool metadata once for hook contracts.

    Parameters
    ----------
    repository_root : pathlib.Path
        Checkout containing the canonical pyproject.toml.

    Yields
    ------
    dict[str, typing.Any]
        Parsed TOML metadata, treated as read-only by consuming tests.

    Raises
    ------
    OSError, UnicodeError, tomllib.TOMLDecodeError
        If the metadata cannot be read or parsed.
    AssertionError
        A consuming test changes the parsed metadata.
    """
    with (repository_root / 'pyproject.toml').open('rb') as stream:
        metadata = tomllib.load(stream)
    original = deepcopy(metadata)
    yield metadata
    assert metadata == original, 'hook tests mutated shared package metadata'


# !SECTION


# SECTION: TESTS


class TestLocalHooks:
    """
    Protect hook interpreter, stage, and filename contracts.

    Notes
    -----
    Inspect configuration without installing or executing hooks.
    """

    def test_autopep8_preserves_ruff_slice_spacing(
        self,
        hook_config: HookConfiguration,
        project_metadata: dict[str, Any],
    ) -> None:
        """
        Keep autopep8's slice-spacing fix from undoing Ruff formatting.

        Parameters
        ----------
        hook_config : HookConfiguration
            Parsed pre-commit configuration with scoped hook selection.
        project_metadata : dict[str, Any]
            Shared project metadata, treated as read-only by the scenario.
        """
        hook = hook_config.hook('https://github.com/hhatto/autopep8', 'autopep8')
        ignored = set(project_metadata['tool']['autopep8']['ignore'])
        assert {'E203', 'E226', 'E24', 'W50', 'W690'} <= ignored
        assert not any(arg.startswith('--ignore') for arg in hook['args'])
        assert not any(arg.startswith('--max-line-length') for arg in hook['args'])
        assert (
            project_metadata['tool']['autopep8']['max_line_length']
            == project_metadata['tool']['ruff']['line-length']
        )

    @pytest.mark.parametrize(
        'filename,selected',
        (
            ('tests/unit/test_u_example.py', True),
            ('tests/integration/test_i_example.py', True),
            ('tests/e2e/test_e_example.py', True),
            ('tests/meta/test_m_example.py', True),
            ('tests/test_example.py', True),
            ('Tests/test_example.py', True),
            ('packages/example/tests/test_example.py', True),
            ('packages/example/Tests/test_example.py', True),
            ('tests/support/helpers.py', False),
            ('tests/unit/support/helpers.py', False),
            ('packages/example/tests/support/helpers.py', False),
            ('Tests/fixtures.py', False),
            ('packages/example/tests/fixtures.py', False),
            ('src/example.py', False),
            ('tests/data.json', False),
        ),
    )
    def test_python_test_filename_selection(
        self,
        hook_config: HookConfiguration,
        filename: str,
        selected: bool,
    ) -> None:
        """
        Select Python test trees independently of repository nesting or layers.

        Parameters
        ----------
        hook_config : HookConfiguration
            Parsed pre-commit configuration.
        filename : str
            Repository-relative test, helper or unrelated candidate.
        selected : bool
            Whether the naming hook should inspect the candidate.
        """
        hook = hook_config.hook(
            'https://github.com/pre-commit/pre-commit-hooks',
            'name-tests-test',
        )
        matches = (
            re.search(hook['files'], filename) is not None
            and re.search(hook['exclude'], filename) is None
        )
        assert matches is selected

    @pytest.mark.parametrize(
        'hook_id,entry',
        (
            ('ruff-check', 'python -m ruff check'),
            ('ruff-format', 'python -m ruff format --check'),
        ),
        ids=('lint', 'format'),
    )
    def test_ruff_hooks(
        self,
        hook_config: HookConfiguration,
        project_metadata: dict[str, Any],
        hook_id: str,
        entry: str,
    ) -> None:
        """
        Pin managed Ruff hooks to the development dependency contract.

        Parameters
        ----------
        hook_config : HookConfiguration
            Parsed pre-commit configuration.
        project_metadata : dict[str, typing.Any]
            Canonical package and tool configuration.
        hook_id : str
            Local Ruff hook to inspect.
        entry : str
            Expected interpreter and Ruff invocation.
        """
        ruff_requirements = [
            value
            for value in project_metadata['project']['optional-dependencies']['dev']
            if Requirement(value).name.casefold() == 'ruff'
        ]
        assert len(ruff_requirements) == 1
        hook = hook_config.hook('local', hook_id)
        assert hook['entry'] == entry
        assert hook['language'] == 'python'
        assert hook_config.document['default_language_version']['python'] == 'python3'
        assert hook['additional_dependencies'] == ruff_requirements
        assert hook.get('pass_filenames', True) is True
        assert hook['types_or'] == ['python', 'pyi']

    @pytest.mark.parametrize(
        'hook_id,entry,stage',
        (
            ('make-check-pre-commit', 'make check-pre-commit', 'pre-commit'),
            ('make-check-pre-push', 'make check-pre-push', 'pre-push'),
        ),
        ids=('self-check', 'pre-push'),
    )
    def test_system_hooks(
        self,
        hook_config: HookConfiguration,
        hook_id: str,
        entry: str,
        stage: str,
    ) -> None:
        """
        Require Make-based hooks to validate the entire checkout.

        Parameters
        ----------
        hook_config : HookConfiguration
            Parsed pre-commit configuration.
        hook_id : str
            Local system hook to inspect.
        entry : str
            Expected Make command.
        stage : str
            Expected execution stage.
        """
        hook = hook_config.hook('local', hook_id)
        assert hook['entry'] == entry
        assert hook['language'] == 'system'
        assert hook['pass_filenames'] is False
        assert hook['always_run'] is True
        assert hook.get('stages', hook_config.document['default_stages']) == [stage]
        assert 'pre-push' in hook_config.document['default_install_hook_types']
        if stage == 'pre-commit':
            assert hook['alias'] == 'popo-self-check'


# !SECTION
