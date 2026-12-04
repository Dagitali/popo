"""
:mod:`tests.unit.checks.test_u_dependencies` module.

Test dependency lower bounds, exact matching, and policy failures.
"""

import json
import re

import pytest

from popo.checks.dependencies import validate
from popo.config import DependencyConfig, DependencyMode
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestDependencyPolicy:
    """
    Exercise normalized comparisons and malformed dependency inputs.

    Notes
    -----
    Compare temporary project metadata and constraint fixtures in exact and
    minimum modes. Include malformed inputs and comment/URL-fragment boundaries
    without installing or resolving dependencies.
    """

    @pytest.mark.parametrize(
        ('dependencies', 'constraints', 'mode', 'message'),
        [
            pytest.param(
                '"demo>=2,<4"',
                '# pins\n\ndemo==2',
                'minimum-constraints',
                None,
                id='minimum-matches',
            ),
            pytest.param(
                '"demo>=2,<4"',
                'demo==1',
                'minimum-constraints',
                "<requirements>: expected {'demo': '2'}; received {'demo': '1'}",
                id='minimum-below-bound',
            ),
            pytest.param(
                '"demo>=2,<4"',
                'demo==3',
                'minimum-constraints',
                "<requirements>: expected {'demo': '2'}; received {'demo': '3'}",
                id='minimum-above-bound',
            ),
            pytest.param('"demo==2"', 'demo==2', 'exact', None, id='exact-matches'),
            pytest.param(
                '"demo==2"',
                'demo==3',
                'exact',
                (
                    "<requirements>: expected {'demo': 'demo==2'}; received "
                    "{'demo': 'demo==3'}"
                ),
                id='exact-drift',
            ),
            pytest.param(
                '"demo_pkg>=1,<2", "demo-pkg>=1,<2"',
                'demo-pkg==1',
                'minimum-constraints',
                "<metadata>: duplicate dependency 'demo-pkg'",
                id='duplicate-metadata-name',
            ),
            pytest.param(
                '"demo>=1,<2"',
                'demo==1\ndemo==1',
                'minimum-constraints',
                "<requirements>: duplicate dependency 'demo'",
                id='duplicate-constraint-name',
            ),
            pytest.param(
                '"demo>=1,<2"',
                'demo>=1',
                'minimum-constraints',
                '<requirements>: constraint must use name==version: demo>=1',
                id='constraint-lower-bound',
            ),
            pytest.param(
                '"demo>=1,<2"',
                'demo>=1,<2',
                'minimum-constraints',
                '<requirements>: constraint must use name==version: demo<2,>=1',
                id='constraint-range',
            ),
            pytest.param(
                '"demo>=1,<2"',
                'demo @ https://example.com/demo.whl',
                'minimum-constraints',
                (
                    '<requirements>: constraint must use name==version: demo '
                    '@ https://example.com/demo.whl'
                ),
                id='constraint-url',
            ),
            pytest.param(
                '"demo~=1.0"',
                'demo==1.0',
                'minimum-constraints',
                (
                    '<metadata>: dependency must declare one >= lower bound '
                    "and an upper bound: 'demo~=1.0'"
                ),
                id='missing-bounds',
            ),
            pytest.param(
                '"demo>=1,<2"',
                '-r other.txt',
                'minimum-constraints',
                (
                    '<requirements>:1: installer directives are not '
                    "supported: '-r other.txt'"
                ),
                id='installer-directive',
            ),
            pytest.param(
                '"demo>=1,<2"',
                'not a requirement!',
                'minimum-constraints',
                "<requirements>: invalid requirement 'not a requirement!': <detail>",
                id='malformed-requirement',
            ),
            pytest.param(
                '"demo>=1,<2"',
                '',
                'minimum-constraints',
                "<requirements>: expected {'demo': '1'}; received {}",
                id='missing-constraint',
            ),
        ],
    )
    def test_comparison(
        self,
        write_file: FileWriter,
        dependencies: str,
        constraints: str,
        mode: DependencyMode,
        message: str | None,
    ) -> None:
        """
        Verify comparison.

        Verify dependency comparisons report the expected result for each
        policy mode.

        Parameters
        ----------
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        dependencies : str
            Project dependency declarations selected for comparison.
        constraints : str
            Requirements or constraint-file text selected for comparison.
        mode : DependencyMode
            Dependency comparison policy selected for the scenario.
        message : str | None
            Complete diagnostic template; ``None`` selects a successful case.
            ``<detail>`` permits upstream parser wording after the label.
        """
        metadata = write_file(
            'pyproject.toml',
            f'[project]\ndependencies = [{dependencies}]',
        )
        requirements = write_file('requirements.txt', constraints)
        before = snapshot_files(metadata.parent)
        failures = validate(DependencyConfig(metadata, requirements, mode))
        if message is None:
            assert failures == []
        else:
            assert len(failures) == 1
            expected = message.replace('<metadata>', str(metadata)).replace(
                '<requirements>',
                str(requirements),
            )
            pattern = re.escape(expected).replace('<detail>', r'[\s\S]+')
            assert re.fullmatch(pattern, failures[0])
        assert snapshot_files(metadata.parent) == before

    @pytest.mark.parametrize(
        'names',
        [('Demo_Pkg', 'demo-pkg'), ('demo.pkg', 'Demo__Pkg'), ('DEMO', 'demo')],
    )
    @pytest.mark.parametrize(
        ('declaration_suffix', 'constraint_suffix'),
        (
            *(
                (suffix, suffix)
                for suffix in (
                    '==1',
                    '[feature]>=1,<2',
                    '>=1,<2; python_version < "3.15"',
                    ' @ https://example.com/demo.whl#sha256=abc123',
                )
            ),
            pytest.param(
                ' @ https://example.com/demo.whl#sha256=abc123',
                ' @ https://example.com/demo.whl#sha256=abc123 # artifact',
                id='url-fragment-with-comment',
            ),
        ),
    )
    def test_exact_comparison_canonicalizes_only_package_names(
        self,
        write_file: FileWriter,
        names: tuple[str, str],
        declaration_suffix: str,
        constraint_suffix: str,
    ) -> None:
        """
        Accept equivalent package spelling while preserving other fields.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        names : tuple[str, str]
            Names checked against the selected matching rule.
        declaration_suffix : str
            Version, extras, marker or URL text declared in project metadata.
        constraint_suffix : str
            Corresponding requirement text, optionally with an inline comment.

        Notes
        -----
        Do not erase a URL hash when stripping a separate inline comment.
        Trailing requirement text exercises comment and URL-fragment handling.
        """
        expected = names[0] + declaration_suffix
        actual = names[1] + constraint_suffix
        metadata = write_file(
            'pyproject.toml',
            f'[project]\ndependencies = [{json.dumps(expected)}]',
        )
        requirements = write_file('requirements.txt', actual)
        before = snapshot_files(metadata.parent)
        assert validate(DependencyConfig(metadata, requirements, 'exact')) == []
        assert snapshot_files(metadata.parent) == before

    @pytest.mark.parametrize('mode', ['exact', 'minimum-constraints'])
    @pytest.mark.parametrize(
        'suffix',
        [' # minimum', '\t# minimum', '   # note # more'],
    )
    def test_inline_comments(
        self,
        write_file: FileWriter,
        suffix: str,
        mode: DependencyMode,
    ) -> None:
        """
        Accept trailing annotations without changing comparison policy.

        Parameters
        ----------
        write_file : FileWriter
            UTF-8 writer creating parent directories in ``tmp_path``.
        suffix : str
            Trailing requirement text exercising comment or URL-fragment
            handling.
        mode : DependencyMode
            Dependency comparison policy selected for the scenario.
        """
        declaration = 'demo==1' if mode == 'exact' else 'demo>=1,<2'
        metadata = write_file(
            'pyproject.toml',
            f'[project]\ndependencies = ["{declaration}"]',
        )
        requirements = write_file(
            'requirements.txt',
            f'  # heading\n\ndemo==1{suffix}\n',
        )
        assert validate(DependencyConfig(metadata, requirements, mode)) == []

    @pytest.mark.parametrize(
        'suffix',
        [
            '==2',
            '[other]==1',
            '==1; python_version < "3.15"',
            ' @ https://example.com/demo.whl',
        ],
    )
    def test_name_normalization_keeps_other_exact_differences(
        self,
        write_file: FileWriter,
        suffix: str,
    ) -> None:
        """
        Keep non-name dependency drift visible after normalization.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        suffix : str
            Suffix appended to the version or syntax input.
        """
        metadata = write_file(
            'pyproject.toml',
            '[project]\ndependencies = ["Demo_Pkg==1"]',
        )
        requirements = write_file('requirements.txt', 'demo-pkg' + suffix)
        expected = {'demo-pkg': 'demo-pkg==1'}
        actual = {'demo-pkg': 'demo-pkg' + suffix}
        before = snapshot_files(metadata.parent)
        assert validate(DependencyConfig(metadata, requirements, 'exact')) == [
            f'{requirements}: expected {expected!r}; received {actual!r}',
        ]
        assert snapshot_files(metadata.parent) == before


# !SECTION
