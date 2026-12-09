"""
:mod:`tests.unit.test_u_inventory_documents` module.

Unit tests for :mod:`popo.inventory`.

Notes
-----
Validate committed inventory documents, checksums, and CLI error channels.
"""

import hashlib
import json
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

import pytest

from popo import inventory
from popo.cli import main
from tests.support.files import snapshot_files
from tests.support.inventory import repository

# SECTION: TESTS


class TestInventoryDocuments:
    """Verify public inventory evidence, rendering, and CLI error channels."""

    @pytest.mark.parametrize('name', ('Example', 'two words', '例🚀'))
    @pytest.mark.parametrize('format_', ('json', 'spdx'))
    def test_committed_bytes_and_read_only_cli(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        format_: str,
        name: str,
        expected_inventory_files: tuple[inventory.SourceFile, ...],
    ) -> None:
        """
        Keep worktree/index edits out of both formats without modifying files.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable root for synthetic Git objects and checkout edits.
        capsys : pytest.CaptureFixture[str]
            Captured public CLI output, including failure channels.
        format_ : str
            Selected plain JSON or source-only SPDX representation.
        name : str
            Literal project name, including spaces and non-BMP Unicode.
        expected_inventory_files : tuple[SourceFile, ...]
            Independent committed paths, modes, and content checksums.
        """
        commit = repository(tmp_path)
        before = snapshot_files(tmp_path)
        assert (
            main(
                [
                    'source-inventory',
                    '--root',
                    str(tmp_path),
                    '--revision',
                    'fixture-tag',
                    '--name',
                    name,
                    '--format',
                    format_,
                ],
            )
            == 0
        )
        captured = capsys.readouterr()
        assert captured.err == ''
        report = json.loads(captured.out)
        if format_ == 'json':
            assert report == {
                'schema_version': 1,
                'kind': 'source-inventory',
                'name': name,
                'revision': commit,
                'scope': 'committed-blobs',
                'files': [
                    {'path': f.path, 'mode': f.mode, 'sha256': f.sha256}
                    for f in expected_inventory_files
                ],
            }
        else:
            namespace = report['documentNamespace']
            prefix = f'https://spdx.org/spdxdocs/source-{commit}-'
            assert namespace.startswith(prefix)
            identity = UUID(namespace.removeprefix(prefix))
            assert identity.version == 4
            assert namespace == prefix + str(identity)
            created = report['creationInfo']['created']
            assert (
                datetime.strptime(created, '%Y-%m-%dT%H:%M:%SZ').strftime(
                    '%Y-%m-%dT%H:%M:%SZ',
                )
                == created
            )
            identifiers = [
                'SPDXRef-File-' + hashlib.sha256(file.path.encode()).hexdigest()
                for file in expected_inventory_files
            ]
            payload = ''.join(sorted(f.sha1 for f in expected_inventory_files)).encode()
            assert report == {
                'spdxVersion': 'SPDX-2.3',
                'dataLicense': 'CC0-1.0',
                'SPDXID': 'SPDXRef-DOCUMENT',
                'name': f'{name} committed source inventory',
                'documentNamespace': namespace,
                'creationInfo': {
                    'created': created,
                    'creators': ['Tool: popo source-inventory'],
                },
                'comment': (
                    f'Source/assets at commit {commit}. Not a binary dependency SBOM.'
                ),
                'files': [
                    {
                        'SPDXID': identifier,
                        'fileName': './' + file.path,
                        'checksums': [
                            {'algorithm': 'SHA1', 'checksumValue': file.sha1},
                            {'algorithm': 'SHA256', 'checksumValue': file.sha256},
                        ],
                        'licenseConcluded': 'NOASSERTION',
                        'licenseInfoInFiles': ['NOASSERTION'],
                        'copyrightText': 'NOASSERTION',
                    }
                    for identifier, file in zip(
                        identifiers,
                        expected_inventory_files,
                        strict=True,
                    )
                ],
                'packages': [
                    {
                        'SPDXID': 'SPDXRef-Source',
                        'name': f'{name} source',
                        'downloadLocation': 'NOASSERTION',
                        'filesAnalyzed': True,
                        'packageVerificationCode': {
                            'packageVerificationCodeValue': hashlib.sha1(
                                payload,
                                usedforsecurity=False,
                            ).hexdigest(),
                        },
                        'licenseConcluded': 'NOASSERTION',
                        'licenseDeclared': 'NOASSERTION',
                        'licenseInfoFromFiles': ['NOASSERTION'],
                        'copyrightText': 'NOASSERTION',
                    },
                ],
                'relationships': [
                    {
                        'spdxElementId': 'SPDXRef-DOCUMENT',
                        'relationshipType': 'DESCRIBES',
                        'relatedSpdxElement': 'SPDXRef-Source',
                    },
                    *(
                        {
                            'spdxElementId': 'SPDXRef-Source',
                            'relationshipType': 'CONTAINS',
                            'relatedSpdxElement': identifier,
                        }
                        for identifier in identifiers
                    ),
                ],
            }
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('format_', ('json', 'spdx'))
    @pytest.mark.parametrize(
        'name',
        ('', ' ', 'two\nlines', 'two\rlines', 'null\0name'),
    )
    def test_invalid_project_name(
        self,
        tmp_path: Path,
        name: str,
        format_: str,
    ) -> None:
        """
        Reject names that cannot be represented as single-line SPDX metadata.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable root for synthetic Git objects and checkout edits.
        name : str
            Invalid single-line metadata value selected by the fixture.
        format_ : str
            JSON or SPDX renderer, both rejecting names before collection.
        """
        with (
            patch.object(inventory, 'collect', autospec=True) as collect,
            pytest.raises(ValueError, match='^name must be nonblank single-line text$'),
        ):
            inventory.document(tmp_path, 'HEAD', name, format_)
        collect.assert_not_called()

    @pytest.mark.parametrize('revision', ('missing', '--help', 'HEAD:no-file'))
    def test_invalid_revision_has_no_partial_json(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        revision: str,
    ) -> None:
        """
        Reject invalid revisions without emitting partial evidence.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable root for synthetic Git objects and checkout edits.
        capsys : pytest.CaptureFixture[str]
            Captured public CLI output, including failure channels.
        revision : str
            Invalid revision expression selected by parameterization.
        """
        repository(tmp_path)
        before = snapshot_files(tmp_path)
        assert (
            main(
                ['source-inventory', '--root', str(tmp_path), '--revision=' + revision],
            )
            == 1
        )
        captured = capsys.readouterr()
        assert captured.out == ''
        assert captured.err == (
            'error: source-inventory: local Git rev-parse failed; '
            'check repository and revision\n'
        )
        assert snapshot_files(tmp_path) == before

    def test_spdx_generations_have_distinct_namespaces(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Verify spdx generations have distinct namespaces.

        Avoid reusing one SPDX namespace across independently created
        documents.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable root for synthetic Git objects and checkout edits.
        """
        repository(tmp_path)
        first = inventory.document(tmp_path, 'HEAD', 'Example', 'spdx')
        second = inventory.document(tmp_path, 'HEAD', 'Example', 'spdx')
        assert first['documentNamespace'] != second['documentNamespace']
        assert first['files'] == second['files']

    def test_unsupported_format(
        self,
        tmp_path: Path,
    ) -> None:
        """
        Reject unsupported direct rendering formats before collection.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable root for synthetic Git objects and checkout edits.
        """
        with (
            patch.object(inventory, 'collect', autospec=True) as collect,
            pytest.raises(ValueError, match='^inventory format must be json or spdx$'),
        ):
            inventory.document(tmp_path, 'HEAD', 'Example', 'xml')
        collect.assert_not_called()
