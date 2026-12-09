"""
:mod:`tests.unit.checks.test_u_apple_project` module.

Unit tests for :mod:`popo.checks.apple_project`.

Notes
-----
Verify native project membership and target reference integrity.
"""

from pathlib import Path

import pytest

from popo.checks import apple_project
from popo.checks._openstep import parse_project
from popo.checks._xcode import mapping
from popo.config.apple_contracts import load_contract_config
from tests.support.apple_contracts import write_project
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestAppleProject:
    """Keep native graph relationships and target aliases structural."""

    @pytest.mark.parametrize(
        'pointer,value,message',
        (
            (
                ('rootObject',),
                'MISSING',
                'an input is missing, unsafe, malformed, or unreadable',
            ),
            (('objects', 'ROOT', 'isa'), 'PBXGroup', 'missing root project'),
            (
                ('objects', 'ROOT', 'targets'),
                ['APP', 'APP', 'TEST'],
                'ambiguous native target',
            ),
            (
                ('objects', 'ROOT', 'targets'),
                {'APP': 'APP', 'TEST': 'TEST'},
                'invalid root target references',
            ),
            (
                ('objects', 'APP', 'productReference'),
                'MISSING',
                'an input is missing, unsafe, malformed, or unreadable',
            ),
            (
                ('objects', 'PRODUCT', 'isa'),
                'PBXGroup',
                'invalid target product reference',
            ),
            (
                ('objects', 'APP', 'fileSystemSynchronizedGroups'),
                [],
                'required synchronized source/resource membership is missing',
            ),
            (
                ('objects', 'APP', 'fileSystemSynchronizedGroups'),
                {'SOURCES': 'SOURCES'},
                'invalid synchronized group list',
            ),
            (
                ('objects', 'SOURCES', 'path'),
                'Elsewhere',
                'required synchronized source/resource membership is missing',
            ),
            (
                ('objects', 'SOURCES', 'isa'),
                'PBXGroup',
                'invalid synchronized group reference',
            ),
            (('objects', 'TEST', 'name'), 'Example', 'ambiguous native target'),
        ),
    )
    def test_graph_drift_fails(
        self,
        apple_consumer: Path,
        pointer: tuple[str, ...],
        value: object,
        message: str,
    ) -> None:
        """
        Reject broken membership and native target aliases.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Disposable native project.
        pointer : tuple[str, ...]
            Object-graph location to replace.
        value : object
            Invalid fixture value; never a real consumer setting.
        message : str
            Complete owned rejection reason, excluding the command prefix.
        """
        document = mapping(
            parse_project(
                (apple_consumer / 'Example.xcodeproj/project.pbxproj').read_text(
                    encoding='utf-8',
                ),
            ),
        )
        target = document
        for key in pointer[:-1]:
            target = mapping(target[key])
        target[pointer[-1]] = value
        write_project(apple_consumer, document)
        before = snapshot_files(apple_consumer)
        assert apple_project.validate(
            load_contract_config(apple_consumer, 'apple-project'),
        ) == [f'apple-project: {message}']
        assert snapshot_files(apple_consumer) == before


# !SECTION
