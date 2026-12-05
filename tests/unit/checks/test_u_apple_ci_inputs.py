"""
:mod:`tests.unit.checks.test_u_apple_ci_inputs` module.

Cover confined Apple CI inputs and precise declaration rejection.
"""

from collections.abc import Callable
from pathlib import Path

import pytest

from popo.checks.apple_ci import validate
from popo.config.apple_ci import load_apple_ci_config
from tests.support.files import snapshot_files

# SECTION: CONSTANTS


INVALID_VERSIONS = (
    'apple-ci-policy: Apple CI versions require numeric releases and literal aliases'
)

OVERSIZED = b'x' * (8 * 1024 * 1024 + 1)


# !SECTION


# SECTION: TESTS


class TestAppleCIInputs:
    """Preserve malformed, absent, oversized and linked declaration inputs."""

    @pytest.mark.parametrize(
        ('file', 'contents', 'message'),
        (
            ('ci.toml', b'PRIVATE', 'invalid or unreadable CI declarations'),
            (
                '.swift-version',
                b'PRIVATE',
                'Apple CI versions require numeric releases and literal aliases',
            ),
            ('ci.toml', b'\xff', 'invalid or unreadable CI declarations'),
            ('.swift-version', b'\xff', 'invalid or unreadable CI declarations'),
            ('ci.toml', OVERSIZED, 'input exceeds eight MiB inspection limit'),
            ('.swift-version', OVERSIZED, 'input exceeds eight MiB inspection limit'),
        ),
    )
    def test_bad_files(
        self,
        apple_ci_consumer: Path,
        file: str,
        contents: bytes,
        message: str,
    ) -> None:
        """
        Bound reads and reject malformed or undecodable inputs.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        file : str
            Root-relative consumer input overwritten or removed for the
            scenario.
        contents : bytes
            Raw replacement input used to exercise parsing, size, or decoding
            boundaries.
        message : str
            Exact trusted input diagnostic without raw source contents.
        """
        (apple_ci_consumer / file).write_bytes(contents)
        before = snapshot_files(apple_ci_consumer)
        assert validate(load_apple_ci_config(apple_ci_consumer)) == [
            f'apple-ci-policy: {message}',
        ]
        assert snapshot_files(apple_ci_consumer) == before

    @pytest.mark.parametrize('version', ['latest', '', '6', '6.2\nPRIVATE', '6.02'])
    def test_invalid_swift(
        self,
        apple_ci_consumer: Path,
        version: str,
    ) -> None:
        """
        Validate compiler declarations before emitting any matrix.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        version : str
            Swift compiler declaration written to the consumer version file.
        """
        (apple_ci_consumer / '.swift-version').write_text(version, encoding='utf-8')
        before = snapshot_files(apple_ci_consumer)
        assert validate(load_apple_ci_config(apple_ci_consumer)) == [
            'apple-ci-policy: Apple CI versions require numeric releases '
            'and literal aliases',
        ]
        assert snapshot_files(apple_ci_consumer) == before

    @pytest.mark.parametrize('file', ['ci.toml', '.swift-version'])
    def test_missing_files(
        self,
        apple_ci_consumer: Path,
        file: str,
    ) -> None:
        """
        Report missing declaration inputs without throwing or leaking paths.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        file : str
            Root-relative consumer input overwritten or removed for the
            scenario.
        """
        (apple_ci_consumer / file).unlink()
        before = snapshot_files(apple_ci_consumer)
        assert validate(load_apple_ci_config(apple_ci_consumer)) == [
            'apple-ci-policy: invalid or unreadable CI declarations',
        ]
        assert snapshot_files(apple_ci_consumer) == before

    @pytest.mark.parametrize('file', ('ci.toml', '.swift-version'))
    def test_symlink_input(
        self,
        apple_ci_consumer: Path,
        tmp_path: Path,
        symlink: Callable[[Path, Path], None],
        file: str,
    ) -> None:
        """
        Reject symlinked input files even when their targets remain in root.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        tmp_path : pathlib.Path
            Per-test temporary directory containing only caller-owned fixture
            inputs.
        symlink : collections.abc.Callable[[Path, Path], None]
            Platform-aware creator for caller-owned fixture paths; unsupported
            link operations skip.
        file : str
            Policy or compiler declaration replaced with an in-root symlink.
        """
        source = apple_ci_consumer / file
        target = tmp_path / 'original-input'
        source.rename(target)
        symlink(source, target)
        before = snapshot_files(apple_ci_consumer)
        assert validate(load_apple_ci_config(apple_ci_consumer)) == [
            'apple-ci-policy: symlinked inputs are not permitted',
        ]
        assert source.is_symlink()
        assert source.resolve() == target
        assert snapshot_files(apple_ci_consumer) == before

    @pytest.mark.parametrize(
        ('before', 'after', 'message'),
        [
            (
                '26.2',
                'latest',
                INVALID_VERSIONS,
            ),
            (
                '26.2',
                '26',
                INVALID_VERSIONS,
            ),
            (
                '26.2',
                '026.2',
                INVALID_VERSIONS,
            ),
            (
                'current = "26.2"',
                'current = true',
                INVALID_VERSIONS,
            ),
            (
                'current = "26.2"',
                'current = 26.2',
                INVALID_VERSIONS,
            ),
            (
                'current = "26.2"',
                'current = "26.2\\nprivate"',
                INVALID_VERSIONS,
            ),
            (
                'current = "26.2"',
                '"bad:alias" = "26.2"',
                INVALID_VERSIONS,
            ),
            (
                '[runtimes]',
                '[unrecognized]',
                'apple-ci-policy: unexpected or missing Apple CI declarations',
            ),
            (
                'compile = ["host", "sdk"]',
                'compile = ["compact:current"]',
                'apple-ci-policy: runtime selections are not permitted in this group',
            ),
            (
                'daily = [',
                'daily = ["sdk", ',
                'apple-ci-policy: generic selector is not permitted in this group',
            ),
            (
                '"compact:current"',
                '"missing:current"',
                'apple-ci-policy: unknown simulator profile',
            ),
            (
                '"compact:current"',
                '"compact:missing"',
                'apple-ci-policy: unknown runtime alias',
            ),
            (
                '"compact:current"',
                '"compact"',
                'apple-ci-policy: runtime selection requires profile:alias',
            ),
            (
                '"compact:current"',
                '"compact:current:extra"',
                'apple-ci-policy: runtime selection requires profile:alias',
            ),
            (
                '"compact:current"',
                'true',
                'apple-ci-policy: selection must be a string',
            ),
            (
                '"compact:current"',
                '"compact:current", "compact:current"',
                'apple-ci-policy: duplicate resolved coverage row',
            ),
            (
                'compatibility = [',
                'unexpected = [',
                'apple-ci-policy: coverage declarations differ from configured '
                'group references',
            ),
            (
                'compatibility = ["compact:minimum", "dual:dual", '
                '"tablet:current", "host"]',
                'compatibility = []',
                'apple-ci-policy: coverage requires a nonempty selection array',
            ),
            (
                '"dual:dual"',
                '"compact:current", "compact:current"',
                'apple-ci-policy: duplicate resolved coverage row',
            ),
        ],
    )
    def test_invalid_declarations(
        self,
        apple_ci_consumer: Path,
        before: str,
        after: str,
        message: str,
    ) -> None:
        """
        Reject malformed declarations, including inactive expanded coverage.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        before : str
            Original text to locate in consumer policy or declarations before
            mutation.
        after : str
            Replacement declaration text selecting the rejection case.
        message : str
            Complete diagnostic assigned independently of the mutation text.
        """
        source = apple_ci_consumer / 'ci.toml'
        content = source.read_text(encoding='utf-8')
        assert before in content
        source.write_text(content.replace(before, after), encoding='utf-8')
        files_before = snapshot_files(apple_ci_consumer)
        assert validate(load_apple_ci_config(apple_ci_consumer)) == [message]
        assert snapshot_files(apple_ci_consumer) == files_before

    def test_normalized_duplicate(
        self,
        apple_ci_consumer: Path,
    ) -> None:
        """
        Treat aliased releases with an omitted zero patch as the same row.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        """
        source = apple_ci_consumer / 'ci.toml'
        content = source.read_text(encoding='utf-8')
        for original, replacement in (
            ('minimum = "26.0"', 'minimum = "26.2.0"'),
            ('"compact:minimum",', '"compact:minimum", "compact:current",'),
        ):
            assert content.count(original) == 1
            content = content.replace(original, replacement, 1)
        source.write_text(content, encoding='utf-8')
        before = snapshot_files(apple_ci_consumer)
        assert validate(load_apple_ci_config(apple_ci_consumer)) == [
            'apple-ci-policy: duplicate resolved coverage row',
        ]
        assert snapshot_files(apple_ci_consumer) == before

    def test_shared_coverage_checks_all_referencing_groups(
        self,
        apple_ci_consumer: Path,
    ) -> None:
        """
        Prevent a more permissive group from hiding another group's violations.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        """
        source = apple_ci_consumer / 'pyproject.toml'
        source.write_text(
            source.read_text(encoding='utf-8')
            + '\n[tool.popo.apple-ci-policy.groups.other]\n'
            'coverage = "daily"\ngeneric-selectors = ["host"]\nallow-runtime = false\n',
            encoding='utf-8',
        )
        before = snapshot_files(apple_ci_consumer)
        assert validate(load_apple_ci_config(apple_ci_consumer)) == [
            'apple-ci-policy: runtime selections are not permitted in this group',
        ]
        assert snapshot_files(apple_ci_consumer) == before


# !SECTION
