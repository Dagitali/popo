"""
:mod:`tests.unit.checks.test_u_source_validation` module.

Unit tests for :mod:`popo.checks._source_validation`.

Notes
-----
Verify ordered source findings and single-pass inspector consumption.
"""

from pathlib import Path
from unittest.mock import Mock, call

import pytest

from popo.checks import _source_validation
from popo.config.source_checks import SourceCheckConfig
from tests.support.source_checks import SourceCase

# SECTION: TESTS


class TestParsedSourceFindings:
    """Preserve limit, documentation and convention evaluation contracts."""

    @pytest.mark.parametrize('single_pass', (False, True))
    def test_findings_preserve_order_and_duplicates(
        self,
        tmp_path: Path,
        single_pass: bool,
        source_case: SourceCase,
    ) -> None:
        """
        Collect list or iterator findings after physical source limits.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Lexical consumer root; no files are read or written.
        single_pass : bool
            Supply single-pass iterators instead of reusable lists.
        source_case : SourceCase
            Native Python or Swift policy, filename and source collector.
        """
        source = (
            '"""Overview."""'
            if source_case.domain == 'python-source'
            else '/// Overview.'
        )
        parsed = source_case.parse(source)
        filename = Path(source_case.filename).with_stem('source').name
        settings: dict[str, object] = {'documentation-width': 5, 'max-file-lines': 0}
        config = SourceCheckConfig(tmp_path, source_case.domain, (), (), settings)
        inspectors = Mock()
        documentation = ['documentation', 'documentation']
        conventions = ['convention']
        inspectors.documentation.return_value = (
            iter(documentation) if single_pass else documentation
        )
        inspectors.conventions.return_value = (
            iter(conventions) if single_pass else conventions
        )
        assert _source_validation.parsed_source_findings(
            parsed,
            config,
            tmp_path / filename,
            [source],
            inspectors.documentation,
            inspectors.conventions,
        ) == [
            f'{filename}: file exceeds configured line limit',
            f'{filename}:1: documentation line too long',
            'documentation',
            'documentation',
            'convention',
        ]
        assert inspectors.mock_calls == [
            call.documentation(parsed, config, filename),
            call.conventions(parsed, config, filename),
        ]
        assert documentation == ['documentation', 'documentation']
        assert conventions == ['convention']
        assert settings == {'documentation-width': 5, 'max-file-lines': 0}

    @pytest.mark.parametrize('stage', ('documentation', 'conventions'))
    def test_iteration_failure_prevents_partial_success(
        self,
        tmp_path: Path,
        stage: str,
        source_case: SourceCase,
    ) -> None:
        """
        Propagate deferred inspector failures before invoking later stages.

        Parameters
        ----------
        tmp_path : pathlib.Path
            Lexical consumer root used without filesystem access.
        stage : str
            Inspector whose iterator fails after yielding one finding.
        source_case : SourceCase
            Native Python or Swift policy, filename and source collector.
        """
        parsed = source_case.parse('')
        filename = Path(source_case.filename).with_stem('source').name
        config = SourceCheckConfig(
            tmp_path,
            source_case.domain,
            (),
            (),
            {'documentation-width': 79, 'max-file-lines': 1000},
        )
        error = RuntimeError('inspector failed')
        inspectors = Mock()
        inspectors.documentation.return_value = iter(())
        inspectors.conventions.return_value = iter(())
        getattr(inspectors, stage).return_value = iter(
            Mock(side_effect=('partial', error)),
            None,
        )
        with pytest.raises(
            RuntimeError,
            match='inspector failed',
            check=lambda raised: raised is error,
        ):
            _source_validation.parsed_source_findings(
                parsed,
                config,
                tmp_path / filename,
                [],
                inspectors.documentation,
                inspectors.conventions,
            )
        inspectors.documentation.assert_called_once_with(parsed, config, filename)
        if stage == 'documentation':
            inspectors.conventions.assert_not_called()
        else:
            inspectors.conventions.assert_called_once_with(parsed, config, filename)


# !SECTION
