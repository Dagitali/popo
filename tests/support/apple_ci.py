"""
:mod:`tests.support.apple_ci` module.

Shared test support for apple ci scenarios.

Notes
-----
Provide independent declarations for configurable Apple CI coverage.
"""

from pathlib import Path

import pytest

# SECTION: CONSTANTS


CONFIG = """[tool.popo]
checks = ["check-apple-ci-policy"]
[tool.popo.profiles.ci-preview]
checks = ["check-apple-ci-policy"]
[tool.popo.apple-ci-policy]
policy = "ci.toml"
swift-version-file = ".swift-version"
generic-selectors = {host = {platform = "macOS", profile = "host"},\
 sdk = {platform = "iOS", profile = "generic"}}
simulator-profiles = {compact = "iOS", tablet = "iOS", dual = "iOS"}
[tool.popo.apple-ci-policy.groups.compile]
coverage = "compile"
generic-selectors = ["host", "sdk"]
allow-runtime = false
[tool.popo.apple-ci-policy.groups.verify]
coverage = "daily"
expanded-coverage = "compatibility"
generic-selectors = ["host"]
allow-runtime = true
"""
DECLARATIONS = """minimum-macos-version = "26.0.1"
xcode-version = "26.2"
[runtimes]
current = "26.2"
minimum = "26.0"
dual = "26.1"
[coverage]
compile = ["host", "sdk"]
daily = ["compact:current", "tablet:current", "host"]
compatibility = ["compact:minimum", "dual:dual", "tablet:current", "host"]
"""


# !SECTION


# SECTION: FIXTURES


@pytest.fixture
def apple_ci_consumer(tmp_path: Path) -> Path:
    """
    Create a disposable consumer without Xcode or simulator dependencies.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Independent temporary checkout supplied by pytest.

    Returns
    -------
    pathlib.Path
        Populated root with policy, declarations, and a compiler version file.

    Raises
    ------
    OSError
        Fixture inputs cannot be created.
    """
    (tmp_path / 'pyproject.toml').write_text(CONFIG)
    (tmp_path / 'ci.toml').write_text(DECLARATIONS)
    (tmp_path / '.swift-version').write_text('6.2.1\n')
    return tmp_path


# !SECTION
