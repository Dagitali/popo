# test_u_safety_npm.py
# Deterministic static safety regressions; never install npm dependencies.
"""
:mod:`tests.unit.checks.test_u_safety_npm` module.

Exercise manifest/lockfile root drift without installing npm dependencies.
"""

import json
from pathlib import Path

import pytest

from popo.checks.safety import validate
from popo.config.safety import SafetyConfig
from tests.support.files import FileWriter, snapshot_files

# SECTION: CONSTANTS


NPM_DEPENDENCY_GROUPS = ('dependencies', 'devDependencies', 'optionalDependencies')


# !SECTION


# SECTION: TESTS


class TestNpmPairs:
    """
    Check source manifests even when CI copies them into locked fixtures.

    Notes
    -----
    Validate dependency objects without resolving floating version ranges.
    Reject malformed specifications even when root metadata matches.
    """

    @pytest.mark.parametrize(
        'group',
        NPM_DEPENDENCY_GROUPS,
    )
    @pytest.mark.parametrize(
        ('dependencies', 'message'),
        (
            pytest.param([], '{group} must be an object', id='nonobject'),
            pytest.param({'lib': '^2.0'}, None, id='floating-range'),
            pytest.param(
                {'lib': 123},
                '{group} specifications must be strings',
                id='numeric',
            ),
            pytest.param(
                {'lib': ''},
                '{group} specifications must be strings',
                id='empty',
            ),
            pytest.param(
                {'lib': ' '},
                '{group} specifications must be strings',
                id='blank',
            ),
        ),
    )
    def test_dependency_shapes(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        group: str,
        dependencies: object,
        message: str | None,
    ) -> None:
        """
        Reject non-objects and permit matching non-exact specifications.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        group : str
            Runtime, development or optional dependency group under inspection.
        dependencies : object
            Dependency declaration shape supplied to the scenario.
        message : str | None
            Exact diagnostic template, or None for a matching floating range.
        """
        write_file('package.json', json.dumps({group: dependencies}))
        write_file(
            'package-lock.json',
            json.dumps(
                {
                    'lockfileVersion': 3,
                    'packages': {'': {group: dependencies}},
                },
            ),
        )
        before = snapshot_files(tmp_path)
        assert validate(
            SafetyConfig(tmp_path, npm_pairs=(('package.json', 'package-lock.json'),)),
        ) == (
            []
            if message is None
            else [f'package.json -> package-lock.json: {message.format(group=group)}']
        )
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        ('content', 'messages'),
        (
            pytest.param('[]', ('npm documents must be objects',), id='nonobject'),
            pytest.param(
                '{',
                (
                    'Expecting property name enclosed in double quotes: '
                    'line 1 column 2 (char 1)',
                ),
                id='invalid-json',
            ),
            pytest.param(
                '{"lockfileVersion":1}',
                ('only npm lockfile versions 2 and 3 are supported',),
                id='unsupported-before-missing-root',
            ),
            pytest.param(
                '{"lockfileVersion":3}',
                ('lockfile packages root is required',),
                id='missing-root',
            ),
            *(
                pytest.param(
                    json.dumps({'lockfileVersion': version, 'packages': {'': {}}}),
                    ()
                    if valid
                    else ('only npm lockfile versions 2 and 3 are supported',),
                    id=label,
                )
                for label, version, valid in (
                    ('version-2', 2, True),
                    ('version-3', 3, True),
                    ('float-2', 2.0, False),
                    ('float-3', 3.0, False),
                    ('string', '2', False),
                    ('boolean', True, False),
                )
            ),
        ),
    )
    def test_lockfile_contract(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        content: str,
        messages: tuple[str, ...],
    ) -> None:
        """
        Report malformed or unsupported lockfiles without running npm.

        Reject numeric lookalikes without rejecting either supported format.
        Retain document, version and packages-root validation precedence.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        content : str
            Lockfile text with a malformed document, root or version value.
        messages : tuple[str, ...]
            Exact ordered diagnostic details, or an empty tuple for success.
        """
        write_file('package.json', '{}')
        write_file('package-lock.json', content)
        before = snapshot_files(tmp_path)
        assert validate(
            SafetyConfig(tmp_path, npm_pairs=(('package.json', 'package-lock.json'),)),
        ) == [f'package.json -> package-lock.json: {message}' for message in messages]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'group',
        NPM_DEPENDENCY_GROUPS,
    )
    @pytest.mark.parametrize(
        'spec',
        ('2.0.0', '2.0.0-rc.1', '2.0.0+build.7', '2.0.0-rc.1+build.7'),
    )
    @pytest.mark.parametrize(
        'root_matches,resolved_matches,problem',
        ((True, True, ''), (False, True, 'root'), (True, False, 'resolved')),
    )
    def test_metadata_drift(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        group: str,
        spec: str,
        root_matches: bool,
        resolved_matches: bool,
        problem: str,
    ) -> None:
        """
        Detect root and resolved drift across groups and literal pin forms.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        group : str
            Dependency group selected for comparison.
        spec : str
            Dependency version specification supplied to the scenario.
        root_matches : bool
            Whether manifest and lockfile root metadata agree.
        resolved_matches : bool
            Whether the resolved npm package matches its exact pin.
        problem : str
            Malformed input or expected problem selected by the scenario.
        """
        write_file(
            'source/package.json',
            json.dumps({group: {'lib': spec}}),
        )
        write_file(
            'locked/package-lock.json',
            json.dumps(
                {
                    'lockfileVersion': 3,
                    'packages': {
                        '': {group: {'lib': spec if root_matches else '1.0.0'}},
                        'node_modules/lib': {
                            'version': spec if resolved_matches else '1.0.0',
                        },
                    },
                },
            ),
        )
        before = snapshot_files(tmp_path)
        failures = validate(
            SafetyConfig(
                tmp_path,
                npm_pairs=(('source/package.json', 'locked/package-lock.json'),),
            ),
        )
        label = 'source/package.json -> locked/package-lock.json'
        expected = {
            '': [],
            'root': [f'{label}: root {group} differs'],
            'resolved': [f'{label}: resolved lib differs from {spec}'],
        }
        assert failures == expected[problem]
        assert snapshot_files(tmp_path) == before


# !SECTION
