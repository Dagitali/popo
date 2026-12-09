# test_u_safety_npm.py
# Deterministic static safety regressions; never install npm dependencies.
"""
:mod:`tests.unit.checks.test_u_safety_npm` module.

Unit tests for :mod:`popo.checks.safety`.

Notes
-----
Exercise manifest/lockfile root drift without installing npm dependencies.
"""

import json
from pathlib import Path
from unittest.mock import call, patch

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
        'manifest,lockfile,messages',
        (
            *(
                pytest.param(
                    json.dumps({group: dependencies}),
                    json.dumps(
                        {'lockfileVersion': 3, 'packages': {'': {group: dependencies}}},
                    ),
                    () if message is None else (message.format(group=group),),
                    id=f'{group}-{label}',
                )
                for group in NPM_DEPENDENCY_GROUPS
                for dependencies, message, label in (
                    ([], '{group} must be an object', 'nonobject'),
                    ({'lib': '^2.0'}, None, 'floating-range'),
                    ({'lib': 123}, '{group} specifications must be strings', 'numeric'),
                    ({'lib': ''}, '{group} specifications must be strings', 'empty'),
                    ({'lib': ' '}, '{group} specifications must be strings', 'blank'),
                )
            ),
            pytest.param(
                '{}',
                '[]',
                ('npm documents must be objects',),
                id='nonobject-lockfile',
            ),
            pytest.param('{}', '{', None, id='invalid-json'),
            pytest.param(
                '{}',
                '{"lockfileVersion":1}',
                ('only npm lockfile versions 2 and 3 are supported',),
                id='unsupported-before-missing-root',
            ),
            pytest.param(
                '{}',
                '{"lockfileVersion":3}',
                ('lockfile packages root is required',),
                id='missing-root',
            ),
            *(
                pytest.param(
                    '{}',
                    content,
                    ('lockfile packages root is required',),
                    id=label,
                )
                for content, label in (
                    ('{"lockfileVersion":3,"packages":[]}', 'nonobject-packages'),
                    ('{"lockfileVersion":3,"packages":{"":[]}}', 'nonobject-root'),
                )
            ),
            *(
                pytest.param(
                    '{}',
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
    def test_dependency_shapes_and_lockfile_contracts(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        manifest: str,
        lockfile: str,
        messages: tuple[str, ...] | None,
    ) -> None:
        """
        Validate dependency shapes and lockfile contracts without running npm.

        Reject non-objects and malformed specifications even when root metadata
        matches; permit matching floating ranges without resolving them.
        Reject numeric version lookalikes while accepting both supported
        formats. Preserve document/version/packages-root validation precedence,
        complete diagnostics, ordered reads, and every consumer byte.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Per-test temporary directory supplied by pytest.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        manifest : str
            Manifest text with runtime, development, or optional dependencies.
        lockfile : str
            Matching dependency declarations or malformed document, root,
            or version data.
        messages : tuple[str, ...] or None
            Exact ordered diagnostic details, an empty tuple for success, or
            None for a complete JSON error obtained independently from input.
        """
        paths = (
            write_file('package.json', manifest),
            write_file('package-lock.json', lockfile),
        )
        if messages is None:
            with pytest.raises(json.JSONDecodeError) as error:
                json.loads(lockfile)
            messages = (str(error.value),)
        before = snapshot_files(tmp_path)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            assert validate(
                SafetyConfig(
                    tmp_path,
                    npm_pairs=(('package.json', 'package-lock.json'),),
                ),
            ) == [
                f'package.json -> package-lock.json: {message}' for message in messages
            ]
        assert read.call_args_list == [call(path, 'utf-8') for path in paths]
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
        'root_matches,resolved_matches,messages',
        (
            (True, True, ()),
            (False, True, ('root {group} differs',)),
            (True, False, ('resolved lib differs from {spec}',)),
            (
                False,
                False,
                ('root {group} differs', 'resolved lib differs from {spec}'),
            ),
        ),
    )
    def test_metadata_drift(
        self,
        tmp_path: Path,
        write_file: FileWriter,
        group: str,
        spec: str,
        root_matches: bool,
        resolved_matches: bool,
        messages: tuple[str, ...],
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
        messages : tuple[str, ...]
            Independent complete diagnostic templates in required order,
            including simultaneous root/resolved drift.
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
        assert failures == [
            f'{label}: {message.format(group=group, spec=spec)}' for message in messages
        ]
        assert snapshot_files(tmp_path) == before


# !SECTION
