"""
:mod:`tests.unit.checks.test_u_upstream_reviews` module.

Unit tests for :mod:`popo.checks.upstream`.

Notes
-----
Verify accountable customization reviews against a fixed evaluation date.
"""

import hashlib
import json
from datetime import date
from pathlib import Path

import pytest

from popo.checks.upstream import validate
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
INVALID_REVIEW = 'customization review is invalid or expired'


# !SECTION


# SECTION: TESTS


class TestUpstreamReviews:
    """Require current reviews only when copied bytes were customized."""

    @pytest.mark.parametrize(
        'changed,customization,message',
        (
            pytest.param(
                True,
                None,
                'local customization requires review',
                id='unreviewed',
            ),
            pytest.param(True, REVIEW, None, id='reviewed'),
            pytest.param(
                True,
                REVIEW | {'reviewBy': '2026-11-28'},
                INVALID_REVIEW,
                id='expired',
            ),
            pytest.param(
                True,
                REVIEW | {'reviewedOn': '2026-12-01'},
                INVALID_REVIEW,
                id='future',
            ),
            pytest.param(
                False,
                REVIEW,
                'customization must describe changed bytes',
                id='unchanged-with-review',
            ),
            pytest.param(False, None, None, id='unchanged-without-review'),
            pytest.param(
                True,
                REVIEW | {'reviewBy': '2026-11-29'},
                None,
                id='deadline-today',
            ),
            pytest.param(
                True,
                REVIEW | {'reviewedOn': '2026-11-29'},
                None,
                id='reviewed-today',
            ),
            pytest.param(
                True,
                REVIEW | {'reviewedOn': '2026-11-29', 'reviewBy': '2026-11-29'},
                None,
                id='same-day-review',
            ),
            pytest.param(
                True,
                REVIEW | {'reviewBy': '2026-10-31'},
                INVALID_REVIEW,
                id='deadline-before-review',
            ),
        ),
    )
    def test_customization_reviews(
        self,
        upstream_consumer: Path,
        changed: bool,
        customization: dict[str, str] | None,
        message: str | None,
    ) -> None:
        """
        Accept only changed bytes with current accountable review metadata.

        Unchanged copies require no customization record. Review and deadline
        dates include the evaluation day; future reviews, expired deadlines,
        and deadlines preceding review remain invalid.

        Parameters
        ----------
        upstream_consumer : pathlib.Path
            Disposable valid consumer.
        changed : bool
            Whether the local file differs from its recorded upstream bytes.
        customization : dict[str, str] or None
            Reviewed, missing, stale, future, or unnecessary customization.
        message : str or None
            Exact trusted diagnostic, or None for accepted provenance.
        """
        manifest = upstream_consumer / 'copies/upstream.json'
        record = json.loads(manifest.read_text(encoding='utf-8'))
        entry = record['files'][0]
        if changed:
            content = b'custom\n'
            (upstream_consumer / 'copies/tool.txt').write_bytes(content)
            entry['sha256'] = hashlib.sha256(content).hexdigest()
        if customization is not None:
            entry['customization'] = customization
        manifest.write_text(json.dumps(record), encoding='utf-8')
        before = snapshot_files(upstream_consumer)
        assert validate(load_upstream_config(upstream_consumer), today=TODAY) == (
            [] if message is None else [f'copies/upstream.json: files/0: {message}']
        )
        assert snapshot_files(upstream_consumer) == before


# !SECTION
