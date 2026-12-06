"""
:mod:`tests.meta.test_m_package_artifacts` module.

Verify public distribution content and entry-point contracts.
"""

import configparser
import tarfile
from email.parser import BytesParser
from pathlib import Path
from zipfile import ZipFile

from packaging.requirements import Requirement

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
            with ZipFile(artifact) as archive:
                names = set(archive.namelist())
                assert {
                    'popo/__init__.py',
                    'popo/__main__.py',
                    'popo/cli.py',
                    'popo/py.typed',
                    'popo/schemas/upstream-manifest-v2.schema.json',
                    'popo/checks/automation.py',
                    'popo/checks/apple_project.py',
                    'popo/checks/apple_resources.py',
                    'popo/config/apple_contracts.py',
                    'popo/config/release_contracts.py',
                    'popo/config/apple_ci.py',
                    'popo/config/apple_simulators.py',
                    'popo/simulators.py',
                    'popo/release_draft.py',
                    'popo/artifact_report.py',
                    'popo/checks/apple_ci.py',
                    'popo/checks/release_evidence.py',
                    'popo/checks/apple_artifact.py',
                } <= names
                metadata = archive.read(
                    next(n for n in names if n.endswith('/METADATA')),
                )
                entries = archive.read(
                    next(n for n in names if n.endswith('/entry_points.txt')),
                ).decode()
                parser = configparser.ConfigParser()
                parser.read_string(entries)
                assert parser['console_scripts']['popo'] == 'popo.cli:main'
        else:
            with tarfile.open(artifact, 'r:gz') as archive:
                names = set(archive.getnames())
                roots = {name.split('/')[0] for name in names}
                assert len(roots) == 1, roots
                root = roots.pop()
                assert {
                    f'{root}/pyproject.toml',
                    f'{root}/upstream.json',
                    f'{root}/docs/apple-ci-policy.md',
                    f'{root}/docs/apple-contracts.md',
                    f'{root}/docs/apple-simulators.md',
                    f'{root}/docs/release-contracts.md',
                    f'{root}/docs/upstream-manifests.md',
                    f'{root}/src/popo/py.typed',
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
                member = f'{root}/PKG-INFO'
                stream = archive.extractfile(member)
                assert stream is not None
                with stream:
                    metadata = stream.read()
        prefix = 'popo/' if artifact.suffix == '.whl' else f'{root}/src/popo/'
        assert {
            f'{prefix}config/{filename}'
            for filename in (
                '__init__.py',
                '_common.py',
                'project.py',
                'dependencies.py',
                'python_policy.py',
                'swift_policy.py',
                'automation.py',
                'source_checks.py',
                'test_results.py',
                'swift_boundaries.py',
            )
        } <= names
        assert {
            f'{prefix}checks/{filename}'
            for filename in (
                '_source_inputs.py',
                '_source_documentation.py',
                '_source_declarations.py',
                '_python_declarations.py',
                '_swift_documentation.py',
                '_python_documentation.py',
                '_swift_declarations.py',
                '_swift_syntax.py',
                '_python_syntax.py',
                'python_source.py',
                'swift_source.py',
                'swift_policy.py',
                '_toolchain_policy.py',
                'logs.py',
                'test_results.py',
                'swift_boundaries.py',
            )
        } <= names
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
