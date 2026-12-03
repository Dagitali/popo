"""
:mod:`popo.cli` module.

Command-line interface for popo.
"""

import argparse
import json
import subprocess
import sys
from typing import cast

import yaml

from . import (
    apple_release,
    artifact_report,
    coverage,
    inventory,
    release_draft,
    simulators,
)
from ._commands import NATIVE_HANDLERS, Command
from ._parser import create_parser as create_parser
from .checks import actionlint, apple_ci, hosted, release_evidence
from .checks._apple_inputs import ContractViolation, read_bytes
from .config import ConfigurationError
from .config.apple_ci import load_apple_ci_config
from .config.apple_simulators import load_simulator_profiles
from .config.hosted import load_hosted_config
from .config.release_contracts import load_release_config
from .config.selection import load_plan
from .reporting import CheckResult, report_results
from .support import report

# SECTION: PROTECTED FUNCTIONS


def _apple_artifact_report(args: argparse.Namespace) -> int:
    """
    Emit validated supplied artifact claims without invoking native tools.

    Parameters
    ----------
    args : argparse.Namespace
        Policy/input roots, captured files, verification claim, and overrides.

    Returns
    -------
    int
        Zero with JSON or one with trusted/redacted stderr and empty stdout.
    """
    try:
        document = artifact_report.compose(
            load_release_config(args.root, 'apple-artifact'),
            args.input_root or args.root,
            info=args.info,
            entitlements=args.entitlements,
            signature_details=args.signature_details,
            variant=args.variant,
            signature_verified=args.signature_verified,
            bundle_id=args.bundle_id,
            team=args.team,
            cloud_container=args.cloud_container,
        )
    except ContractViolation as error:
        print(f'error: apple-artifact-report: {error}', file=sys.stderr)
        return 1
    except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError):
        print(
            'error: apple-artifact-report: invalid configuration or captured inputs',
            file=sys.stderr,
        )
        return 1
    print(json.dumps(document, allow_nan=False))
    return 0


def _apple_ci_matrix(
    args: argparse.Namespace,
) -> int:
    """
    Emit validated JSON matrices without environment or native-tool effects.

    Parameters
    ----------
    args : argparse.Namespace
        Consumer root and explicit expanded coverage switch.

    Returns
    -------
    int
        Zero for a JSON document, or one with redacted stderr on input errors.
        Failed resolution emits no partial stdout document.
    """
    try:
        document = apple_ci.resolve(
            load_apple_ci_config(args.root),
            expanded=args.expanded,
        )
    except ContractViolation as error:
        print(f'error: apple-ci-matrix: {error}', file=sys.stderr)
        return 1
    except (ConfigurationError, OSError, ValueError, UnicodeError):
        print(
            'error: apple-ci-matrix: invalid configuration or declarations',
            file=sys.stderr,
        )
        return 1
    print(json.dumps(document))
    return 0


def _apple_release_identity(
    args: argparse.Namespace,
) -> int:
    """
    Emit selected release fields only after complete offline validation.

    Parameters
    ----------
    args : argparse.Namespace
        Consumer root, optional explicit tag and text/JSON format.

    Returns
    -------
    int
        Zero with a complete report, or one with empty stdout and redacted
        stderr. Policy/parser errors never disclose native values or paths.
    """
    try:
        result = apple_release.read_identity(args.root, args.tag)
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        RecursionError,
        OverflowError,
    ):
        print(
            'error: apple-release-identity: invalid configuration or release metadata',
            file=sys.stderr,
        )
        return 1
    if args.format == 'json':
        print(
            json.dumps(
                {
                    'schema_version': 1,
                    'version': result.version,
                    'build': result.build,
                },
            ),
        )
    else:
        print(f'Release identity: {result.version} / build {result.build}')
    return 0


def _apple_simulator_select(
    args: argparse.Namespace,
) -> int:
    """
    Select from explicit inventory JSON with trusted failure diagnostics.

    Parameters
    ----------
    args : argparse.Namespace
        Consumer root, inventory filename or stdin marker, profile, runtime,
        kind, and optional successful empty-result permission.

    Returns
    -------
    int
        Zero with JSON metadata/null, one for invalid input or a required
        missing match. No native tools are invoked and no files are written.
    """
    try:
        profiles = load_simulator_profiles(args.root)
        if args.inventory == '-':
            data = sys.stdin.buffer.read(simulators.MAX_INPUT_BYTES + 1)
        else:
            data = read_bytes(args.root.resolve(), args.inventory)
        document = simulators.select(
            simulators.decode_inventory(data),
            profiles,
            args.profile,
            os_version=args.os,
            kind=args.kind,
        )
        if document is None and not args.allow_empty:
            print(
                'error: apple-simulator-select: no available simulator matches request',
                file=sys.stderr,
            )
            return 1
    except ContractViolation as error:
        print(f'error: apple-simulator-select: {error}', file=sys.stderr)
        return 1
    except (ConfigurationError, OSError, ValueError, UnicodeError, RecursionError):
        print(
            'error: apple-simulator-select: '
            'invalid configuration, request, or inventory',
            file=sys.stderr,
        )
        return 1
    print(json.dumps(document))
    return 0


def _coverage_summary(
    args: argparse.Namespace,
) -> int:
    """
    Generate aggregate coverage without writing files or running native tools.

    Parameters
    ----------
    args : argparse.Namespace
        Explicit adapter, source path, selections and output format.

    Returns
    -------
    int
        Zero after emitting a complete summary, one after a redacted failure.
        Failed commands leave stdout empty and report diagnostics to stderr.
    """
    try:
        summary = coverage.read_summary(
            args.source,
            args.adapter,
            tuple(args.include),
            tuple(args.exclude),
            args.zero_total,
        )
    except (OSError, UnicodeError):
        print(
            'error: coverage-summary: cannot read coverage input',
            file=sys.stderr,
        )
        return 1
    except ValueError as error:
        print(f'error: coverage-summary: {error}', file=sys.stderr)
        return 1
    if args.format == 'json':
        print(json.dumps(coverage.document(summary), indent=2))
    else:
        print(coverage.markdown(summary), end='')
    return 0


def _explain(
    args: argparse.Namespace,
) -> int:
    """
    Describe selection and provenance without running any validators.

    Parameters
    ----------
    args : argparse.Namespace
        Parsed command arguments, including the consumer root and overrides.

    Returns
    -------
    int
        Zero after writing the selection explanation to standard output.

    Raises
    ------
    ConfigurationError
        If selection or profile configuration is invalid.
    OSError
        If output cannot be written or configuration paths cannot be inspected.
    """
    plan = load_plan(args.root, args.profile)
    explanation = {
        'schema_version': 1,
        'root': str(args.root.resolve()),
        'configuration': str(plan.source),
        'configuration_exists': plan.source.exists(),
        'selection': plan.reason,
        'checks': list(plan.checks),
    }
    if args.format == 'json':
        print(json.dumps(explanation))
    else:
        print(f'Configuration: {plan.source}')
        print(f'Selection: {plan.reason}')
        for check in plan.checks:
            print(f'  {check}')
    return 0


def _hosted_audit(
    args: argparse.Namespace,
) -> int:
    """
    Run an explicitly requested hosted audit and report its narrow findings.

    Parameters
    ----------
    args : argparse.Namespace
        Parser-validated options for this command, including root and format.

    Returns
    -------
    int
        Zero on success, or one for reported configuration/validation failures.

    Notes
    -----
    Only this explicit command contacts GitHub. Configuration/read failures use
    the selected text or JSON format. Drift and inaccessible evidence fail;
    approved exceptions follow the auditor's expiry policy. Custom adapter
    errors outside the handled configuration/read errors propagate.
    """
    try:
        result = hosted.audit(load_hosted_config(args.root))
    except (ConfigurationError, OSError, UnicodeError) as error:
        if args.format == 'json':
            print(json.dumps({'error': f'configuration: {error}'}))
            return 1
        return report([f'configuration: {error}'], success='')
    if args.format == 'json':
        print(result.to_json())
    else:
        print(f'GitHub settings audit: {result.observed_at}')
        for item in result.findings:
            print(f'{item.status}: {item.repository} {item.check}: {item.detail}')
            print(f'  evidence: {item.evidence}')
    return int(result.failed)


def _invoke(
    args: argparse.Namespace,
) -> CheckResult:
    """
    Convert a native check's configuration errors into identified results.

    Parameters
    ----------
    args : argparse.Namespace
        Parsed command arguments, including the consumer root and overrides.

    Returns
    -------
    CheckResult
        Identified native result, including caught configuration-error
        diagnostics.

    Raises
    ------
    OSError, UnicodeError
        If a native adapter propagates an input read or decode failure. Only
        ConfigurationError is converted into an identified result; other
        adapter exceptions also propagate.
    """
    command = cast(Command, args.handler)
    try:
        failures, success = command(args)
    except ConfigurationError as error:
        failures, success = [f'configuration: {error}'], ''
    return CheckResult(args.command, tuple(failures), success)


def _release_evidence_draft(
    args: argparse.Namespace,
) -> int:
    """
    Emit pending draft JSON without inspecting sources or stored records.

    Parameters
    ----------
    args : argparse.Namespace
        Root and explicitly required version, build, variant, and digest.

    Returns
    -------
    int
        Zero with validated JSON or one with value-redacted stderr only.
    """
    try:
        document = release_draft.draft(
            load_release_config(args.root, 'release-evidence'),
            version=args.version,
            build=args.build,
            variant=args.variant,
            source_digest=args.source_digest,
        )
    except (ConfigurationError, OSError, ValueError, TypeError, KeyError):
        print(
            'error: release-evidence-draft: invalid configuration or draft inputs',
            file=sys.stderr,
        )
        return 1
    print(json.dumps(document, allow_nan=False))
    return 0


def _release_fingerprint(
    args: argparse.Namespace,
) -> int:
    """
    Emit a configured worktree fingerprint without updating evidence.

    Parameters
    ----------
    args : argparse.Namespace
        Explicit root and output format, plus an optional committed-source
        requirement.

    Returns
    -------
    int
        Zero for a digest or one for redacted configuration/source failures.
    """
    try:
        digest = release_evidence.fingerprint(
            load_release_config(args.root, 'release-evidence'),
            require_committed=args.require_committed,
        )
    except (
        ConfigurationError,
        OSError,
        ValueError,
        UnicodeError,
        subprocess.SubprocessError,
    ):
        print(
            'error: release-source-fingerprint: invalid configuration or sources',
            file=sys.stderr,
        )
        return 1
    document = {'algorithm': 'git-worktree-v1', 'sourceDigest': digest}
    print(json.dumps(document) if args.format == 'json' else digest)
    return 0


def _selected_results(
    args: argparse.Namespace,
) -> list[CheckResult]:
    """
    Execute selected offline checks and retain each check's identity.

    Explicit checks or a named profile replace the baseline selection.
    Otherwise retain documentation, action-pin, dependency and Python-policy
    checks plus configured opt-in domains. Preserve declaration order and
    continue after reported validation or domain configuration failures; other
    exceptions propagate. Release checks need a version and remain separate,
    as do external-tool and hosted checks. Constructing parsers does not run
    validators. Native adapters supply their own optional argument defaults,
    so aggregate execution does not reconstruct or reparse command lines.

    Parameters
    ----------
    args : argparse.Namespace
        Parsed command arguments, including the consumer root and overrides.

    Returns
    -------
    list[CheckResult]
        Native results in configured selection order, including domain
        failures.

    Raises
    ------
    ConfigurationError
        If selecting the check plan fails. Configuration errors from an
        individual selected adapter instead become identified results.
    OSError, UnicodeError
        If loading the plan or executing an adapter propagates a read or decode
        failure. Other uncaught adapter exceptions also propagate.
    """
    plan = load_plan(args.root, args.profile)
    return [
        _invoke(
            argparse.Namespace(
                command=check,
                root=args.root,
                handler=NATIVE_HANDLERS[check],
            ),
        )
        for check in plan.checks
    ]


def _source_inventory(
    args: argparse.Namespace,
) -> int:
    """
    Generate committed source evidence with command-specific error reporting.

    Parameters
    ----------
    args : argparse.Namespace
        Parser-validated options for this command, including root and format.

    Returns
    -------
    int
        Zero on success, or one for reported configuration/validation failures.

    Notes
    -----
    Generation errors are reported only to stderr; successful evidence goes to
    stdout. Inventory output is separate from the native check-result schema.
    No tag, package, checkout file or remote repository is modified.
    """
    try:
        doc = inventory.document(args.root, args.revision, args.name, args.format)
    except (OSError, UnicodeError, ValueError) as error:
        print(f'error: source-inventory: {error}', file=sys.stderr)
        return 1
    print(json.dumps(doc, indent=2))
    return 0


# !SECTION


# SECTION: FUNCTIONS


def main(
    argv: list[str] | None = None,
) -> int:
    """
    Run a popo command.

    Parameters
    ----------
    argv : list[str] or None, optional
        Arguments excluding the executable name. When omitted, :mod:`argparse`
        reads the process arguments; an empty list is not treated as omission.

    Returns
    -------
    int
        Zero for a successful check or explanation, or one for reported
        validation and configuration failures. Native check results use shared
        text or JSON reporting; explanation reports selection without checks.
        check-actionlint instead returns the exact external validator status.
        audit-github-settings returns one for drift or inaccessible evidence;
        approved, unexpired exceptions do not fail the audit.

    Raises
    ------
    SystemExit
        With status zero for help or version output, or status two for invalid
        arguments. These parser exits are distinct from returned check
        statuses.

    Notes
    -----
    :exc:`~popo.config.ConfigurationError` is converted to a reported failure.
    Native adapters may return I/O and decoding errors as diagnostics;
    uncaught exceptions propagate. Check reports go to standard output;
    :mod:`argparse` handles its own help and error streams.
    check-actionlint reports source/tool errors as status one and preserves
    the external linter's streams and exact returned exit status.
    source-inventory emits committed evidence, not check-result JSON. Failures
    print only diagnostics to stderr; generation is excluded from profiles.
    apple-artifact-report emits validated supplied claims without native
    verification, file writes, or aggregate-profile participation.
    release-evidence-draft emits pending JSON from explicit inputs and policy,
    without writing evidence or checking source truth; excluded from profiles.
    apple-release-identity emits selected version/build fields and is excluded
    from check profiles. It reads no Git state and invokes no native tools.
    coverage-summary emits aggregate Markdown or JSON to stdout and redacted
    failures to stderr. It is excluded from check profiles and runs no tools.
    apple-simulator-select reads supplied inventory JSON and emits selected
    metadata without querying or mutating devices; it is not a check profile.
    apple-ci-matrix emits configured JSON versions and matrices without native
    tools or file writes and is excluded from check profiles.
    audit-github-settings is an explicit network operation, excluded from
    check-all. It prints sanitized text or JSON findings to standard output.
    """
    args = create_parser().parse_args(argv)
    if args.command == 'upstream':
        args.command = f'upstream {args.upstream_operation}'
        args.handler = NATIVE_HANDLERS['check-upstream-manifests']
    output_handlers = {
        'apple-simulator-select': _apple_simulator_select,
        'apple-ci-matrix': _apple_ci_matrix,
        'apple-artifact-report': _apple_artifact_report,
        'release-evidence-draft': _release_evidence_draft,
        'release-source-fingerprint': _release_fingerprint,
        'apple-release-identity': _apple_release_identity,
        'coverage-summary': _coverage_summary,
        'source-inventory': _source_inventory,
        'audit-github-settings': _hosted_audit,
    }
    if handler := output_handlers.get(args.command):
        return handler(args)
    if args.command == 'check-actionlint':
        try:
            return actionlint.run(args.root, args.paths, args.actionlint)
        except (
            ConfigurationError,
            OSError,
            UnicodeError,
            ValueError,
            yaml.YAMLError,
        ) as error:
            return report([f'actionlint: {error}'], success='')
    try:
        if args.command == 'explain':
            return _explain(args)
        results = (
            _selected_results(args) if args.command == 'check-all' else [_invoke(args)]
        )
    except ConfigurationError as error:
        results = [CheckResult('configuration', (f'configuration: {error}',), '')]
    return report_results(args.command, results, args.format)


# !SECTION
