"""
:mod:`tests.unit.checks.test_u_xcode` module.

Unit tests for :mod:`popo.checks._xcode`.

Notes
-----
Verify native configuration lookup order, identity, and ambiguity handling.
"""

from contextlib import nullcontext
from copy import deepcopy

import pytest

from popo.checks._xcode import configuration_settings

# SECTION: TESTS


class TestProjectConfigurationSelection:
    """Keep native configuration lookup ordered and ambiguity-aware."""

    #: Exact selection rejects extra, malformed, or duplicate references.
    SET_ERROR = 'configuration set differs'

    @pytest.mark.parametrize('target', ('', 'Sample'), ids=('project', 'target'))
    @pytest.mark.parametrize('exact', (False, True), ids=('subset', 'exact'))
    @pytest.mark.parametrize(
        'names,selected,expected,exact_error',
        (
            pytest.param(
                ('Debug', 'Release'),
                ('Release', 'Debug'),
                (1, 0),
                None,
                id='order',
            ),
            pytest.param(
                ('Debug', 'Debug'),
                ('Debug',),
                None,
                SET_ERROR,
                id='selected-duplicate',
            ),
            pytest.param(
                ('Debug', 'Release', 'Release'),
                ('Debug',),
                (0,),
                SET_ERROR,
                id='unselected-duplicate',
            ),
            pytest.param(
                ('Debug', []),
                ('Debug',),
                (0,),
                SET_ERROR,
                id='unselected-list-name',
            ),
            pytest.param(
                ('Debug', {}),
                ('Debug',),
                (0,),
                SET_ERROR,
                id='unselected-mapping-name',
            ),
            pytest.param(
                ('Debug',),
                ('Release',),
                None,
                SET_ERROR,
                id='missing-selection',
            ),
            pytest.param(
                ('Debug', 'Release'),
                ('Debug',),
                (0,),
                SET_ERROR,
                id='unselected-unique',
            ),
        ),
    )
    def test_native_configuration_selection(
        self,
        names: tuple[object, ...],
        selected: tuple[str, ...],
        expected: tuple[int, ...] | None,
        exact_error: str | None,
        target: str,
        exact: bool,
    ) -> None:
        """
        Preserve selection order and native identities when indexing names.

        Root-project and named-target lookups share the same setting contract.
        Exact matching rejects extra, malformed, or repeated references; subset
        selection ignores unselected names. Never inspect unrelated target
        configuration lists or mutate any input object.

        Parameters
        ----------
        names : tuple[object, ...]
            Literal configuration names, including malformed unselected names.
        selected : tuple[str, ...]
            Requested names in consumer-defined result order.
        expected : tuple[int, ...] | None
            Expected source-object indices, or None for missing or ambiguous
            names under subset selection.
        exact_error : str or None
            Complete strict-selection diagnostic, or None for an exact match.
        target : str
            Native target name, or an empty string selecting the root project.
        exact : bool
            Whether to require exactly the selected configuration set.
        """
        configs = {
            str(index): {
                'isa': 'XCBuildConfiguration',
                'name': name,
                'buildSettings': {'index': index},
            }
            for index, name in enumerate(names)
        }
        objects: dict[str, object] = {
            **configs,
            'project': {'isa': 'PBXProject', 'buildConfigurationList': 'list'},
            'list': {
                'isa': 'XCConfigurationList',
                'buildConfigurations': list(configs),
            },
        }
        if target:
            objects |= {
                'other': {
                    'isa': 'PBXNativeTarget',
                    'name': 'Other',
                    'buildConfigurationList': 'absent',
                },
                'target': {
                    'isa': 'PBXNativeTarget',
                    'name': 'Sample',
                    'buildConfigurationList': 'list',
                },
                'unrelated': None,
            }
        project = {'rootObject': 'project', 'objects': objects}
        before = deepcopy(project)
        error = exact_error if exact else None
        if not exact and expected is None:
            error = 'expected one named build configuration'
        with pytest.raises(ValueError) if error else nullcontext() as raised:
            actual = configuration_settings(project, target, selected, exact=exact)
            if raised is None:
                assert expected is not None
                assert actual == [{'index': index} for index in expected]
                assert all(
                    item is configs[str(index)]['buildSettings']
                    for item, index in zip(actual, expected, strict=True)
                )
        if raised is not None:
            assert str(raised.value) == error
        assert project == before


# !SECTION
