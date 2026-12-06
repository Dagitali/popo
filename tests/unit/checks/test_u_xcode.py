"""
:mod:`tests.unit.checks.test_u_xcode` module.

Verify native configuration lookup order, identity, and ambiguity handling.
"""

from copy import deepcopy

import pytest

from popo.checks._xcode import configuration_settings

# SECTION: TESTS


class TestProjectConfigurationSelection:
    """Keep native configuration lookup ordered and ambiguity-aware."""

    @pytest.mark.parametrize(
        ('names', 'selected', 'expected'),
        (
            pytest.param(
                ('Debug', 'Release'),
                ('Release', 'Debug'),
                (1, 0),
                id='order',
            ),
            pytest.param(('Debug', 'Debug'), ('Debug',), None, id='selected-duplicate'),
            pytest.param(
                ('Debug', 'Release', 'Release'),
                ('Debug',),
                (0,),
                id='unselected-duplicate',
            ),
            pytest.param(('Debug', []), ('Debug',), (0,), id='unselected-list-name'),
            pytest.param(('Debug', {}), ('Debug',), (0,), id='unselected-mapping-name'),
            pytest.param(('Debug',), ('Release',), None, id='missing-selection'),
        ),
    )
    def test_native_configuration_selection(
        self,
        names: tuple[object, ...],
        selected: tuple[str, ...],
        expected: tuple[int, ...] | None,
    ) -> None:
        """
        Preserve selection order and native identities when indexing names.

        Parameters
        ----------
        names : tuple[object, ...]
            Literal configuration names, including malformed unselected names.
        selected : tuple[str, ...]
            Requested names in consumer-defined result order.
        expected : tuple[int, ...] | None
            Expected source-object indices, or None for missing or ambiguous
            names.
        """
        configs = {
            str(index): {
                'isa': 'XCBuildConfiguration',
                'name': name,
                'buildSettings': {'index': index},
            }
            for index, name in enumerate(names)
        }
        project = {
            'rootObject': 'project',
            'objects': configs
            | {
                'project': {'isa': 'PBXProject', 'buildConfigurationList': 'list'},
                'list': {
                    'isa': 'XCConfigurationList',
                    'buildConfigurations': list(configs),
                },
            },
        }
        before = deepcopy(project)
        if expected is None:
            with pytest.raises(
                ValueError,
                match='^expected one named build configuration$',
            ):
                configuration_settings(project, '', selected)
        else:
            actual = configuration_settings(project, '', selected)
            assert actual == [{'index': index} for index in expected]
            assert all(
                item is configs[str(index)]['buildSettings']
                for item, index in zip(actual, expected, strict=True)
            )
        assert project == before


# !SECTION
