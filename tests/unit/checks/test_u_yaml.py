"""
:mod:`tests.unit.checks.test_u_yaml` module.

Unit tests for :mod:`popo.checks._yaml`.

Notes
-----
Verify safe YAML parsing, traversal order, cycles and deep structures.
"""

from dataclasses import dataclass

import pytest
import yaml

from popo.checks._yaml import mapping_nodes, parse_mapping, read_mapping
from tests.support.files import FileWriter

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class YamlParser:
    """
    Select an independent parsing boundary without shared mutable state.

    Attributes
    ----------
    writer : FileWriter or None
        Writer owning an isolated consumer input, or None for in-memory text.

    Notes
    -----
    Construction performs no I/O. File parsing writes trusted scenario text
    to ci.yml before checking that the reader preserves its bytes on success
    or failure. Neither interface executes source or automation commands.
    """

    writer: FileWriter | None = None

    def __call__(
        self,
        source: str,
        *,
        label: str = 'document',
    ) -> dict[str, object]:
        """
        Parse YAML text or write and parse an isolated scenario input.

        Parameters
        ----------
        source : str
            Decoded YAML scenario text to inspect without executing it.
        label : str, optional
            Mapping label passed unchanged to either native parser interface.

        Returns
        -------
        dict[str, object]
            Parsed mapping retaining native objects and cyclic alias identity.

        Notes
        -----
        Native parse and file errors propagate. File-byte preservation is
        asserted even when parsing fails; changed bytes raise AssertionError.
        """
        if self.writer is None:
            return parse_mapping(source, label=label)
        path = self.writer('ci.yml', source)
        before = path.read_bytes()
        try:
            return read_mapping(path, label=label)
        finally:
            assert path.read_bytes() == before


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(
    name='parse_yaml',
    params=('text', 'file'),
)
def parse_yaml_fixture(
    request: pytest.FixtureRequest,
    write_file: FileWriter,
) -> YamlParser:
    """
    Select a parsing boundary with an independent input per scenario.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Pytest request carrying the selected fixture parameter.
    write_file : FileWriter
        Fixture writing UTF-8 files beneath the temporary consumer root.

    Returns
    -------
    YamlParser
        Callable selecting text parsing or writing/parsing YAML within the
        temporary consumer, with file-byte preservation checked on every call.
    """
    return YamlParser(write_file if request.param == 'file' else None)


# !SECTION


# SECTION: TESTS


class TestMappingTraversal:
    """
    Cover mapping traversal.

    Preserve deterministic traversal without recursion or alias duplication.
    """

    @pytest.mark.parametrize('container', ('mapping', 'sequence'))
    def test_deep_containers(
        self,
        container: str,
    ) -> None:
        """
        Visit mappings beyond Python's recursion limit without recursive calls.

        Parameters
        ----------
        container : str
            Container syntax used to surround the scenario input.
        """
        leaf: dict[str, object] = {'uses': './action'}
        value: object = leaf
        for _ in range(2500):
            value = {'child': value} if container == 'mapping' else [value]
        nodes = list(mapping_nodes(value))
        assert nodes[-1] is leaf
        assert len(nodes) == (2501 if container == 'mapping' else 1)

    def test_order_and_shared_seen_set(self) -> None:
        """
        Verify order and shared seen set.

        Keep depth-first order, shared-container deduplication and caller
        state.
        """
        first: dict[str, object] = {'name': 'first'}
        last: dict[str, object] = {'name': 'last'}
        root: dict[str, object] = {'children': [first, first, last]}
        root['cycle'] = root
        seen: set[int] = set()
        assert [id(node) for node in mapping_nodes(root, seen)] == [
            id(root),
            id(first),
            id(last),
        ]
        assert list(mapping_nodes(root, seen)) == []
        assert {id(root), id(root['children']), id(first), id(last)} <= seen

    @pytest.mark.parametrize('container', ('mapping', 'sequence'))
    def test_partial_consumption_tracks_only_reached_containers(
        self,
        container: str,
    ) -> None:
        """
        Retain native identities and caller state while traversal is paused.

        Parameters
        ----------
        container : str
            Whether siblings belong to a mapping or sequence.
        """
        first: dict[str, object] = {'name': 'first'}
        last: dict[str, object] = {'name': 'last'}
        root: dict[str, object] | list[object] = (
            {'first': first, 'last': last} if container == 'mapping' else [first, last]
        )
        seen: set[int] = set()
        traversal = mapping_nodes(root, seen)
        if container == 'mapping':
            assert next(traversal) is root
        assert next(traversal) is first
        assert seen == {id(root), id(first)}
        assert next(traversal) is last
        assert list(traversal) == []
        assert seen == {id(root), id(first), id(last)}
        assert root == (
            {'first': first, 'last': last} if container == 'mapping' else [first, last]
        )

    @pytest.mark.parametrize('container', ('mapping', 'sequence'))
    def test_previsited_shared_containers_skip_their_descendants(
        self,
        container: str,
    ) -> None:
        """
        Skip caller-visited aliases without suppressing independent siblings.

        Parameters
        ----------
        container : str
            Container variant shared between two parent paths.
        """
        hidden: dict[str, object] = {'name': 'hidden'}
        shared: dict[str, object] | list[object] = (
            {'child': hidden} if container == 'mapping' else [hidden]
        )
        visible: dict[str, object] = {'name': 'visible'}
        root: dict[str, object] = {
            'first': shared,
            'second': [shared, visible],
        }
        root['cycle'] = root
        seen = {id(shared)}
        assert [id(node) for node in mapping_nodes(root, seen)] == [
            id(root),
            id(visible),
        ]
        assert id(hidden) not in seen
        assert {id(root), id(shared), id(root['second']), id(visible)} == seen

    @pytest.mark.parametrize('value', (None, False, 0, '', 'PRIVATE', (), set()))
    def test_scalars_do_not_change_caller_state(
        self,
        value: object,
    ) -> None:
        """
        Ignore values outside the mapping/list traversal contract.

        Parameters
        ----------
        value : object
            Scalar or unsupported container that supplies no mapping nodes.
        """
        seen = {123}
        assert list(mapping_nodes(value, seen)) == []
        assert seen == {123}


class TestYamlSnapshots:
    """Keep text and file parsing under the same safe mapping contract."""

    @pytest.mark.parametrize('label', ('document', 'workflow'))
    @pytest.mark.parametrize(
        'source,error,message',
        (
            ('', ValueError, '{label} must be a mapping'),
            ('[]', ValueError, '{label} must be a mapping'),
            ('null', ValueError, '{label} must be a mapping'),
            ('a: 1\na: 2', ValueError, 'duplicate YAML key: a'),
            ('1: value', ValueError, 'YAML mapping keys must be strings'),
            ('child: {a: 1, a: 2}', ValueError, 'duplicate YAML key: a'),
            ('child: {1: value}', ValueError, 'YAML mapping keys must be strings'),
            ('[', yaml.YAMLError, None),
            ('!!python/object:builtins.object {}', yaml.YAMLError, None),
        ),
    )
    def test_invalid_inputs(
        self,
        parse_yaml: YamlParser,
        source: str,
        label: str,
        error: type[ValueError | yaml.YAMLError],
        message: str | None,
    ) -> None:
        """
        Reject unsafe, malformed or non-mapping inputs with either interface.

        Label shape errors consistently through both parsing interfaces; key
        validation and native parser details remain independent of the label.

        Parameters
        ----------
        parse_yaml : YamlParser
            Independent text or file parser retaining the same safe contract.
        source : str
            Decoded input text to inspect without executing it.
        label : str
            Mapping name retained in shape errors by either parser interface.
        error : type[ValueError] or type[yaml.YAMLError]
            Expected owned validation or native parser exception class.
        message : str or None
            Owned error template with an optional label placeholder, or None
            to compare complete native details with the safe-loader oracle.
        """
        if message is None:
            with pytest.raises(error) as native:
                yaml.safe_load(source)
            expected = str(native.value)
        else:
            expected = message.format(label=label)
        with pytest.raises(error) as raised:
            parse_yaml(source, label=label)
        assert str(raised.value) == expected

    @pytest.mark.parametrize(
        'source,expected',
        (
            ('on: push', {'on': 'push'}),
            (
                'enabled: TRUE\ndisabled: FaLsE\nyes: no\nno: yes',
                {'enabled': True, 'disabled': False, 'yes': 'no', 'no': 'yes'},
            ),
        ),
    )
    def test_mapping_inputs(
        self,
        parse_yaml: YamlParser,
        source: str,
        expected: dict[str, object],
    ) -> None:
        """
        Retain workflow event keys and native boolean/string distinctions.

        Parameters
        ----------
        parse_yaml : YamlParser
            Independent text or file parser retaining the same safe contract.
        source : str
            Decoded input text to inspect without executing it.
        expected : dict[str, object]
            Exact mapping whose scalar types must also remain unchanged.
        """
        document = parse_yaml(source)
        assert document == expected
        assert {key: type(value) for key, value in document.items()} == {
            key: type(value) for key, value in expected.items()
        }

    def test_cyclic_alias_identity(
        self,
        parse_yaml: YamlParser,
    ) -> None:
        """
        Safely construct cyclic aliases without replacing native objects.

        Parameters
        ----------
        parse_yaml : YamlParser
            Independent text or file parser retaining the same safe contract.
        """
        document = parse_yaml('a: &a {loop: *a}')
        assert set(document) == {'a'}
        child = document['a']
        assert isinstance(child, dict)
        assert set(child) == {'loop'}
        assert child['loop'] is child


# !SECTION
