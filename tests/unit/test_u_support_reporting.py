"""
:mod:`tests.unit.test_u_support_reporting` module.

Unit tests for :mod:`popo.support`.

Notes
-----
Protect streaming text reports, unchanged diagnostics and error propagation.
"""

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from unittest.mock import patch

import pytest

from popo.support import report

# SECTION: DATA CLASSES


@dataclass(slots=True)
class SinglePassFailures:
    """
    Reject truthiness, length queries and repeated iteration requests.

    Attributes
    ----------
    messages : tuple[str, ...]
        Ordered diagnostics retained unchanged for each independent case.
    iterations : int
        Number of iteration requests, initialized to zero per instance.
    """

    messages: tuple[str, ...]
    iterations: int = field(default=0, init=False)

    def __bool__(self) -> bool:
        """
        Forbid inferring failures from the iterable's truthiness.

        Raises
        ------
        AssertionError
            Always; reporting must consume diagnostics to determine status.
        """
        raise AssertionError('failure iterable truthiness was inspected')

    def __iter__(self) -> Iterator[str]:
        """
        Supply the diagnostics for exactly one iteration request.

        Returns
        -------
        Iterator[str]
            One-shot iterator over the original messages.

        Raises
        ------
        AssertionError
            More than one iterator is requested from this instance.
        """
        self.iterations += 1
        assert self.iterations == 1
        return iter(self.messages)

    def __len__(self) -> int:
        """
        Reject length queries and eager built-in collection sizing.

        Raises
        ------
        AssertionError
            Always; reporting must stream the supplied diagnostics.
        """
        raise AssertionError('failure iterable length was inspected')


# !SECTION


# SECTION: TESTS


class TestTextReporting:
    """Consume failure iterables once without depending on their truthiness."""

    def test_iteration_failure_propagates_after_partial_output(
        self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Propagate iterator errors without printing a misleading success line.

        Parameters
        ----------
        capsys : pytest.CaptureFixture[str]
            Captured partial output and error streams.
        """
        error = RuntimeError('failure iteration stopped')

        def failures() -> Iterator[str]:
            """
            Yield one diagnostic before failing to produce later observations.

            Yields
            ------
            str
                First failure message, emitted before the injected exception.

            Raises
            ------
            RuntimeError
                Always raise the enclosing scenario's exception after yielding.
            """
            yield 'first'
            raise error

        with pytest.raises(
            RuntimeError,
            match='failure iteration stopped',
            check=lambda raised: raised is error,
        ):
            report(failures(), success='done')
        assert capsys.readouterr() == ('FAIL: first\n', '')

    @pytest.mark.parametrize(
        'make_values',
        (tuple, iter, SinglePassFailures),
        ids=('tuple', 'iterator', 'single-pass'),
    )
    @pytest.mark.parametrize(
        'failures,expected,status',
        (
            ((), 'PASS: done\n', 0),
            (('one',), 'FAIL: one\n', 1),
            (('same', 'same'), 'FAIL: same\nFAIL: same\n', 1),
            (('',), 'FAIL: \n', 1),
            (('é😀',), 'FAIL: é😀\n', 1),
            (('first\nsecond',), 'FAIL: first\nsecond\n', 1),
        ),
        ids=('empty', 'single', 'duplicates', 'blank-message', 'unicode', 'multiline'),
    )
    def test_order_content_and_status(
        self,
        capsys: pytest.CaptureFixture[str],
        make_values: Callable[[tuple[str, ...]], Iterable[str]],
        failures: tuple[str, ...],
        expected: str,
        status: int,
    ) -> None:
        """
        Report sequences and one-shot iterators with identical public output.

        Parameters
        ----------
        capsys : pytest.CaptureFixture[str]
            Captured output and error streams.
        make_values : Callable[[tuple[str, ...]], Iterable[str]]
            Construct a sequence, one-shot iterator or guarded single-pass
            iterable from the same ordered messages.
        failures : tuple[str, ...]
            Ordered diagnostic contents, including intentionally blank strings.
        expected : str
            Complete standard output, including prefixes and final newlines.
        status : int
            Exit status determined by the presence of failure observations.
        """
        values = make_values(failures)
        assert report(values, success='done') == status
        assert capsys.readouterr() == (expected, '')
        if isinstance(values, Iterator):
            assert list(values) == []
        elif isinstance(values, SinglePassFailures):
            assert values.iterations == 1

    @pytest.mark.parametrize('failures', ((), ('first', 'second')))
    def test_print_failure_stops_consumption(
        self,
        capsys: pytest.CaptureFixture[str],
        failures: tuple[str, ...],
    ) -> None:
        """
        Propagate output errors without consuming later diagnostics.

        Parameters
        ----------
        capsys : pytest.CaptureFixture[str]
            Streams that must remain empty after the mocked print fails.
        failures : tuple[str, ...]
            Empty success or multiple failure observations awaiting output.
        """
        error = BrokenPipeError('stdout closed')
        values = iter(failures)
        with patch('builtins.print', side_effect=error) as printed:
            with pytest.raises(BrokenPipeError, check=lambda raised: raised is error):
                report(values, success='done')
        printed.assert_called_once_with('FAIL: first' if failures else 'PASS: done')
        assert tuple(values) == failures[1:]
        assert capsys.readouterr() == ('', '')


# !SECTION
