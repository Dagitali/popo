"""
:mod:`tests.unit.schemas.test_u_upstream_manifest_v2_schema` module.

Unit tests for the bundled upstream manifest v2 JSON schema.

Notes
-----
Verify bundled provenance-state requirements independently of checker policy.
"""

import json
from copy import deepcopy
from importlib.resources import files

import pytest
from jsonschema import Draft202012Validator, FormatChecker

# SECTION: FIXTURES


@pytest.fixture(name='schema_validator', scope='module')
def schema_validator_fixture() -> Draft202012Validator:
    """
    Load and validate the bundled offline JSON Schema contract.

    Returns
    -------
    jsonschema.Draft202012Validator
        Draft 2020-12 validator with explicit calendar-date checking.

    Raises
    ------
    OSError, UnicodeError, json.JSONDecodeError
        The bundled resource cannot be read or decoded as UTF-8 JSON.
    jsonschema.exceptions.SchemaError
        The bundled resource violates the Draft 2020-12 schema definition.
    """
    schema = json.loads(
        files('popo')
        .joinpath('schemas/upstream-manifest-v2.schema.json')
        .read_text(
            encoding='utf-8',
        ),
    )
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker(['date']))


# !SECTION


# SECTION: TESTS


class TestUpstreamManifestSchema:
    """Keep revision and tag requirements conditional on provenance state."""

    @pytest.mark.parametrize(
        'state,revision,tag,valid',
        (
            ('unreleased', None, None, True),
            ('unreleased', 'a' * 40, None, False),
            ('unreleased', None, 'v1.0.0', False),
            ('pinned', 'a' * 40, None, True),
            ('pinned', 'a' * 64, None, True),
            ('pinned', None, None, False),
            ('pinned', 'a' * 40, 'v1.0.0', False),
            ('tagged', 'a' * 40, 'v1.0.0', True),
            ('tagged', 'a' * 64, 'v1.0.0', True),
            ('tagged', None, 'v1.0.0', False),
            ('tagged', 'a' * 40, None, False),
            ('unknown', 'a' * 40, None, False),
        ),
    )
    def test_provenance_state_contract(
        self,
        schema_validator: Draft202012Validator,
        state: str,
        revision: str | None,
        tag: str | None,
        valid: bool,
    ) -> None:
        """
        Require immutable revisions and tags only in their declared states.

        These are schema claims, not independent Git-object authentication or
        customization-review policy decisions made by the checker.

        Parameters
        ----------
        schema_validator : jsonschema.Draft202012Validator
            Validator loaded from the actual bundled package resource.
        state : str
            Declared provenance state, including an unsupported value.
        revision : str or None
            Absent revision or a SHA-1/SHA-256 object identifier.
        tag : str or None
            Absent tag or a syntactically valid release tag.
        valid : bool
            Expected schema acceptance independent of runtime checker output.
        """
        document = {
            '$schema': (
                'https://raw.githubusercontent.com/Dagitali/engineering/main/'
                'schemas/upstream-manifest-v2.schema.json'
            ),
            'schemaVersion': 2,
            'upstream': {
                'repository': 'https://github.com/example/tools',
                'state': state,
                'revision': revision,
                'tag': tag,
            },
            'files': [
                {
                    'path': 'tool.txt',
                    'upstreamPath': 'tool.txt',
                    'sha256': 'b' * 64,
                    'upstreamSha256': 'b' * 64,
                },
            ],
        }
        before = deepcopy(document)
        assert schema_validator.is_valid(document) is valid
        assert document == before


# !SECTION
