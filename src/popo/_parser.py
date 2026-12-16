"""
:mod:`popo._parser` module.

Build command-line arguments independently of execution and reporting.
"""

import argparse
from pathlib import Path

from . import __version__
from ._commands import NATIVE_HANDLERS, Command

# SECTION: CLASSES


class _ParserBuilder:
    """
    Assemble isolated command parsers using the native adapter registry.


    Attributes
    ----------
    parser : argparse.ArgumentParser
        Complete top-level parser whose command families are built eagerly.
    _commands : argparse._SubParsersAction
        Required command dispatcher owning each fresh subcommand parser.

    Notes
    -----
    Each builder owns fresh parsers, argument defaults, and subcommand state.
    Construction reads no consumer configuration and invokes no validators.
    Root defaults capture the working directory as each command is added.
    """

    def __init__(self) -> None:
        """
        Assemble command families in their established help/discovery order.

        Raises
        ------
        OSError
            If a root default cannot capture the current working directory.
        """
        self.parser = argparse.ArgumentParser(
            description='Command-line interface for popo.',
        )
        self.parser.add_argument(
            '--version',
            action='version',
            version=f'%(prog)s {__version__}',
        )
        self._commands = self.parser.add_subparsers(dest='command', required=True)

        self._add_checks()
        self._add_upstream()
        self._add_captures()
        self._add_reports()

    def _add_captures(self) -> None:
        """Declare explicit supplied-input and release-preparation commands."""
        simulator = self._commands.add_parser(
            'apple-simulator-select',
            help='Select from supplied simulator inventory JSON',
        )
        self._add_root(simulator)
        simulator.add_argument(
            '--inventory',
            required=True,
            help='Root-relative JSON or - for stdin',
        )
        simulator.add_argument('--profile', required=True)
        simulator.add_argument('--os')
        simulator.add_argument(
            '--kind',
            choices=('device', 'device-type'),
            default='device',
        )
        simulator.add_argument('--allow-empty', action='store_true')

        matrix = self._commands.add_parser(
            'apple-ci-matrix',
            help='Resolve Apple CI JSON matrices',
        )
        self._add_root(matrix)
        matrix.add_argument('--expanded', action='store_true')

        artifact = self._commands.add_parser(
            'apple-artifact-report',
            help=(
                'Normalize and validate supplied signing claims; '
                'never verify signatures'
            ),
        )
        self._add_root(artifact)
        artifact.add_argument('--input-root', type=Path)
        for option in ('info', 'entitlements', 'signature-details', 'variant'):
            artifact.add_argument('--' + option, required=True)
        artifact.add_argument(
            '--signature-verified',
            action='store_true',
            required=True,
            help='Explicit caller claim of successful native verification',
        )
        for option in ('bundle-id', 'team', 'cloud-container'):
            artifact.add_argument('--' + option)
        draft = self._commands.add_parser(
            'release-evidence-draft',
            help=(
                'Emit pending evidence JSON from explicit inputs and configured policy'
            ),
        )
        self._add_root(draft)
        draft.add_argument('--version', required=True)
        draft.add_argument('--build', type=int, required=True)
        draft.add_argument('--variant', required=True)
        draft.add_argument('--source-digest', required=True)
        fingerprint = self._commands.add_parser(
            'release-source-fingerprint',
            help='Report configured worktree source digest',
        )
        self._add_root(fingerprint)
        fingerprint.add_argument('--require-committed', action='store_true')
        fingerprint.add_argument('--format', choices=('text', 'json'), default='text')

    def _add_checks(self) -> None:
        """
        Declare native checks, selection options, and external-tool arguments.
        """
        handlers: dict[str, Command | None] = {
            **NATIVE_HANDLERS,
            'check-actionlint': None,
            'check-all': None,
            'audit-github-settings': None,
            'explain': None,
        }
        help_text = {
            'check-upstream-manifests': (
                'Validate upstream provenance, copied bytes, '
                'and reviewed customizations'
            ),
            'check-automation-contracts': (
                'Validate automation using consumer tool.popo.automation settings'
            ),
            'check-repository-safety': (
                'Check opt-in privileged triggers, shell interpolation, and npm pairs'
            ),
            'check-actionlint': (
                'Run actionlint with temporary self-reference compatibility'
            ),
            'audit-github-settings': (
                'Explicit read-only hosted drift audit (requires gh)'
            ),
        }
        parsers: dict[str, argparse.ArgumentParser] = {}
        for name, handler in handlers.items():
            subparser = (
                self._commands.add_parser(name, help=help_text[name])
                if name in help_text
                else self._commands.add_parser(name)
            )
            self._add_root(subparser)
            if name == 'check-upstream-manifests':
                subparser.add_argument(
                    '--upstream-source',
                    action='append',
                    default=[],
                    metavar='REPOSITORY=PATH',
                    help='Verify original bytes in an explicit local Git checkout',
                )
            if name != 'check-actionlint':
                subparser.add_argument(
                    '--format',
                    choices=('text', 'json'),
                    default='text',
                )
            if name in ('check-all', 'explain'):
                subparser.add_argument(
                    '--profile',
                    help='Explicit configured check profile',
                )
            if handler is not None:
                subparser.set_defaults(handler=handler)
            parsers[name] = subparser

        parsers['check-file-manifest'].add_argument(
            '--reference',
            type=Path,
            action='append',
            default=[],
        )
        parsers['check-dbt-package'].add_argument(
            '--metadata-only',
            action='store_true',
        )

        for command, option in (
            ('check-release-evidence', '--record'),
            ('check-apple-artifact', '--report'),
        ):
            parsers[command].add_argument(
                option,
                help='Explicit root-relative JSON input',
            )
            parsers[command].add_argument('--variant')
        evidence = parsers['check-release-evidence']
        evidence.add_argument('--version')
        evidence.add_argument('--build', type=int)
        evidence.add_argument('--match-source', action='store_true')
        evidence.add_argument('--require-ready', action='store_true')
        parsers['check-apple-resources'].add_argument(
            '--app',
            type=Path,
            help='Explicit app directory; never discovered or built',
        )
        parsers['check-apple-resources'].add_argument(
            '--variant',
            help='Configured packaged-metadata variant to require',
        )

        parsers['check-swift-policy'].add_argument(
            '--compiler-version',
            help='Explicit observed Swift compiler version (never inferred)',
        )
        result_inputs = parsers['check-test-results'].add_mutually_exclusive_group()
        result_inputs.add_argument(
            '--summary',
            type=Path,
            help='Explicit single exported test summary',
        )
        result_inputs.add_argument(
            '--results-root',
            type=Path,
            help='Explicit root of exported test summaries',
        )
        parsers['check-logs'].add_argument(
            '--log-root',
            type=Path,
            help='Explicit root of exported logs',
        )
        parsers['check-github-actions-pins'].add_argument(
            '--automation-directory',
            type=Path,
        )
        parsers['check-automation-contracts'].add_argument(
            '--pins-only',
            action='store_true',
            help='Check parsed references without input, composite, or metadata checks',
        )
        parsers['check-actionlint'].add_argument('--actionlint', default='actionlint')
        parsers['check-actionlint'].add_argument('paths', nargs='*')
        parsers['check-release-changelog'].add_argument('release')
        parsers['check-release-changelog'].add_argument('--changelog', type=Path)

    def _add_reports(self) -> None:
        """
        Declare identity, coverage, and committed-inventory report arguments.
        """
        release = self._commands.add_parser(
            'apple-release-identity',
            help='Validate and report one explicitly selected Apple release identity',
        )
        self._add_root(release)
        release.add_argument('--tag', help='Explicit tag to match; never inferred')
        release.add_argument('--format', choices=('text', 'json'), default='text')
        summary = self._commands.add_parser(
            'coverage-summary',
            help='Normalize an exported LLVM or Xcode coverage report',
        )
        summary.add_argument('source', type=Path)
        summary.add_argument('--adapter', choices=('llvm', 'xccov'), required=True)
        summary.add_argument('--include', action='append', required=True)
        summary.add_argument('--exclude', action='append', default=[])
        summary.add_argument('--zero-total', choices=('allow', 'reject'))
        summary.add_argument(
            '--format',
            choices=('markdown', 'json'),
            default='markdown',
        )
        source = self._commands.add_parser(
            'source-inventory',
            help='Committed source inventory',
        )
        self._add_root(source)
        source.add_argument('--revision', required=True)
        source.add_argument('--name', default='Source')
        source.add_argument('--format', choices=('json', 'spdx'), default='json')

    @staticmethod
    def _add_root(
        parser: argparse.ArgumentParser,
    ) -> None:
        """
        Add ``--root``, capturing the working directory as its default
        immediately.

        Parameters
        ----------
        parser : argparse.ArgumentParser
            Parser to mutate by adding the repository-root option.

        Raises
        ------
        OSError
            If the current working directory cannot be determined.
        """
        parser.add_argument(
            '--root',
            type=Path,
            default=Path.cwd(),
            help='Repository root (default: current directory)',
        )

    def _add_upstream(self) -> None:
        """
        Declare read-only upstream operations and their shared native handler.
        """
        upstream = self._commands.add_parser(
            'upstream',
            help='Read-only upstream governance',
        )
        operations = upstream.add_subparsers(dest='upstream_operation', required=True)
        for operation in ('validate', 'status', 'check', 'diff'):
            subparser = operations.add_parser(operation)
            self._add_root(subparser)
            subparser.add_argument('--format', choices=('text', 'json'), default='text')
            subparser.add_argument('--upstream-source', action='append', default=[])
            subparser.set_defaults(
                command='upstream ' + operation,
                handler=NATIVE_HANDLERS['check-upstream-manifests'],
            )


# !SECTION


# SECTION: FUNCTIONS


def create_parser() -> argparse.ArgumentParser:
    """
    Create the complete command-line parser.

    Returns
    -------
    argparse.ArgumentParser
        Parser with supported subcommands, options, and dispatch handlers.
        Constructing the parser does not run repository checks.

    Raises
    ------
    OSError
        If a root-option default cannot obtain the current working directory.

    Notes
    -----
    A subcommand is required. Each --root default captures the current working
    directory during construction. Explicit relative --changelog and
    --automation-directory paths are interpreted relative to the working
    directory when dispatched, independently of --root.
    """
    return _ParserBuilder().parser


# !SECTION
