"""
:mod:`tests.unit.test_u_inventory_documents` module.

Validate committed inventory documents, checksums, and CLI error channels.
"""

import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from popo import inventory
from popo.cli import main
from tests.support.files import snapshot_files
from tests.support.inventory import repository

# SECTION: TESTS


class TestInventoryDocuments:
    """Verify public inventory evidence, rendering, and CLI error channels."""

    @pytest.mark.parametrize('format_', ['json', 'spdx'])
    def test_committed_bytes_and_read_only_cli(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        format_: str,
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
                    'Example',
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
                'name': 'Example',
                'revision': commit,
                'scope': 'committed-blobs',
                'files': [
                    {'path': f.path, 'mode': f.mode, 'sha256': f.sha256}
                    for f in expected_inventory_files
                ],
            }
        else:
            assert report['spdxVersion'] == 'SPDX-2.3'
            assert commit in report['comment']
            assert 'documentComment' not in report
            identifiers = [f['SPDXID'] for f in report['files']]
            assert len(set(identifiers)) == len(expected_inventory_files)
            assert report['files'] == [
                {
                    'SPDXID': identifier,
                    'fileName': './' + f.path,
                    'checksums': [
                        {'algorithm': 'SHA1', 'checksumValue': f.sha1},
                        {'algorithm': 'SHA256', 'checksumValue': f.sha256},
                    ],
                    'licenseConcluded': 'NOASSERTION',
                    'licenseInfoInFiles': ['NOASSERTION'],
                    'copyrightText': 'NOASSERTION',
                }
                for identifier, f in zip(
                    identifiers,
                    expected_inventory_files,
                    strict=True,
                )
            ]
            payload = ''.join(sorted(f.sha1 for f in expected_inventory_files)).encode()
            expected = hashlib.sha1(payload, usedforsecurity=False).hexdigest()
            assert (
                report['packages'][0]['packageVerificationCode'][
                    'packageVerificationCodeValue'
                ]
                == expected
            )
            assert report['packages'][0]['licenseDeclared'] == 'NOASSERTION'
            assert report['relationships'] == [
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
            ]
        assert snapshot_files(tmp_path) == before

    @pytest.mark.parametrize('name', ['', ' ', 'two\nlines', 'null\0name'])
    def test_invalid_project_name(
        self,
        tmp_path: Path,
        name: str,
    ) -> None:
        """
        Reject names that cannot be represented as single-line SPDX metadata.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Disposable root for synthetic Git objects and checkout edits.
        name : str
            Invalid single-line metadata value selected by the fixture.
        """
        with (
            patch.object(inventory, 'collect', autospec=True) as collect,
            pytest.raises(ValueError, match='^name must be nonblank single-line text$'),
        ):
            inventory.document(tmp_path, 'HEAD', name, 'json')
        collect.assert_not_called()

    @pytest.mark.parametrize('revision', ['missing', '--help', 'HEAD:no-file'])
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
