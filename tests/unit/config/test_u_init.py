"""
:mod:`tests.unit.config.test_u_init` module.

Unit tests for :mod:`popo.config`.

Notes
-----
Verify intentional configuration facade exports retain their owning objects.
"""

from popo import config
from popo.config import _common, automation, dependencies, project, python_policy

# SECTION: TESTS


class TestConfigurationFacade:
    """Preserve public model, loader, error, and type-alias identities."""

    def test_public_exports_match_policy_modules(self) -> None:
        """Expose exactly the documented facade with no replacement objects."""
        expected = {
            'AutomationConfig': automation.AutomationConfig,
            'DependencyConfig': dependencies.DependencyConfig,
            'ProjectConfig': project.ProjectConfig,
            'PythonPolicyConfig': python_policy.PythonPolicyConfig,
            'ConfigurationError': _common.ConfigurationError,
            'load_automation_config': automation.load_automation_config,
            'load_config': project.load_config,
            'DependencyMode': dependencies.DependencyMode,
        }
        assert config.__all__ == list(expected)
        assert all(getattr(config, name) is value for name, value in expected.items())


# !SECTION
