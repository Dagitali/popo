"""
:mod:`tests.unit.checks.test_u_release_evidence_inputs` module.

Unit tests for :mod:`popo.checks.release_evidence`.

Notes
-----
Test required release/report selections and redacted JSON input boundaries.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Literal, NamedTuple
from unittest.mock import patch

import pytest

from popo.checks import apple_artifact, release_evidence
from popo.config.release_contracts import ReleaseContractConfig, load_release_config
from tests.support.files import snapshot_files

# SECTION: NAMED TUPLES


class ReleaseInput(NamedTuple):
    """
    Pair each report boundary with independent diagnostic expectations.

    Attributes
    ----------
    domain, filename : str
        Consumer policy domain and its configured root-relative JSON input.
    validate : collections.abc.Callable
        Public offline validator for the selected domain.
    noun : str
        Record or report terminology in missing-input diagnostics.
    invalid_reason, shape_reason : str
        Redacted reasons for malformed JSON and non-object payloads.
    selection_line : str
        Domain-owned TOML selection removed without changing its peer policy.
    """

    domain: Literal['release-evidence', 'apple-artifact']
    filename: str
    validate: Callable[[ReleaseContractConfig], list[str]]
    noun: str
    invalid_reason: str
    shape_reason: str
    selection_line: str


# !SECTION


# SECTION: CONSTANTS


RELEASE_INPUTS = (
    pytest.param(
        ReleaseInput(
            'release-evidence',
            'Evidence/candidate.json',
            release_evidence.validate,
            'record',
            'invalid or unreadable evidence/source input',
            'record must be an object',
            'records = ["Evidence/*.json"]\n',
        ),
        id='release-evidence',
    ),
    pytest.param(
        ReleaseInput(
            'apple-artifact',
            'Reports/export.json',
            apple_artifact.validate,
            'report',
            'invalid or unreadable artifact report',
            'artifact report must be an object',
            'reports = ["Reports/*.json"]\n',
        ),
        id='apple-artifact',
    ),
)


# !SECTION


# SECTION: TESTS


@pytest.mark.parametrize('release_input', RELEASE_INPUTS)
class TestReleaseInputs:
    """Verify required explicit inputs and redacted report diagnostics."""

    def test_explicit_input_is_required_without_discovery(
        self,
        release_consumer: Path,
        release_input: ReleaseInput,
    ) -> None:
        """
        An opt-in policy without input paths cannot pass an aggregate check.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        release_input : ReleaseInput
            Named policy domain, input filename, validator, and independent
            diagnostic expectations.
        """
        policy = release_consumer / 'pyproject.toml'
        contents = policy.read_text(encoding='utf-8')
        assert release_input.selection_line in contents
        contents = contents.replace(release_input.selection_line, '', 1)
        policy.write_text(contents, encoding='utf-8')
        config = load_release_config(release_consumer, release_input.domain)
        before = snapshot_files(release_consumer)
        noun = release_input.noun
        assert release_input.validate(config) == [
            f'{release_input.domain}: explicit {noun} '
            f'or configured {noun}s are required',
        ]
        assert snapshot_files(release_consumer) == before

    @pytest.mark.parametrize(
        'contents,reason_kind',
        (
            pytest.param('{', 'invalid', id='malformed-json'),
            pytest.param('{"key":1,"key":2}', 'duplicate', id='duplicate-key'),
            pytest.param('"private-value"', 'shape', id='string'),
            pytest.param('[]', 'shape', id='array'),
            pytest.param('null', 'shape', id='null'),
            pytest.param('true', 'shape', id='boolean'),
            pytest.param('1', 'shape', id='integer'),
            pytest.param('1.0', 'shape', id='float'),
            pytest.param(b'private-value\xff', 'invalid', id='undecodable'),
            pytest.param(b'\xef\xbb\xbf{}', 'invalid', id='utf8-bom'),
            pytest.param(
                '{"private":{"key":1,"key":2}}',
                'duplicate',
                id='nested-duplicate-key',
            ),
            pytest.param(float('nan'), 'invalid', id='nan'),
            pytest.param(float('inf'), 'invalid', id='positive-infinity'),
            pytest.param(float('-inf'), 'invalid', id='negative-infinity'),
        ),
    )
    def test_invalid_inputs_are_read_once_and_redacted(
        self,
        release_consumer: Path,
        release_input: ReleaseInput,
        contents: str | bytes | float,
        reason_kind: Literal['invalid', 'duplicate', 'shape'],
    ) -> None:
        """
        Reject malformed inputs and nonstandard constants without disclosure.

        Never expose raw malformed payloads through validation findings. Reject
        non-finite JSON constants even in unused metadata fields. Inspect the
        selected report exactly once and preserve every consumer fixture byte.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        release_input : ReleaseInput
            Named policy domain, input filename, validator, and independent
            diagnostic expectations.
        contents : str, bytes or float
            Raw JSON/undecodable bytes, or a non-finite constant inserted into
            otherwise unused metadata of an accepted report.
        reason_kind : {'invalid', 'duplicate', 'shape'}
            Independent expected error category, without inspecting the
            payload.
        """
        source = release_consumer / release_input.filename
        if isinstance(contents, float):
            record = json.loads(source.read_text(encoding='utf-8'))
            record['unused'] = contents
            contents = json.dumps(record)
        source.write_bytes(
            contents.encode('utf-8') if isinstance(contents, str) else contents,
        )
        config = load_release_config(release_consumer, release_input.domain)
        before = snapshot_files(release_consumer)
        reason = {
            'invalid': release_input.invalid_reason,
            'duplicate': 'duplicate JSON key',
            'shape': release_input.shape_reason,
        }[reason_kind]
        with patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened:
            assert release_input.validate(config) == [
                f'{release_input.domain}: {reason}',
            ]
        opened.assert_called_once_with(source, 'rb')
        assert snapshot_files(release_consumer) == before

    def test_required_discovery_cannot_silently_skip(
        self,
        release_consumer: Path,
        release_input: ReleaseInput,
    ) -> None:
        """
        Missing configured reports fail rather than producing an empty pass.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        release_input : ReleaseInput
            Named policy domain, input filename, validator, and independent
            diagnostic expectations.
        """
        (release_consumer / release_input.filename).unlink()
        config = load_release_config(release_consumer, release_input.domain)
        before = snapshot_files(release_consumer)
        assert release_input.validate(config) == [
            f'{release_input.domain}: configured pattern matched no inputs',
        ]
        assert snapshot_files(release_consumer) == before


# !SECTION
