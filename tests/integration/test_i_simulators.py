"""
:mod:`tests.integration.test_i_simulators` module.

Integration tests for offline simulator-selection CLI behavior.

Notes
-----
Exercise offline inventory CLI output, privacy, confinement, and exit codes.
"""

import io
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from popo.cli import main
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestSimulatorCLI:
    """Verify offline selection, confined inputs, privacy, and usage errors."""

    @pytest.mark.parametrize('contents', (b'PRIVATE!', b'\xff'))
    def test_bad_configuration(
        self,
        simulator_consumer: Path,
        contents: bytes,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Keep malformed configuration contents and paths out of diagnostics.

        Parameters
        ----------
        simulator_consumer : pathlib.Path
            Isolated consumer declaring explicit offline simulator name and
            runtime rules.
        contents : bytes
            Raw replacement input used to exercise parsing, size, or decoding
            boundaries.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        """
        (simulator_consumer / 'pyproject.toml').write_bytes(contents)
        assert (
            main(
                [
                    'apple-simulator-select',
                    '--root',
                    str(simulator_consumer),
                    '--profile',
                    'compact',
                    '--inventory',
                    'missing.json',
                ],
            )
            == 1
        )
        result = capsys.readouterr()
        assert result.out == '' and 'PRIVATE' not in result.err
        assert str(simulator_consumer) not in result.err

    @pytest.mark.parametrize('allow_empty', (False, True))
    def test_empty_and_invalid_are_distinct(
        self,
        simulator_consumer: Path,
        capsys: pytest.CaptureFixture[str],
        allow_empty: bool,
    ) -> None:
        """
        Permit explicit empty lookup without accepting malformed inventories.

        Parameters
        ----------
        simulator_consumer : pathlib.Path
            Isolated consumer declaring explicit offline simulator name and
            runtime rules.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        allow_empty : bool
            Permit a valid inventory without a matching selection to exit
            successfully.
        """
        source = simulator_consumer / 'inventory.json'
        source.write_text('{"devices": {}}')
        args = [
            'apple-simulator-select',
            '--root',
            str(simulator_consumer),
            '--inventory',
            'inventory.json',
            '--profile',
            'compact',
        ]
        if allow_empty:
            args.append('--allow-empty')
        assert main(args) == (0 if allow_empty else 1)
        output = capsys.readouterr()
        assert output.out == ('null\n' if allow_empty else '')
        source.write_text('PRIVATE SENSITIVE INVENTORY')
        assert main(args) == 1
        output = capsys.readouterr()
        assert output.out == '' and 'PRIVATE' not in output.err
        assert str(simulator_consumer) not in output.err

    @pytest.mark.parametrize('stdin', (False, True))
    @pytest.mark.parametrize('kind', ('device', 'device-type'))
    def test_readonly_cli(
        self,
        simulator_consumer: Path,
        qualified_simulator_inventory: dict[str, Any],
        stdin: bool,
        kind: str,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Read supplied JSON without native executables or environment writes.

        Parameters
        ----------
        simulator_consumer : pathlib.Path
            Isolated consumer declaring explicit offline simulator name and
            runtime rules.
        qualified_simulator_inventory : dict[str, Any]
            Fresh inventory retaining hardware-qualified runtime identities and
            an unavailable stale device.
        stdin : bool
            Supply inventory JSON through standard input rather than a named
            fixture file.
        kind : str
            Installed device or supported device-type selection mode.
        monkeypatch : pytest.MonkeyPatch
            Restore temporary process, environment, or adapter overrides after
            the case.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        """
        source = simulator_consumer / 'inventory.json'
        source.write_text(json.dumps(qualified_simulator_inventory))
        monkeypatch.setenv('PATH', '')
        monkeypatch.setenv('GITHUB_OUTPUT', str(simulator_consumer / 'outputs'))
        if stdin:
            monkeypatch.setattr(
                'sys.stdin',
                io.TextIOWrapper(io.BytesIO(source.read_bytes())),
            )
        before = snapshot_files(simulator_consumer)
        args = [
            'apple-simulator-select',
            '--root',
            str(simulator_consumer),
            '--inventory',
            '-' if stdin else 'inventory.json',
            '--profile',
            'large',
            '--kind',
            kind,
        ]
        assert main(args) == 0
        document = json.loads(capsys.readouterr().out)
        assert document['kind'] == kind
        assert document['runtime'].endswith('-iPhone19-4')
        assert document['os'] == '26.10'
        assert 'PRIVATE' not in json.dumps(document)
        assert snapshot_files(simulator_consumer) == before

    def test_stdin_has_the_same_size_limit(
        self,
        simulator_consumer: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Bound stdin before parsing or exposing a partial selected result.

        Parameters
        ----------
        simulator_consumer : pathlib.Path
            Isolated consumer declaring explicit offline simulator name and
            runtime rules.
        monkeypatch : pytest.MonkeyPatch
            Restore temporary process, environment, or adapter overrides after
            the case.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        """
        monkeypatch.setattr(
            'sys.stdin',
            io.TextIOWrapper(io.BytesIO(b'x' * (8 * 1024 * 1024 + 1))),
        )
        assert (
            main(
                [
                    'apple-simulator-select',
                    '--root',
                    str(simulator_consumer),
                    '--profile',
                    'compact',
                    '--inventory',
                    '-',
                    '--allow-empty',
                ],
            )
            == 1
        )
        assert capsys.readouterr().out == ''

    def test_symlinked_inventory_is_rejected(
        self,
        simulator_consumer: Path,
        symlink: Callable[[Path, Path], None],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Keep file-based inventory reads confined without following symlinks.

        Parameters
        ----------
        simulator_consumer : pathlib.Path
            Isolated consumer declaring explicit offline simulator name and
            runtime rules.
        symlink : collections.abc.Callable[[Path, Path], None]
            Platform-aware creator for caller-owned fixture paths; unsupported
            link operations skip.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        """
        target = simulator_consumer / 'real.json'
        target.write_text('{"devices": {}}')
        link = simulator_consumer / 'inventory.json'
        symlink(link, target)
        assert (
            main(
                [
                    'apple-simulator-select',
                    '--root',
                    str(simulator_consumer),
                    '--profile',
                    'compact',
                    '--inventory',
                    'inventory.json',
                    '--allow-empty',
                ],
            )
            == 1
        )
        assert capsys.readouterr().out == ''

    @pytest.mark.parametrize(
        'inventory',
        ('../outside.json', '/PRIVATE/inventory.json', 'missing.json'),
    )
    def test_unsafe_or_missing_input(
        self,
        simulator_consumer: Path,
        inventory: str,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Reject unsafe file references with empty stdout and redacted
        diagnostics.

        Parameters
        ----------
        simulator_consumer : pathlib.Path
            Isolated consumer declaring explicit offline simulator name and
            runtime rules.
        inventory : str
            Explicit inventory path or stream selector supplied to the CLI.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        """
        assert (
            main(
                [
                    'apple-simulator-select',
                    '--root',
                    str(simulator_consumer),
                    '--profile',
                    'compact',
                    '--inventory',
                    inventory,
                ],
            )
            == 1
        )
        result = capsys.readouterr()
        assert result.out == '' and 'PRIVATE' not in result.err
        assert str(simulator_consumer) not in result.err

    def test_usage_rejects_native_mutation_flags(self) -> None:
        """Never introduce native preparation through the read-only
        reporter."""
        with pytest.raises(SystemExit) as result:
            main(
                [
                    'apple-simulator-select',
                    '--inventory',
                    '-',
                    '--profile',
                    'compact',
                    '--prepare',
                ],
            )
        assert result.value.code == 2


# !SECTION
