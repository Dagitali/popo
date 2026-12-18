"""
:mod:`tests.meta.test_m_package_artifacts` module.

Meta tests for wheel and source-distribution content contracts.

Notes
-----
Verify public distribution content and entry-point contracts.
"""

import configparser
import tarfile
from email.parser import BytesParser
from pathlib import Path
from zipfile import ZipFile

from packaging.requirements import Requirement

# SECTION: CONSTANTS


REQUIRED_PACKAGE_FILES = (
    '__init__.py',
    '__main__.py',
    'artifact_report.py',
    'checks/_python_declarations.py',
    'checks/_python_documentation.py',
    'checks/_python_syntax.py',
    'checks/_source_declarations.py',
    'checks/_source_documentation.py',
    'checks/_source_inputs.py',
    'checks/_swift_declarations.py',
    'checks/_swift_documentation.py',
    'checks/_swift_syntax.py',
    'checks/_toolchain_policy.py',
    'checks/apple_artifact.py',
    'checks/apple_ci.py',
    'checks/apple_project.py',
    'checks/apple_resources.py',
    'checks/automation.py',
    'checks/logs.py',
    'checks/python_source.py',
    'checks/release_evidence.py',
    'checks/swift_boundaries.py',
    'checks/swift_policy.py',
    'checks/swift_source.py',
    'checks/test_results.py',
    'cli.py',
    'config/__init__.py',
    'config/_common.py',
    'config/apple_ci.py',
    'config/apple_contracts.py',
    'config/apple_simulators.py',
    'config/automation.py',
    'config/dependencies.py',
    'config/project.py',
    'config/python_policy.py',
    'config/release_contracts.py',
    'config/source_checks.py',
    'config/swift_boundaries.py',
    'config/swift_policy.py',
    'config/test_results.py',
    'py.typed',
    'release_draft.py',
    'schemas/upstream-manifest-v2.schema.json',
    'simulators.py',
)


# !SECTION


# SECTION: TESTS


class TestPackageArtifacts:
    """
    Verify package artifacts contracts.

    Notes
    -----
    Inspect wheel and sdist contents, metadata, licensing, configuration
    modules, typing markers, and the wheel console entry point. Shared fixtures
    select validated artifacts; archive inspection does not extract them into
    the checkout.

    Both formats share explicit package-file expectations. Archive member
    names remain unique, and wheel metadata and entry points have exactly one
    record each under the same distribution directory.
    """

    def test_distribution_contract(
        self,
        artifact: Path,
        repository_root: Path,
    ) -> None:
        """
        Verify distribution contract.

        Verify wheel and sdist contents, metadata, typing, and entry-point
        contracts.

        Parameters
        ----------
        artifact : pathlib.Path
            Wheel or sdist selected by the shared artifact fixture.
        repository_root : pathlib.Path
            Candidate checkout whose complete release archive must be packaged.
        """
        if artifact.suffix == '.whl':
            prefix = 'popo/'
            with ZipFile(artifact) as archive:
                members = archive.namelist()
                names = set(members)
                (metadata_name,) = (
                    name for name in names if name.endswith('/METADATA')
                )
                (entry_name,) = (
                    name for name in names if name.endswith('/entry_points.txt')
                )
                assert metadata_name.rpartition('/')[0] == entry_name.rpartition('/')[0]
                metadata = archive.read(metadata_name)
                entries = archive.read(entry_name).decode()
                parser = configparser.ConfigParser()
                parser.read_string(entries)
                assert parser['console_scripts']['popo'] == 'popo.cli:main'
        else:
            with tarfile.open(artifact, 'r:gz') as archive:
                members = archive.getnames()
                names = set(members)
                roots = {name.split('/')[0] for name in names}
                assert len(roots) == 1, roots
                root = roots.pop()
                prefix = f'{root}/src/popo/'
                assert {
                    f'{root}/pyproject.toml',
                    f'{root}/upstream.json',
                    f'{root}/docs/apple-ci-policy.md',
                    f'{root}/docs/apple-contracts.md',
                    f'{root}/docs/apple-simulators.md',
                    f'{root}/docs/release-contracts.md',
                    f'{root}/docs/upstream-manifests.md',
                    f'{root}/docs/PYPI.md',
                    f'{root}/requirements/installers.txt',
                    f'{root}/tests/e2e/test_e_installers.py',
                    f'{root}/tests/e2e/test_e_apple_ci.py',
                    f'{root}/tests/e2e/test_e_apple_contracts.py',
                    f'{root}/tests/e2e/test_e_release_contracts.py',
                    f'{root}/tests/e2e/test_e_simulators.py',
                    f'{root}/tests/integration/test_i_apple_contracts.py',
                    f'{root}/tests/support/apple_ci.py',
                    f'{root}/tests/support/release_contracts.py',
                    f'{root}/tests/support/simulators.py',
                    f'{root}/tests/support/apple_contracts.py',
                    f'{root}/tests/unit/checks/test_u_apple_project_inputs.py',
                    f'{root}/Makefile',
                    f'{root}/.make/common.mk',
                    f'{root}/.make/python.mk',
                    f'{root}/.make/policy.mk',
                    f'{root}/.make/upstream.json',
                } <= names
                assert {
                    f'{root}/{path.relative_to(repository_root).as_posix()}'
                    for path in (repository_root / 'docs/releases').glob('*.md')
                } <= names
                assert {
                    f'{root}/{path.relative_to(repository_root).as_posix()}'
                    for layer in ('unit', 'meta')
                    for path in (repository_root / 'tests' / layer).rglob('*.py')
                } <= names
                assert not any(
                    name.startswith(f'{root}/tests/unit/popo/') for name in names
                )
                assert not any(
                    set(name.split('/'))
                    & {'.git', '.venv', '.build', '.swiftpm', '__pycache__'}
                    for name in names
                ), 'generated environments and caches must stay out of the sdist'
                for example in ('dbt', 'markdown'):
                    for path in (repository_root / 'examples' / example).rglob('*'):
                        if path.is_file():
                            member_name = (
                                f'{root}/{path.relative_to(repository_root).as_posix()}'
                            )
                            assert member_name in names
                            stream = archive.extractfile(member_name)
                            assert stream is not None
                            with stream:
                                assert stream.read() == path.read_bytes()
                member = f'{root}/PKG-INFO'
                stream = archive.extractfile(member)
                assert stream is not None
                with stream:
                    metadata = stream.read()
        assert len(names) == len(members), 'duplicate archive member names'
        assert {f'{prefix}{name}' for name in REQUIRED_PACKAGE_FILES} <= names
        assert f'{prefix}checks/swift_documentation.py' not in names
        assert f'{prefix}config.py' not in names
        assert f'{prefix}automation_config.py' not in names
        assert {'LICENSE', 'NOTICE'} <= {name.rsplit('/', 1)[-1] for name in names}
        parsed = BytesParser().parsebytes(metadata)
        assert parsed['Name'] == 'popo'
        assert parsed['Summary'] == 'Reusable repository policy and consistency checks'
        assert (
            'Documentation, https://github.com/Dagitali/popo/tree/main/docs'
            in parsed.get_all('Project-URL', [])
        )
        assert parsed['License-Expression'] == 'MIT'
        assert set(parsed['Requires-Python'].split(',')) == {'>=3.13', '<3.15'}
        runtime_dependencies = {
            Requirement(value).name.lower()
            for value in parsed.get_all('Requires-Dist', [])
            if 'extra ==' not in value
        }
        assert {
            'jsonschema',
            'packaging',
            'pyyaml',
            'tree-sitter',
            'tree-sitter-swift',
        } <= runtime_dependencies


# !SECTION
