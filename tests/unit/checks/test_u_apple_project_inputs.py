"""
:mod:`tests.unit.checks.test_u_apple_project_inputs` module.

Unit tests for :mod:`popo.checks.apple_project`.

Notes
-----
Verify required project selections without silently reducing their scope.
"""

from collections.abc import Callable
from pathlib import Path

import pytest

from popo.checks import apple_project
from popo.config.apple_contracts import load_contract_config
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestAppleContractInputs:
    """
    Fail closed on missing selections and unsafe symlinked project inputs.
    """

    @pytest.mark.parametrize(
        'relative,missing_message',
        [
            pytest.param(relative, message, id=relative)
            for relative, message in (
                (
                    'Example.xcodeproj/project.pbxproj',
                    'an input is missing, unsafe, malformed, or unreadable',
                ),
                ('UITests/Smoke.swift', 'configured pattern matched no inputs'),
                ('Smoke.xctestplan', 'configured pattern matched no inputs'),
                (
                    'Example.xcodeproj/xcshareddata/xcschemes/Example.xcscheme',
                    'configured pattern matched no inputs',
                ),
            )
        ],
    )
    @pytest.mark.parametrize('state', ('missing', 'existing-link', 'dangling-link'))
    def test_missing_or_symlinked_project_inputs_fail(
        self,
        apple_consumer: Path,
        relative: str,
        missing_message: str,
        state: str,
        symlink: Callable[[Path, Path], None],
    ) -> None:
        """
        Reject both missing files and links instead of silently reducing scope.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Configured source selection.
        relative : str
            Required input to remove or replace with a symlink.
        missing_message : str
            Exact missing-file or unmatched-selection diagnostic.
        state : str
            Missing input, link to an ordinary file, or dangling link.
        symlink : collections.abc.Callable[[pathlib.Path, pathlib.Path], None]
            Shared creator that skips only unsupported platform operations.
        """
        path = apple_consumer / relative
        data = path.read_bytes()
        path.unlink()
        message = missing_message
        destination = apple_consumer / 'link-target.txt'
        if state != 'missing':
            if state == 'existing-link':
                destination.write_bytes(data)
            symlink(path, destination)
            message = 'symlinked inputs are not permitted'
        config = load_contract_config(apple_consumer, 'apple-project')
        before = snapshot_files(apple_consumer)
        assert apple_project.validate(config) == [f'apple-project: {message}']
        assert snapshot_files(apple_consumer) == before
        if state != 'missing':
            assert path.is_symlink()
            assert path.readlink() == destination


# !SECTION
