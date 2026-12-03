"""
:mod:`tests.unit.checks.test_u_apple_contracts` module.

Verify generic native contracts using disposable projects, assets, and apps.
"""

from collections.abc import Callable
from pathlib import Path

import pytest

from popo.checks import apple_project
from popo.checks._apple_inputs import read_bytes, xml_input
from popo.config import ConfigurationError
from popo.config.apple_contracts import load_contract_config
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestAppleContractInputs:
    """
    Fail closed on malformed policy, missing selections, and unsafe paths.
    """

    def test_bounded_reads_and_utf16_entities_fail(
        self,
        apple_consumer: Path,
    ) -> None:
        """
        Bound byte reads and reject encoded entity declarations before parsing.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Disposable ordinary input directory.
        """
        path = apple_consumer / 'huge.txt'
        path.write_bytes(b'x' * (8 * 1024 * 1024 + 1))
        with pytest.raises(ValueError):
            read_bytes(apple_consumer, 'huge.txt')
        path.write_bytes(
            '<!DOCTYPE x [<!ENTITY y "value">]><x>&y;</x>'.encode('utf-16'),
        )
        with pytest.raises((UnicodeError, ValueError)):
            xml_input(apple_consumer, 'huge.txt')

    @pytest.mark.parametrize(
        'old,new',
        [
            ('project = "Example.xcodeproj/project.pbxproj"', 'project = "../secret"'),
            ('project = "Example.xcodeproj/project.pbxproj"', 'project = "C:/secret"'),
            ('[apple-project]', '[apple-project]\nunknown = true'),
            ('Example = ["Sources"]', 'Example = []'),
            ('target = "Example"', 'target = "Missing"'),
            ('view-box = "0 0 1 1"', 'view-box = false'),
        ],
    )
    def test_configuration_is_strict(
        self,
        apple_consumer: Path,
        old: str,
        new: str,
    ) -> None:
        """
        Reject malformed paths, unknown fields, and unselected targets.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Consumer with the two opt-in contract tables.
        old, new : str
            Exact policy fragment and invalid replacement.
        """
        path = apple_consumer / 'popo.toml'
        original = path.read_text(encoding='utf-8')
        assert old in original
        path.write_text(original.replace(old, new), encoding='utf-8')
        domain = 'apple-resources' if old.startswith('view-box') else 'apple-project'
        with pytest.raises(ConfigurationError):
            load_contract_config(apple_consumer, domain)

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
    def test_missing_or_symlinked_project_inputs_fail(
        self,
        apple_consumer: Path,
        tmp_path: Path,
        relative: str,
        missing_message: str,
        symlink: Callable[[Path, Path], None],
    ) -> None:
        """
        Reject both missing files and links instead of silently reducing scope.

        Parameters
        ----------
        apple_consumer : pathlib.Path
            Configured source selection.
        tmp_path : pathlib.Path
            Disposable boundary for the link target.
        relative : str
            Required input to remove, then replace with a symlink.
        missing_message : str
            Exact missing-file or unmatched-selection diagnostic.
        symlink : collections.abc.Callable[[pathlib.Path, pathlib.Path], None]
            Shared creator that skips only unsupported platform operations.
        """
        path = apple_consumer / relative
        data = path.read_bytes()
        path.unlink()
        config = load_contract_config(apple_consumer, 'apple-project')
        before = snapshot_files(apple_consumer)
        assert apple_project.validate(config) == [
            f'apple-project: {missing_message}',
        ]
        assert snapshot_files(apple_consumer) == before
        destination = tmp_path / 'outside.txt'
        destination.write_bytes(data)
        symlink(path, destination)
        before = snapshot_files(apple_consumer)
        assert apple_project.validate(config) == [
            'apple-project: symlinked inputs are not permitted',
        ]
        assert snapshot_files(apple_consumer) == before


# !SECTION
