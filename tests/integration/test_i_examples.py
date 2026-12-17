"""
:mod:`tests.integration.test_i_examples` module.

Integration tests for maintained consumer example CLI profiles.

Notes
-----
Validate the maintained consumer examples without tools, credentials or
network.
"""

import json
from pathlib import Path

import pytest

from popo.cli import main
from tests.support.files import snapshot_files

# SECTION: FIXTURES


@pytest.fixture(name='example_arguments')
def example_arguments_fixture(
    example_consumer: Path,
) -> list[str]:
    """
    Build fresh guardrails-profile arguments for an independent example.

    Parameters
    ----------
    example_consumer : pathlib.Path
        Disposable copy of the selected example repository.

    Returns
    -------
    list[str]
        Fresh CLI tokens selecting the profile and JSON output. Construction
        does not execute commands or alter the consumer's files.
    """
    return [
        'check-all',
        '--root',
        str(example_consumer),
        '--profile',
        'guardrails',
        '--format',
        'json',
    ]


# !SECTION


# SECTION: TESTS


class TestConsumerExamples:
    """Keep the executable example aligned with the public policy contract."""

    def test_shared_profile(
        self,
        example_consumer: Path,
        example_arguments: list[str],
        capsys: pytest.CaptureFixture[str],
        example_checks: tuple[str, ...],
    ) -> None:
        """
        Run each example's shared checks and its language-specific additions.

        Parameters
        ----------
        example_consumer : Path
            Disposable copy of the selected example repository.
        example_arguments : list[str]
            Fresh guardrails-profile arguments for this consumer.
        capsys : pytest.CaptureFixture[str]
            Pytest fixture capturing standard output and error streams.
        example_checks : tuple[str, ...]
            Expected checks selected by the example profile.
        """
        original = snapshot_files(example_consumer)
        status = main(example_arguments)
        output = capsys.readouterr()
        assert status == 0, output.out + output.err
        assert output.err == ''
        report = json.loads(output.out)
        assert report['passed'] is True
        assert tuple(check['check'] for check in report['checks']) == example_checks
        assert snapshot_files(example_consumer) == original

    def test_specific_drift(
        self,
        example_consumer: Path,
        example_arguments: list[str],
        example_drift: str,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Give each declared entry-point mismatch a specific JSON diagnostic.

        Parameters
        ----------
        example_consumer : Path
            Disposable copy of the selected example repository.
        example_arguments : list[str]
            Fresh guardrails-profile arguments for this consumer.
        example_drift : str
            Example entry-point mutation introducing policy drift.
        capsys : pytest.CaptureFixture[str]
            Pytest fixture capturing standard output and error streams.
        """
        original = snapshot_files(example_consumer)
        status = main(example_arguments)
        output = capsys.readouterr()
        assert status == 1, output.out + output.err
        assert output.err == ''
        report = json.loads(output.out)
        assert report['passed'] is False
        parity = report['checks'][-1]
        assert parity['check'] == 'check-guardrail-parity'
        assert len(parity['diagnostics']) == 1
        assert example_drift in parity['diagnostics'][0]['message']
        assert snapshot_files(example_consumer) == original


class TestPythonConsumerPolicies:
    """
    Cover Python consumer policies.

    Preserve Python-specific policy differences in Python and CDK examples.
    """

    @pytest.mark.parametrize('example_name', ('python', 'cdk'), indirect=True)
    @pytest.mark.parametrize('domain', ('dependencies', 'python-policy'))
    def test_declared_policy_drift(
        self,
        example_consumer: Path,
        example_arguments: list[str],
        example_name: str,
        domain: str,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Fail a changed language policy while the shared wiring still passes.

        Parameters
        ----------
        example_consumer : Path
            Disposable copy of the selected example repository.
        example_arguments : list[str]
            Fresh guardrails-profile arguments for this consumer.
        example_name : str
            Python or CDK example selected by the fixture. Swift examples
            retain coverage in the shared profile and entry-point drift cases.
        domain : str
            Native check domain selected for the scenario.
        capsys : pytest.CaptureFixture[str]
            Pytest fixture capturing standard output and error streams.
        """
        if domain == 'python-policy':
            (example_consumer / '.python-version').write_text(
                '3.12\n',
                encoding='utf-8',
            )
            check = 'check-python-policy'
            diagnostic = "expected '3.13'"
        else:
            relative = (
                'requirements/lowest.txt'
                if example_name == 'python'
                else 'requirements.txt'
            )
            (example_consumer / relative).write_text(
                'packaging==0.0.1\n',
                encoding='utf-8',
            )
            check = 'check-dependency-boundaries'
            diagnostic = 'received'
        original = snapshot_files(example_consumer)
        status = main(example_arguments)
        output = capsys.readouterr()
        assert status == 1, output.out + output.err
        assert output.err == ''
        report = json.loads(output.out)
        results = {item['check']: item for item in report['checks']}
        assert results[check]['passed'] is False
        assert diagnostic in results[check]['diagnostics'][0]['message']
        assert results['check-guardrail-parity']['passed'] is True
        assert snapshot_files(example_consumer) == original


class TestRepositoryToolExamples:
    """
    Exercise maintained dbt and tracked Markdown fixtures via the CLI."""

    @pytest.mark.parametrize('example_name', ('dbt', 'markdown'), indirect=True)
    def test_domain_policy_failure(
        self,
        example_consumer: Path,
        example_arguments: list[str],
        example_policy_drift: str,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Preserve source bytes while rejecting each documented policy failure.

        Parameters
        ----------
        example_consumer : pathlib.Path
            Independent copy with one deliberate domain mutation.
        example_arguments : list[str]
            Explicit guardrails profile and JSON output selection.
        example_policy_drift : str
            Expected diagnostic from the independent fixture mutation.
        capsys : pytest.CaptureFixture[str]
            Captured public CLI output and error streams.
        """
        original = snapshot_files(example_consumer)
        status = main(example_arguments)
        output = capsys.readouterr()
        assert status == 1, output.out + output.err
        assert output.err == ''
        report = json.loads(output.out)
        assert report['passed'] is False
        messages = [
            item['message']
            for check in report['checks']
            for item in check['diagnostics']
        ]
        assert any(example_policy_drift in message for message in messages)
        assert report['checks'][-1]['passed'] is True
        assert snapshot_files(example_consumer) == original

    @pytest.mark.parametrize('example_name', ('dbt',), indirect=True)
    def test_metadata_before_installation(
        self,
        example_consumer: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Metadata validation works before installed package bytes are present.

        Parameters
        ----------
        example_consumer : pathlib.Path
            Disposable dbt consumer with reviewed acquisition metadata.
        capsys : pytest.CaptureFixture[str]
            Captured CLI streams for both validation modes.
        """
        package = example_consumer / 'dbt/dbt_packages/sample_travel'
        package.rename(example_consumer / 'held-package')
        original = snapshot_files(example_consumer)
        arguments = ['check-dbt-package', '--root', str(example_consumer)]
        assert main([*arguments, '--metadata-only']) == 0
        metadata = capsys.readouterr()
        assert metadata.err == ''
        assert main(arguments) == 1
        installed = capsys.readouterr()
        assert (
            'check_dbt: invalid or unavailable contract inputs (ValueError)'
            in installed.out
        )
        assert installed.err == ''
        assert snapshot_files(example_consumer) == original


# !SECTION
