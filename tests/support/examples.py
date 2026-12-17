"""
:mod:`tests.support.examples` module.

Shared test support for examples scenarios.

Notes
-----
Copy maintained consumers without changing their source examples.
"""

import shutil
from pathlib import Path

import pytest

from .git import GitRunner

# SECTION: FIXTURES


@pytest.fixture(name='example_checks')
def example_checks_fixture(
    example_name: str,
) -> tuple[str, ...]:
    """
    Describe shared checks and consumer-specific policy additions.

    Parameters
    ----------
    example_name : str
        Maintained consumer identifier selected by the fixture.

    Returns
    -------
    tuple[str, ...]
        Expected native check identities for the selected example.
    """
    python_checks = (
        ('check-dependency-boundaries', 'check-python-policy')
        if example_name in ('python', 'cdk')
        else ()
    )
    return (
        'check-docs',
        'check-required-files',
        'check-github-actions-pins',
        *python_checks,
        *(('check-dbt-package',) if example_name == 'dbt' else ()),
        'check-guardrail-parity',
    )


@pytest.fixture(name='example_consumer')
def example_consumer_fixture(
    repository_root: Path,
    tmp_path: Path,
    example_name: str,
) -> Path:
    """
    Copy maintained inputs and dot-files, excluding local Git and build state.

    Parameters
    ----------
    repository_root : pathlib.Path
        Checkout containing the maintained example.
    tmp_path : pathlib.Path
        Per-test temporary directory outside the example.
    example_name : str
        Consumer type selected by the module-scoped example parameter.

    Returns
    -------
    pathlib.Path
        Consumer root with no inherited Git metadata or generated environments.

    Raises
    ------
    OSError
        If copying the example or starting Git fails.
    subprocess.CalledProcessError, subprocess.TimeoutExpired
        If disposable Git setup fails or exceeds thirty seconds.
    """
    source = repository_root / 'examples' / example_name
    # Exclude local Git, Python and application state when copying the example.
    consumer = Path(
        shutil.copytree(
            source,
            tmp_path / 'consumer',
            ignore=shutil.ignore_patterns(
                '.git',
                '.venv',
                '.build',
                '.swiftpm',
                '__pycache__',
                '*.egg-info',
                'build',
                'dist',
                'cdk.out',
            ),
        ),
    )
    if example_name == 'markdown':
        git = GitRunner()
        git(consumer, '-c', 'init.templateDir=', 'init', '--quiet')
        git(consumer, 'config', 'core.autocrlf', 'false')
        git(consumer, 'add', '--all')
    return consumer


@pytest.fixture(
    name='example_drift',
    params=(
        (
            'Makefile',
            '\tpopo check-all --profile guardrails',
            '\tpopo check-all --profile guardrails\n\t@echo unexpected',
            'guardrails recipe must be exactly',
        ),
        (
            '.pre-commit-config.yaml',
            '        entry: make guardrails',
            '        entry: make guardrails\n        args: [unexpected]',
            'popo must be one local system hook',
        ),
        (
            '.github/workflows/ci.yml',
            'run: make guardrails',
            'run: make another-target',
            'must run make guardrails',
        ),
        (
            '.github/workflows/ci.yml',
            '    runs-on: ubuntu-latest',
            '    runs-on: ubuntu-latest\n    defaults:\n'
            '      run:\n        working-directory: Sources',
            'guardrail invocation must use the repository root',
        ),
    ),
    ids=('make-recipe', 'hook-arguments', 'ci-command', 'working-directory'),
)
def example_drift_fixture(
    request: pytest.FixtureRequest,
    example_consumer: Path,
) -> str:
    """
    Change one real entry point and supply its expected failure text.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Input filename, original text, replacement, and expected diagnostic.
    example_consumer : pathlib.Path
        Independent copy of the maintained consumer example.

    Returns
    -------
    str
        Diagnostic substring expected from the parity checker.

    Raises
    ------
    AssertionError
        If the maintained example no longer has exactly one mutation target.
    OSError, UnicodeError
        If reading or writing the disposable input fails.

    Notes
    -----
    Mutations are independent from validation. Both deterministic integration
    tests and installed tool execution use these isolated consumer scenarios.
    """
    filename, before, after, diagnostic = request.param
    path = example_consumer / filename
    source = path.read_text(encoding='utf-8')
    assert source.count(before) == 1
    path.write_text(source.replace(before, after), encoding='utf-8')
    return str(diagnostic)


@pytest.fixture(
    name='example_name',
    scope='module',
    params=('swift', 'python', 'cdk', 'dbt', 'markdown'),
)
def example_name_fixture(
    request: pytest.FixtureRequest,
) -> str:
    """
    Select a self-contained maintained consumer example.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Pytest request carrying the selected fixture parameter.

    Returns
    -------
    str
        Example identifier selected by the fixture parameter.
    """
    return str(request.param)


@pytest.fixture(
    name='example_policy_drift',
    params=(
        'metadata-or-heading',
        'lock-or-order',
        'source-or-footer',
        'extra-or-label',
    ),
)
def example_policy_drift_fixture(
    request: pytest.FixtureRequest,
    example_consumer: Path,
    example_name: str,
) -> str:
    """
    Damage one maintained dbt or Markdown policy input independently.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Scenario selecting one domain-specific mutation.
    example_consumer : pathlib.Path
        Disposable example whose tracked inputs may be modified.
    example_name : str
        dbt or Markdown consumer selected by the caller.

    Returns
    -------
    str
        Owned diagnostic expected from the public check.

    Raises
    ------
    AssertionError
        The caller selects another example or a mutation target drifts.
    OSError, UnicodeError
        Reading or writing a disposable fixture fails.
    """
    assert example_name in ('dbt', 'markdown')
    scenario = request.param
    if example_name == 'dbt':
        mutations = {
            'metadata-or-heading': (
                'dbt/packages.yml',
                'a' * 40,
                'b' * 40,
                'check_dbt: invalid or unavailable contract inputs (ValueError)',
            ),
            'lock-or-order': (
                'dbt/package-lock.yml',
                '',
                '# changed lock bytes\n',
                'check_dbt: invalid or unavailable contract inputs (ValueError)',
            ),
            'source-or-footer': (
                'dbt/dbt_packages/sample_travel/models/airport_weather.sql',
                '',
                '-- changed installed SQL\n',
                'check_dbt: invalid or unavailable contract inputs (ValueError)',
            ),
            'extra-or-label': (
                'dbt/dbt_packages/sample_travel/macros/unreviewed.sql',
                '',
                '-- unexpected resource\n',
                'check_dbt: invalid or unavailable contract inputs (ValueError)',
            ),
        }
    else:
        mutations = {
            'metadata-or-heading': (
                'README.md',
                '\n# Markdown Guardrail Example\n',
                '\n# markdown guardrail example\n',
                'heading must use Title Case',
            ),
            'lock-or-order': (
                'README.md',
                '[CI workflow]: .github/workflows/ci.yml\n[guide]: docs/guide.md',
                '[guide]: docs/guide.md\n[CI workflow]: .github/workflows/ci.yml',
                'references must be sorted by destination/label',
            ),
            'source-or-footer': (
                'README.md',
                '',
                '\nProse after the reference footer.\n',
                'reference definitions must form a footer',
            ),
            'extra-or-label': (
                'README.md',
                '',
                '\n[guide]: docs/guide.md\n',
                'duplicate reference labels',
            ),
        }
    filename, original, replacement, diagnostic = mutations[scenario]
    path = example_consumer / filename
    source = path.read_text(encoding='utf-8') if path.exists() else ''
    if original:
        assert source.count(original) == 1
        changed = source.replace(original, replacement)
    else:
        changed = source + replacement
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(changed, encoding='utf-8')
    return diagnostic


# !SECTION
