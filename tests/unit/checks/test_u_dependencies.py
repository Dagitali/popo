"""
:mod:`tests.unit.checks.test_u_dependencies` module.

Unit tests for :mod:`popo.checks.dependencies`.

Notes
-----
Test dependency lower bounds, exact matching, and policy failures.
"""

import json

import pytest
from packaging.requirements import InvalidRequirement, Requirement

from popo.checks.dependencies import validate
from popo.config import DependencyMode
from tests.support.dependencies import DependencyWriter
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
        'dependencies,constraints,mode,message',
        (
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
            *(
                pytest.param(
                    f'"{declaration}"',
                    f'  # heading\n\ndemo==1{suffix}\n',
                    mode,
                    None,
                    id=f'{mode}-{label}',
                )
                for mode, declaration in (
                    ('exact', 'demo==1'),
                    ('minimum-constraints', 'demo>=1,<2'),
                )
                for suffix, label in (
                    (' # minimum', 'space-comment'),
                    ('\t# minimum', 'tab-comment'),
                    ('   # note # more', 'multiple-comment-markers'),
                )
            ),
        ),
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
        Report dependency agreement or drift under each comparison policy.

        Accept trailing annotations without changing comparison policy.
        Requirement text exercises inline-comment and URL-fragment boundaries.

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
            An independent native parser supplies that complete detail.
        """
        config = DependencyWriter(write_file)(
            f'[project]\ndependencies = [{dependencies}]',
            constraints,
            mode,
        )
        before = snapshot_files(config.metadata.parent)
        failures = validate(config)
        if message is None:
            assert failures == []
        else:
            expected = message.replace('<metadata>', str(config.metadata)).replace(
                '<requirements>',
                str(config.requirements),
            )
            if '<detail>' in expected:
                with pytest.raises(InvalidRequirement) as native:
                    Requirement(constraints)
                expected = expected.replace('<detail>', str(native.value))
            assert failures == [expected]
        assert snapshot_files(config.metadata.parent) == before

    @pytest.mark.parametrize(
        'declared_name,constraint_name,canonical_name',
        (
            pytest.param('Demo_Pkg', 'demo-pkg', 'demo-pkg', id='underscore-hyphen'),
            pytest.param('demo.pkg', 'Demo__Pkg', 'demo-pkg', id='dot-underscores'),
            pytest.param('DEMO', 'demo', 'demo', id='case'),
        ),
    )
    @pytest.mark.parametrize(
        'declaration_suffix,constraint_suffix,matches',
        (
            *(
                pytest.param(suffix, suffix, True, id=label)
                for suffix, label in (
                    ('==1', 'version'),
                    ('[feature]>=1,<2', 'extras'),
                    ('>=1,<2; python_version < "3.15"', 'marker'),
                    (' @ https://example.com/demo.whl#sha256=abc123', 'url-hash'),
                    (' @ https://example.com/🚀.whl#sha256=abc123', 'unicode-url'),
                )
            ),
            pytest.param(
                ' @ https://example.com/demo.whl#sha256=abc123',
                ' @ https://example.com/demo.whl#sha256=abc123 # artifact',
                True,
                id='url-fragment-with-comment',
            ),
            *(
                pytest.param('==1', suffix, False, id=label)
                for suffix, label in (
                    ('==2', 'version-drift'),
                    ('[other]==1', 'added-extras'),
                    ('==1; python_version < "3.15"', 'added-marker'),
                    (' @ https://example.com/demo.whl', 'version-to-url'),
                )
            ),
            pytest.param('[feature]==1', '[other]==1', False, id='extras-drift'),
            pytest.param(
                '==1; python_version < "3.15"',
                '==1; python_version < "3.14"',
                False,
                id='marker-drift',
            ),
            pytest.param(
                ' @ https://example.com/demo.whl#sha256=abc123',
                ' @ https://example.com/demo.whl#sha256=def456',
                False,
                id='url-hash-drift',
            ),
        ),
    )
    def test_exact_comparison_normalizes_names_and_preserves_other_fields(
        self,
        write_file: FileWriter,
        declared_name: str,
        constraint_name: str,
        canonical_name: str,
        declaration_suffix: str,
        constraint_suffix: str,
        matches: bool,
    ) -> None:
        """
        Accept equivalent package names while retaining non-name drift.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        declared_name : str
            Package spelling used in project metadata.
        constraint_name : str
            Equivalent spelling used in the requirements file.
        canonical_name : str
            Independent expected name shared by both normalized declarations.
        declaration_suffix : str
            Version, extras, marker or URL text declared in project metadata.
        constraint_suffix : str
            Corresponding requirement text, optionally with an inline comment.
        matches : bool
            Whether the declarations agree after name/comment normalization.

        Notes
        -----
        Do not erase a URL hash when stripping a separate inline comment.
        Trailing requirement text exercises comment and URL-fragment handling.
        Version, extras, marker, and URL differences must remain visible after
        normalization; compare complete diagnostics and preserve input bytes.
        """
        declaration = declared_name + declaration_suffix
        config = DependencyWriter(write_file)(
            '[project]\n'
            f'dependencies = [{json.dumps(declaration, ensure_ascii=False)}]',
            constraint_name + constraint_suffix,
            'exact',
        )
        expected = {canonical_name: canonical_name + declaration_suffix}
        actual = {canonical_name: canonical_name + constraint_suffix}
        before = snapshot_files(config.metadata.parent)
        assert validate(config) == (
            []
            if matches
            else [f'{config.requirements}: expected {expected!r}; received {actual!r}']
        )
        assert snapshot_files(config.metadata.parent) == before


# !SECTION
