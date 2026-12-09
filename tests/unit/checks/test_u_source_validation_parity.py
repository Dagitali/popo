"""
:mod:`tests.unit.checks.test_u_source_validation_parity` module.

Unit tests for :mod:`popo.checks._source_validation`.

Notes
-----
Verify shared source-policy limits, guides, and diagnostic order.
"""

from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import pytest

from popo.config import ConfigurationError
from popo.config.source_checks import load_source_check
from tests.support.files import FileWriter, snapshot_files
from tests.support.source_checks import SourceCase

# SECTION: TESTS


class TestParsedSourceEvaluation:
    """Keep shared evaluation order independent of native parser behavior."""

    def test_limits_documentation_and_conventions_keep_order(
        self,
        source_case: SourceCase,
        tmp_path: Path,
    ) -> None:
        """
        Report limits before documentation and signature-layout findings.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        """
        (tmp_path / 'popo.toml').write_text(
            f'[{source_case.domain}]\ninclude=["{source_case.filename}"]\n'
            'max-file-lines=1\n'
            'file-overviews=true\ndeclaration-docs=true\nparameter-lines=true\n'
            + ('member-docs=true\n' if source_case.domain == 'swift-source' else ''),
            encoding='utf-8',
        )
        (tmp_path / source_case.filename).write_text(
            'def f(value: int):\n    pass'
            if source_case.domain == 'python-source'
            else 'func f(value: Int) {\n}',
            encoding='utf-8',
        )
        before = snapshot_files(tmp_path)
        findings = source_case.validate(load_source_check(tmp_path, source_case.domain))
        assert findings == [
            f'{source_case.filename}: file exceeds configured line limit',
            f'{source_case.filename}: missing file overview',
            f'{source_case.filename}:1: missing declaration documentation',
            f'{source_case.filename}:1: parameters require separate lines',
        ]
        assert snapshot_files(tmp_path) == before


class TestSourceConventions:
    """
    Cover source conventions.

    Keep common option names, diagnostics and collector contracts aligned.
    """

    def test_common_diagnostics(
        self,
        source_case: SourceCase,
        write_file: FileWriter,
        tmp_path: Path,
    ) -> None:
        """
        Verify common diagnostics.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        """
        write_file(
            'popo.toml',
            f'[{source_case.domain}]\ninclude=["{source_case.filename}"]\n'
            'documentation-width=10\nmax-file-lines=1\nfile-overviews=false',
        )
        source = (
            '"""Long documentation."""\nx=1'
            if source_case.domain == 'python-source'
            else '/// Long documentation.\nlet x=1'
        )
        write_file(source_case.filename, source)
        before = snapshot_files(tmp_path)
        assert source_case.validate(
            load_source_check(tmp_path, source_case.domain),
        ) == [
            f'{source_case.filename}: file exceeds configured line limit',
            f'{source_case.filename}:1: documentation line too long',
        ]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('setting', ('docstring-width=79', 'max-module-lines=1000'))
    def test_prerelease_option_names_are_rejected(
        self,
        source_case: SourceCase,
        write_file: FileWriter,
        tmp_path: Path,
        setting: str,
    ) -> None:
        """
        Verify prerelease option names are rejected.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        setting : str
            Configuration setting selected for mutation.
        """
        write_file(
            'popo.toml',
            f'[{source_case.domain}]\ninclude=["{source_case.filename}"]\n{setting}',
        )
        before = snapshot_files(tmp_path)
        with pytest.raises(ConfigurationError) as error:
            load_source_check(tmp_path, source_case.domain)
        key = setting.split('=', 1)[0]
        assert str(error.value) == f"{source_case.domain}: unknown settings: ['{key}']"
        assert snapshot_files(tmp_path) == before


class TestSourceParity:
    """Require common behavior without executing either language's source."""

    @pytest.mark.parametrize('setting', ('max-file-lines = 1', 'file-overviews = true'))
    def test_common_limits(
        self,
        source_case: SourceCase,
        write_file: FileWriter,
        tmp_path: Path,
        setting: str,
    ) -> None:
        """
        Verify common limits.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        setting : str
            Configuration setting selected for mutation.
        """
        write_file(
            'popo.toml',
            f'[{source_case.domain}]\ninclude=["{source_case.filename}"]\n{setting}',
        )
        write_file(source_case.filename, 'value = 1\nvalue = 2')
        before = snapshot_files(tmp_path)
        findings = source_case.validate(load_source_check(tmp_path, source_case.domain))
        expected = []
        if 'max-' in setting:
            expected.append(
                f'{source_case.filename}: file exceeds configured line limit',
            )
        if source_case.domain == 'swift-source' or 'file-overviews' in setting:
            expected.append(f'{source_case.filename}: missing file overview')
        assert findings == expected
        assert snapshot_files(tmp_path) == before

    def test_diagnostic_order_across_selected_files(
        self,
        source_case: SourceCase,
        write_file: FileWriter,
        tmp_path: Path,
    ) -> None:
        """
        Report discovery and guide failures before sorted file findings.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        """
        suffix = Path(source_case.filename).suffix
        first, last = f'a{suffix}', f'z{suffix}'
        write_file(
            'popo.toml',
            f'[{source_case.domain}]\ninclude=["*{suffix}", "missing{suffix}"]\n'
            'file-overviews=true\nsource-guide="Guide.md"',
        )
        write_file(last, 'value = 1')
        write_file(first, '').write_bytes(b'\xff')
        before = snapshot_files(tmp_path)
        assert source_case.validate(
            load_source_check(tmp_path, source_case.domain),
        ) == [
            f'no inputs match: missing{suffix}',
            'Guide.md: cannot read UTF-8 input',
            f'{first}: cannot read UTF-8 input',
            f'{last}: missing file overview',
        ]
        assert snapshot_files(tmp_path) == before

    def test_documentation_width_and_guide(
        self,
        source_case: SourceCase,
        write_file: FileWriter,
        tmp_path: Path,
    ) -> None:
        """
        Verify documentation width and guide.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        """
        write_file(
            'popo.toml',
            f'[{source_case.domain}]\ninclude=["{source_case.filename}"]\n'
            'documentation-width=10\nsource-guide="Guide.md"',
        )
        source = (
            '"""Long overview."""'
            if source_case.domain == 'python-source'
            else '/// Long overview.\nlet x = 1'
        )
        write_file(source_case.filename, source)
        guide = write_file('Guide.md', f'`other/{source_case.filename}`')
        before = snapshot_files(tmp_path)
        findings = source_case.validate(load_source_check(tmp_path, source_case.domain))
        width_error = f'{source_case.filename}:1: documentation line too long'
        assert findings == [
            f'{source_case.filename}: missing source-guide entry',
            width_error,
        ]
        assert snapshot_files(tmp_path) == before
        guide.write_text(f'`{source_case.filename}`', encoding='utf-8')
        before = snapshot_files(tmp_path)
        assert source_case.validate(
            load_source_check(tmp_path, source_case.domain),
        ) == [width_error]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('kind', ('absent', 'decode', 'escape', 'resolve'))
    def test_guide_failures_are_diagnostics(
        self,
        source_case: SourceCase,
        write_file: FileWriter,
        tmp_path: Path,
        symlink: Callable[[Path, Path], None],
        kind: str,
    ) -> None:
        """
        Verify guide failures are diagnostics.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        symlink : Callable[[Path, Path], None]
            Platform-aware fixture creating a symbolic link or skipping
            support.
        kind : str
            Native syntax kind or policy variant under test.
        """
        write_file(
            'popo.toml',
            f'[{source_case.domain}]\ninclude=["{source_case.filename}"]\n'
            'source-guide="Guide.md"',
        )
        write_file(
            source_case.filename,
            '"""Overview."""'
            if source_case.domain == 'python-source'
            else '/// Overview.\nlet x = 1',
        )
        guide = tmp_path / 'Guide.md'
        if kind == 'decode':
            guide.write_bytes(b'\xff')
        elif kind == 'escape':
            symlink(guide, tmp_path.parent / 'external-guide')
        before = snapshot_files(tmp_path)
        if kind == 'resolve':
            config = load_source_check(tmp_path, source_case.domain)
            with patch.object(Path, 'resolve', side_effect=ValueError('PRIVATE PATH')):
                findings = source_case.validate(config)
        else:
            findings = source_case.validate(
                load_source_check(tmp_path, source_case.domain),
            )
        expected = {
            'absent': ['Guide.md: cannot read UTF-8 input'],
            'decode': ['Guide.md: cannot read UTF-8 input'],
            'escape': ['source-guide escapes repository root'],
            'resolve': [
                'cannot resolve selected input root',
                'cannot resolve source-guide inside repository root',
            ],
        }
        assert findings == expected[kind]
        assert 'PRIVATE' not in '\n'.join(findings)
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize(
        'setting',
        (
            'source-guide="../Guide.md"',
            'source-guide="/Guide.md"',
            'parameter-docs=1',
            'return-docs="true"',
            'raises-docs=[]',
        ),
    )
    def test_invalid_shared_options(
        self,
        source_case: SourceCase,
        write_file: FileWriter,
        tmp_path: Path,
        setting: str,
    ) -> None:
        """
        Verify invalid shared options.

        Parameters
        ----------
        source_case : SourceCase
            Language-specific source parser, policy and fixture helpers.
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        setting : str
            Configuration setting selected for mutation.
        """
        write_file(
            'popo.toml',
            f'[{source_case.domain}]\ninclude=["{source_case.filename}"]\n{setting}',
        )
        with pytest.raises(ConfigurationError):
            load_source_check(tmp_path, source_case.domain)


# !SECTION
