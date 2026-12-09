"""
:mod:`tests.support.python_boundaries` module.

Shared test support for python boundaries scenarios.

Notes
-----
Share inert Python boundary consumers across checker and CLI test layers.
"""

from dataclasses import dataclass
from pathlib import Path

import pytest

# SECTION: CONSTANTS


# Keep the shared alias oracle independent of checker output and source reads.
PATH_FINDINGS = ('src/pkg/core.py:2: core: forbidden symbol pathlib.Path',)


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class PythonBoundaryCase:
    """
    Name an inert consumer and its complete expected boundary findings.

    Attributes
    ----------
    root : pathlib.Path
        Independent source/import graph owned by the requesting test.
    findings : tuple[str, ...]
        Exact ordered diagnostics, empty for accepted source. Expectations
        retain locations and contain no excerpts or inferred runtime behavior.

    Notes
    -----
    The fixture selects only the Python boundary checker for aggregate runs.
    Constructing this immutable record does not execute or validate sources.
    """

    root: Path
    findings: tuple[str, ...]


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(
    name='python_boundary_case',
    params=(
        ('import pkg.ui', ('src/pkg/core.py:1: core: forbidden layer import pkg.ui',)),
        (
            'from .ui import Screen',
            ('src/pkg/core.py:1: core: forbidden layer import pkg.ui.Screen',),
        ),
        (
            'from . import ui',
            ('src/pkg/core.py:1: core: forbidden layer import pkg.ui',),
        ),
        (
            'from ..ui import Screen',
            ('src/pkg/core.py:1: core: unresolved relative import',),
        ),
        ('import os', ('src/pkg/core.py:1: core: forbidden import os',)),
        (
            'import pathlib.Path\nx = pathlib.Path()',
            PATH_FINDINGS,
        ),
        ('from pathlib import Path as P\nx = P()', PATH_FINDINGS),
        ('import pathlib as p\nx = p.Path()', PATH_FINDINGS),
        ('from pathlib import Path\nx = Path', PATH_FINDINGS),
        ('import pathlib.Path as P\nx = P', PATH_FINDINGS),
        ('import pathlib as Π\nx = Π.Path', PATH_FINDINGS),
        ('import pathlib as p\nx = pExtra.Path', ()),
        ('def broken(', ('src/pkg/core.py:1: invalid Python source',)),
        ('# import pkg.ui\nx = "pkg.ui"', ()),
        ('raise RuntimeError("must not execute")', ()),
        ('from pathlib import PurePath', ()),
        (
            'import os\nfrom .ui import Screen\nfrom pathlib import Path as P\nx = P()',
            (
                'src/pkg/core.py:1: core: forbidden import os',
                'src/pkg/core.py:2: core: forbidden layer import pkg.ui.Screen',
                'src/pkg/core.py:4: core: forbidden symbol pathlib.Path',
            ),
        ),
        (
            'import pathlib as p\nx = p.Path()\nimport os',
            ('src/pkg/core.py:3: core: forbidden import os', *PATH_FINDINGS),
        ),
    ),
)
def python_boundary_case_fixture(
    tmp_path: Path,
    request: pytest.FixtureRequest,
) -> PythonBoundaryCase:
    """
    Create an independent source/import graph without executing consumer code.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Disposable consumer repository owned by the requesting test.
    request : pytest.FixtureRequest
        Native source and complete ordered diagnostics from the case table.

    Returns
    -------
    PythonBoundaryCase
        Named consumer root and findings, empty for accepted inputs.
        Each case selects only the Python boundary checker for aggregate runs.
    """
    source, findings = request.param
    folder = tmp_path / 'src/pkg'
    folder.mkdir(parents=True)
    (folder / 'core.py').write_text(source, encoding='utf-8')
    (folder / 'ui.py').write_text('class Screen: pass', encoding='utf-8')
    (tmp_path / 'popo.toml').write_text(
        'checks=["check-python-boundaries"]\n'
        '[[python-boundaries.layers]]\nname="core"\n'
        'include=["src/pkg/core.py"]\nallowed-imports=["pathlib"]\n'
        'forbidden-layers=["ui"]\nforbidden-symbols=["pathlib.Path"]\n'
        '[[python-boundaries.layers]]\nname="ui"\n'
        'include=["src/pkg/ui.py"]\n',
        encoding='utf-8',
    )
    return PythonBoundaryCase(tmp_path, findings)


# !SECTION
