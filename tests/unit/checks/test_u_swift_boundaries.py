"""
:mod:`tests.unit.checks.test_u_swift_boundaries` module.

Exercise consumer layouts, lexical masking and directional boundary policy.
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import Mock

import pytest

from popo.checks import swift_boundaries
from popo.checks.swift_boundaries import validate
from popo.config.swift_boundaries import load_swift_boundaries_config
from tests.support.files import snapshot_files

# SECTION: DATA CLASSES


@dataclass(frozen=True, slots=True)
class BoundaryProject:
    """
    Name one disposable repository and its layer source files.

    Attributes
    ----------
    root : pathlib.Path
        Consumer root beneath the requesting test's temporary directory.
    core : pathlib.Path
        Source owned by the core layer, with import and symbol restrictions.
    data : pathlib.Path
        Storage-layer source forbidden to the core layer.
    ui : pathlib.Path
        Presentation-layer source forbidden to core and storage layers.
    """

    root: Path
    core: Path
    data: Path
    ui: Path

    def check(self) -> list[str]:
        """
        Validate the consumer and assert that all fixture bytes are retained.

        Returns
        -------
        list[str]
            Complete ordered native boundary diagnostics.

        Notes
        -----
        Snapshot the test's containing directory so escaping-link targets
        are covered alongside consumer files. Configuration and validation
        errors propagate. An unexpected file change raises AssertionError.
        """
        before = snapshot_files(self.root.parent)
        findings = validate(load_swift_boundaries_config(self.root))
        assert snapshot_files(self.root.parent) == before
        return findings


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(
    name='boundary_project',
    params=(('Core', 'Data', 'UI'), ('Engine', 'Adapters', 'Screens')),
)
def boundary_project_fixture(
    tmp_path: Path,
    request: pytest.FixtureRequest,
) -> BoundaryProject:
    """
    Build two unrelated layouts with the same consumer-selected graph.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Disposable directory owning the consumer and escaping-link targets.
    request : pytest.FixtureRequest
        Independent folder-name layout.

    Returns
    -------
    BoundaryProject
        Consumer root and named core/storage/presentation source files in
        independent directory layouts.
    """
    core, data, ui = request.param
    root = tmp_path / 'consumer'
    root.mkdir()
    (root / 'popo.toml').write_text(
        '[swift-boundaries]\n'
        '[[swift-boundaries.layers]]\nname="core"\n'
        f'include=["{core}/**/*.swift"]\nallowed-imports=["Foundation"]\n'
        'forbidden-layers=["data","ui"]\nforbidden-symbols=["UserDefaults"]\n'
        '[[swift-boundaries.layers]]\nname="data"\n'
        f'include=["{data}/**/*.swift"]\nforbidden-layers=["ui"]\n'
        '[[swift-boundaries.layers]]\nname="ui"\n'
        f'include=["{ui}/**/*.swift"]\n',
        encoding='utf-8',
    )
    for folder, text in (
        (core, 'import Foundation\nstruct Rule {}'),
        (data, 'struct Store { let rule: Rule }'),
        (ui, 'struct Screen {}'),
    ):
        path = root / folder / 'Source.swift'
        path.parent.mkdir()
        path.write_text(text, encoding='utf-8')
    return BoundaryProject(
        root,
        *(root / folder / 'Source.swift' for folder in (core, data, ui)),
    )


# !SECTION


# SECTION: TESTS


class TestSwiftBoundaries:
    """
    Report only configured metadata, not arbitrary source contents.

    Collect structural imports and types without executing Swift tools.
    """

    def test_class_methods_do_not_declare_a_type_named_func(
        self,
        boundary_project: BoundaryProject,
    ) -> None:
        """
        Do not confuse class func with a nominal type declaration.

        Parameters
        ----------
        boundary_project : BoundaryProject
            Disposable repository and named core/storage/presentation source
            files in the selected directory layout.
        """
        boundary_project.data.write_text(
            'class Host {\n class func helper() {}\n}',
            encoding='utf-8',
        )
        boundary_project.core.write_text('func allowed() {}', encoding='utf-8')
        assert boundary_project.check() == []

    @pytest.mark.parametrize(
        'text',
        (
            '// Store UserDefaults\n',
            '/* Store /* UserDefaults */ Screen */\n',
            'let text = "Store UserDefaults Screen"\n',
            'let text = #"""\nStore UserDefaults Screen\n"""#\n',
        ),
    )
    def test_comments_and_strings_are_masked(
        self,
        boundary_project: BoundaryProject,
        text: str,
    ) -> None:
        """
        Reuse the existing Swift masker instead of a second comment regex.

        Parameters
        ----------
        boundary_project : BoundaryProject
            Disposable repository and named core/storage/presentation source
            files in the selected directory layout.
        text : str
            Swift comment or string content that lexical masking must ignore.
        """
        with boundary_project.core.open('a', encoding='utf-8') as stream:
            stream.write('\n' + text)
        assert boundary_project.check() == []

    @pytest.mark.parametrize(
        'source,rule',
        (
            ('import SwiftUI\nstruct Rule {}', 'forbidden import SwiftUI'),
            (
                '@preconcurrency import struct SwiftUI.View\nstruct Rule {}',
                'forbidden import SwiftUI',
            ),
            ('let value: Store', 'forbidden symbol Store'),
            ('let value: Screen', 'forbidden symbol Screen'),
            ('let value: UserDefaults', 'forbidden symbol UserDefaults'),
        ),
    )
    def test_forbidden_dependencies(
        self,
        boundary_project: BoundaryProject,
        source: str,
        rule: str,
    ) -> None:
        """
        Keep architecture choices independent of branded directory names.

        Parameters
        ----------
        boundary_project : BoundaryProject
            Disposable repository and named core/storage/presentation source
            files in the selected directory layout.
        source : str
            Synthetic Swift source introducing the configured dependency.
        rule : str
            Complete import or symbol rule description for line one.
        """
        boundary_project.core.write_text(source, encoding='utf-8')
        relative = boundary_project.core.relative_to(boundary_project.root).as_posix()
        assert boundary_project.check() == [f'{relative}:1: core: {rule}']

    @pytest.mark.parametrize(
        'source,rules',
        (
            ('struct Store { let value: Store }', ()),
            ('extension Store {}', ('forbidden symbol Store',)),
            ('struct UserDefaults {}', ('forbidden symbol UserDefaults',)),
        ),
    )
    def test_local_ownership_preserves_explicit_symbol_restrictions(
        self,
        boundary_project: BoundaryProject,
        source: str,
        rules: tuple[str, ...],
    ) -> None:
        """
        Exclude local types without granting ownership to extensions.

        Parameters
        ----------
        boundary_project : BoundaryProject
            Disposable repository and named core/storage/presentation source
            files in the selected directory layout.
        source : str
            Core declaration that shares an owned or explicitly banned name.
        rules : tuple[str, ...]
            Complete line-one rule descriptions, empty for local ownership.

        Notes
        -----
        A local Store declaration suppresses cross-layer Store restrictions.
        Extensions do not establish ownership, and an explicitly forbidden
        UserDefaults name remains forbidden even when declared locally.
        """
        boundary_project.core.write_text(source, encoding='utf-8')
        relative = boundary_project.core.relative_to(boundary_project.root).as_posix()
        assert boundary_project.check() == [
            f'{relative}:1: core: {rule}' for rule in rules
        ]

    @pytest.mark.parametrize('case', ('deleted', 'undecodable', 'escaped'))
    def test_missing_or_unreadable_layers_cannot_pass(
        self,
        boundary_project: BoundaryProject,
        symlink: Callable[[Path, Path], None],
        case: str,
    ) -> None:
        """
        Incomplete source inventories cannot establish architecture safety.

        Parameters
        ----------
        boundary_project : BoundaryProject
            Disposable repository and named core/storage/presentation source
            files in the selected directory layout.
        symlink : collections.abc.Callable[[pathlib.Path, pathlib.Path], None]
            Platform-aware link creator; unavailable link operations skip.
        case : str
            Independent missing, malformed, unreadable or escaping input
            scenario.
        """
        root = boundary_project.root
        path = boundary_project.data
        data = path.parent.name
        if case == 'undecodable':
            path.write_bytes(b'\xff')
        else:
            path.unlink()
            if case == 'escaped':
                outside = root.parent / 'outside.swift'
                outside.write_bytes(b'\xffPRIVATE outside source')
                symlink(path, outside)
        expected = {
            'deleted': [f'data: no inputs match: {data}/**/*.swift'],
            'undecodable': [f'{data}/Source.swift: cannot read UTF-8 input'],
            'escaped': [
                f'data: {data}/Source.swift: input escapes selected root',
                f'data: no inputs match: {data}/**/*.swift',
            ],
        }
        assert boundary_project.check() == expected[case]
        if case == 'escaped':
            assert path.is_symlink()
            assert path.resolve() == outside

    def test_native_imports_and_regex_masking(
        self,
        boundary_project: BoundaryProject,
    ) -> None:
        """
        Inspect same-line attributed imports but ignore literal fake code.

        Parameters
        ----------
        boundary_project : BoundaryProject
            Disposable repository and named core/storage/presentation source
            files in the selected directory layout.
        """
        boundary_project.core.write_text(
            'import Foundation; @preconcurrency import struct SwiftUI.View\n'
            'let regex = /UserDefaults/\nlet text = #"import Blocked"#',
            encoding='utf-8',
        )
        relative = boundary_project.core.relative_to(boundary_project.root).as_posix()
        assert boundary_project.check() == [
            f'{relative}:1: core: forbidden import SwiftUI',
        ]

    @pytest.mark.parametrize(
        'declaration,name',
        (
            ('struct Store {}', 'Store'),
            ('class Store {}', 'Store'),
            ('enum Store {}', 'Store'),
            ('actor Store {}', 'Store'),
            ('protocol Store {}', 'Store'),
            ('typealias Store = Int', 'Store'),
            ('struct First {}; struct Target {}', 'Target'),
            ('typealias Target = Int', 'Target'),
            ('protocol Target {}', 'Target'),
            ('actor Target {}', 'Target'),
            ('enum Target { case value }', 'Target'),
            ('class Host { class func helper() {} }; struct Target {}', 'Target'),
        ),
    )
    def test_nominal_and_alias_names_are_collected(
        self,
        boundary_project: BoundaryProject,
        declaration: str,
        name: str,
    ) -> None:
        """
        Include the declaration categories supported by the boundary guard.

        Recognize native nominal/typealias names including same-line types.

        Parameters
        ----------
        boundary_project : BoundaryProject
            Disposable repository and named core/storage/presentation source
            files in the selected directory layout.
        declaration : str
            Nominal or typealias syntax supplying a forbidden type name.
        name : str
            Expected ownership name referenced independently from core code.
        """
        boundary_project.data.write_text(declaration, encoding='utf-8')
        boundary_project.core.write_text(f'let dependency: {name}', encoding='utf-8')
        relative = boundary_project.core.relative_to(boundary_project.root).as_posix()
        assert boundary_project.check() == [
            f'{relative}:1: core: forbidden symbol {name}',
        ]

    @pytest.mark.parametrize('allowed', (None, (), ('Foundation',)))
    def test_optional_import_policy_keeps_symbol_checks(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        allowed: tuple[str, ...] | None,
    ) -> None:
        """
        Skip absent import policy without suppressing import-token symbols.

        Parameters
        ----------
        tmp_path : Path
            Per-test temporary directory supplied by pytest.
        monkeypatch : pytest.MonkeyPatch
            Pytest fixture restoring patched attributes and environment values.
        allowed : tuple[str, ...] | None
            Permitted imports, or None to disable the allowlist.
        """
        policy = (
            '[[swift-boundaries.layers]]\nname="core"\ninclude=["source.swift"]\n'
            'forbidden-symbols=["Foundation"]\n'
        )
        if allowed is not None:
            policy += f'allowed-imports={list(allowed)!r}\n'
        (tmp_path / 'popo.toml').write_text(policy, encoding='utf-8')
        (tmp_path / 'source.swift').write_text('import Foundation\n', encoding='utf-8')
        imports = Mock(wraps=swift_boundaries._imports)
        monkeypatch.setattr(swift_boundaries, '_imports', imports)
        before = snapshot_files(tmp_path)
        assert validate(load_swift_boundaries_config(tmp_path)) == [
            *(
                ['source.swift:1: core: forbidden import Foundation']
                if allowed == ()
                else []
            ),
            'source.swift:1: core: forbidden symbol Foundation',
        ]
        assert imports.call_count == int(allowed is not None)
        assert snapshot_files(tmp_path) == before


# !SECTION
