"""
:mod:`tests.unit.test_u_repository_tools` module.

Unit tests for :mod:`popo.repository_tools`.

Notes
-----
Public policy dispatch rejects absent or ambiguous consumer declarations.
"""

import argparse
from collections.abc import Callable
from pathlib import Path

import pytest

from popo import repository_tools as tools
from popo.config import ConfigurationError

# SECTION: TESTS


class TestRepositoryTools:
    """Keep source identities in consumer policy and reject mutable pins."""

    @pytest.mark.parametrize(
        'command',
        [tools.check_manifest, tools.check_sources, tools.check_dbt],
    )
    def test_explicit_policy_required(
        self,
        tmp_path: Path,
        command: Callable[[argparse.Namespace], tuple[list[str], str]],
    ) -> None:
        """
        Reject missing repository-tool policy through each native adapter.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated directory supplied by pytest for this scenario.
        command : Callable[[argparse.Namespace], tuple[list[str], str]]
            Native adapter selected to test the explicit-policy
            requirement.
        """
        (tmp_path / 'pyproject.toml').write_text('')
        (tmp_path / 'uv.lock').write_text('')
        with pytest.raises((ConfigurationError, KeyError)):
            command(argparse.Namespace(root=tmp_path))

    def test_git_source_policy(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Resolve only the independently approved, immutable Git declaration.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated directory supplied by pytest for this scenario.
        """
        project = tmp_path / 'pyproject.toml'
        project.write_text(
            '[dependency-groups]\ndev=["tool @ git+https://example.com/x.git@'
            + 'a' * 40
            + '"]\n[tool.popo.repository-tools.git-sources]\ntool="https://example.com/x.git"\n',
        )
        assert tools.git_pins(tmp_path) == {
            'tool': ('https://example.com/x.git', 'a' * 40),
        }
        project.write_text(project.read_text().replace('a' * 40, 'main'))
        with pytest.raises(ConfigurationError, match='immutable'):
            tools.git_pins(tmp_path)


# !SECTION
