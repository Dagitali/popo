"""
:mod:`tests.unit.config.test_u_guardrails` module.

Unit tests for :mod:`popo.config.guardrails`.

Notes
-----
Validate explicit invocation identifiers and confined contract inputs.
"""

from collections.abc import Callable
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from popo.config import ConfigurationError, guardrails, selection
from popo.config._common import read_popo
from popo.config.guardrails import GuardrailsConfig, load_guardrails_config
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: TESTS


class TestGuardrailConfiguration:
    """Reject ambiguous or unsafe entry-point settings before inspection."""

    def test_defaults(
        self,
        tmp_path: Path,
        guardrail_consumer: GuardrailsConfig,
    ) -> None:
        """
        Resolve each default path under the consumer root.

        Parameters
        ----------
        tmp_path : Path
            Independent expected root for the isolated consumer fixture.
        guardrail_consumer : GuardrailsConfig
            Isolated consumer paths and guardrail parity expectations.
        """
        root = tmp_path.resolve()
        assert guardrail_consumer == GuardrailsConfig(
            root=root,
            makefile=root / 'Makefile',
            hooks=root / '.pre-commit-config.yaml',
            workflow=root / '.github/workflows/ci.yml',
            target='guardrails',
            hook='popo',
            job='guardrails',
            step='popo',
            profile='guardrails',
        )

    @pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
    @pytest.mark.parametrize(
        'settings,message',
        (
            ('', 'guardrails must be a TOML table'),
            ('[tool.popo]\nguardrails=[]', 'guardrails must be a TOML table'),
            ('[tool.popo.guardrails]\nunknown=true', 'unknown guardrails setting'),
            (
                '[tool.popo.guardrails]\ntarget="make check"',
                'guardrails.target must be a literal identifier',
            ),
            ('[tool.popo.guardrails]\nhook=""', 'hook must be a non-empty string'),
            (
                '[tool.popo.guardrails]\nworkflow="../ci.yml"',
                'guardrails.workflow must stay inside the repository',
            ),
            (
                '[tool.popo.guardrails]\nworkflow="/tmp/ci.yml"',
                'guardrails.workflow must stay inside the repository',
            ),
            ('[tool.popo.guardrails]\nprofile="missing"', 'unknown profile: missing'),
            *(
                pytest.param(
                    f'[tool.popo.guardrails]\n{field}="bad/name"',
                    f'guardrails.{field} must be a literal identifier',
                    id=f'invalid-{field}',
                )
                for field in ('target', 'hook', 'job', 'step', 'profile')
            ),
        ),
    )
    def test_invalid_settings(
        self,
        write_file: FileWriter,
        tmp_path: Path,
        filename: str,
        settings: str,
        message: str,
    ) -> None:
        """
        Fail configuration rather than resolving unsafe paths or commands.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        filename : str
            Standalone or embedded policy source exercised independently.
        settings : str
            Consumer policy text inserted into the scenario.
        message : str
            Expected error message or scenario diagnostic.
        """
        PolicyWriter(write_file, filename)(settings)
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_guardrails_config(tmp_path)
        assert str(raised.value) == message
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
    def test_self_inspecting_profile(
        self,
        write_file: FileWriter,
        tmp_path: Path,
        filename: str,
    ) -> None:
        """
        The delegated profile may inspect its own inert invocation contract.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        filename : str
            Standalone or embedded policy source exercised independently.
        """
        PolicyWriter(write_file, filename)(
            '[tool.popo.profiles.guardrails]\n'
            'checks=["check-guardrail-parity"]\n[tool.popo.guardrails]',
        )
        before = snapshot_files(tmp_path)
        assert load_guardrails_config(tmp_path).profile == 'guardrails'
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
    @pytest.mark.parametrize('exists', (False, True), ids=('dangling', 'existing'))
    @pytest.mark.parametrize(
        'attribute,relative',
        (
            ('makefile', 'Makefile'),
            ('hooks', '.pre-commit-config.yaml'),
            ('workflow', '.github/workflows/ci.yml'),
        ),
    )
    def test_symlink_escape(
        self,
        tmp_path: Path,
        filename: str,
        symlink: Callable[[Path, Path], None],
        attribute: str,
        relative: str,
        exists: bool,
    ) -> None:
        """
        Resolved contract paths must remain within the consumer root.

        Parameters
        ----------
        tmp_path : Path
            Isolated parent of consumer paths and outside targets.
        filename : str
            Standalone or embedded policy source. A UTF-8 writer creates only
            guardrail parity expectations inside the consumer directory.
        symlink : Callable[[Path, Path], None]
            Platform-aware fixture creating a symbolic link or skipping
            support.
        attribute : str
            Attribute whose observation is replaced in this scenario.
        relative : str
            Default contract path beneath the consumer root.
        exists : bool
            Whether the outside target exists or the symlink is dangling.
        """
        root = tmp_path / 'consumer'
        policy = PolicyWriter(FileWriter(root), filename)(
            '[tool.popo.profiles.guardrails]\n'
            'checks=["check-docs"]\n[tool.popo.guardrails]',
        )
        target = tmp_path / 'outside'
        if exists:
            target.write_bytes(b'PRIVATE contract input')
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        symlink(path, target)
        before = snapshot_files(tmp_path)
        with (
            patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened,
            pytest.raises(ConfigurationError) as raised,
        ):
            load_guardrails_config(root)
        assert str(raised.value) == (
            f'guardrails.{attribute} must stay inside the repository'
        )
        assert [args[0].resolve() for args, _ in opened.call_args_list] == [
            policy.resolve(),
        ]
        assert path.is_symlink() and path.resolve() == target.resolve()
        assert snapshot_files(tmp_path) == before


class TestGuardrailConfigurationSnapshot:
    """Validate entry points and their profile from one configuration read."""

    @pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
    def test_profile_uses_the_same_snapshot(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        filename: str,
        write_file: FileWriter,
    ) -> None:
        """
        Do not combine entry points with a subsequently changed profile.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        monkeypatch : pytest.MonkeyPatch
            Pytest fixture restoring patched attributes and environment values.
        filename : str
            Input filename used in the scenario.
        write_file : FileWriter
            Shared UTF-8 writer creating the selected consumer policy.
        """
        PolicyWriter(write_file, filename)(
            '[tool.popo.guardrails]\n'
            '[tool.popo.profiles.guardrails]\nchecks=["check-docs"]',
        )
        original = read_popo(tmp_path)
        original_values = deepcopy(original)
        before = snapshot_files(tmp_path)
        reader = Mock(side_effect=[original, {}])
        monkeypatch.setattr(guardrails, 'read_popo', reader)
        monkeypatch.setattr(selection, 'read_popo', reader)
        assert load_guardrails_config(tmp_path).profile == 'guardrails'
        reader.assert_called_once_with(tmp_path)
        assert original == original_values
        assert snapshot_files(tmp_path) == before


# !SECTION
