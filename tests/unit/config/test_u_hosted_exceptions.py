"""
:mod:`tests.unit.config.test_u_hosted_exceptions` module.

Reject malformed hosted configuration and ambiguous approval scopes.
"""

from datetime import date
from pathlib import Path

import pytest

from popo.config import ConfigurationError
from popo.config.hosted import (
    ExceptionPolicy,
    HostedConfig,
    RepositoryPolicy,
    load_hosted_config,
)
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: TESTS


@pytest.mark.parametrize('filename', ('popo.toml', 'pyproject.toml'))
class TestHostedExceptionConfiguration:
    """Validate approval fields and exact repository/check scopes."""

    @pytest.mark.parametrize(
        'repository',
        ['owner/first', 'owner/second', 'OWNER/first'],
    )
    @pytest.mark.parametrize('check', ['label:bug', 'label:docs'])
    def test_exception_scope_uses_own_repository(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        repository: str,
        check: str,
    ) -> None:
        """
        Keep exception checks scoped to the exact configured repository.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        filename : str
            Standalone or embedded consumer policy filename.
        repository : str
            Repository identity used in hosted policy or evidence.
        check : str
            Check identity used in policy selection or hosted evidence.
        """
        PolicyWriter(write_file, filename)(
            '[[tool.popo.hosted.repositories]]\nname="owner/first"\nlabels=["bug"]\n'
            '[[tool.popo.hosted.repositories]]\nname="owner/second"\nlabels=["docs"]\n'
            '[[tool.popo.hosted.exceptions]]\n'
            f'repository="{repository}"\ncheck="{check}"\n'
            'owner="team"\nreason="reviewed"\napproved-by="reviewer"\n'
            'approval="https://example.com/review"\nexpires="2026-10-31"',
        )
        before = snapshot_files(tmp_path)
        expected = {'owner/first': 'label:bug', 'owner/second': 'label:docs'}
        if expected.get(repository) == check:
            assert load_hosted_config(tmp_path) == HostedConfig(
                repositories=(
                    RepositoryPolicy('owner/first', {}, ('bug',), False, {}),
                    RepositoryPolicy('owner/second', {}, ('docs',), False, {}),
                ),
                exceptions=(
                    ExceptionPolicy(
                        repository=repository,
                        check=check,
                        owner='team',
                        reason='reviewed',
                        approved_by='reviewer',
                        approval='https://example.com/review',
                        expires=date(2026, 10, 31),
                    ),
                ),
            )
        else:
            with pytest.raises(ConfigurationError) as raised:
                load_hosted_config(tmp_path)
            assert str(raised.value) == (
                'exception must target a configured repository/check'
            )
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        ('original', 'replacement', 'message'),
        [
            (
                'owner = "owner"',
                'owner = ""',
                'exceptions require all documented string fields',
            ),
            (
                'reason = "Migration"',
                '',
                'exceptions require all documented string fields',
            ),
            (
                'approved-by = "reviewer"',
                'approved-by = false',
                'exceptions require all documented string fields',
            ),
            (
                'check = "label:bug"',
                'check = "label:other"',
                'exception must target a configured repository/check',
            ),
            (
                'repository = "example/library"',
                'repository = "other/repository"',
                'exception must target a configured repository/check',
            ),
            (
                'expires = "2026-10-31"',
                'expires = "20261031"',
                'exception expires must be an ISO date',
            ),
            (
                'expires = "2026-10-31"',
                'expires = "2026-02-31"',
                'exception expires must be an ISO date',
            ),
            (
                'expires = "2026-10-31"',
                'expires = 2026-10-31',
                'exceptions require all documented string fields',
            ),
            (
                'https://example.com/review',
                'http://example.com/review',
                'exception approval must be an HTTPS evidence URL',
            ),
            (
                'https://example.com/review',
                'https://',
                'exception approval must be an HTTPS evidence URL',
            ),
            (
                'https://example.com/review',
                'https://[broken',
                'invalid exception approval URL',
            ),
            (
                'https://example.com/review',
                'https://example.com:abc/review',
                'invalid exception approval URL',
            ),
            (
                'https://example.com/review',
                'https://example.com:-1/review',
                'invalid exception approval URL',
            ),
            (
                'https://example.com/review',
                'https://example.com:65536/review',
                'invalid exception approval URL',
            ),
            (
                'https://example.com/review',
                'https://user:secret@example.com/review',
                'exception approval must be an HTTPS evidence URL',
            ),
        ],
    )
    def test_invalid_exception(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        hosted_exception_config: str,
        original: str,
        replacement: str,
        message: str,
    ) -> None:
        """
        Reject incomplete approvals, unsafe URLs, and invalid expiry dates.

        Each mutation changes exactly one field and leaves policy bytes intact.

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
        original : str
            Original source or policy text retained for comparison.
        replacement : str
            Replacement text inserted into the scenario input.
        message : str
            Expected error message or scenario diagnostic.
        """
        assert hosted_exception_config.count(original) == 1
        PolicyWriter(write_file, filename)(
            hosted_exception_config.replace(original, replacement, 1),
        )
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_hosted_config(tmp_path)
        assert str(raised.value) == message
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'approval',
        (
            pytest.param('https://example.com/review', id='https'),
            pytest.param('https://example.com:443/review', id='explicit-port'),
            pytest.param('https://[::1]:8443/review', id='ipv6'),
            pytest.param(
                'https://example.com/tool.popo.review?x=tool.popo.keep',
                id='literal-namespace',
            ),
        ),
    )
    def test_valid_exception(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        filename: str,
        hosted_exception_config: str,
        approval: str,
    ) -> None:
        """
        Retain approved exception fields and literal HTTPS evidence URLs.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated consumer root containing the approval policy.
        write_file : FileWriter
            UTF-8 writer creating the consumer policy.
        filename : str
            Standalone or embedded consumer policy filename.
        hosted_exception_config : str
            Valid policy with one repository and one reviewed exception.
        approval : str
            Accepted HTTPS URL, including optional ports and IPv6 hosts.
        """
        original = 'https://example.com/review'
        assert hosted_exception_config.count(original) == 1
        PolicyWriter(write_file, filename)(
            hosted_exception_config.replace(original, approval, 1),
        )
        before = snapshot_files(tmp_path)
        assert load_hosted_config(tmp_path) == HostedConfig(
            repositories=(
                RepositoryPolicy('example/library', {}, ('bug',), False, {}),
            ),
            exceptions=(
                ExceptionPolicy(
                    repository='example/library',
                    check='label:bug',
                    owner='owner',
                    reason='Migration',
                    approved_by='reviewer',
                    approval=approval,
                    expires=date(2026, 10, 31),
                ),
            ),
        )
        assert snapshot_files(tmp_path) == before


# !SECTION
