"""
:mod:`tests.unit.conftest` module.

Share isolated consumer header policy across unit-only file-checker suites.
"""

from pathlib import Path
from unittest.mock import Mock

import pytest

from popo.config.files import HeaderRule, HeadersConfig

# SECTION: FIXTURES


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


# !SECTION
