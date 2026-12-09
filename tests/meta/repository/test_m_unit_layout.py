"""
:mod:`tests.meta.repository.test_m_unit_layout` module.

Meta tests for source-to-unit-test ownership and discovery.

Notes
-----
Require discoverable unit-test ownership for every Python source module.
"""

import ast
import tomllib
from pathlib import Path

import pytest

# SECTION: CONSTANTS


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
SOURCE_ROOT = REPOSITORY_ROOT / 'src/popo'
UNIT_ROOT = REPOSITORY_ROOT / 'tests/unit'
SOURCE_MODULES = tuple(sorted(SOURCE_ROOT.rglob('*.py')))
SOURCE_TEST_STEMS = {
    source: source.stem.lstrip('_').removesuffix('__').replace('__', '_')
    for source in SOURCE_MODULES
}
SOURCE_SUITES = tuple(
    path
    for path in sorted(UNIT_ROOT.rglob('test_u_*.py'))
    if path.relative_to(UNIT_ROOT).parts[0] not in {'repository', 'schemas'}
)
SOURCE_SCHEMAS = tuple(sorted((SOURCE_ROOT / 'schemas').rglob('*.json')))


# !SECTION


# SECTION: TESTS


class TestSourceUnitLayout:
    """Keep source ownership visible in paths and collected test bodies."""

    @pytest.mark.parametrize(
        'source',
        tuple(
            pytest.param(path, id=path.relative_to(SOURCE_ROOT).as_posix())
            for path in SOURCE_MODULES
        ),
    )
    def test_every_source_module_has_unit_tests(self, source: Path) -> None:
        """
        Require at least one corresponding suite containing test methods.

        Private leading underscores and initializer trailing underscores are
        omitted from suite stems. Additional aspects follow a single underscore
        after the normalized source stem.

        Parameters
        ----------
        source : pathlib.Path
            Python implementation module selected from the source tree.
        """
        relative = source.relative_to(SOURCE_ROOT)
        directory = UNIT_ROOT / relative.parent
        stem = SOURCE_TEST_STEMS[source]
        suites = sorted(
            {
                *directory.glob(f'test_u_{stem}.py'),
                *directory.glob(f'test_u_{stem}_*.py'),
            },
        )
        assert suites, f'{relative}: missing mirrored unit suite'
        for suite in suites:
            tree = ast.parse(suite.read_text(encoding='utf-8'))
            assert any(
                isinstance(node, ast.ClassDef)
                and node.name.startswith('Test')
                and any(
                    isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and method.name.startswith('test_')
                    for method in node.body
                )
                for node in tree.body
            ), f'{suite.relative_to(UNIT_ROOT)}: missing test class methods'

    @pytest.mark.parametrize(
        'suite',
        tuple(
            pytest.param(path, id=path.relative_to(UNIT_ROOT).as_posix())
            for path in SOURCE_SUITES
        ),
    )
    def test_each_source_suite_has_one_owner(self, suite: Path) -> None:
        """
        Prefer the longest source stem and reject missing or tied owners.

        Exact names take precedence over shorter aspect prefixes, such as
        upstream_sources versus upstream. Normalized source-name collisions
        remain ambiguous and require explicit resolution.

        Parameters
        ----------
        suite : pathlib.Path
            Unit suite at the unit root or in a mirrored source directory.
        """
        relative = suite.relative_to(UNIT_ROOT)
        stem = suite.stem.removeprefix('test_u_')
        candidates = [
            (source, source_stem)
            for source, source_stem in SOURCE_TEST_STEMS.items()
            if source.relative_to(SOURCE_ROOT).parent == relative.parent
            and (stem == source_stem or stem.startswith(source_stem + '_'))
        ]
        longest = max((len(name) for _, name in candidates), default=0)
        owners = [source for source, name in candidates if len(name) == longest]
        assert len(owners) == 1, (relative, owners)

    @pytest.mark.parametrize(
        'schema',
        tuple(
            pytest.param(path, id=path.relative_to(SOURCE_ROOT).as_posix())
            for path in SOURCE_SCHEMAS
        ),
    )
    def test_bundled_schema_has_corresponding_suite(self, schema: Path) -> None:
        """
        Keep bundled JSON contracts represented under the schema test folder.

        Parameters
        ----------
        schema : pathlib.Path
            Bundled source schema whose filename determines the unit suite.
        """
        stem = schema.name.removesuffix('.json').replace('-', '_').replace('.', '_')
        suite = UNIT_ROOT / 'schemas' / f'test_u_{stem}.py'
        assert suite.is_file(), schema.relative_to(SOURCE_ROOT)

    def test_unit_module_names_use_single_underscores(self) -> None:
        """
        Use single underscores throughout unit-test module filenames.
        """
        for suite in UNIT_ROOT.rglob('test_u_*.py'):
            assert '__' not in suite.name, suite

    def test_default_discovery_keeps_repository_meta_checks(self) -> None:
        """
        Select deterministic meta-tests without selecting artifact builds.
        """
        with (REPOSITORY_ROOT / 'pyproject.toml').open('rb') as stream:
            settings = tomllib.load(stream)
        assert settings['tool']['pytest']['testpaths'] == [
            'tests/unit',
            'tests/integration',
            'tests/meta/repository',
        ]

    def test_unit_suites_use_source_or_repository_scope(self) -> None:
        """Keep checkout-only automation tests outside source-owned suites."""
        assert not (UNIT_ROOT / 'popo').exists()
        assert all(
            len(path.relative_to(UNIT_ROOT).parts) == 1
            or path.relative_to(UNIT_ROOT).parts[0]
            in {'checks', 'config', 'schemas', 'repository'}
            for path in UNIT_ROOT.rglob('test_*.py')
        )


# !SECTION
