"""
:mod:`tests.unit.test_u_reporting` module.

Unit tests for :mod:`popo.reporting`.

Notes
-----
Protect single-pass text reporting, JSON contracts and aggregate exit status.
"""

import json

import pytest

from popo.reporting import CheckResult, report_results

# SECTION: TESTS


class TestCheckReporting:
    """Preserve command identity, schemas and empty-result behavior."""

    @pytest.mark.parametrize('command', ('check-docs', 'check-all'))
    @pytest.mark.parametrize('output_format', ('text', 'json'))
    @pytest.mark.parametrize(
        'failure_states',
        (
            pytest.param((False, False), id='all-pass'),
            pytest.param((True, False), id='first-fails'),
            pytest.param((False, True), id='last-fails'),
            pytest.param((True, True), id='both-fail'),
        ),
    )
    def test_check_order_messages_and_exit_status(
        self,
        capsys: pytest.CaptureFixture[str],
        command: str,
        output_format: str,
        failure_states: tuple[bool, bool],
    ) -> None:
        """
        Preserve check order, duplicate/blank findings and summary selection.

        Parameters
        ----------
        capsys : pytest.CaptureFixture[str]
            Captured public output and error streams.
        command : str
            Individual or aggregate command whose reporting rules apply.
        output_format : str
            Text or versioned JSON output selection.
        failure_states : tuple[bool, bool]
            Independent failure flags for the first and second check.
        """
        first_failed, second_failed = failure_states
        failed = any(failure_states)
        first_failures = ('earlier',) if first_failed else ()
        failures = ('first', 'first', '') if second_failed else ()
        checks = (
            ('check-docs', first_failures, first_failed, 'docs passed'),
            ('check-python-policy', failures, second_failed, 'python passed'),
        )
        results = [
            CheckResult(check, messages, summary)
            for check, messages, _, summary in checks
        ]
        before = list(results)
        assert report_results(command, results, output_format) == int(failed)
        assert results == before
        output = capsys.readouterr()
        assert output.err == ''
        if output_format == 'json':
            assert json.loads(output.out) == {
                'schema_version': 1,
                'command': command,
                'passed': not failed,
                'checks': [
                    {
                        'check': check,
                        'passed': not is_failed,
                        'diagnostics': [
                            {'severity': 'error', 'message': message}
                            for message in messages
                        ],
                        'summary': '' if is_failed else summary,
                    }
                    for check, messages, is_failed, summary in checks
                ],
            }
        elif failed:
            assert output.out == (
                ('FAIL: earlier\n' if first_failed else '')
                + ('FAIL: first\nFAIL: first\nFAIL: \n' if second_failed else '')
            )
        else:
            assert output.out == (
                'PASS: all configured repository checks passed\n'
                if command == 'check-all'
                else 'PASS: docs passed\n'
            )

    @pytest.mark.parametrize(
        'command,output_format',
        (('check-all', 'text'), ('check-all', 'json'), ('check-docs', 'json')),
    )
    def test_empty_aggregate_or_json_results_pass(
        self,
        capsys: pytest.CaptureFixture[str],
        command: str,
        output_format: str,
    ) -> None:
        """
        Preserve empty aggregate success and empty versioned result arrays.

        Parameters
        ----------
        capsys : pytest.CaptureFixture[str]
            Captured standard output and error.
        command : str
            Individual or aggregate reporting command.
        output_format : str
            Supported output format permitting empty results.
        """
        assert report_results(command, [], output_format) == 0
        output = capsys.readouterr()
        assert output.err == ''
        if output_format == 'json':
            assert json.loads(output.out) == {
                'schema_version': 1,
                'command': command,
                'passed': True,
                'checks': [],
            }
        else:
            assert output.out == 'PASS: all configured repository checks passed\n'

    def test_empty_individual_text_results_raise(
        self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Require an individual text result before emitting any report output.

        Parameters
        ----------
        capsys : pytest.CaptureFixture[str]
            Captured streams that must remain empty on contract failure.
        """
        with pytest.raises(IndexError):
            report_results('check-docs', [], 'text')
        assert capsys.readouterr() == ('', '')


# !SECTION
