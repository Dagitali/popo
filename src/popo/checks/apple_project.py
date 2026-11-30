"""
:mod:`popo.checks.apple_project` module.

Validate Xcode membership, conditional settings, schemes, and test plans
offline.
"""

from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from ..config.apple_contracts import AppleContractConfig
from ._apple_inputs import (
    ContractViolation,
    checked,
    discover,
    json_input,
    read_bytes,
    xml_input,
)
from ._openstep import parse_project
from ._swift_syntax import nodes, parse
from ._xcode import mapping

# SECTION: PROTECTED FUNCTIONS


def _settings(
    project: dict[str, Any],
    targets: dict[str, Any],
    rules: list[dict[str, Any]],
) -> None:
    """
    Compare conditional settings in every actual target configuration.

    Parameters
    ----------
    project : dict[str, Any]
        Parsed native object graph.
    targets : dict[str, Any]
        Native target names mapped to object identifiers and definitions.
    rules : list[dict[str, Any]]
        Consumer-selected token conditions and literal expected values.

    Raises
    ------
    ValueError, KeyError, TypeError
        Configurations, conditions, or literal expectations are invalid.
    """
    objects = project['objects']
    for rule in rules:
        target = targets[rule['target']][1]
        listing = objects[target['buildConfigurationList']]
        checked(
            listing.get('isa') == 'XCConfigurationList',
            'invalid configuration list',
        )
        references = listing['buildConfigurations']
        checked(
            isinstance(references, list) and bool(references),
            'missing target configurations',
        )
        names = set()
        for identity in references:
            config = objects[identity]
            checked(
                config.get('isa') == 'XCBuildConfiguration',
                'invalid build configuration',
            )
            name = config['name']
            checked(
                isinstance(name, str) and bool(name) and name not in names,
                'ambiguous configuration name',
            )
            names.add(name)
            settings = mapping(config['buildSettings'])
            flags = settings.get(rule['condition']['setting'], '')
            if isinstance(flags, str):
                flags = flags.split()
            checked(
                isinstance(flags, list)
                and all(isinstance(item, str) for item in flags),
                'invalid condition tokens',
            )
            expected = (
                rule['enabled']
                if rule['condition']['token'] in flags
                else rule['disabled']
            )
            checked(
                all(
                    type(settings.get(key)) is type(value)
                    and settings.get(key) == value
                    for key, value in expected.items()
                ),
                'conditional build settings differ',
            )


def _swift_members(
    root: Path,
    patterns: list[str],
) -> tuple[set[str], dict[str, set[str]]]:
    """
    Collect declared suites and directly owned methods, including extensions.

    Parameters
    ----------
    root : pathlib.Path
        Consumer boundary.
    patterns : list[str]
        Explicit Swift test-source globs.

    Returns
    -------
    tuple[set[str], dict[str, set[str]]]
        Declared suite names and their directly declared/extended method names.
        Comments, strings, unrelated classes, and nested functions do not
        count.

    Raises
    ------
    OSError, ValueError, UnicodeError
        A configured source selection is empty, unsafe, or unreadable.
    """
    declared: set[str] = set()
    members: dict[str, set[str]] = {}
    for path in discover(root, patterns):
        parsed = parse(
            read_bytes(root, path.relative_to(root).as_posix()).decode('utf-8'),
        )
        for node in nodes(parsed.root):
            if node.type == 'class_declaration':
                name = node.child_by_field_name('name')
                if name is not None:
                    identity = (
                        parsed.source[name.start_byte : name.end_byte]
                        .decode()
                        .strip('`')
                    )
                    if any(
                        child.type in ('class', 'struct', 'actor')
                        for child in node.children
                    ):
                        declared.add(identity)
            if node.type != 'function_declaration':
                continue
            owner = node.parent
            while owner is not None and owner.type not in (
                'class_declaration',
                'function_declaration',
            ):
                owner = owner.parent
            if owner is None or owner.type != 'class_declaration':
                continue
            name = node.child_by_field_name('name')
            target = owner.child_by_field_name('name')
            if name is not None and target is not None:
                identity = (
                    parsed.source[target.start_byte : target.end_byte]
                    .decode()
                    .strip('`')
                )
                member = (
                    parsed.source[name.start_byte : name.end_byte].decode().strip('`')
                )
                members.setdefault(identity, set()).add(member)
    return declared, members


def _targets(
    project: dict[str, Any],
    selected: dict[str, list[str]],
) -> dict[str, Any]:
    """
    Resolve root-owned native targets and selected synchronized memberships.

    Parameters
    ----------
    project : dict[str, Any]
        Strictly parsed OpenStep project mapping.
    selected : dict[str, list[str]]
        Consumer target names and required synchronized group paths.

    Returns
    -------
    dict[str, Any]
        Native target names mapped to identifiers and their object definitions.

    Raises
    ------
    ValueError, KeyError, TypeError
        Native references, products, target names, or required groups are
        invalid.
    """
    objects = mapping(project['objects'])
    owner = objects[project['rootObject']]
    checked(owner.get('isa') == 'PBXProject', 'missing root project')
    result = {}
    references = owner['targets']
    checked(
        isinstance(references, list) and bool(references),
        'invalid root target references',
    )
    for identity in references:
        target = objects[identity]
        if target.get('isa') != 'PBXNativeTarget':
            continue
        name = target['name']
        checked(
            isinstance(name, str) and bool(name) and name not in result,
            'ambiguous native target',
        )
        result[name] = (identity, target)
    for name, groups in selected.items():
        checked(name in result, 'required target is missing')
        target = result[name][1]
        checked(
            objects[target['productReference']].get('isa') == 'PBXFileReference',
            'invalid target product reference',
        )
        actual = []
        groups_refs = target['fileSystemSynchronizedGroups']
        checked(isinstance(groups_refs, list), 'invalid synchronized group list')
        for identity in groups_refs:
            group = objects[identity]
            checked(
                group.get('isa') == 'PBXFileSystemSynchronizedRootGroup',
                'invalid synchronized group reference',
            )
            actual.append(group['path'])
        checked(
            set(groups) <= set(actual),
            'required synchronized source/resource membership is missing',
        )
    return result


# !SECTION


# SECTION: FUNCTIONS


def validate(
    config: AppleContractConfig,
) -> list[str]:
    """
    Validate configured native contracts with no Xcode or consumer execution.

    Parameters
    ----------
    config : AppleContractConfig
        Schema-validated project rules and confined consumer boundary.

    Returns
    -------
    list[str]
        Relative, value-redacted project findings. Invalid data fails closed;
        validation never modifies projects or evaluates build settings.
    """
    rules, root = config.rules, config.root
    try:
        project = mapping(
            parse_project(read_bytes(root, rules['project']).decode('utf-8')),
        )
        targets = _targets(project, rules['targets'])
        _settings(project, targets, rules.get('settings-rules', []))
        container = 'container:' + str(Path(rules['project']).parent.as_posix())
        schemes = discover(root, rules.get('schemes', []))
        documents = {}
        for path in schemes:
            label = path.relative_to(root).as_posix()
            document = xml_input(root, label)
            documents[label] = document
            checked(document.tag == 'Scheme', 'invalid scheme root')
            for reference in document.iter('BuildableReference'):
                identity = reference.attrib['BlueprintIdentifier']
                checked(
                    identity in project['objects']
                    and project['objects'][identity].get('isa') == 'PBXNativeTarget',
                    'broken scheme target reference',
                )
                target = project['objects'][identity]
                checked(
                    reference.get('BlueprintName', target['name']) == target['name'],
                    'scheme target name differs',
                )
                checked(
                    reference.get('ReferencedContainer', container) == container,
                    'scheme references another project',
                )
        for requirement in rules.get('scheme-arguments', []):
            checked(
                requirement['path'] in documents,
                'argument rule refers to an unselected scheme',
            )
            action = documents[requirement['path']].find('TestAction')
            checked(action is not None, 'scheme has no test action')
            assert action is not None
            actual = {
                item.get('argument')
                for item in action.iter('CommandLineArgument')
                if item.get('isEnabled') == 'YES'
            }
            checked(
                set(requirement['arguments']) <= actual,
                'required disposable test-host arguments are missing',
            )
        sources = {
            name: _swift_members(root, patterns)
            for name, patterns in rules.get('test-sources', {}).items()
        }
        for path in discover(root, rules.get('test-plans', [])):
            plan = json_input(root, path.relative_to(root).as_posix())
            checked(
                isinstance(plan['testTargets'], list) and bool(plan['testTargets']),
                'missing test-plan targets',
            )
            seen = set()
            for item in plan['testTargets']:
                target = item['target']
                name = target['name']
                checked(
                    name in targets and targets[name][0] == target['identifier'],
                    'broken test-plan target reference',
                )
                checked(name not in seen, 'duplicate test-plan target')
                seen.add(name)
                checked(
                    target.get('containerPath', container) == container,
                    'test plan references another project',
                )
                if name not in sources:
                    continue
                declared, members = sources[name]
                for key in ('selectedTests', 'skippedTests'):
                    selections = item.get(key, [])
                    checked(
                        isinstance(selections, list)
                        and all(isinstance(selection, str) for selection in selections),
                        'invalid test-plan selections',
                    )
                    for selection in selections:
                        suite, _, method = selection.partition('/')
                        checked(
                            suite in declared,
                            'unknown selected or skipped test suite',
                        )
                        checked(
                            not method
                            or method.removesuffix('()') in members.get(suite, set()),
                            'unknown selected or skipped test method',
                        )
    except ContractViolation as error:
        return [f'apple-project: {error}']
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        UnicodeError,
        RecursionError,
        ET.ParseError,
    ):
        return ['apple-project: an input is missing, unsafe, malformed, or unreadable']
    return []


# !SECTION
