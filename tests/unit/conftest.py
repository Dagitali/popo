"""
:mod:`tests.unit.conftest` module.

Share isolated consumer policies, markup cases, and Make runners.
"""

import re
import shutil
from pathlib import Path
from unittest.mock import Mock

import pytest

from popo.checks import _python_documentation, _swift_documentation
from popo.config.files import HeaderRule, HeadersConfig
from tests.support.documentation import DocumentationCase
from tests.support.make import MakeRunner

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


# !SECTION
