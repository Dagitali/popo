"""
:mod:`tests.unit.checks.test_u_apple_project_schemes` module.

Unit tests for :mod:`popo.checks.apple_project`.

Notes
-----
Verify scheme references, XML roots, and disposable test-host arguments.
"""

from pathlib import Path

import pytest

from popo.checks import apple_project
from popo.config.apple_contracts import load_contract_config
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestAppleProjectSchemes:
    """Separate malformed XML from valid XML that violates scheme contracts."""

    @pytest.mark.parametrize(
        'old,new,message',
        (
            (
                'BlueprintIdentifier="APP"',
                'BlueprintIdentifier="MISSING"',
                'broken scheme target reference',
            ),
            (
                'BlueprintName="Example"',
                'BlueprintName="Wrong"',
                'scheme target name differs',
            ),
            (
                'container:Example.xcodeproj',
                'container:Elsewhere.xcodeproj',
                'scheme references another project',
            ),
            (
                'isEnabled="YES"',
                'isEnabled="NO"',
                'required disposable test-host arguments are missing',
            ),
            ('TestAction', 'LaunchAction', 'scheme has no test action'),
            (
                '<Scheme>',
                '<NotScheme>',
                'an input is missing, unsafe, malformed, or unreadable',
            ),
            (
                '<Scheme>',
                '<!DOCTYPE Scheme [<!ENTITY content "value">]><Scheme>',
                'XML declarations are not permitted',
            ),
            ('Scheme', 'NotScheme', 'invalid scheme root'),
        ),
    )
    def test_scheme_drift_fails(
        self,
        apple_consumer: Path,
        old: str,
        new: str,
        message: str,
    ) -> None:
        """
        Validate actual XML references and enabled disposable test arguments.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Disposable scheme and project graph.
        old, new : str
            Exact synthetic fragment and invalid replacement.
        message : str
            Exact owned diagnostic for references, arguments, or XML shape.
        """
        path = (
            apple_consumer / 'Example.xcodeproj/xcshareddata/xcschemes/Example.xcscheme'
        )
        original = path.read_text(encoding='utf-8')
        assert old in original
        path.write_text(original.replace(old, new), encoding='utf-8')
        before = snapshot_files(apple_consumer)
        assert apple_project.validate(
            load_contract_config(apple_consumer, 'apple-project'),
        ) == [f'apple-project: {message}']
        assert snapshot_files(apple_consumer) == before


# !SECTION
