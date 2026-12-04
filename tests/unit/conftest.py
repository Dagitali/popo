"""
:mod:`tests.unit.conftest` module.

Share isolated consumer policies, markup cases, and Make runners.
"""

import hashlib
import re
import shutil
from pathlib import Path
from unittest.mock import Mock

import pytest

from popo.checks import _python_documentation, _swift_documentation
from popo.config import PythonPolicyConfig
from popo.config.files import HeaderRule, HeadersConfig
from popo.config.test_results import TestResultsConfig as ResultConfig
from popo.config.test_results import load_test_results_config
from popo.inventory import SourceFile
from tests.support.documentation import DocumentationCase
from tests.support.files import FileWriter
from tests.support.make import MakeRunner
from tests.support.workflows import WorkflowLoader

# SECTION: FIXTURES


@pytest.fixture(name='documentation_case', params=['numpy', 'docc'])
def documentation_case_fixture(
    request: pytest.FixtureRequest,
) -> DocumentationCase:
    """
    Select an independent markup interpreter with a common evidence type.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Pytest request carrying the selected fixture parameter.

    Returns
    -------
    DocumentationCase
        Native documentation reader and markup helpers for the selected
        language.
    """
    style = str(request.param)
    return (
        DocumentationCase(style, 'python-source', _python_documentation._documentation)
        if style == 'numpy'
        else DocumentationCase(
            style,
            'swift-source',
            _swift_documentation._documentation,
        )
    )


@pytest.fixture(name='expected_inventory_files')
def expected_inventory_files_fixture() -> tuple[SourceFile, ...]:
    """
    Provide independent immutable expectations for committed fixture bytes.

    Returns
    -------
    tuple[SourceFile, ...]
        Path-ordered regular-file modes and SHA-1/SHA-256 content checksums,
        excluding the synthetic repository's staged and worktree edits.
    """
    return tuple(
        SourceFile(
            path,
            '100644',
            hashlib.sha1(contents, usedforsecurity=False).hexdigest(),
            hashlib.sha256(contents).hexdigest(),
        )
        for path, contents in (
            ('a-b.txt', b'\x00\xff\nblob'),
            ('a_b.txt', b'committed\n'),
        )
    )


@pytest.fixture(name='headers')
def headers_fixture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> HeadersConfig:
    """
    Provide a synthetic consumer header policy with no repository coupling.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Isolated source root.
    monkeypatch : pytest.MonkeyPatch
        Isolate discovery from installed Git and inherited Git configuration.

    Returns
    -------
    HeadersConfig
        Ordered hash-comment rule with identity and purpose requirements.
    """
    monkeypatch.setattr(
        'popo.checks.files.subprocess.run',
        Mock(side_effect=FileNotFoundError('Git unavailable in fixture')),
    )
    return HeadersConfig(
        tmp_path,
        'Sample',
        'Copyright Sample',
        (HeaderRule(('*',), 'hash', '{filename}\n{project}\n\n{notice}\n\n'),),
        (),
        ('.git', '.build', '.venv'),
    )


@pytest.fixture(name='make')
def make_fixture(
    repository_root: Path,
    tmp_path: Path,
) -> MakeRunner:
    """
    Provide an isolated, bounded Make runner.

    Provide a bounded Make runner using a temporary copy of the checkout
    Makefile.

    Parameters
    ----------
    repository_root : pathlib.Path
        Checkout containing the canonical Makefile to copy.
    tmp_path : pathlib.Path
        Per-test directory containing the temporary checkout.

    Returns
    -------
    MakeRunner
        Callable accepting Make arguments and returning captured text results.

    Raises
    ------
    OSError
        If directory creation or copying the Makefile fails.

    Notes
    -----
    Skip the test if Make is unavailable. Remove inherited Make control
    variables and configurable Makefile variables from each subprocess
    environment. The returned runner permits nonzero exits for assertions and
    bounds each call to 60 seconds. Scenario commands may create files and
    environments only in their fixtures.
    """
    executable = shutil.which('make')
    if executable is None:
        pytest.skip('Make is not available')
    checkout = tmp_path / 'checkout'
    checkout.mkdir()
    shutil.copyfile(repository_root / 'Makefile', checkout / 'Makefile')
    shutil.copytree(repository_root / '.make', checkout / '.make')
    override_names = {
        'MAKEFLAGS',
        'MFLAGS',
        'MAKELEVEL',
        'MAKEOVERRIDES',
        'MAKEFILES',
        'VIRTUAL_ENV',
    } | set(
        re.findall(
            r'^([A-Z][A-Z0-9_]*)\s*\?=',
            '\n'.join(
                path.read_text(encoding='utf-8')
                for path in [
                    checkout / 'Makefile',
                    *sorted((checkout / '.make').glob('*.mk')),
                ]
            ),
            re.MULTILINE,
        ),
    )

    return MakeRunner(executable, checkout, frozenset(override_names))


@pytest.fixture(name='native_result_config')
def native_result_config_fixture(
    tmp_path: Path,
) -> ResultConfig:
    """
    Load independent report selection and thresholds for each input test.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Disposable consumer root used by the requesting test.

    Returns
    -------
    ResultConfig
        JSON selection and fresh acceptance settings from the public loader.
    """
    (tmp_path / 'popo.toml').write_text(
        '[test-results]\nadapter="xcode-summary"\ninclude=["*.json"]',
        encoding='utf-8',
    )
    return load_test_results_config(tmp_path)


@pytest.fixture(name='passing_result_summary')
def passing_result_summary_fixture() -> dict[str, object]:
    """
    Supply one accepted Xcode-summary record per scenario.

    Returns
    -------
    dict[str, object]
        Independent native counts with no failures, skips or warnings.
    """
    return {'totalTestCount': 1, 'passedTests': 1, 'failedTests': 0, 'skippedTests': 0}


@pytest.fixture(name='python_policy')
def python_policy_fixture(
    tmp_path: Path,
    write_file: FileWriter,
) -> PythonPolicyConfig:
    """
    Prepare consistent Python-policy inputs for an isolated test.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Consumer root for temporary metadata, version file, and workflow.
    write_file : tests.support.files.FileWriter
        Helper creating the UTF-8 policy input files.

    Returns
    -------
    PythonPolicyConfig
        Python >=3.13,<3.15 policy with preferred version 3.13, Ruff target
        py313, and mypy version 3.13, pointing to the prepared input files.

    Raises
    ------
    OSError, UnicodeError
        If writing a fixture file fails.

    Notes
    -----
    Individual scenarios modify only the relevant input or replace a model
    field. Creating the fixture does not run the policy validator or contact
    services.
    """
    metadata = write_file(
        'pyproject.toml',
        '[project]\nrequires-python = ">=3.13,<3.15"\n'
        '[tool.mypy]\npython_version = "3.13"\n'
        '[tool.ruff]\ntarget-version = "py313"\n',
    )
    version = write_file('.python-version', '3.13\n')
    workflow = write_file('.github/workflows/ci.yml', 'python-version: "3.13"\n')
    return PythonPolicyConfig(
        metadata,
        '>=3.13,<3.15',
        '3.13',
        version,
        metadata,
        'py313',
        '3.13',
        workflow.parent,
    )


@pytest.fixture(
    name='unresolved_python_reference',
    params=['${{ env.MISSING }}', '${{ matrix.missing }}'],
)
def unresolved_python_reference_fixture(
    request: pytest.FixtureRequest,
) -> str:
    """
    Supply recognized version references with no matching declaration.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Pytest request carrying the selected fixture parameter.

    Returns
    -------
    str
        Workflow expression selected for the unresolved-reference scenario.
    """
    return str(request.param)


@pytest.fixture(name='workflow')
def workflow_fixture(
    repository_root: Path,
) -> WorkflowLoader:
    """
    Provide a loader for workflow documents in the checkout.

    Parameters
    ----------
    repository_root : pathlib.Path
        Checkout containing .github/workflows.

    Returns
    -------
    WorkflowLoader
        Callable reading a named workflow with :class:`yaml.BaseLoader`,
        preserving scalar values such as on and false as strings.

    Notes
    -----
    The fixture itself does not read files. Loading happens when the returned
    callable is invoked; read, decode, and YAML errors propagate from that
    call. The loader performs no schema validation or workflow execution.
    """
    return WorkflowLoader(repository_root)


# !SECTION
