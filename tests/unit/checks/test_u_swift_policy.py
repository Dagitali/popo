"""
:mod:`tests.unit.checks.test_u_swift_policy` module.

Unit tests for :mod:`popo.checks.swift_policy`.

Notes
-----
Exercise Swift declaration drift without launching tools or manifests.
"""

import subprocess
from collections.abc import Callable, Iterator
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from unittest.mock import call, patch

import pytest

from popo.checks.swift_policy import validate
from popo.config.swift_policy import load_swift_policy_config
from tests.support.files import snapshot_files

# SECTION: CONSTANTS


UNSUPPORTED_COMPILER = 'compiler version is not supported by policy'
CI_MISSING_PREFERRED = 'Swift CI declarations do not include the preferred compiler'
CI_UNSUPPORTED = (
    '.github/workflows/ci.yml: jobs.swift.steps[0].with.swift-version: '
    + UNSUPPORTED_COMPILER
)


# !SECTION


# SECTION: FIXTURES


@pytest.fixture(
    name='reject_tool_execution',
    autouse=True,
)
def reject_tool_execution_fixture() -> Iterator[None]:
    """
    Guard every Swift-policy scenario against external tool execution.

    Yields
    ------
    None
        A process-launch guard active throughout each test and its dependent
        fixture setup. Attempted launches fail immediately; teardown also
        rejects attempts whose assertion the validator might have caught.
    """
    with patch.object(
        subprocess,
        'run',
        side_effect=AssertionError('no tools may execute'),
    ) as runner:
        yield
        runner.assert_not_called()


# !SECTION


# SECTION: TESTS


class TestSwiftPolicy:
    """
    Validate Swift declarations without executing native tools.

    Keep package minimums, preferred compilers and observed versions distinct.
    """

    @pytest.mark.parametrize(
        'observed,message',
        (
            *(
                pytest.param(version, None, id=f'accepted-{version}')
                for version in (None, '6.1.2', '6.2.0')
            ),
            ('6.3.0', UNSUPPORTED_COMPILER),
            *(
                (version, 'invalid stable Swift version')
                for version in ('6.1-SNAPSHOT', '', '6', '6.01.2')
            ),
        ),
    )
    def test_observed_compiler(
        self,
        swift_policy_consumer: Path,
        observed: str | None,
        message: str | None,
    ) -> None:
        """
        Check declarations and compiler evidence without Python metadata.

        Accept supported observations without requiring the preferred compiler;
        omission selects declaration checking only. Unsupported or malformed
        stable versions produce exactly one compiler-version diagnostic.
        Preserve every input byte and never create Python project metadata.

        Parameters
        ----------
        swift_policy_consumer : pathlib.Path
            Isolated Swift consumer with explicit compiler policy.
        observed : str or None
            Optional caller observation, including malformed stable versions.
        message : str or None
            Exact diagnostic after the compiler-version label, or None for
            consistent declarations and an absent or supported observation.
        """
        before = snapshot_files(swift_policy_consumer)
        assert validate(
            load_swift_policy_config(swift_policy_consumer),
            compiler_version=observed,
        ) == ([] if message is None else [f'--compiler-version: {message}'])
        assert snapshot_files(swift_policy_consumer) == before
        assert not (swift_policy_consumer / 'pyproject.toml').exists()

    @pytest.mark.parametrize(
        'ci_version,require_preferred,messages',
        (
            ('6.1.2', False, ()),
            ('6.1.2', True, ()),
            ('6.2.0', False, ()),
            ('6.2.0', True, (CI_MISSING_PREFERRED,)),
            ('6.3.0', False, (CI_UNSUPPORTED,)),
            ('6.3.0', True, (CI_UNSUPPORTED, CI_MISSING_PREFERRED)),
        ),
    )
    @pytest.mark.parametrize('observed', (None, '6.1.2'))
    def test_ci_policy_is_independent_of_caller_observations(
        self,
        swift_policy_consumer: Path,
        require_preferred: bool,
        ci_version: str,
        observed: str | None,
        messages: tuple[str, ...],
    ) -> None:
        """
        Keep caller observations distinct from actual workflow declarations.

        Explicit compiler evidence cannot satisfy preferred-version coverage
        in CI or conceal an unsupported CI declaration. Retain diagnostic order
        when both policy rules fail.

        Parameters
        ----------
        swift_policy_consumer : Path
            Isolated Swift consumer with explicit compiler policy.
        require_preferred : bool
            Whether the preferred tool selection must be declared.
        ci_version : str
            Compiler or runtime version declared by CI.
        observed : str | None
            Observed version or evidence value supplied by the scenario.
        messages : tuple[str, ...]
            Complete ordered CI diagnostics, independent of caller evidence.
        """
        root = swift_policy_consumer
        workflow = root / '.github/workflows/ci.yml'
        source = workflow.read_text(encoding='utf-8')
        marker = '["6.1.2", "6.2.0"]'
        assert source.count(marker) == 1
        workflow.write_text(
            source.replace(marker, f'["{ci_version}"]', 1),
            encoding='utf-8',
        )
        config = replace(
            load_swift_policy_config(root),
            require_preferred_in_ci=require_preferred,
        )
        before = snapshot_files(root)
        assert validate(config, compiler_version=observed) == list(messages)
        assert snapshot_files(root) == before

    @pytest.mark.parametrize(
        'filename,content,message',
        (
            (
                '.swift-version',
                '6.2.0',
                'local declaration: preferred version differs from policy',
            ),
            (
                '.swift-version',
                'PRIVATE SECRET',
                'local declaration: invalid stable Swift version',
            ),
            (
                'Package.swift',
                '// swift-tools-version: 6.0\n',
                'local declaration: tools version differs from policy',
            ),
            ('Package.swift', '', 'missing literal first-line tools version'),
            (
                'Package.swift',
                '// comment\n// swift-tools-version: 5.9',
                'missing literal first-line tools version',
            ),
            (
                '.github/workflows/ci.yml',
                'jobs: {}',
                'no explicit swift-version declarations',
            ),
            (
                '.github/workflows/ci.yml',
                '[',
                'cannot read a valid workflow version declaration',
            ),
        ),
    )
    def test_drift(
        self,
        swift_policy_consumer: Path,
        filename: str,
        content: str,
        message: str,
    ) -> None:
        """
        Report exactly one located drift finding without changing inputs.

        Parameters
        ----------
        swift_policy_consumer : Path
            Isolated Swift consumer with explicit compiler policy.
        filename : str
            Input filename used in the scenario.
        content : str
            Text written to the scenario input.
        message : str
            Expected error message or scenario diagnostic.
        """
        (swift_policy_consumer / filename).write_text(content, encoding='utf-8')
        before = snapshot_files(swift_policy_consumer)
        failures = validate(load_swift_policy_config(swift_policy_consumer))
        assert failures == [f'{filename}: {message}']
        assert 'PRIVATE SECRET' not in '\n'.join(failures)
        assert snapshot_files(swift_policy_consumer) == before

    @pytest.mark.parametrize(
        'path,message',
        (
            ('.swift-version', 'Swift policy input escapes repository root'),
            ('Package.swift', 'Swift policy input escapes repository root'),
            ('.github/workflows/ci.yml', 'workflow escapes repository root'),
        ),
    )
    def test_escaping_links(
        self,
        swift_policy_consumer: Path,
        symlink: Callable[[Path, Path], None],
        path: str,
        message: str,
    ) -> None:
        """
        Reject escapes before decoding and preserve inside/outside bytes.

        Parameters
        ----------
        swift_policy_consumer : Path
            Isolated Swift consumer with explicit compiler policy.
        symlink : Callable[[Path, Path], None]
            Platform-aware fixture creating a symbolic link or skipping
            support.
        path : str
            Input path inspected by the operation.
        message : str
            Expected error message or scenario diagnostic.
        """
        root = swift_policy_consumer / 'consumer'
        for relative, content in snapshot_files(swift_policy_consumer).items():
            selected = root / relative
            selected.parent.mkdir(parents=True, exist_ok=True)
            selected.write_bytes(content)
        outside = swift_policy_consumer / 'outside-toolchain-input'
        outside.write_bytes(b'\xffPRIVATE')
        target = root / path
        target.unlink()
        symlink(target, outside)
        config = load_swift_policy_config(root)
        before = snapshot_files(swift_policy_consumer)
        with patch.object(Path, 'open', autospec=True, side_effect=Path.open) as opened:
            assert validate(config) == [f'{path}: {message}']
        expected = [
            root / name
            for name in ('.swift-version', 'Package.swift', '.github/workflows/ci.yml')
            if name != path
        ]
        assert [args[0] for args, _ in opened.call_args_list] == expected
        assert target.is_symlink() and target.resolve() == outside.resolve()
        assert snapshot_files(swift_policy_consumer) == before

    @pytest.mark.parametrize(
        'path',
        ('.swift-version', 'Package.swift', '.github/workflows/ci.yml'),
    )
    @pytest.mark.parametrize('state', ('missing', 'decode', 'permission'))
    def test_missing_and_unreadable_inputs(
        self,
        swift_policy_consumer: Path,
        path: str,
        state: str,
    ) -> None:
        """
        Reject each inaccessible declaration without revealing private data.

        Parameters
        ----------
        swift_policy_consumer : Path
            Isolated Swift consumer with explicit compiler policy.
        path : str
            Input path inspected by the operation.
        state : str
            Observed audit state or scenario condition.

        Notes
        -----
        Inject the selected permission failure with private details while
        unaffected inputs retain their original decoded contents. These
        reads use explicit UTF-8 and the native default decoding-error policy;
        native errors from unaffected setup reads propagate. Permission cases
        require every declaration to be read once in local/manifest/CI order,
        even after the injected error becomes a redacted diagnostic.
        """
        root = swift_policy_consumer
        config = load_swift_policy_config(root)
        target = root / path
        if state == 'missing':
            target.unlink()
        elif state == 'decode':
            target.write_bytes(b'PRIVATE\xff')
        if path.startswith('.github/'):
            expected = (
                'no Swift policy workflows match: .github/workflows/ci.yml'
                if state == 'missing'
                else '.github/workflows/ci.yml: '
                'cannot read a valid workflow version declaration'
            )
        else:
            expected = f'{path}: cannot read Swift policy input'
        before = snapshot_files(root)
        inputs = (
            config.version_file,
            config.manifest,
            root / '.github/workflows/ci.yml',
        )
        with (
            patch.object(
                Path,
                'read_text',
                autospec=True,
                side_effect=[
                    PermissionError('PRIVATE PERMISSION DETAILS')
                    if selected == target
                    else selected.read_text(encoding='utf-8')
                    for selected in inputs
                ],
            )
            if state == 'permission'
            else nullcontext()
        ) as reader:
            assert validate(config) == [expected]
            if reader is not None:
                assert reader.call_args_list == [
                    call(selected, encoding='utf-8') for selected in inputs
                ]
        assert snapshot_files(root) == before

    @pytest.mark.parametrize('operation', ('resolve', 'glob'))
    @pytest.mark.parametrize('error', (OSError, ValueError))
    def test_root_and_workflow_inspection_errors_are_redacted(
        self,
        swift_policy_consumer: Path,
        operation: str,
        error: type[Exception],
    ) -> None:
        """
        Isolate discovery failures and suppress raw exception details.

        Parameters
        ----------
        swift_policy_consumer : Path
            Isolated Swift consumer with explicit compiler policy.
        operation : str
            Filesystem or adapter operation selected for failure injection.
        error : type[Exception]
            Error value or exception class injected by the scenario.
        """
        root = swift_policy_consumer
        config = load_swift_policy_config(root)
        before = snapshot_files(root)
        with patch.object(Path, operation, side_effect=error('PRIVATE')):
            findings = validate(config)
        assert findings == (
            [
                '.swift-version: cannot read Swift policy input',
                'Package.swift: cannot read Swift policy input',
                'cannot resolve Swift policy workflow',
            ]
            if operation == 'resolve'
            else ['cannot discover Swift policy workflows']
        )
        assert snapshot_files(root) == before


# !SECTION
