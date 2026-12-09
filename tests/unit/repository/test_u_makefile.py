"""
:mod:`tests.unit.repository.test_u_makefile` module.

Unit tests for isolated Make target dispatch.

Notes
-----
Test Make target discovery, command overrides, and validation boundaries.
"""

import os
from pathlib import Path

import pytest

from tests.support.make import MakeRunner

# SECTION: TESTS


class TestMakefile:
    """
    Verify Make command contracts and non-destructive environment management.

    Notes
    -----
    Run Make against a copied Makefile with inherited overrides removed. Most
    command-contract scenarios use dry runs; environment-management scenarios
    exercise temporary directories and verify existing state is preserved.
    """

    @pytest.mark.parametrize(
        'alias,target',
        (
            ('fmt', 'format'),
            ('check-pre-push', 'check'),
        ),
    )
    def test_aliases_preserve_commands(
        self,
        make: MakeRunner,
        alias: str,
        target: str,
    ) -> None:
        """
        Verify aliases and canonical Make targets emit identical commands.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        alias : str
            Contributor convenience target compared with its canonical target.
        target : str
            Canonical Make target whose dry-run commands must match the alias.
        """
        aliased = make('-n', alias)
        direct = make('-n', target)
        assert aliased.returncode == direct.returncode == 0
        assert aliased.stdout == direct.stdout

    def test_build_preserves_distribution_commands(
        self,
        make: MakeRunner,
    ) -> None:
        """
        Build the configured artifacts through the shared build aggregate.

        Parameters
        ----------
        make : MakeRunner
            Bounded runner for a copied Makefile and local includes in an
            isolated checkout.
        """
        variables = (
            'DIST_BUILD_COMMAND=build-tool',
            'DIST_CHECK_COMMAND=validate-tool',
        )
        direct = make('-n', 'dist', *variables)
        aggregate = make('-n', 'build', *variables)
        assert direct.returncode == aggregate.returncode == 0
        assert direct.stdout.splitlines() == ['build-tool', 'validate-tool']
        assert aggregate.stdout.splitlines()[:2] == direct.stdout.splitlines()
        assert 'BUILD_TARGETS must select local build outputs' in aggregate.stdout

    def test_check_preserves_fail_fast_and_allows_keep_going(
        self,
        make: MakeRunner,
        tmp_path: Path,
    ) -> None:
        """
        Preserve Popo's default failure boundary with an explicit override.

        Parameters
        ----------
        make : MakeRunner
            Runner for the copied checkout and its local includes.
        tmp_path : pathlib.Path
            Disposable checkout containing synthetic check targets only.
        """
        checkout = tmp_path / 'checkout'
        with (checkout / 'Makefile').open('a', encoding='utf-8') as stream:
            stream.write(
                '\n.PHONY: stop-check\nstop-check:\n'
                '\t@echo first >> calls\n\t@exit 7\n'
                '.PHONY: later-check\nlater-check:\n\t@echo last >> calls\n',
            )
        result = make('check', 'CHECK_TARGETS=stop-check later-check')
        assert result.returncode != 0
        assert (checkout / 'calls').read_text().splitlines() == ['first']
        result = make(
            'check',
            'CHECK_TARGETS=stop-check later-check',
            'CHECK_MAKE_FLAGS=--no-print-directory -k',
        )
        assert result.returncode != 0
        assert (checkout / 'calls').read_text().splitlines() == [
            'first',
            'first',
            'last',
        ]

    def test_checks_use_checkout_source_path(
        self,
        make: MakeRunner,
        tmp_path: Path,
    ) -> None:
        """
        Verify Make supplies the checkout source path to test subprocesses.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        tmp_path : pathlib.Path
            Temporary directory for isolated test inputs.
        """
        result = make('-s', 'test', 'PYTEST=printf \'%s\' "$$PYTHONPATH"')
        assert result.returncode == 0, result.stderr
        assert result.stdout.split(os.pathsep)[0] == str(tmp_path / 'checkout/src')

    def test_commit_check_configuration_preserves_self_check_and_failure(
        self,
        make: MakeRunner,
    ) -> None:
        """
        Retain default self-check dispatch and reject empty hook selections.

        Parameters
        ----------
        make : MakeRunner
            Runner using a disposable checkout with selected command overrides.
        """
        for target in ('self-check', 'check-pre-commit'):
            result = make(target, 'SELF_CHECK_COMMAND=echo selected-check')
            assert result.returncode == 0, result.stderr
            assert result.stdout.splitlines()[-1] == 'selected-check'
            result = make(target, 'SELF_CHECK_COMMAND=false')
            assert result.returncode != 0
            result = make(target, 'SELF_CHECK_COMMAND=')
            assert result.returncode != 0
            assert 'SELF_CHECK_COMMAND must select' in result.stderr
        result = make('check-pre-commit', 'PRE_COMMIT_CHECK_TARGETS=show-venv')
        assert result.returncode == 0, result.stderr
        assert 'VENV_DIR =' in result.stdout
        result = make('check-pre-commit', 'PRE_COMMIT_CHECK_TARGETS=')
        assert result.returncode != 0
        assert 'PRE_COMMIT_CHECK_TARGETS must select' in result.stderr

    def test_default_gate_preserves_existing_checks(
        self,
        make: MakeRunner,
    ) -> None:
        """
        Verify default gate preserves existing checks.

        Verify default Make checks include source gates without building or
        installing.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        """
        result = make('-n', 'PYTHON=custom-python')
        explicit = make('-n', 'check', 'PYTHON=custom-python')
        assert result.returncode == explicit.returncode == 0
        assert result.stdout == explicit.stdout
        for command in ('ruff check .', 'ruff format --check .', 'mypy', 'pytest'):
            assert f'custom-python -m {command}' in result.stdout
        assert 'custom-python -m popo check-all' in result.stdout
        assert ' -m build' not in result.stdout
        assert 'pip install' not in result.stdout

    @pytest.mark.parametrize(
        'target,prefix',
        (('test-distribution', 'DISTRIBUTION'), ('test-installation', 'INSTALLATION')),
    )
    def test_distribution_paths_and_arguments_are_overridable(
        self,
        make: MakeRunner,
        target: str,
        prefix: str,
    ) -> None:
        """
        Verify independent overrides for artifact test paths and arguments.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        target : str
            Artifact test target whose path and arguments are overridden.
        prefix : str
            Make variable prefix selecting distribution or installation test
            overrides.
        """
        selected = make(
            '-n',
            target,
            f'{prefix}_TEST_PATH=custom tests/test_check.py',
            'TEST_ARGS=-x',
        )
        assert selected.returncode == 0, selected.stderr
        assert 'pytest -x "custom tests/test_check.py"' in selected.stdout
        replaced = make('-n', target, f'{prefix}_TEST_ARGS=-q alternate.py')
        assert replaced.returncode == 0, replaced.stderr
        assert 'pytest -q alternate.py' in replaced.stdout

    def test_help_lists_public_targets_without_running_checks(
        self,
        make: MakeRunner,
    ) -> None:
        """
        Verify help lists public targets without running checks.

        Verify Make help lists contributor targets without executing the
        quality gate.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        """
        result = make('help')
        assert result.returncode == 0, result.stderr
        targets = (
            'check',
            'format-check',
            'docs-markdown',
            'check-release',
            'test-full',
        )
        for target in targets:
            assert target in result.stdout
        assert ' -m pytest' not in result.stdout

    def test_inherited_overrides_do_not_leak(
        self,
        make: MakeRunner,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Keep nested Make assertions independent of caller overrides.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        monkeypatch : pytest.MonkeyPatch
            Restore environment, attributes, and working directory.
        """
        monkeypatch.setenv('TEST_ARGS', '--must-not-leak')
        monkeypatch.setenv('PYTHON', 'must-not-run')
        result = make('-n', 'test')
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == 'python3 -m pytest'

    def test_packaging_commands_are_overridable(
        self,
        make: MakeRunner,
    ) -> None:
        """
        Verify distribution build and metadata-check commands accept overrides.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        """
        result = make(
            '-n',
            'dist',
            'DIST_BUILD_COMMAND=build-tool',
            'DIST_CHECK_COMMAND=validate-tool',
        )
        assert result.returncode == 0, result.stderr
        assert result.stdout.splitlines() == ['build-tool', 'validate-tool']

    @pytest.mark.parametrize(
        'target,command',
        (
            ('docs-markdown', 'check-docs'),
            ('github-actions-pins', 'check-github-actions-pins'),
            ('hosted-audit', 'audit-github-settings --format json'),
        ),
    )
    def test_policy_command_prefix_preserves_arguments_and_failures(
        self,
        make: MakeRunner,
        target: str,
        command: str,
    ) -> None:
        """
        Dispatch shared policy commands without accessing hosted services.

        Parameters
        ----------
        make : MakeRunner
            Runner using disposable Makefiles and controlled environment.
        target : str
            Shared policy target selected for execution.
        command : str
            Expected checker and forwarded audit arguments.
        """
        result = make(
            target,
            'PROJECT_TOOLS_COMMAND=printf "%s\\n"',
            'HOSTED_AUDIT_ARGS=--format json',
        )
        assert result.returncode == 0, result.stderr
        assert result.stdout.splitlines() == command.split()
        result = make(target, 'PROJECT_TOOLS_COMMAND=false')
        assert result.returncode != 0

    @pytest.mark.parametrize(
        'target,command',
        (
            ('python-policy', 'check-python-policy'),
            ('dependency-policy', 'check-dependency-boundaries'),
            ('github-actions-pins', 'check-github-actions-pins'),
            ('docs-markdown', 'check-docs'),
            ('hosted-audit', 'audit-github-settings'),
            ('self-check', 'check-all'),
        ),
    )
    def test_policy_targets_use_overridable_commands(
        self,
        make: MakeRunner,
        target: str,
        command: str,
    ) -> None:
        """
        Verify policy targets honor Python and tooling-module overrides.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        target : str
            Make policy target to inspect without executing its checker.
        command : str
            Expected Popo subcommand emitted by the Make policy target.
        """
        result = make(
            '-n',
            target,
            'PYTHON=custom-python',
            'PROJECT_TOOLS_MODULE=tooling',
        )
        assert result.returncode == 0, result.stderr
        assert f'custom-python -m tooling {command}' in result.stdout

    def test_release_changelog_requires_explicit_version(
        self,
        make: MakeRunner,
    ) -> None:
        """
        Verify release changelog requires explicit version.

        Verify release-changelog fails before invocation when its version is
        absent.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        """
        result = make('release-changelog', 'RELEASE_VERSION=', 'PYTHON=must-not-run')
        assert result.returncode != 0
        assert 'RELEASE_VERSION is required' in result.stderr

    def test_release_validation_reuses_configured_artifacts(
        self,
        make: MakeRunner,
    ) -> None:
        """
        Verify release checks share the configured artifact directory.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        """
        result = make('-n', 'check-release', 'PYTHON_DIST_DIR=release artifacts')
        assert result.returncode == 0, result.stderr
        assert '--outdir "release artifacts"' in result.stdout
        assert 'check "release artifacts"/*' in result.stdout
        assert '--artifact-dir "release artifacts"' in result.stdout

    def test_standalone_distribution_tests_keep_temporary_builds(
        self,
        make: MakeRunner,
    ) -> None:
        """
        Verify standalone distribution tests keep temporary builds.

        Verify standalone artifact targets leave build-on-demand selection to
        fixtures.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile.
        """
        result = make('-n', 'test-distribution', 'test-installation', 'TEST_ARGS=-x')
        assert result.returncode == 0, result.stderr
        assert 'pytest -x "tests/meta/test_m_package_artifacts.py"' in result.stdout
        assert 'pytest -x "tests/e2e"' in result.stdout
        assert '--artifact-dir' not in result.stdout
        assert ' -m build' not in result.stdout

    @pytest.mark.parametrize(
        'target,expected',
        (
            ('test-host', '-x tests/unit tests/integration tests/meta/repository\n'),
            ('test-repository', '-x tests/meta/repository\n'),
            ('test-unit', '-x tests/unit\n'),
        ),
    )
    def test_deterministic_test_selection(
        self,
        make: MakeRunner,
        target: str,
        expected: str,
    ) -> None:
        """
        Preserve host coverage and separate unit and repository test scopes.

        Parameters
        ----------
        make : MakeRunner
            Runner for the isolated copied Makefile and local includes.
        target : str
            Default host, repository-meta, or unit-only test target.
        expected : str
            Complete selected pytest arguments, including caller options.
        """
        result = make('-s', target, 'PYTEST=echo', 'TEST_ARGS=-x')
        assert result.returncode == 0, result.stderr
        assert result.stdout == expected
        assert result.stderr == ''


# !SECTION
