"""
:mod:`tests.unit.checks.test_u_guardrails` module.

Unit tests for :mod:`popo.checks.guardrails`.

Notes
-----
Inspect local and CI guardrail contracts as inert repository data.
"""

from itertools import combinations
from pathlib import Path
from unittest.mock import call, patch

import pytest
import yaml

from popo.checks.guardrails import validate
from popo.config.guardrails import GuardrailsConfig
from tests.support.files import snapshot_files

# SECTION: CONSTANTS


NO_FILENAMES = 'pass_filenames: false'


# !SECTION


# SECTION: TESTS


class TestGuardrailParity:
    """
    Inspect literal Make, local-hook, and CI entry points.

    Collect independent drift without invoking any configured consumer tool.
    """

    @pytest.mark.parametrize(
        'input_name,old,new,failure',
        (
            pytest.param(
                'hooks',
                NO_FILENAMES,
                NO_FILENAMES + '\n        args: []',
                None,
                id='explicit-empty-arguments',
            ),
            ('hooks', 'entry: make guardrails', 'entry: popo check-docs', 'hook'),
            ('hooks', 'language: system', 'language: python', 'hook'),
            ('hooks', NO_FILENAMES, NO_FILENAMES + '\n        args: false', 'hook'),
            ('hooks', NO_FILENAMES, NO_FILENAMES + '\n        args: null', 'hook'),
            ('hooks', 'always_run: true', 'always_run: false', 'hook'),
            ('hooks', 'always_run: true', 'always_run: 1', 'hook'),
            ('hooks', NO_FILENAMES, 'pass_filenames: 0', 'hook'),
            ('hooks', NO_FILENAMES, 'pass_filenames: true', 'hook'),
            ('hooks', NO_FILENAMES, 'pass_filenames: "false"', 'hook'),
            ('hooks', 'repo: local', 'repo: https://example.invalid/hooks', 'hook'),
            ('hooks', 'id: popo', 'id: other', 'hook'),
            ('hooks', NO_FILENAMES, NO_FILENAMES + '\n        args: [extra]', 'hook'),
            ('hooks', NO_FILENAMES, NO_FILENAMES + '\n      - id: popo', 'hook'),
            ('workflow', 'id: popo', 'id: other', 'workflow'),
            ('workflow', 'run: make guardrails', 'run: popo check-docs', 'workflow'),
            ('workflow', 'run: make guardrails', 'run: []', 'workflow'),
            (
                'workflow',
                'run: make guardrails',
                'run: make guardrails\n        uses: ./other',
                'workflow',
            ),
            (
                'workflow',
                'run: make guardrails',
                'run: make guardrails\n        working-directory: infra',
                'directory',
            ),
            (
                'workflow',
                'runs-on: ubuntu-latest',
                'defaults: {run: {working-directory: infra}}',
                'directory',
            ),
            (
                'workflow',
                'name: Guardrails',
                'defaults: {run: {working-directory: infra}}',
                'directory',
            ),
            (
                'workflow',
                'run: make guardrails',
                'run: make guardrails\n      - id: popo\n        run: true',
                'workflow',
            ),
            ('workflow', '  guardrails:', '  other:', 'workflow'),
        ),
    )
    def test_entry_point_settings(
        self,
        guardrail_consumer: GuardrailsConfig,
        guardrail_diagnostics: dict[str, str],
        input_name: str,
        old: str,
        new: str,
        failure: str | None,
    ) -> None:
        """
        Check whole-repository hook settings and reject appended arguments.

        Reject drift in the declared workflow step, root or job selection.
        Each mutation runs against an independent consumer fixture. An empty
        argument list preserves the canonical Make invocation without weakening
        type checks.

        Parameters
        ----------
        guardrail_consumer : GuardrailsConfig
            Isolated consumer paths and guardrail parity expectations.
        guardrail_diagnostics : dict[str, str]
            Expected parity diagnostics indexed by entry point.
        input_name : {'hooks', 'workflow'}
            Input selected independently of the expected diagnostic.
        old : str
            Original value replaced by the scenario.
        new : str
            Replacement value supplied by the scenario.
        failure : str | None
            Diagnostic key for drift, or None for accepted empty arguments.
        """
        path = (
            guardrail_consumer.hooks
            if input_name == 'hooks'
            else guardrail_consumer.workflow
        )
        content = path.read_text(encoding='utf-8')
        assert content.count(old) == 1, f'Mutation marker must be unique in {path}'
        path.write_text(content.replace(old, new, 1), encoding='utf-8')
        before = snapshot_files(guardrail_consumer.root)
        assert validate(guardrail_consumer) == (
            [] if failure is None else [guardrail_diagnostics[failure]]
        )
        assert snapshot_files(guardrail_consumer.root) == before

    @pytest.mark.parametrize(
        'missing',
        [
            pytest.param(fields, id='+'.join(fields))
            for count in range(1, 4)
            for fields in combinations(('makefile', 'hooks', 'workflow'), count)
        ],
    )
    def test_missing_inputs_preserve_independent_check_order(
        self,
        guardrail_consumer: GuardrailsConfig,
        missing: tuple[str, ...],
    ) -> None:
        """
        Report every missing contract input without skipping later checks.

        Compare complete native filesystem diagnostics in Make/hook/workflow
        order, independently of which inputs are missing. Every declaration is
        read exactly once, and remaining consumer bytes are preserved.

        Parameters
        ----------
        guardrail_consumer : GuardrailsConfig
            Isolated consumer paths and guardrail parity expectations.
        missing : tuple[str, ...]
            Nonempty subset of Makefile, hooks, and workflow inputs to remove.
        """
        paths = {
            'makefile': guardrail_consumer.makefile,
            'hooks': guardrail_consumer.hooks,
            'workflow': guardrail_consumer.workflow,
        }
        for name in missing:
            paths[name].unlink()
        expected = []
        for name, path in paths.items():
            if name in missing:
                with pytest.raises(FileNotFoundError) as error:
                    path.read_text(encoding='utf-8')
                expected.append(f'guardrail parity: {error.value}')
        before = snapshot_files(guardrail_consumer.root)
        with patch.object(
            Path,
            'read_text',
            autospec=True,
            side_effect=Path.read_text,
        ) as read:
            assert validate(guardrail_consumer) == expected
        assert read.call_args_list == [
            call(path, encoding='utf-8') for path in paths.values()
        ]
        assert snapshot_files(guardrail_consumer.root) == before

    @pytest.mark.parametrize(
        'recipe,failure',
        (
            ('other:\n\tpopo check-all --profile guardrails', 'target'),
            ('guardrails:\n\ttrue', 'make'),
            ('guardrails:\n\tpopo check-all --profile guardrails\n\tfalse', 'make'),
            (
                'guardrails:\n\tpopo check-all --profile guardrails\n'
                '# Comment\n\tfalse',
                'make',
            ),
            ('guardrails:\nguardrails:\n', 'target'),
            (
                'guardrails: prerequisite\n\tpopo check-all --profile guardrails',
                'target',
            ),
            (
                'guardrails:\n\t@popo check-all --profile guardrails\n',
                None,
            ),
            (
                'guardrails:\n# Consumer comment\n'
                '\tpopo check-all --profile guardrails\n',
                None,
            ),
            (
                'guardrails:\n\n\tpopo check-all --profile guardrails\n'
                '\nother:\n\tfalse',
                None,
            ),
        ),
    )
    def test_make_recipe_contract(
        self,
        guardrail_consumer: GuardrailsConfig,
        guardrail_diagnostics: dict[str, str],
        recipe: str,
        failure: str | None,
    ) -> None:
        """
        Reject missing, duplicate, indirect or changed invocation recipes.

        Permit Make's silent prefix and whitespace between literal targets.
        Preserve consumer comments and leave all fixture inputs unchanged.

        Parameters
        ----------
        guardrail_consumer : GuardrailsConfig
            Isolated consumer paths and guardrail parity expectations.
        guardrail_diagnostics : dict[str, str]
            Expected parity diagnostics indexed by entry point.
        recipe : str
            Literal Make recipe used in the parity scenario.
        failure : str | None
            Expected failure text, or None for a successful scenario.
        """
        guardrail_consumer.makefile.write_text(recipe, encoding='utf-8')
        before = snapshot_files(guardrail_consumer.root)
        assert validate(guardrail_consumer) == (
            [guardrail_diagnostics[failure]] if failure is not None else []
        )
        assert snapshot_files(guardrail_consumer.root) == before

    @pytest.mark.parametrize('inputs', (('hook',), ('workflow',), ('hook', 'workflow')))
    @pytest.mark.parametrize(
        'content,parse_error,native',
        (
            ('[', None, True),
            ('jobs: {}\njobs: {}', 'duplicate YAML key: jobs', False),
            ('[]', None, False),
            ('jobs: true', None, False),
        ),
    )
    def test_malformed_yaml(
        self,
        guardrail_consumer: GuardrailsConfig,
        guardrail_diagnostics: dict[str, str],
        content: str,
        parse_error: str | None,
        native: bool,
        inputs: tuple[str, ...],
    ) -> None:
        """
        Unexpected YAML structures produce diagnostics rather than crashes.

        Parameters
        ----------
        guardrail_consumer : GuardrailsConfig
            Isolated consumer paths and guardrail parity expectations.
        guardrail_diagnostics : dict[str, str]
            Expected parity diagnostics indexed by entry point.
        content : str
            Text written to the scenario input.
        parse_error : str | None
            Exact owned duplicate-key diagnostic, or None when the parser
            supplies native details or the parsed contract shape is invalid.
        native : bool
            Compare complete syntax errors against an independent safe YAML
            parse so native wording may vary with the installed parser.
        inputs : tuple[str, ...]
            Hook, workflow, or both inputs to corrupt independently.
        """
        paths = {
            'hook': guardrail_consumer.hooks,
            'workflow': guardrail_consumer.workflow,
        }
        for name in inputs:
            paths[name].write_text(content, encoding='utf-8')
        before = snapshot_files(guardrail_consumer.root)
        failures = validate(guardrail_consumer)
        assert snapshot_files(guardrail_consumer.root) == before
        if native:
            with pytest.raises(yaml.YAMLError) as error:
                yaml.safe_load(content)
            expected = [f'guardrail parity: {error.value}'] * len(inputs)
        elif parse_error is not None:
            expected = [f'guardrail parity: {parse_error}'] * len(inputs)
        else:
            expected = [guardrail_diagnostics[name] for name in inputs]
        assert failures == expected

    def test_matching_contract(
        self,
        guardrail_consumer: GuardrailsConfig,
    ) -> None:
        """
        Accept the explicit chain and preserve every consumer input byte.

        Parameters
        ----------
        guardrail_consumer : GuardrailsConfig
            Isolated consumer paths and guardrail parity expectations.
        """
        root = guardrail_consumer.root
        original = snapshot_files(root)
        assert set(original) == {
            Path('popo.toml'),
            Path('Makefile'),
            Path('.pre-commit-config.yaml'),
            Path('.github/workflows/ci.yml'),
        }
        assert validate(guardrail_consumer) == []
        assert snapshot_files(root) == original


# !SECTION
