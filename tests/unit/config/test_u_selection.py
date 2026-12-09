"""
:mod:`tests.unit.config.test_u_selection` module.

Unit tests for :mod:`popo.config.selection`.

Notes
-----
Exercise consumer-language-independent configuration and check planning.
"""

from pathlib import Path

import pytest

from popo.config import ConfigurationError
from popo.config.selection import CheckPlan, load_plan
from tests.support.files import FileWriter, snapshot_files
from tests.support.policies import PolicyWriter

# SECTION: CONSTANTS


EXPECTED_BASELINE = (
    'check-docs',
    'check-github-actions-pins',
    'check-dependency-boundaries',
    'check-python-policy',
)


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='write_selection', params=('popo.toml', 'pyproject.toml'))
def write_selection_fixture(
    request: pytest.FixtureRequest,
    write_file: FileWriter,
) -> PolicyWriter:
    """
    Write selection scenarios to either supported consumer-policy source.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Standalone or embedded policy filename selected for this scenario.
    write_file : FileWriter
        UTF-8 writer rooted in the requesting test's temporary repository.

    Returns
    -------
    PolicyWriter
        Writer accepting root settings beneath [tool.popo] and simple
        single-bracket tool.popo.* table headers. Standalone cases remove
        those namespaces; this fixture does not parse arbitrary TOML or merge
        existing files.
    """
    return PolicyWriter(write_file, str(request.param))


# !SECTION


# SECTION: TESTS


class TestCheckSelection:
    """
    Cover check selection.

    Validate explicit selection without imposing a language or running code.
    """

    def test_defaults(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Absent selection preserves all legacy baseline checks.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        """
        plan = load_plan(tmp_path)
        assert plan == CheckPlan(
            tmp_path.resolve() / 'pyproject.toml',
            EXPECTED_BASELINE,
            'legacy defaults and configured opt-in checks',
        )
        assert snapshot_files(tmp_path) == {}

    def test_explicit_selection(
        self,
        write_selection: PolicyWriter,
        tmp_path: Path,
    ) -> None:
        """
        Full command names select only the requested checks in either source.

        Parameters
        ----------
        write_selection : PolicyWriter
            Fixture writing the selected consumer policy.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        """
        source = write_selection(
            '[tool.popo]\nchecks=["check-required-files","check-docs"]',
        )
        before = snapshot_files(tmp_path)
        assert load_plan(tmp_path) == CheckPlan(
            source.resolve(),
            ('check-required-files', 'check-docs'),
            'explicit checks',
        )
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'settings,profile,message',
        (
            ('checks=[]', None, 'checks must select at least one check'),
            (
                'checks="check-docs"',
                None,
                'checks must be an array of nonempty strings',
            ),
            ('checks=[1]', None, 'checks must be an array of nonempty strings'),
            ('checks=[" "]', None, 'checks must be an array of nonempty strings'),
            ('checks=["check-docs","check-docs"]', None, 'checks contains duplicates'),
            ('checks=["check-all"]', None, 'unknown offline checks: check-all'),
            (
                'checks=["audit-github-settings"]',
                None,
                'unknown offline checks: audit-github-settings',
            ),
            (
                'checks=["check-actionlint"]',
                None,
                'unknown offline checks: check-actionlint',
            ),
            (
                'checks=["check-release-changelog"]',
                None,
                'unknown offline checks: check-release-changelog',
            ),
            ('checks=["check-typo"]', None, 'unknown offline checks: check-typo'),
            ('checks=false', None, 'checks must be an array of nonempty strings'),
            ('profiles=[]', 'quick', 'profiles must be a TOML table'),
            ('', 'quick', 'unknown profile: quick'),
            (
                '[tool.popo.profiles]\nquick=1',
                'quick',
                'profiles.quick must be a TOML table',
            ),
            (
                '[tool.popo.profiles.quick]\nother=[]',
                'quick',
                'profiles.quick requires only checks',
            ),
            (
                '[tool.popo.profiles.quick]\nchecks=[]',
                'quick',
                'checks must select at least one check',
            ),
            (
                'checks=["check-z","check-a"]',
                None,
                'unknown offline checks: check-a, check-z',
            ),
        ),
    )
    def test_invalid_selection(
        self,
        write_selection: PolicyWriter,
        tmp_path: Path,
        settings: str,
        profile: str | None,
        message: str,
    ) -> None:
        """
        Reject invalid selections before any validator executes.

        Parameters
        ----------
        write_selection : PolicyWriter
            Fixture writing the selected consumer policy.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        settings : str
            Consumer policy text inserted into the scenario.
        profile : str | None
            Named check profile, or None for the default selection.
        message : str
            Expected error message or scenario diagnostic.
        """
        write_selection(f'[tool.popo]\n{settings}')
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as raised:
            load_plan(tmp_path, profile)
        assert str(raised.value) == message
        assert snapshot_files(tmp_path) == before

    def test_opt_in_defaults(
        self,
        write_selection: PolicyWriter,
        tmp_path: Path,
    ) -> None:
        """
        Legacy defaults retain declared optional domains in stable order.

        Parameters
        ----------
        write_selection : PolicyWriter
            Fixture writing the selected consumer policy.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        """
        source = write_selection(
            '[tool.popo]\n[tool.popo.automation]\n[tool.popo.safety]\n'
            '[tool.popo.files]\n[tool.popo.headers]\n[tool.popo.guardrails]',
        )
        before = snapshot_files(tmp_path)
        assert load_plan(tmp_path) == CheckPlan(
            source.resolve(),
            (
                *EXPECTED_BASELINE,
                'check-automation-contracts',
                'check-repository-safety',
                'check-required-files',
                'check-file-headers',
                'check-guardrail-parity',
            ),
            'legacy defaults and configured opt-in checks',
        )
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('default_check', ('check-docs', 'check-typo'))
    def test_profile(
        self,
        write_selection: PolicyWriter,
        tmp_path: Path,
        default_check: str,
    ) -> None:
        """
        An explicit profile replaces the default selection.

        Parameters
        ----------
        write_selection : PolicyWriter
            Fixture writing the selected consumer policy.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        default_check : str
            Valid or unknown default check superseded by the explicit profile.
        """
        source = write_selection(
            f'[tool.popo]\nchecks=["{default_check}"]\n'
            '[tool.popo.profiles.quick]\nchecks=["check-github-actions-pins"]',
        )
        before = snapshot_files(tmp_path)
        assert load_plan(tmp_path, 'quick') == CheckPlan(
            source.resolve(),
            ('check-github-actions-pins',),
            'profile: quick',
        )
        if default_check == 'check-docs':
            assert load_plan(tmp_path) == CheckPlan(
                source.resolve(),
                ('check-docs',),
                'explicit checks',
            )
        else:
            with pytest.raises(ConfigurationError) as raised:
                load_plan(tmp_path)
            assert str(raised.value) == 'unknown offline checks: check-typo'
        assert snapshot_files(tmp_path) == before


# !SECTION
