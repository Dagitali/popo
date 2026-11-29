"""
:mod:`tests.unit.checks.test_u_upstream` module.

Exercise strict provenance schemas, path safety, checksums, and reviewed
deviations.
"""

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from popo.checks.upstream import validate
from popo.config import ConfigurationError
from popo.config.upstream import load_upstream_config
from tests.support.files import snapshot_files

# SECTION: CONSTANTS


TODAY = date(2026, 11, 29)
REVIEW = {
    'reason': 'Retain project-owned behavior',
    'owner': 'platform maintainers',
    'reviewedOn': '2026-11-01',
    'reviewBy': '2027-01-01',
}


# !SECTION


# SECTION: TESTS


class TestUpstream:
    """Reject drift without executing or rewriting consumer files."""

    @pytest.mark.parametrize(
        'scenario',
        ('unreviewed', 'reviewed', 'expired', 'future', 'unchanged'),
    )
    def test_customization_reviews(
        self,
        upstream_consumer: Path,
        scenario: str,
    ) -> None:
        """
        Accept only changed bytes with current accountable review metadata.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Disposable valid consumer.
        scenario : str
            Reviewed, missing, stale, future, or unnecessary customization.
        """
        manifest = upstream_consumer / 'copies/upstream.json'
        record = json.loads(manifest.read_text())
        entry = record['files'][0]
        if scenario != 'unchanged':
            (upstream_consumer / 'copies/tool.txt').write_bytes(b'custom\n')
            entry['sha256'] = hashlib.sha256(b'custom\n').hexdigest()
        if scenario != 'unreviewed':
            entry['customization'] = REVIEW.copy()
        if scenario == 'expired':
            entry['customization']['reviewBy'] = '2026-11-28'
        if scenario == 'future':
            entry['customization']['reviewedOn'] = '2026-12-01'
        manifest.write_text(json.dumps(record))
        findings = validate(load_upstream_config(upstream_consumer), today=TODAY)
        assert bool(findings) == (scenario != 'reviewed')

    @pytest.mark.parametrize(
        'setting',
        (
            'missing',
            'unknown',
            'empty',
            'duplicate',
            'escape',
            'boolean',
            'manifest-drive',
            'include-drive',
        ),
    )
    def test_invalid_configuration(
        self,
        upstream_consumer: Path,
        setting: str,
    ) -> None:
        """
        Fail closed for invalid opt-in configuration.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Disposable consumer whose policy alone is replaced.
        setting : str
            Malformed policy selection.
        """
        policies = {
            'missing': '',
            'unknown': '[upstream]\nextra=true',
            'empty': '[upstream]\nmanifests=[]',
            'duplicate': '[upstream]\nmanifests=["a", "a"]',
            'escape': '[upstream]\nmanifests=["../a"]',
            'manifest-drive': '[upstream]\nmanifests=["C:/manifest.json"]',
            'include-drive': '[upstream]\nmanifests=["a"]\ninclude=["C:/*.txt"]',
            'boolean': '[upstream]\nmanifests=["a"]\nrequire-pinned="false"',
        }
        (upstream_consumer / 'popo.toml').write_text(policies[setting])
        with pytest.raises(ConfigurationError):
            load_upstream_config(upstream_consumer)

    @pytest.mark.parametrize(
        'content',
        ('{', '{"schemaVersion":2,"schemaVersion":2}', '[]', 'null'),
    )
    def test_invalid_json(
        self,
        upstream_consumer: Path,
        content: str,
    ) -> None:
        """
        Return findings for malformed, duplicate-key, or non-object manifests.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Disposable consumer.
        content : str
            Untrusted manifest text.
        """
        (upstream_consumer / 'copies/upstream.json').write_text(content)
        assert validate(load_upstream_config(upstream_consumer), today=TODAY)

    @pytest.mark.parametrize(
        'scenario',
        (
            'checksum',
            'missing-file',
            'missing-manifest',
            'uncovered',
            'no-match',
            'duplicate',
            'case-collision',
            'self-reference',
            'non-utf8',
            'oversized',
            'directory',
            'directory-only',
            'symlink-file',
            'symlink-parent',
            'symlink-manifest',
        ),
    )
    def test_local_integrity_and_coverage(
        self,
        upstream_consumer: Path,
        scenario: str,
    ) -> None:
        """
        Cover missing evidence, unsafe paths, duplicate ownership, and drift.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Disposable consumer directory.
        scenario : str
            Input mutation that must never pass silently.
        """
        manifest = upstream_consumer / 'copies/upstream.json'
        target = upstream_consumer / 'copies/tool.txt'
        record = json.loads(manifest.read_text())
        if scenario == 'checksum':
            target.write_bytes(b'PRIVATE FILE CONTENT')
        elif scenario == 'missing-file':
            target.unlink()
        elif scenario == 'missing-manifest':
            manifest.unlink()
        elif scenario == 'uncovered':
            (target.parent / 'extra.txt').write_text('extra')
        elif scenario == 'no-match':
            policy = upstream_consumer / 'popo.toml'
            policy.write_text(
                policy.read_text().replace('copies/*.txt', 'copies/*.absent'),
            )
        elif scenario in ('duplicate', 'case-collision'):
            entry = record['files'][0].copy()
            if scenario == 'case-collision':
                entry['path'] = 'TOOL.txt'
            record['files'].append(entry)
            manifest.write_text(json.dumps(record))
        elif scenario == 'self-reference':
            record['files'][0]['path'] = 'upstream.json'
            manifest.write_text(json.dumps(record))
        elif scenario == 'non-utf8':
            manifest.write_bytes(b'\xff')
        elif scenario == 'oversized':
            manifest.write_text(' ' * (2 * 1024 * 1024 + 1))
        elif scenario == 'directory-only':
            (upstream_consumer / 'only-directory').mkdir()
            policy = upstream_consumer / 'popo.toml'
            policy.write_text(
                policy.read_text().replace('copies/*.txt', 'only-directory'),
            )
        elif scenario == 'directory':
            target.unlink()
            target.mkdir()
        elif scenario == 'symlink-file':
            target.unlink()
            target.symlink_to(manifest)
        elif scenario == 'symlink-manifest':
            saved = manifest.with_suffix('.saved')
            manifest.rename(saved)
            manifest.symlink_to(saved)
        elif scenario == 'symlink-parent':
            saved = upstream_consumer / 'saved'
            target.parent.rename(saved)
            (upstream_consumer / 'copies').symlink_to(saved, target_is_directory=True)
        before = snapshot_files(upstream_consumer)
        findings = validate(load_upstream_config(upstream_consumer), today=TODAY)
        assert findings
        assert 'PRIVATE FILE CONTENT' not in '\n'.join(findings)
        assert snapshot_files(upstream_consumer) == before

    def test_pinning_default_requires_an_immutable_revision(
        self,
        upstream_consumer: Path,
    ) -> None:
        """
        Require explicit consent before accepting unpublished source
        provenance.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Consumer initially allowing reviewed preparation copies.
        """
        policy = upstream_consumer / 'popo.toml'
        policy.write_text(policy.read_text().replace('require-pinned=false', ''))
        assert 'immutable' in '\n'.join(
            validate(load_upstream_config(upstream_consumer)),
        )

    @pytest.mark.parametrize(
        'field,value',
        [
            ('schemaVersion', 1),
            ('schemaVersion', True),
            ('unexpected', True),
            ('upstream.revision', 'main'),
            ('upstream.revision', 'a' * 40),
            ('upstream.repository', 'https://user:secret@example.com/a/b'),
            ('upstream.repository', 'https://example.com/a/b?token=PRIVATE'),
            ('upstream.state', 'tagged'),
            ('upstream.state', 'pinned'),
            ('files.path', '../escape'),
            ('files.path', '/absolute'),
            ('files.path', 'C:/absolute'),
            ('files.path', 'a//b'),
            ('files.path', './a'),
            ('files.path', 'a/../b'),
            ('files.path', 'a\\b'),
            ('files.path', 'a/'),
            ('files.sha256', 'f' * 63),
            ('files.sha256', 'F' * 64),
            ('files.customization', {'reason': 'missing required review'}),
        ],
    )
    def test_schema_rejects_invalid_contracts(
        self,
        upstream_consumer: Path,
        field: str,
        value: Any,
    ) -> None:
        """
        Reject unsafe provenance and unsupported manifest shapes without leaks.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Consumer containing one valid v2 manifest.
        field : str
            Root, provenance, or first file property to replace.
        value : object
            Deliberately invalid synthetic field value.
        """
        manifest = upstream_consumer / 'copies/upstream.json'
        record = json.loads(manifest.read_text())
        section, _, key = field.partition('.')
        owner = (
            record
            if not key
            else record['files'][0]
            if section == 'files'
            else record[section]
        )
        owner[key or section] = value
        manifest.write_text(json.dumps(record))
        findings = validate(load_upstream_config(upstream_consumer), today=TODAY)
        assert findings
        assert 'PRIVATE' not in '\n'.join(findings)

    def test_valid_copy_is_read_only(
        self,
        upstream_consumer: Path,
    ) -> None:
        """
        Preserve every input byte when validating a correct copied file.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Disposable synthetic consumer.
        """
        before = snapshot_files(upstream_consumer)
        assert validate(load_upstream_config(upstream_consumer), today=TODAY) == []
        assert snapshot_files(upstream_consumer) == before


# !SECTION
