"""
:mod:`tests.unit.checks.test_u_upstream` module.

Exercise strict provenance schemas, path safety, checksums, and coverage.

Customization review deadlines have a dedicated checker suite; configuration
loading is covered independently in the configuration layer.
"""

import json
from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest

from popo.checks.upstream import validate
from popo.config.upstream import load_upstream_config
from tests.support.files import snapshot_files

# SECTION: CONSTANTS


TODAY = date(2026, 11, 29)
MANIFEST_ERROR = (
    'copies/upstream.json: manifest is missing, unsafe, oversized, or invalid JSON'
)
SCHEMA_ERROR = (
    'copies/upstream.json: invalid upstream manifest v2 schema (or unsupported version)'
)
UNCOVERED_COPY = 'copies/tool.txt: copied file is not covered by an upstream manifest'
UNSAFE_COPY = (
    'copies/upstream.json: files/0: local file is missing, unsafe, or unreadable'
)
NO_MATCH = 'upstream.include: pattern matched no inputs: copies/*.txt'


# !SECTION


# SECTION: TESTS


class TestUpstream:
    """Reject drift without executing or rewriting consumer files."""

    @pytest.mark.parametrize(
        'field,value,message',
        [
            pytest.param(None, '{', MANIFEST_ERROR, id='malformed'),
            pytest.param(
                None,
                '{"schemaVersion":2,"schemaVersion":2}',
                MANIFEST_ERROR,
                id='duplicate-key',
            ),
            pytest.param(None, '[]', SCHEMA_ERROR, id='array'),
            pytest.param(None, 'null', SCHEMA_ERROR, id='null'),
            pytest.param(None, 'true', SCHEMA_ERROR, id='boolean'),
            pytest.param(None, '"PRIVATE"', SCHEMA_ERROR, id='string'),
            pytest.param(
                None,
                '{"files":[{"path":"tool.txt","path":"tool.txt"}]}',
                MANIFEST_ERROR,
                id='nested-duplicate-key',
            ),
            *(
                (field, value, SCHEMA_ERROR)
                for field, value in [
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
                ]
            ),
        ],
    )
    def test_invalid_manifest_contracts(
        self,
        upstream_consumer: Path,
        field: str | None,
        value: object,
        message: str,
    ) -> None:
        """
        Reject malformed JSON, unsafe provenance and invalid manifest shapes.

        Return findings for malformed, duplicate-key, or non-object manifests.
        Reject unsafe provenance and unsupported shapes without leaking input
        details, while preserving the uncovered-copy finding and source bytes.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Disposable consumer initially containing one valid v2 manifest.
        field : str or None
            Root, provenance, or first file property to replace, or None to
            supply complete untrusted manifest text.
        value : object
            Deliberately invalid synthetic field value, or raw JSON text when
            no field is selected.
        message : str
            Complete manifest-read or object-schema diagnostic, followed by
            the independently expected uncovered-copy finding.
        """
        manifest = upstream_consumer / 'copies/upstream.json'
        if field is None:
            assert isinstance(value, str)
            content = value
        else:
            record = json.loads(manifest.read_text(encoding='utf-8'))
            section, _, key = field.partition('.')
            owner = (
                record
                if not key
                else record['files'][0]
                if section == 'files'
                else record[section]
            )
            owner[key or section] = value
            content = json.dumps(record)
        manifest.write_text(content, encoding='utf-8')
        before = snapshot_files(upstream_consumer)
        assert validate(load_upstream_config(upstream_consumer), today=TODAY) == [
            message,
            UNCOVERED_COPY,
        ]
        assert snapshot_files(upstream_consumer) == before

    @pytest.mark.parametrize(
        'scenario,expected',
        (
            ('checksum', ['copies/upstream.json: files/0: local SHA-256 mismatch']),
            ('missing-file', [UNSAFE_COPY, NO_MATCH]),
            ('missing-manifest', [MANIFEST_ERROR, UNCOVERED_COPY]),
            (
                'uncovered',
                [
                    'copies/extra.txt: copied file is not covered '
                    'by an upstream manifest',
                ],
            ),
            (
                'no-match',
                ['upstream.include: pattern matched no inputs: copies/*.absent'],
            ),
            (
                'duplicate',
                ['copies/upstream.json: files/1: duplicate or self-referential path'],
            ),
            (
                'case-collision',
                ['copies/upstream.json: files/1: duplicate or self-referential path'],
            ),
            (
                'self-reference',
                [
                    'copies/upstream.json: files/0: duplicate or self-referential path',
                    UNCOVERED_COPY,
                ],
            ),
            ('non-utf8', [MANIFEST_ERROR, UNCOVERED_COPY]),
            ('oversized', [MANIFEST_ERROR, UNCOVERED_COPY]),
            ('directory', [UNSAFE_COPY, NO_MATCH]),
            (
                'directory-only',
                ['upstream.include: pattern matched no inputs: only-directory'],
            ),
            ('symlink-file', [UNSAFE_COPY]),
            ('symlink-parent', [MANIFEST_ERROR, UNCOVERED_COPY]),
            ('symlink-manifest', [MANIFEST_ERROR, UNCOVERED_COPY]),
        ),
    )
    def test_local_integrity_and_coverage(
        self,
        upstream_consumer: Path,
        scenario: str,
        expected: list[str],
        symlink: Callable[[Path, Path], None],
    ) -> None:
        """
        Cover missing evidence, unsafe paths, duplicate ownership, and drift.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Disposable consumer directory.
        scenario : str
            Input mutation that must never pass silently.
        expected : list[str]
            Complete ordered diagnostics for the selected integrity defect.
        symlink : collections.abc.Callable
            Platform-aware creator that preserves directory target semantics.
        """
        manifest = upstream_consumer / 'copies/upstream.json'
        target = upstream_consumer / 'copies/tool.txt'
        record = json.loads(manifest.read_text(encoding='utf-8'))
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
                policy.read_text(encoding='utf-8').replace(
                    'copies/*.txt',
                    'copies/*.absent',
                ),
            )
        elif scenario in ('duplicate', 'case-collision'):
            entry = record['files'][0].copy()
            if scenario == 'case-collision':
                entry['path'] = 'TOOL.txt'
            record['files'].append(entry)
            manifest.write_text(json.dumps(record), encoding='utf-8')
        elif scenario == 'self-reference':
            record['files'][0]['path'] = 'upstream.json'
            manifest.write_text(json.dumps(record), encoding='utf-8')
        elif scenario == 'non-utf8':
            manifest.write_bytes(b'\xff')
        elif scenario == 'oversized':
            manifest.write_text(' ' * (2 * 1024 * 1024 + 1))
        elif scenario == 'directory-only':
            (upstream_consumer / 'only-directory').mkdir()
            policy = upstream_consumer / 'popo.toml'
            policy.write_text(
                policy.read_text(encoding='utf-8').replace(
                    'copies/*.txt',
                    'only-directory',
                ),
            )
        elif scenario == 'directory':
            target.unlink()
            target.mkdir()
        elif scenario == 'symlink-file':
            target.unlink()
            symlink(target, manifest)
        elif scenario == 'symlink-manifest':
            saved = manifest.with_suffix('.saved')
            manifest.rename(saved)
            symlink(manifest, saved)
        elif scenario == 'symlink-parent':
            saved = upstream_consumer / 'saved'
            target.parent.rename(saved)
            symlink(upstream_consumer / 'copies', saved)
        before = snapshot_files(upstream_consumer)
        findings = validate(load_upstream_config(upstream_consumer), today=TODAY)
        assert findings == expected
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
        policy.write_text(
            policy.read_text(encoding='utf-8').replace('require-pinned=false', ''),
        )
        before = snapshot_files(upstream_consumer)
        assert validate(load_upstream_config(upstream_consumer), today=TODAY) == [
            'copies/upstream.json: immutable upstream revision is required',
        ]
        assert snapshot_files(upstream_consumer) == before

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
