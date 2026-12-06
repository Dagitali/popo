"""
:mod:`tests.unit.checks.test_u_source_inputs` module.

Verify source discovery, read failures and inspection without source writes.
"""

from collections.abc import Iterator
from contextlib import nullcontext
from itertools import chain, islice
from pathlib import Path
from unittest.mock import Mock, call, patch

import pytest

from popo.checks import _source_inputs
from popo.config.source_checks import SourceCheckConfig, load_source_check
from tests.support.files import FileWriter, snapshot_files
from tests.support.source_checks import SourceCase

# SECTION: TESTS


class TestSourceInputDiscovery:
    """Retain matches across overlapping patterns and partial traversals."""

    @pytest.mark.parametrize('interrupted', (False, True))
    def test_overlapping_patterns_retain_partial_matches(
        self,
        source_case: SourceCase,
        write_file: FileWriter,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        interrupted: bool,
    ) -> None:
        """
        Deduplicate paths without treating repeated matches as missing.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        monkeypatch : pytest.MonkeyPatch
            Pytest fixture restoring patched attributes and environment values.
        interrupted : bool
            Whether discovery fails after yielding partial results.
        """
        path = write_file(source_case.filename, 'PRIVATE source')
        before = snapshot_files(tmp_path)
        config = SourceCheckConfig(
            tmp_path,
            source_case.domain,
            ('first', 'second', 'missing'),
            (),
            {},
        )

        def glob(
            directory: Path,
            pattern: str,
        ) -> Iterator[Path]:
            """
            Yield a repeated match before an optional traversal failure.

            Parameters
            ----------
            directory : Path
                Directory containing the isolated operation inputs.
            pattern : str
                Glob or literal selection passed to the operation.

            Yields
            ------
            Path
                Real matching paths yielded before any injected discovery
                error.

            Raises
            ------
            OSError, ValueError
                If the configured discovery operation fails; earlier matches
                may already have been yielded.
            """
            assert directory == tmp_path
            if pattern != 'missing':
                yield path
            if interrupted and pattern == 'first':
                raise OSError('PRIVATE traversal error')

        with monkeypatch.context() as scoped:
            scoped.setattr(Path, 'glob', glob)
            paths, failures = _source_inputs.discover(config)
        assert paths == [path]
        assert failures == [
            *(['cannot discover configured source inputs'] if interrupted else []),
            'no inputs match: missing',
        ]
        assert snapshot_files(tmp_path) == before


class TestSourceInputFailures:
    """Keep discovery/read errors redacted and equivalent across languages."""

    @pytest.mark.parametrize(
        ('kind', 'operation', 'messages'),
        (
            pytest.param(
                'decode',
                None,
                ('{filename}: cannot read UTF-8 input',),
                id='decode',
            ),
            pytest.param(
                'read',
                'read_text',
                ('{filename}: cannot read UTF-8 input',),
                id='read-failure',
            ),
            pytest.param(
                'directory',
                None,
                ('no inputs match: {filename}',),
                id='directory',
            ),
            pytest.param(
                'inspect',
                'is_file',
                (
                    '{filename}: cannot inspect selected input',
                    'no inputs match: {filename}',
                ),
                id='inspection-failure',
            ),
            pytest.param(
                'glob',
                'glob',
                (
                    'cannot discover configured source inputs',
                    'no inputs match: {filename}',
                ),
                id='discovery-failure',
            ),
        ),
    )
    def test_failed_inputs(
        self,
        source_case: SourceCase,
        write_file: FileWriter,
        tmp_path: Path,
        kind: str,
        operation: str | None,
        messages: tuple[str, ...],
    ) -> None:
        """
        Preserve exact redacted failure order without changing source inputs.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        kind : str
            Invalid encoding, directory, read, inspection or discovery failure.
        operation : str | None
            Path operation to fail, or None to inspect real malformed inputs.
        messages : tuple[str, ...]
            Ordered diagnostic templates with native filename placeholders.
        """
        write_file(
            'popo.toml',
            f'[{source_case.domain}]\ninclude=["{source_case.filename}"]',
        )
        path = tmp_path / source_case.filename
        if kind == 'directory':
            path.mkdir()
        else:
            path.write_bytes(b'\xff' if kind == 'decode' else b'value = 1')
        config = load_source_check(tmp_path, source_case.domain)
        before = snapshot_files(tmp_path)
        context = (
            patch.object(
                Path,
                operation,
                autospec=True,
                side_effect=PermissionError('PRIVATE'),
            )
            if operation is not None
            else nullcontext()
        )
        with context as failed_operation:
            assert source_case.validate(config) == [
                message.format(filename=source_case.filename) for message in messages
            ]
        if operation is not None:
            assert failed_operation is not None
            failed_operation.assert_called_once()
        assert snapshot_files(tmp_path) == before


class TestSourceInspection:
    """Keep shared reads ordered, redacted and independent of domain policy."""

    @pytest.mark.parametrize('consumed', (1, 2, 3, 4))
    def test_consumes_only_requested_findings(
        self,
        tmp_path: Path,
        consumed: int,
    ) -> None:
        """
        Defer each file read and consume inspector iterators incrementally.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Isolated root containing two readable source inputs.
        consumed : int
            Number of findings requested before inspecting read activity.
        """
        paths = [tmp_path / name for name in ('first', 'last')]
        for path in paths:
            path.write_text(path.name, encoding='utf-8')
        before = snapshot_files(tmp_path)
        inspect = Mock(side_effect=lambda path, source: iter((source,) * 2))
        with patch.object(
            _source_inputs,
            'read_source',
            wraps=_source_inputs.read_source,
        ) as read:
            findings = _source_inputs.inspect_sources(iter(paths), tmp_path, inspect)
            read.assert_not_called()
            inspect.assert_not_called()
            expected = ['first', 'first', 'last', 'last']
            assert list(islice(findings, consumed)) == expected[:consumed]
            reached = paths[: (consumed + 1) // 2]
            assert read.call_args_list == [call(path, tmp_path) for path in reached]
            assert inspect.call_args_list == [call(path, path.name) for path in reached]
            assert list(findings) == expected[consumed:]
            assert list(findings) == []
            assert read.call_args_list == [call(path, tmp_path) for path in paths]
            assert inspect.call_args_list == [call(path, path.name) for path in paths]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'during_iteration,emitted',
        [
            pytest.param(False, (), id='call'),
            pytest.param(True, (), id='iteration-start'),
            pytest.param(True, ('partial finding',), id='after-finding'),
        ],
    )
    def test_inspector_failures_propagate(
        self,
        tmp_path: Path,
        during_iteration: bool,
        emitted: tuple[str, ...],
    ) -> None:
        """
        Propagate inspector failures instead of reporting partial success.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        during_iteration : bool
            Raise while consuming findings instead of calling the inspector.
        emitted : tuple[str, ...]
            Findings emitted before an iteration failure, including no output.
        """
        path = tmp_path / 'input'
        path.write_text('text', encoding='utf-8')
        later = tmp_path / 'later'
        later.write_text('unreached', encoding='utf-8')
        before = snapshot_files(tmp_path)
        error = RuntimeError('inspection failed')
        inspect = (
            Mock(return_value=chain(emitted, iter(Mock(side_effect=error), None)))
            if during_iteration
            else Mock(side_effect=error)
        )
        with patch.object(
            _source_inputs,
            'read_source',
            wraps=_source_inputs.read_source,
        ) as read:
            findings = _source_inputs.inspect_sources((path, later), tmp_path, inspect)
            read.assert_not_called()
            inspect.assert_not_called()
            assert list(islice(findings, len(emitted))) == list(emitted)
            with pytest.raises(
                RuntimeError,
                match='inspection failed',
                check=lambda raised: raised is error,
            ):
                list(findings)
            read.assert_called_once_with(path, tmp_path)
            inspect.assert_called_once_with(path, 'text')
            assert list(findings) == []
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('failure', ('decode', 'missing'))
    def test_reads_once_and_continues_after_input_errors(
        self,
        tmp_path: Path,
        failure: str,
    ) -> None:
        """
        Retain duplicate findings and skip inspection of unreadable inputs.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        failure : str
            Invalid UTF-8 bytes or a missing input between readable sources.
        """
        first, bad, last = (tmp_path / name for name in ('first', 'bad', 'last'))
        first.write_text('one', encoding='utf-8')
        last.write_text('two', encoding='utf-8')
        if failure == 'decode':
            bad.write_bytes(b'PRIVATE\xff')
        paths = (first, bad, last)
        before = snapshot_files(tmp_path)
        inspect = Mock(side_effect=lambda path, source: iter((path.name,) * 2))
        with patch.object(
            _source_inputs,
            'read_source',
            wraps=_source_inputs.read_source,
        ) as read:
            findings = list(
                _source_inputs.inspect_sources(iter(paths), tmp_path, inspect),
            )
        assert findings == [
            'first',
            'first',
            'bad: cannot read UTF-8 input',
            'last',
            'last',
        ]
        assert read.call_args_list == [call(path, tmp_path) for path in paths]
        assert inspect.call_args_list == [call(first, 'one'), call(last, 'two')]
        assert snapshot_files(tmp_path) == before


# !SECTION
