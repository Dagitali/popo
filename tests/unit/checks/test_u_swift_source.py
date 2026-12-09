"""
:mod:`tests.unit.checks.test_u_swift_source` module.

Unit tests for :mod:`popo.checks.swift_source`.

Notes
-----
Exercise Swift source policy and language-specific findings.
"""

from pathlib import Path

import pytest

from popo.checks import swift_source
from popo.checks._swift_declarations import lexical_view
from popo.config.source_checks import load_source_check
from tests.support.files import FileWriter, snapshot_files

# SECTION: TESTS


class TestSwiftDocumentation:
    """Check nominal documentation without interpreting strings as code."""

    @pytest.mark.parametrize(
        'source,expected',
        (
            (
                'struct Rule {}',
                (
                    'Rule.swift: missing file overview',
                    'Rule.swift:1: missing declaration documentation',
                ),
            ),
            (
                '/// File overview.\nimport Foundation\nstruct Rule {}',
                ('Rule.swift:3: missing declaration documentation',),
            ),
            (
                '/// File overview.\nimport Foundation\n/// Rule.\nstruct Rule {}',
                ('Rule.swift:3: missing blank line before documentation',),
            ),
            (
                '/// File overview.\nimport Foundation\n\n/// Rule.\n'
                '@MainActor\nstruct Rule {}',
                (),
            ),
            (
                '/// File overview.\nlet text = #"""\nstruct Fake {}\n"""#\n'
                '/* outer /* nested */ struct Fake {} */',
                (),
            ),
        ),
    )
    def test_documentation_rules(
        self,
        tmp_path: Path,
        source: str,
        expected: tuple[str, ...],
    ) -> None:
        """
        Compare complete ordered overview, declaration and spacing findings.

        Comments and strings cannot add declarations. Preserve every fixture
        byte for accepted sources and all independently expected diagnostics.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        source : str
            Decoded input text to inspect without executing it.
        expected : tuple[str, ...]
            Complete ordered diagnostics; an empty tuple denotes acceptance.
        """
        (tmp_path / 'popo.toml').write_text(
            '[swift-source]\ninclude = ["*.swift"]',
            encoding='utf-8',
        )
        (tmp_path / 'Rule.swift').write_text(source, encoding='utf-8')
        before = snapshot_files(tmp_path)
        findings = swift_source.validate(
            load_source_check(tmp_path, 'swift-source'),
        )
        assert findings == list(expected)
        assert snapshot_files(tmp_path) == before

    def test_guide_requires_exact_relative_source_entry(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Require an exact relative source-guide entry and preserve input bytes.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        """
        (tmp_path / 'popo.toml').write_text(
            '[swift-source]\ninclude = ["*.swift"]\nsource-guide = "Guide.md"',
            encoding='utf-8',
        )
        (tmp_path / 'Rule.swift').write_text(
            '/// File and rule overview.\nstruct Rule {}',
            encoding='utf-8',
        )
        guide = tmp_path / 'Guide.md'
        guide.write_text('`Other/Rule.swift`', encoding='utf-8')
        config = load_source_check(tmp_path, 'swift-source')
        for replacement, expected in (
            (None, ('Rule.swift: missing source-guide entry',)),
            ('`Rule.swift`', ()),
        ):
            if replacement is not None:
                guide.write_text(replacement, encoding='utf-8')
            before = snapshot_files(tmp_path)
            assert swift_source.validate(config) == list(expected)
            assert snapshot_files(tmp_path) == before


class TestSwiftSource:
    """Check lexical contracts while retaining explicit parser boundaries."""

    @pytest.mark.parametrize(
        'parameter_docs',
        (
            '/// - Parameter values: Inputs.\n/// - Parameter transform: Callback.',
            '/// - Parameters:\n///   - values: Inputs.\n///   - transform: Callback.',
        ),
    )
    def test_complete_multiline_contract(
        self,
        write_file: FileWriter,
        tmp_path: Path,
        parameter_docs: str,
    ) -> None:
        """
        Verify complete multiline contract.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        parameter_docs : str
            Parameter documentation inserted into the callable markup.
        """
        write_file(
            'popo.toml',
            '[swift-source]\ninclude=["*.swift"]\nmember-docs=true\nparameter-docs=true\nreturn-docs=true\nraises-docs=true\nparameter-lines=true',
        )
        source = (
            '/// File overview.\nimport Foundation\n\n/// Transform inputs.\n'
            + parameter_docs
            + '\n/// - Returns: The result.\n/// - Throws: Invalid input.\n'
            '@MainActor\nfunc transform<T>(\n'
            ' values: Dictionary<String, Array<T>>,\n'
            ' transform: (T, Int) -> T = { value, _ in value },\n'
            ')\n async throws -> [T] { [] }'
        )
        write_file('sample.swift', source)
        assert swift_source.validate(load_source_check(tmp_path, 'swift-source')) == []

    @pytest.mark.parametrize(
        'source,options,message',
        (
            *(
                (source, f'file-overviews=false\n{option}=true', message)
                for option, message, sources in (
                    (
                        'member-docs',
                        'missing declaration documentation',
                        ('func f(value: Int) {}', 'let value = 1'),
                    ),
                    (
                        'parameter-docs',
                        'parameter documentation incomplete',
                        ('func f(value: Int) {}',),
                    ),
                    (
                        'return-docs',
                        'return documentation missing',
                        ('func f() -> Int { 1 }',),
                    ),
                    (
                        'raises-docs',
                        'raises documentation missing',
                        ('func f() throws {}', 'func f() rethrows {}'),
                    ),
                    (
                        'parameter-lines',
                        'parameters require separate lines',
                        ('func f(x: Int, y: Int) {}',),
                    ),
                    (
                        'return-docs',
                        'unsupported callable signature',
                        ('func +(x: Int, y: Int) -> Int { 1 }',),
                    ),
                    (
                        'parameter-docs',
                        'unsupported callable signature',
                        (
                            'func broken(x: Int',
                            'func broken {}',
                            'func broken(value) {}',
                            'func broken(: Int) {}',
                            'func f(@Custom(label: 1) value: Int) {}',
                        ),
                    ),
                )
                for source in sources
            ),
            *(
                (
                    f'/// Overview.\nfunc f() -> {result} {{}}',
                    'return-docs=true',
                    None,
                )
                for result in ('Void', '()', 'Swift.Void', 'Never', 'Swift.Never')
            ),
            (
                'func f() async -> Void {}',
                'file-overviews=false\nreturn-docs=true',
                None,
            ),
            (
                'func f() async -> Int { 1 }',
                'file-overviews=false\nreturn-docs=true',
                'return documentation missing',
            ),
        ),
    )
    def test_callable_contracts(
        self,
        write_file: FileWriter,
        tmp_path: Path,
        source: str,
        options: str,
        message: str | None,
    ) -> None:
        """
        Verify missing contracts and accepted Void/Never return exemptions.

        Compare complete located diagnostics for missing callable/member docs,
        parameter layout and unsupported signatures. Void results need no
        return documentation; asynchronous callables retain result semantics.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        source : str
            Decoded source, including the selected result syntax, inspected
            without executing it.
        options : str
            Configuration options selected for the scenario.
        message : str or None
            Complete line-one rule description, or None for accepted source.
        """
        write_file('popo.toml', '[swift-source]\ninclude=["*.swift"]\n' + options)
        write_file('sample.swift', source)
        before = snapshot_files(tmp_path)
        assert swift_source.validate(load_source_check(tmp_path, 'swift-source')) == (
            [] if message is None else [f'sample.swift:1: {message}']
        )
        assert snapshot_files(tmp_path) == before

    def test_strings_cannot_supply_overviews_or_declarations(
        self,
        write_file: FileWriter,
        tmp_path: Path,
    ) -> None:
        """
        Verify strings cannot supply overviews or declarations.

        Parameters
        ----------
        write_file : FileWriter
            Fixture writing UTF-8 files beneath the temporary consumer root.
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        """
        source = (
            'let text = #"""\n/// Fake overview.\n'
            'func fake(x: Int) throws -> Int {}\n"""#\n'
            '/* outer /* nested */ func fake() {} */'
        )
        code, documentation = lexical_view(source)
        assert 'fake' not in code
        assert documentation == set()
        assert len(source) == len(code)
        write_file(
            'popo.toml',
            '[swift-source]\ninclude=["*.swift"]\nparameter-docs=true\nreturn-docs=true\nraises-docs=true',
        )
        write_file('sample.swift', source)
        assert swift_source.validate(load_source_check(tmp_path, 'swift-source')) == [
            'sample.swift: missing file overview',
        ]


# !SECTION
