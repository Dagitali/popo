"""
:mod:`tests.unit.test_u_coverage_inputs` module.

Unit tests for :mod:`popo.coverage`.

Notes
-----
Reject malformed coverage exports without exposing private input contents.
"""

from copy import deepcopy
from pathlib import Path

import pytest

from popo.coverage import read_summary, summarize
from tests.support.coverage import export_report
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestCoverageInputs:
    """Reject malformed exports and options without exposing private data."""

    @pytest.mark.parametrize('adapter', ('llvm', 'xccov'))
    @pytest.mark.parametrize(
        'covered,total',
        (
            (True, 2),
            (0, False),
            (1.0, 2),
            ('1', 2),
            (-1, 2),
            (3, 2),
            (0, -1),
            (None, 2),
            (0, None),
        ),
    )
    def test_counts_reject_invalid_values(
        self,
        adapter: str,
        covered: object,
        total: object,
    ) -> None:
        """
        Reject malformed measurements with redacted diagnostics.

        Parameters
        ----------
        adapter : str
            Explicitly parameterized LLVM or Xcode export adapter.
        covered : object
            Invalid or boundary covered count.
        total : object
            Invalid or boundary executable total.
        """
        report = export_report(adapter, [('App/File.swift', 1, 2)])
        groups = report['data' if adapter == 'llvm' else 'targets']
        assert isinstance(groups, list)
        file = groups[0]['files'][0]
        if adapter == 'llvm':
            file['summary']['lines'] = {'covered': covered, 'count': total}
        else:
            file.update(coveredLines=covered, executableLines=total)
        before = deepcopy(report)
        with pytest.raises(ValueError, match='coverage count'):
            summarize(report, adapter, ('**/App/**/*.swift',))

        assert report == before

    @pytest.mark.parametrize(
        'report',
        (
            None,
            [],
            {1: 'PRIVATE'},
            {'data': {}},
            {'data': [None]},
            {'data': [{'files': {}}]},
            {'data': [{'files': [None]}]},
            {'data': [{'files': [{'filename': None}]}]},
            {'data': [{'files': [{'filename': 'bad\x00name'}]}]},
            {'data': [{'files': [{'filename': 'App/X.swift'}]}]},
        ),
    )
    def test_malformed_structure_fails_without_contents(
        self,
        report: object,
    ) -> None:
        """
        Fail closed on malformed export structure.

        Parameters
        ----------
        report : object
            Malformed decoded JSON or direct-call object.
        """
        before = deepcopy(report)
        with pytest.raises(ValueError) as failure:
            summarize(report, 'llvm', ('**/App/**/*.swift',))
        assert 'PRIVATE' not in str(failure.value)
        assert report == before

    @pytest.mark.parametrize(
        'source,message',
        (
            pytest.param(b'{PRIVATE malformed', 'invalid coverage JSON', id='json'),
            pytest.param(b'[]', 'invalid coverage object', id='root'),
            pytest.param(b'\xffPRIVATE', 'invalid coverage JSON', id='utf8'),
        ),
    )
    def test_read_errors_do_not_expose_source(
        self,
        tmp_path: Path,
        source: bytes,
        message: str,
    ) -> None:
        """
        Preserve redaction across decoding and root-structure failures.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable input directory.
        source : bytes
            Invalid or structurally malformed report text, including bad UTF-8.
        message : str
            Complete redacted diagnostic owned by the coverage reader.
        """
        path = tmp_path / 'report.json'
        path.write_bytes(source)
        before = snapshot_files(tmp_path)
        with pytest.raises(ValueError) as failure:
            read_summary(path, 'llvm', ('**/*.swift',))
        assert str(failure.value) == message
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'adapter,include,exclude,zero',
        (
            ('bad', ('*',), (), None),
            ('llvm', (), (), None),
            ('llvm', ('',), (), None),
            ('llvm', ('*',), ('',), None),
            ('llvm', ('*',), (), 'bad'),
        ),
    )
    def test_unsupported_options_fail(
        self,
        adapter: str,
        include: tuple[str, ...],
        exclude: tuple[str, ...],
        zero: str | None,
    ) -> None:
        """
        Reject options that cannot establish an explicit measurement scope.

        Parameters
        ----------
        adapter : str
            Adapter name supplied by a direct caller.
        include : tuple[str, ...]
            Explicit inclusion patterns, potentially invalid.
        exclude : tuple[str, ...]
            Explicit exclusion patterns, potentially invalid.
        zero : str or None
            Zero-denominator option to validate.
        """
        with pytest.raises(ValueError):
            summarize({}, adapter, include, exclude, zero)


# !SECTION
