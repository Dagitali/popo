"""
:mod:`tests.unit.config.test_u_hosted` module.

Unit tests for :mod:`popo.config.hosted`.

Notes
-----
Reject malformed hosted configuration and ambiguous approval scopes.
"""

from pathlib import Path

import pytest

from popo.config import ConfigurationError
from popo.config.hosted import load_hosted_config
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: CONSTANTS


REPOSITORY_TOML = '[[tool.popo.hosted.repositories]]\nname="owner/repo"\n'


# !SECTION


# SECTION: TESTS


@pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
class TestHostedConfiguration:
    """Reject malformed hosted configuration and ambiguous approval scopes."""

    @pytest.mark.parametrize(
        'section,message',
        (
            ('repositories', 'duplicate repository policy'),
            ('exceptions', 'duplicate exception scope'),
        ),
    )
    def test_duplicate_scopes(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        hosted_exception_config: str,
        section: str,
        message: str,
    ) -> None:
        """
        Reject duplicate repository inventory and exception scopes.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        filename : str
            Standalone or embedded consumer policy filename.
        hosted_exception_config : str
            Valid hosted policy and explicit approval TOML.
        section : str
            Repository inventory or exception scope being duplicated.
        message : str
            Expected error message or scenario diagnostic.
        """
        marker = '[[tool.popo.hosted.exceptions]]'
        assert hosted_exception_config.count(marker) == 1
        extras = {
            'repositories': (
                '\n[[tool.popo.hosted.repositories]]\n'
                'name="example/library"\nlabels=["bug"]'
            ),
            'exceptions': '\n' + marker + hosted_exception_config.split(marker, 1)[1],
        }
        PolicyWriter(write_file, filename)(hosted_exception_config + extras[section])
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_hosted_config(tmp_path)
        assert str(raised.value) == message
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'config,message',
        (
            ('', 'tool.popo.hosted must be a TOML table'),
            (REPOSITORY_TOML, 'each repository needs at least one expectation'),
            (
                '[tool.popo.hosted]\nrepositories=[]',
                'hosted.repositories must be a nonempty array',
            ),
            ('[tool.popo.hosted]\nunknown=true', 'unknown hosted configuration key'),
            (REPOSITORY_TOML + 'unknown=true', 'unknown hosted repository key'),
            (REPOSITORY_TOML + 'branches={""=[]}', 'branch names cannot be empty'),
            (
                '[tool.popo.hosted]\nexceptions="bad"\n'
                'repositories=[{name="owner/repo", labels=["bug"]}]',
                'hosted.exceptions must be an array',
            ),
            (
                REPOSITORY_TOML + 'labels=[1]',
                'labels must be an array of nonempty strings',
            ),
            (
                '[[tool.popo.hosted.repositories]]\nname="bad"',
                'repository name must be owner/repository',
            ),
            (REPOSITORY_TOML + 'labels=["bug","bug"]', 'labels contains duplicates'),
            (REPOSITORY_TOML + 'codeowners="yes"', 'codeowners must be boolean'),
            (
                REPOSITORY_TOML + 'settings={unknown=true}',
                'settings must contain supported boolean expectations',
            ),
            (
                REPOSITORY_TOML + 'settings={secret-scanning=1}',
                'settings must contain supported boolean expectations',
            ),
        ),
    )
    def test_invalid_config(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        config: str,
        message: str,
    ) -> None:
        """
        Reject absent, malformed, or unsupported hosted expectations.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        filename : str
            Standalone or embedded consumer policy filename.
        config : str
            Consumer configuration text supplied by the scenario.
        message : str
            Expected error message or scenario diagnostic.
        """
        PolicyWriter(write_file, filename)(config)
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_hosted_config(tmp_path)
        assert str(raised.value) == message
        assert snapshot_files(tmp_path) == before


# !SECTION
