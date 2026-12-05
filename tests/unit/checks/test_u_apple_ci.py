"""
:mod:`tests.unit.checks.test_u_apple_ci` module.

Cover strict declarations, matrix constraints, and confined input handling.
"""

from collections.abc import Callable
from pathlib import Path

import pytest

from popo.checks.apple_ci import resolve, validate
from popo.config import ConfigurationError
from popo.config.apple_ci import load_apple_ci_config
from tests.support.files import snapshot_files

# SECTION: TESTS


class TestAppleCI:
    """Verify offline Apple CI policy contracts with isolated fixtures."""

    @pytest.mark.parametrize('file', ['ci.toml', '.swift-version'])
    @pytest.mark.parametrize(
        'contents',
        [b'PRIVATE', b'\xff', b'x' * (8 * 1024 * 1024 + 1)],
    )
    def test_bad_files(
        self,
        apple_ci_consumer: Path,
        file: str,
        contents: bytes,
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
        """
        (apple_ci_consumer / file).write_bytes(contents)
        assert validate(load_apple_ci_config(apple_ci_consumer))

    def test_compiler_and_alias_updates_propagate(
        self,
        apple_ci_consumer: Path,
    ) -> None:
        """
        Use declaration values without a fixed compiler or runtime policy.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        """
        source = apple_ci_consumer / 'ci.toml'
        source.write_text(source.read_text().replace('26.2', '28.1'))
        (apple_ci_consumer / '.swift-version').write_text('6.5.1\n')
        document = resolve(load_apple_ci_config(apple_ci_consumer))
        assert document['versions']['swift-version'] == '6.5.1'
        assert document['matrices']['verify'][0]['os'] == '28.1'

    @pytest.mark.parametrize(
        'before,after',
        [
            ('policy = "ci.toml"', 'policy = "../ci.toml"'),
            ('policy = "ci.toml"', 'policy = "/ci.toml"'),
            ('policy = "ci.toml"', 'policy = "C:/ci.toml"'),
            ('policy = "ci.toml"', 'unknown = "ci.toml"'),
            ('allow-runtime = false', 'allow-runtime = "false"'),
            ('allow-runtime = false', 'allow-runtime = 1'),
            ('generic-selectors = ["host", "sdk"]', 'generic-selectors = ["missing"]'),
            ('compact = "iOS"', 'host = "iOS"'),
            ('compact = "iOS"', '"bad:profile" = "iOS"'),
            ('compact = "iOS"', '"bad\\n" = "iOS"'),
        ],
    )
    def test_invalid_config(
        self,
        apple_ci_consumer: Path,
        before: str,
        after: str,
    ) -> None:
        """
        Reject unsafe paths, unknown fields, wrong types, and alias collisions.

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
        """
        source = apple_ci_consumer / 'pyproject.toml'
        source.write_text(source.read_text().replace(before, after))
        with pytest.raises(ConfigurationError):
            load_apple_ci_config(apple_ci_consumer)

    @pytest.mark.parametrize(
        'before,after',
        [
            ('26.2', 'latest'),
            ('26.2', '26'),
            ('26.2', '026.2'),
            ('current = "26.2"', 'current = true'),
            ('current = "26.2"', 'current = 26.2'),
            ('current = "26.2"', 'current = "26.2\\nprivate"'),
            ('current = "26.2"', '"bad:alias" = "26.2"'),
            ('[runtimes]', '[unrecognized]'),
            ('compile = ["host", "sdk"]', 'compile = ["compact:current"]'),
            ('daily = [', 'daily = ["sdk", '),
            ('"compact:current"', '"missing:current"'),
            ('"compact:current"', '"compact:missing"'),
            ('"compact:current"', '"compact"'),
            ('"compact:current"', '"compact:current:extra"'),
            ('"compact:current"', 'true'),
            ('"compact:current"', '"compact:current", "compact:current"'),
            ('"compact:minimum", ', ''),
            ('compatibility = [', 'unexpected = ['),
            (
                'compatibility = ["compact:minimum", "dual:dual", '
                '"tablet:current", "host"]',
                'compatibility = []',
            ),
            ('"dual:dual"', '"compact:current", "compact:current"'),
        ],
    )
    def test_invalid_declarations(
        self,
        apple_ci_consumer: Path,
        before: str,
        after: str,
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
        """
        source = apple_ci_consumer / 'ci.toml'
        source.write_text(source.read_text().replace(before, after))
        config = load_apple_ci_config(apple_ci_consumer)
        # Removing one valid row is intentionally valid, independent of group size.
        if before == '"compact:minimum", ':
            assert validate(config) == []
        else:
            assert validate(config)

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
        (apple_ci_consumer / '.swift-version').write_text(version)
        assert validate(load_apple_ci_config(apple_ci_consumer))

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
        assert validate(load_apple_ci_config(apple_ci_consumer))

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
        source.write_text(
            source.read_text()
            .replace('minimum = "26.0"', 'minimum = "26.2.0"')
            .replace('"compact:minimum",', '"compact:minimum", "compact:current",'),
        )
        assert validate(load_apple_ci_config(apple_ci_consumer))

    @pytest.mark.parametrize('expanded,count', [(False, 3), (True, 4)])
    def test_resolve_readonly(
        self,
        apple_ci_consumer: Path,
        expanded: bool,
        count: int,
    ) -> None:
        """
        Preserve order, distinct layouts, independent versions, and input
        bytes.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        expanded : bool
            Select configured expanded coverage instead of ordinary coverage.
        count : int
            Independent expected number of rows in the resolved verify matrix.
        """
        before = snapshot_files(apple_ci_consumer)
        config = load_apple_ci_config(apple_ci_consumer)
        result = resolve(config, expanded=expanded)
        assert result['versions'] == {
            'minimum-macos-version': '26.0.1',
            'xcode-version': '26.2',
            'swift-version': '6.2.1',
        }
        assert result['matrices']['compile'] == [
            {'platform': 'macOS', 'profile': 'host', 'os': ''},
            {'platform': 'iOS', 'profile': 'generic', 'os': ''},
        ]
        rows = result['matrices']['verify']
        assert len(rows) == count
        assert rows[0]['os'] == ('26.0' if expanded else '26.2')
        assert rows[-1] == {'platform': 'macOS', 'profile': 'host', 'os': ''}
        assert validate(config) == []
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
            source.read_text() + '\n[tool.popo.apple-ci-policy.groups.other]\n'
            'coverage = "daily"\ngeneric-selectors = ["host"]\nallow-runtime = false\n',
        )
        assert validate(load_apple_ci_config(apple_ci_consumer))

    def test_standalone_precedence(
        self,
        apple_ci_consumer: Path,
    ) -> None:
        """
        Standalone configuration replaces embedded policy without merging.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        """
        (apple_ci_consumer / 'popo.toml').write_text(
            '[apple-ci-policy]\nunknown = true',
        )
        with pytest.raises(ConfigurationError):
            load_apple_ci_config(apple_ci_consumer)

    def test_symlink_input(
        self,
        apple_ci_consumer: Path,
        tmp_path: Path,
        symlink: Callable[[Path, Path], None],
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
        """
        source = apple_ci_consumer / 'ci.toml'
        target = tmp_path / 'other.toml'
        source.rename(target)
        symlink(source, target)
        assert validate(load_apple_ci_config(apple_ci_consumer))


# !SECTION
