"""
:mod:`tests.unit.checks.test_u_apple_project_plans` module.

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
        ),
    )
    def test_hidden_or_unrelated_methods_do_not_satisfy_plan(
        self,
        apple_consumer: Path,
        source: str,
        message: str,
    ) -> None:
        """
        Use native Swift ownership rather than matching comments or strings.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Synthetic test-source checkout.
        source : str
            Misleading text without the required directly owned suite methods.
        message : str
            Exact unknown-suite or directly owned method diagnostic.
        """
        (apple_consumer / 'UITests/Smoke.swift').write_text(source, encoding='utf-8')
        before = snapshot_files(apple_consumer)
        assert apple_project.validate(
            load_contract_config(apple_consumer, 'apple-project'),
        ) == [f'apple-project: {message}']
        assert snapshot_files(apple_consumer) == before

    @pytest.mark.parametrize(
        'field,value,message',
        (
            (
                'selectedTests',
                ['Missing/testOpen()'],
                'unknown selected or skipped test suite',
            ),
            (
                'selectedTests',
                ['SmokeTests/testMissing()'],
                'unknown selected or skipped test method',
            ),
            (
                'skippedTests',
                ['SmokeTests/testMissing()'],
                'unknown selected or skipped test method',
            ),
            ('selectedTests', 'SmokeTests', 'invalid test-plan selections'),
            ('selectedTests', [False], 'invalid test-plan selections'),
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

    @pytest.mark.parametrize(
        'source',
        (
            'class SmokeTests { func testOpen() {} func testOther() {} }',
            'struct SmokeTests { func testOpen() {} func testOther() {} }',
            'actor SmokeTests { func testOpen() {} func testOther() {} }',
            'extension SmokeTests { func testOpen() {} }\n'
            'class SmokeTests { func testOther() {} }',
            'class `SmokeTests` { func `testOpen`() {} func `testOther`() {} }',
        ),
        ids=('class', 'struct', 'actor', 'extension-first', 'escaped-identifiers'),
    )
    @pytest.mark.parametrize(
        'selection',
        ('SmokeTests', 'SmokeTests/testOpen', 'SmokeTests/testOpen()'),
        ids=('suite', 'bare-method', 'parenthesized-method'),
    )
    def test_declared_suite_and_direct_members_are_accepted(
        self,
        apple_consumer: Path,
        source: str,
        selection: str,
    ) -> None:
        """
        Accept declared ownership independently of order and selector spelling.

        These are structural source contracts, not test-runner or compiler
        verification of the supplied suites.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Synthetic project, test plan, and directly selected Swift source.
        source : str
            Declared suite and directly owned or extended fixture methods.
        selection : str
            Suite-only selection or a method with optional parentheses.
        """
        (apple_consumer / 'UITests/Smoke.swift').write_text(source, encoding='utf-8')
        path = apple_consumer / 'Smoke.xctestplan'
        document = json.loads(path.read_text(encoding='utf-8'))
        document['testTargets'][0]['selectedTests'] = [selection]
        path.write_text(json.dumps(document), encoding='utf-8')
        before = snapshot_files(apple_consumer)
        assert (
            apple_project.validate(
                load_contract_config(apple_consumer, 'apple-project'),
            )
            == []
        )
        assert snapshot_files(apple_consumer) == before


# !SECTION
