"""
:mod:`tests.unit.checks.test_u_apple_project_plans` module.

Unit tests for :mod:`popo.checks.apple_project`.

Notes
-----
Verify test-plan references against directly owned Swift suite members.
"""

import json
from pathlib import Path

import pytest

from popo.checks import apple_project
from popo.config.apple_contracts import load_contract_config
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestAppleProjectPlans:
    """
    Keep selected and skipped tests tied to declared Swift suite ownership.
    """

    @pytest.mark.parametrize(
        'source,message',
        (
            (
                '// class SmokeTests { func testOpen() {} func testOther() {} }',
                'unknown selected or skipped test suite',
            ),
            (
                'let note = "class SmokeTests { func testOpen() {} }"',
                'unknown selected or skipped test suite',
            ),
            (
                'class SmokeTests {}\n'
                'class Other { func testOpen() {} func testOther() {} }',
                'unknown selected or skipped test method',
            ),
            (
                'class SmokeTests { class Nested { func testOpen() {} func testOther() '
                '{} } }',
                'unknown selected or skipped test method',
            ),
            (
                'extension SmokeTests { func testOpen() {} func testOther() {} }',
                'unknown selected or skipped test suite',
            ),
            pytest.param(
                'class SmokeTests { func testOpen() {} func testOther() {} }',
                None,
                id='class',
            ),
            pytest.param(
                'struct SmokeTests { func testOpen() {} func testOther() {} }',
                None,
                id='struct',
            ),
            pytest.param(
                'actor SmokeTests { func testOpen() {} func testOther() {} }',
                None,
                id='actor',
            ),
            pytest.param(
                'extension SmokeTests { func testOpen() {} }\n'
                'class SmokeTests { func testOther() {} }',
                None,
                id='extension-first',
            ),
            pytest.param(
                'class SmokeTests { func testOpen() {} }\n'
                'extension SmokeTests { func testOther() {} }',
                None,
                id='extension-last',
            ),
            pytest.param(
                'class `SmokeTests` { func `testOpen`() {} func `testOther`() {} }',
                None,
                id='escaped-identifiers',
            ),
        ),
    )
    @pytest.mark.parametrize(
        'selection',
        ('SmokeTests', 'SmokeTests/testOpen', 'SmokeTests/testOpen()'),
        ids=('suite', 'bare-method', 'parenthesized-method'),
    )
    def test_suite_ownership_and_selector_contracts(
        self,
        apple_consumer: Path,
        source: str,
        message: str | None,
        selection: str,
    ) -> None:
        """
        Resolve native suite ownership independently of selector spelling.

        Ignore comments, strings, unrelated and nested methods, and extension
        declarations without a nominal suite. Accept class/struct/actor suites,
        escaped identifiers, and directly owned extension members in either
        declaration order. Select suites or methods with optional parentheses.
        These are structural contracts, not compiler or test-runner evidence.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Synthetic test-source checkout.
        source : str
            Native declarations or misleading text testing direct ownership.
        message : str or None
            Exact unknown-suite/method diagnostic, or None for declared owners.
        selection : str
            Suite-only selection or a method with optional parentheses.
        """
        (apple_consumer / 'UITests/Smoke.swift').write_text(source, encoding='utf-8')
        path = apple_consumer / 'Smoke.xctestplan'
        document = json.loads(path.read_text(encoding='utf-8'))
        document['testTargets'][0]['selectedTests'] = [selection]
        path.write_text(json.dumps(document), encoding='utf-8')
        before = snapshot_files(apple_consumer)
        assert apple_project.validate(
            load_contract_config(apple_consumer, 'apple-project'),
        ) == ([] if message is None else [f'apple-project: {message}'])
        assert snapshot_files(apple_consumer) == before

    @pytest.mark.parametrize(
        'field,value,message',
        (
            *(
                (field, value, message)
                for field in ('selectedTests', 'skippedTests')
                for value, message in (
                    (['Missing/testOpen()'], 'unknown selected or skipped test suite'),
                    (
                        ['SmokeTests/testMissing()'],
                        'unknown selected or skipped test method',
                    ),
                    ('SmokeTests', 'invalid test-plan selections'),
                    ([False], 'invalid test-plan selections'),
                )
            ),
            (
                'target',
                {'name': 'ExampleUITests', 'identifier': 'APP'},
                'broken test-plan target reference',
            ),
            (
                'target',
                {
                    'name': 'ExampleUITests',
                    'identifier': 'TEST',
                    'containerPath': 'container:Wrong.xcodeproj',
                },
                'test plan references another project',
            ),
        ),
    )
    def test_plan_drift_fails(
        self,
        apple_consumer: Path,
        field: str,
        value: object,
        message: str,
    ) -> None:
        """
        Reject invalid test targets and selected or skipped test references.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Disposable project and plan.
        field : str
            Synthetic plan-member field to replace.
        value : object
            Malformed or unresolved member value.
        message : str
            Exact owned diagnostic for the invalid plan member.
        """
        path = apple_consumer / 'Smoke.xctestplan'
        document = json.loads(path.read_text(encoding='utf-8'))
        document['testTargets'][0][field] = value
        path.write_text(json.dumps(document), encoding='utf-8')
        before = snapshot_files(apple_consumer)
        assert apple_project.validate(
            load_contract_config(apple_consumer, 'apple-project'),
        ) == [f'apple-project: {message}']
        assert snapshot_files(apple_consumer) == before


# !SECTION
