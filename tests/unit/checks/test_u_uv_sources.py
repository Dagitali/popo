"""
:mod:`tests.unit.checks.test_u_uv_sources` module.

Unit tests for :mod:`popo.checks.uv_sources`.

Notes
-----
Reject dependency origin and artifact tampering before advisory lookup.

Lock fixtures use dynamic dictionaries so tests can replace nested values with
invalid shapes without constraining the mutation interface.
"""

from typing import Any

import pytest

from popo.checks import uv_sources

# SECTION: CONSTANTS

REPOSITORY = 'https://example.com/tools.git'

REVISION = 'a' * 40


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(name='lock')
def lock_fixture() -> dict[str, Any]:
    """
    Build a reviewed editable, Git and registry lock for mutation tests.

    Returns
    -------
    dict[str, Any]
        Lock graph with editable, Git and registry packages.
    """
    return {
        'package': [
            {'name': 'demo', 'source': {'editable': '.'}},
            {
                'name': 'tools',
                'source': {'git': f'{REPOSITORY}?rev={REVISION}#{REVISION}'},
            },
            {
                'name': 'example',
                'version': '1.0.0',
                'source': {'registry': 'https://pypi.org/simple'},
                'wheels': [
                    {
                        'url': 'https://files.pythonhosted.org/example.whl',
                        'hash': 'sha256:' + 'b' * 64,
                    },
                ],
            },
        ],
    }


# !SECTION


# SECTION: TESTS


class TestUvSources:
    """Exercise observable contracts and rejection boundaries."""

    def test_approved_sources_keep_registry_pins(
        self,
        lock: dict[str, Any],
    ) -> None:
        """
        Export registry pins after accepting the reviewed editable/Git sources.

        Parameters
        ----------
        lock : dict[str, Any]
            Editable, immutable Git and registry-package fixture.
        """
        assert uv_sources.inspect_lock(
            lock,
            'demo',
            {'tools': (REPOSITORY, REVISION)},
        ) == ['example==1.0.0']

    @pytest.mark.parametrize(
        'artifact',
        [
            {'url': 'http://files.pythonhosted.org/x', 'hash': 'sha256:' + 'b' * 64},
            {'url': 'https://unreviewed.example/x', 'hash': 'sha256:' + 'b' * 64},
            {'url': 'https://files.pythonhosted.org/x', 'hash': 'sha256:abc'},
        ],
    )
    def test_artifact_tampering_fails(
        self,
        lock: dict[str, Any],
        artifact: dict[str, str],
    ) -> None:
        """
        Reject artifact URLs or hashes outside the reviewed contract.

        Parameters
        ----------
        lock : dict[str, Any]
            Editable, immutable Git and registry-package fixture.
        artifact : dict[str, str]
            URL/hash mutation substituted for a reviewed registry artifact.
        """
        lock['package'][2]['wheels'] = [artifact]
        with pytest.raises(ValueError, match='artifact|SHA-256'):
            uv_sources.inspect_lock(lock, 'demo', {'tools': (REPOSITORY, REVISION)})

    def test_missing_artifacts_or_git_pins_fail(
        self,
        lock: dict[str, Any],
    ) -> None:
        """
        Reject missing artifact inventories and missing approved Git sources.

        Parameters
        ----------
        lock : dict[str, Any]
            Editable, immutable Git and registry-package fixture.
        """
        lock['package'][2]['wheels'] = []
        with pytest.raises(ValueError, match='Missing hashed'):
            uv_sources.inspect_lock(lock, 'demo', {'tools': (REPOSITORY, REVISION)})
        lock['package'] = lock['package'][:1]
        with pytest.raises(ValueError, match='missing'):
            uv_sources.inspect_lock(lock, 'demo', {'tools': (REPOSITORY, REVISION)})

    @pytest.mark.parametrize('revision', ['main', 'v0.24.6', 'a' * 39])
    def test_mutable_or_incomplete_revision_fails(
        self,
        lock: dict[str, Any],
        revision: str,
    ) -> None:
        """
        Reject mutable and incomplete Git revision declarations.

        Parameters
        ----------
        lock : dict[str, Any]
            Editable, immutable Git and registry-package fixture.
        revision : str
            Mutable or incomplete revision used to test source rejection.
        """
        with pytest.raises(ValueError, match='immutable'):
            uv_sources.inspect_lock(lock, 'demo', {'tools': (REPOSITORY, revision)})

    @pytest.mark.parametrize(
        'source',
        [
            {'registry': 'http://pypi.org/simple'},
            {'registry': 'https://unreviewed.example/simple'},
            {'editable': '/tmp/another-project'},
            {'git': 'https://github.com/another/project.git@main'},
        ],
    )
    def test_unapproved_origins_fail(
        self,
        lock: dict[str, Any],
        source: dict[str, str],
    ) -> None:
        """
        Reject an origin outside the configured source boundary.

        Parameters
        ----------
        lock : dict[str, Any]
            Editable, immutable Git and registry-package fixture.
        source : dict[str, str]
            Unapproved origin substituted for the registry package source.
        """
        lock['package'][2]['source'] = source
        with pytest.raises(ValueError, match='origin'):
            uv_sources.inspect_lock(lock, 'demo', {'tools': (REPOSITORY, REVISION)})


# !SECTION
