"""
:mod:`popo.checks.automation` module.

Validate configured automation contracts without execution or network access.
"""

import json
import re
from functools import cache
from pathlib import Path

import yaml

from ..config.automation import AutomationConfig
from ._yaml import mapping_nodes, read_mapping, require_mapping
from .actions import is_pinned

# SECTION: PROTECTED FUNCTIONS


def _automation_paths(
    config: AutomationConfig,
) -> tuple[dict[Path, str], list[str]]:
    """
    Discover categorized automation inputs without losing independent findings.

    Parameters
    ----------
    config : AutomationConfig
        Consumer root and ordered workflow/action/template/YAML patterns.

    Returns
    -------
    tuple[dict[pathlib.Path, str], list[str]]
        Deduplicated paths in discovery order, plus missing-pattern, category
        conflict and redacted discovery-error findings. The first category
        assigned to a path wins. Failed patterns do not stop later patterns.

    Notes
    -----
    Discover files only; containment and contents are checked separately.
    Glob iteration and file-inspection OSError/ValueError failures become
    findings without exposing exception text or executing consumer code.
    """
    failures: list[str] = []
    paths: dict[Path, str] = {}
    for kind, patterns in (
        ('workflow', config.workflow_globs),
        ('action', config.action_globs),
        ('template', config.template_globs),
        ('yaml', config.yaml_globs),
    ):
        for pattern in patterns:
            try:
                matches = sorted(p for p in config.root.glob(pattern) if p.is_file())
            except (OSError, ValueError):
                failures.append(f'cannot discover automation files: {pattern}')
                continue
            if not matches:
                failures.append(f'no automation files match: {pattern}')
            for path in matches:
                if path in paths and paths[path] != kind:
                    failures.append(f'{path}: conflicting automation categories')
                else:
                    paths[path] = kind
    return paths, failures


def _call(
    node: dict[str, object],
    target: dict[str, object],
    workflow: bool,
) -> None:
    """
    Validate supplied inputs against a local action or workflow contract.

    Parameters
    ----------
    node : dict[str, object]
        Caller mapping with optional ``with`` inputs.
    target : dict[str, object]
        Action document or workflow_call mapping with optional ``inputs``.
    workflow : bool
        Whether declarations require workflow input types and supplied values
        must match string, boolean, or number types.

    Raises
    ------
    ValueError
        If input tables or declarations are not mappings, supplied names are
        unknown, required inputs lack values and defaults, or workflow input
        types or supplied values are invalid.

    Notes
    -----
    Validate without mutating either mapping. Strings containing ``${{`` skip
    supplied-value type checks; expressions are not evaluated. Action inputs
    receive name/required checks without workflow type enforcement. A required
    input with a declared default may be omitted. Errors propagate here and
    become per-file diagnostics in :func:`~popo.checks.automation.validate`.
    """
    declared = require_mapping(target.get('inputs', {}), 'inputs')
    supplied = require_mapping(node.get('with', {}), 'with')
    if unknown := supplied.keys() - declared.keys():
        raise ValueError(f'unknown inputs: {sorted(unknown)}')
    for name, declaration in declared.items():
        spec = require_mapping(declaration, f'input {name}')
        if (
            spec.get('required') is True
            and 'default' not in spec
            and name not in supplied
        ):
            raise ValueError(f'missing required input: {name}')
        if workflow and spec.get('type') not in ('string', 'boolean', 'number'):
            raise ValueError(f'invalid workflow input type: {name}')
    for name, value in supplied.items():
        if isinstance(value, str) and '${{' in value:
            continue
        spec = require_mapping(declared[name], f'input {name}')
        kind = spec.get('type') if workflow else None
        valid = (
            kind is None
            or (kind == 'string' and isinstance(value, str))
            or (kind == 'boolean' and type(value) is bool)
            or (kind == 'number' and type(value) in (int, float))
        )
        if not valid:
            raise ValueError(f'wrong type for input: {name}')


def _composite(
    data: dict[str, object],
) -> None:
    """
    Validate action metadata and the supported composite-step structure.

    Parameters
    ----------
    data : dict[str, object]
        Parsed action document containing name, description, and runs settings.

    Raises
    ------
    ValueError
        If name or description is not a nonempty string, runs is not a mapping,
        composite steps are not a nonempty list of mappings, a step does not
        contain exactly one of run/uses, or a run step lacks a nonempty shell.

    Notes
    -----
    Non-composite runtimes return after validating name, description, and the
    runs mapping. This helper does not validate the complete action schema or
    execute steps. It does not mutate ``data``;
    :func:`~popo.checks.automation.validate` converts its errors into per-file
    diagnostics.
    """
    for key in ('name', 'description'):
        if not isinstance(data.get(key), str) or not data[key]:
            raise ValueError(f'action needs {key}')
    runs = require_mapping(data.get('runs'), 'runs')
    if runs.get('using') != 'composite':
        # Other action runtimes are outside composite structural validation.
        return
    steps = runs.get('steps')
    if not isinstance(steps, list) or not steps:
        raise ValueError('composite steps must be a nonempty list')
    for item in steps:
        step = require_mapping(item, 'step')
        if ('run' in step) == ('uses' in step):
            raise ValueError('composite step needs exactly one of run/uses')
        if 'run' in step and (
            not isinstance(step.get('shell'), str) or not step['shell']
        ):
            raise ValueError('composite run step needs shell')


def _inside(
    root: Path,
    path: Path,
) -> Path:
    """
    Resolve a path and require it to remain within the resolved root.

    Parameters
    ----------
    root : pathlib.Path
        Repository boundary, resolved before comparison.
    path : pathlib.Path
        Path to resolve, including any symlinks. Relative paths are based on
        the process working directory, not implicitly joined to root.

    Returns
    -------
    pathlib.Path
        Resolved absolute path equal to root or below it.

    Raises
    ------
    ValueError
        If the resolved path lies outside the resolved root.
    OSError
        If path resolution fails, including a symlink loop.

    Notes
    -----
    Resolution does not require the target to exist. This containment check
    does not establish file type, readability, or a general filesystem sandbox.
    """
    resolved = path.resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ValueError(f'path escapes repository: {path}')
    return resolved


def _metadata(
    root: Path,
    path: Path,
) -> None:
    """
    Validate the JSON companion of an automation template.

    Parameters
    ----------
    root : pathlib.Path
        Repository boundary for the companion file.
    path : pathlib.Path
        Template path whose final suffix is replaced with .properties.json.

    Raises
    ------
    ValueError
        If the companion escapes root, is not a mapping, lacks nonempty string
        name/description fields, or has invalid categories/filePatterns arrays.
    json.JSONDecodeError
        If the companion contains invalid JSON.
    OSError, UnicodeError
        If path resolution, reading, or UTF-8 decoding fails. Reading is
        independent of the execution environment's default text encoding.
    re.PatternError
        If a filePatterns entry is not a valid regular expression.

    Notes
    -----
    Missing optional arrays default to empty lists. Compile patterns without
    matching files, evaluating automation, or changing either file. These
    errors propagate here and are converted into diagnostics by
    :func:`~popo.checks.automation.validate`.
    """
    metadata = _inside(root, path.with_suffix('.properties.json'))
    doc = require_mapping(
        json.loads(metadata.read_text(encoding='utf-8')),
        'template metadata',
    )
    for key in ('name', 'description'):
        if not isinstance(doc.get(key), str) or not doc[key]:
            raise ValueError(f'template metadata needs {key}')
    for key in ('filePatterns', 'categories'):
        values = doc.get(key, [])
        if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
            raise ValueError(f'{key} must be an array of strings')
        if key == 'filePatterns':
            for pattern in values:
                re.compile(pattern)


def _orphan_metadata_findings(
    paths: dict[Path, str],
) -> list[str]:
    """
    Find orphan template companions while retaining independent discoveries.

    Parameters
    ----------
    paths : dict[pathlib.Path, str]
        Selected automation paths and their assigned categories.

    Returns
    -------
    list[str]
        Orphan findings in sorted parent/file order. Parent discovery and
        companion-file inspection errors become redacted findings; later
        parents and metadata files are still inspected when possible.

    Notes
    -----
    Inspect companion names and YAML file existence only, without reading JSON
    contents or executing templates. Full validation invokes this stage;
    pins-only validation skips it.
    """
    failures: list[str] = []
    parents = {path.parent for path, kind in paths.items() if kind == 'template'}
    for parent in sorted(parents):
        try:
            metadata_files = sorted(parent.glob('*.properties.json'))
        except (OSError, ValueError):
            failures.append(f'{parent}: cannot discover template metadata')
            continue
        for metadata in metadata_files:
            stem = metadata.name.removesuffix('.properties.json')
            try:
                if not any(
                    (parent / (stem + ext)).is_file() for ext in ('.yml', '.yaml')
                ):
                    failures.append(f'{metadata}: orphan template metadata')
            except (OSError, ValueError):
                failures.append(f'{metadata}: cannot inspect template companion')
    return failures


def _target(
    config: AutomationConfig,
    reference: str,
) -> Path | None:
    """
    Resolve a local or configured self-aliased automation reference.

    Parameters
    ----------
    config : AutomationConfig
        Consumer root and owner/repository aliases for this checkout.
    reference : str
        A ./ or $/ path, an aliased owner/repository/path@revision reference,
        or a reference outside the configured local forms.

    Returns
    -------
    pathlib.Path or None
        Resolved in-root YAML file, or ``None`` for a reference that is neither
        a ./
        path nor a configured alias. Directory targets select exactly one
        action.yml or
        action.yaml file.

    Raises
    ------
    ValueError
        If an aliased reference lacks a single nonempty revision, the resolved
        path escapes root, a directory lacks exactly one action file, or the
        final target is missing or does not have a .yml/.yaml suffix.
    OSError
        If filesystem inspection or path resolution fails.

    Notes
    -----
    Self references resolve against the supplied checkout, without copying
    files or resolving against a consumer workspace. Reject revisions and
    traversal before resolving them. Resolve aliases in configuration order
    against the current checkout. Revision text is parsed but not fetched or
    verified, and pin/placeholder policy is checked separately. Do not parse
    the target's contents or execute it.
    :func:`~popo.checks.automation.validate` converts these errors into per-
    file diagnostics.
    """
    relative: str | None = None
    if reference.startswith('$/'):
        if not is_pinned(reference):
            raise ValueError(f'invalid self-repository reference: {reference}')
        relative = reference[2:]
    elif reference.startswith('./'):
        relative = reference[2:]
    else:
        for alias in config.local_repositories:
            if reference.startswith(alias + '/'):
                location, separator, revision = reference.removeprefix(
                    alias + '/',
                ).partition('@')
                if not separator or not revision or '@' in revision:
                    raise ValueError(f'invalid aliased reference: {reference}')
                relative = location
                break
    if relative is None:
        return None
    path = _inside(config.root, config.root / relative)
    if path.is_dir():
        candidates = [path / 'action.yml', path / 'action.yaml']
        existing = [p for p in candidates if p.is_file()]
        if len(existing) != 1:
            raise ValueError(f'expected one action.yml/action.yaml: {reference}')
        path = _inside(config.root, existing[0])
    if not path.is_file() or path.suffix not in ('.yml', '.yaml'):
        raise ValueError(f'missing local automation target: {reference}')
    return path


# !SECTION


# SECTION: FUNCTIONS


def validate(
    config: AutomationConfig,
    *,
    pins_only: bool = False,
) -> list[str]:
    """
    Report automation contract and reference-pin failures for a consumer.

    Parameters
    ----------
    config : AutomationConfig
        Consumer-owned discovery patterns, self aliases, and template
        exceptions.
    pins_only : bool, optional
        Check parsed uses values and narrowly scoped template placeholders
        only.

    Returns
    -------
    list[str]
        Per-file diagnostics for malformed YAML/JSON, missing or escaping
        targets, input mismatches, composite structure, template metadata, and
        unsafe pins. Configured-pattern discovery and file-inspection errors
        become redacted findings; later patterns and independent files are
        still checked. Read/decode errors become per-file diagnostics. Orphan
        metadata discovery and inspection failures also retain later findings.

    Notes
    -----
    Never execute commands, mutate files, or query remote references. Aliased
    refs describe the current checkout, not the historical commit named by a
    caller. Expressions are not evaluated. This is not a full GitHub schema
    validator. Generic pin rules are shared with check-github-actions-pins.
    Placeholder refs are exempt only in templates with configured self aliases
    and existing targets.
    """
    read = cache(read_mapping)
    paths, failures = _automation_paths(config)
    for path, kind in paths.items():
        try:
            _inside(config.root, path)
            data = read(path)
            if not pins_only:
                if kind == 'action':
                    _composite(data)
                if kind == 'template':
                    _metadata(config.root, path)
            if kind == 'yaml':
                continue
            for node in mapping_nodes(data):
                if 'uses' not in node:
                    continue
                reference = node['uses']
                if not isinstance(reference, str):
                    raise ValueError('uses must be a string')
                target = _target(config, reference)
                placeholder = (
                    kind == 'template'
                    and target is not None
                    and any(
                        reference.startswith(alias + '/')
                        for alias in config.local_repositories
                    )
                    and reference.rpartition('@')[2] in config.template_placeholder_refs
                )
                if not placeholder and not is_pinned(reference):
                    raise ValueError(
                        f'remote action must use a full commit SHA: {reference}',
                    )
                if target is not None and not pins_only:
                    doc = read(target)
                    workflow = target.name not in ('action.yml', 'action.yaml')
                    if workflow:
                        events = require_mapping(doc.get('on'), 'workflow on')
                        if 'workflow_call' not in events:
                            raise ValueError(f'target lacks workflow_call: {reference}')
                        event = events['workflow_call']
                        doc = require_mapping(
                            {} if event is None else event,
                            'workflow_call',
                        )
                    _call(node, doc, workflow)
        except (
            OSError,
            UnicodeError,
            ValueError,
            yaml.YAMLError,
            re.PatternError,
        ) as error:
            failures.append(f'{path}: {error}')
    if not pins_only:
        failures.extend(_orphan_metadata_findings(paths))
    return failures


# !SECTION
