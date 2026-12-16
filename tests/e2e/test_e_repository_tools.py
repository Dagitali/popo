"""
:mod:`tests.e2e.test_e_repository_tools` module.

End-to-end tests for installed repository-tool checks and explicit operations.

Notes
-----
Installed repository-tool checks work without source-path overrides.
"""

import hashlib
import json
from pathlib import Path

import pytest

from tests.support.installation import Installation

# SECTION: TESTS


class TestInstalledRepositoryTools:
    """Exercise public checks from both wheel and sdist installations."""

    def test_explicit_operations_are_discoverable(
        self,
        installation: Installation,
    ) -> None:
        """
        Setup operation help imports from the installed distribution.

        Parameters
        ----------
        installation : Installation
            Wheel or sdist installed in an isolated interpreter.
        """
        result = installation.execute(
            str(installation.python),
            '-m',
            'popo.repository_tools',
            '--help',
        )
        assert result.returncode == 0, result.stdout + result.stderr
        for name in ['install-hooks', 'verify-bootstrap', 'export-registry-pins']:
            assert name in result.stdout

    @pytest.mark.parametrize('module', [False, True])
    def test_manifest_and_sources(
        self,
        installation: Installation,
        tmp_path: Path,
        module: bool,
    ) -> None:
        """
        Installed checks preserve bytes and reject subsequent drift.

        Parameters
        ----------
        installation : Installation
            Wheel or sdist installed in an isolated interpreter.
        tmp_path : pathlib.Path
            Isolated directory supplied by pytest for this scenario.
        module : bool
            Select the installed module instead of its console entry point.
        """
        (tmp_path / 'pyproject.toml').write_text('[project]\nname="example"\n')
        (tmp_path / 'uv.lock').write_text(
            '[[package]]\nname="example"\nsource={editable="."}\n'
            '[[package]]\nname="sample"\nversion="1.0"\n'
            'source={registry="https://pypi.org/simple"}\n'
            'wheels=[{url="https://files.pythonhosted.org/sample.whl",hash="sha256:'
            + 'a' * 64
            + '"}]\n',
        )
        document = tmp_path / 'README.md'
        document.write_text('# Example\n')
        manifest = tmp_path / 'manifest.json'
        manifest.write_text(
            json.dumps(
                {
                    'version': 1,
                    'files': {
                        'README.md': hashlib.sha256(document.read_bytes()).hexdigest(),
                    },
                },
            ),
        )
        (tmp_path / 'popo.toml').write_text(
            'checks=["check-file-manifest","check-uv-sources"]\n'
            '[repository-tools]\nmanifest="manifest.json"\n',
        )
        result = installation.run('check-all', '--root', str(tmp_path), module=module)
        assert result.returncode == 0, result.stdout + result.stderr
        before = manifest.read_bytes()
        document.write_text('# Changed\n')
        result = installation.run(
            'check-file-manifest',
            '--root',
            str(tmp_path),
            module=module,
        )
        assert result.returncode == 1, result.stdout + result.stderr
        assert manifest.read_bytes() == before
        lock = tmp_path / 'uv.lock'
        lock.write_text(
            lock.read_text().replace(
                'https://pypi.org/simple',
                'https://unapproved.invalid/simple',
            ),
        )
        result = installation.run(
            'check-uv-sources',
            '--root',
            str(tmp_path),
            module=module,
        )
        assert result.returncode == 1, result.stdout + result.stderr
        assert 'configuration:' in result.stdout
        assert 'Traceback' not in result.stderr

    def test_metadata_and_reference_policy(
        self,
        installation: Installation,
        tmp_path: Path,
    ) -> None:
        """
        Installed opt-in style preserves YAML metadata boundaries.

        Parameters
        ----------
        installation : Installation
            Wheel or sdist installed in an isolated interpreter.
        tmp_path : pathlib.Path
            Isolated directory supplied by pytest for this scenario.
        """
        installation.execute('git', 'init', '--quiet', str(tmp_path))
        (tmp_path / 'popo.toml').write_text(
            '[docs-style]\ntitle-case=true\nreference-order=true\nreference-footer=true\n',
        )
        document = tmp_path / 'README.md'
        document.write_text(
            '---\ntitle: lower\n[metadata]: z.md\n---\n'
            '# Good Heading\n\n[real]: a.md\n',
        )
        for name in ['a.md', 'z.md']:
            (tmp_path / name).write_text('# Target\n')
        installation.execute('git', '-C', str(tmp_path), 'add', '.')
        result = installation.run('check-docs', '--root', str(tmp_path))
        assert result.returncode == 0, result.stdout + result.stderr
        document.write_text(document.read_text().replace('Good Heading', 'bad Heading'))
        result = installation.run('check-docs', '--root', str(tmp_path))
        assert result.returncode == 1, result.stdout + result.stderr


# !SECTION
