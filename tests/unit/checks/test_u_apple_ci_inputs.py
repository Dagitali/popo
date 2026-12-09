"""
:mod:`tests.unit.checks.test_u_apple_ci_inputs` module.

Unit tests for :mod:`popo.checks.apple_ci`.

Notes
-----
Cover confined Apple CI inputs and precise declaration rejection.
"""

from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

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
        'file,contents,message',
        (
            pytest.param(
                'ci.toml',
                b'PRIVATE',
                'apple-ci-policy: invalid or unreadable CI declarations',
                id='malformed-toml',
            ),
            *(
                pytest.param(
                    '.swift-version',
                    version.encode('utf-8'),
                    INVALID_VERSIONS,
                    id=f'invalid-swift-{name}',
                )
                for name, version in (
                    ('literal', 'PRIVATE'),
                    ('alias', 'latest'),
                    ('empty', ''),
                    ('missing-minor', '6'),
                    ('multiline', '6.2\nPRIVATE'),
                    ('leading-zero', '6.02'),
                )
            ),
            *(
                pytest.param(
                    file,
                    contents,
                    f'apple-ci-policy: {message}',
                    id=f'{file}-{boundary}',
                )
                for file in ('ci.toml', '.swift-version')
                for boundary, contents, message in (
                    ('undecodable', b'\xff', 'invalid or unreadable CI declarations'),
                    (
                        'oversized',
                        OVERSIZED,
                        'input exceeds eight MiB inspection limit',
                    ),
                    ('missing', None, 'invalid or unreadable CI declarations'),
                )
            ),
        ),
    )
    def test_rejected_declaration_files(
        self,
        apple_ci_consumer: Path,
        file: str,
        contents: bytes | None,
        message: str,
    ) -> None:
        """
        Bound reads and reject malformed, undecodable, or missing declarations.

        Validate compiler versions before emitting any matrix. Missing inputs
        produce diagnostics without throwing or leaking paths. Preserve all
        remaining consumer bytes after parsing, size, or decoding failures.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        file : str
            Root-relative policy or compiler declaration overwritten or
            removed.
        contents : bytes or None
            Raw replacement bytes exercising parsing, size, or decoding
            boundaries, or None to remove the selected input.
        message : str
            Complete trusted diagnostic without raw contents or private paths.
        """
        source = apple_ci_consumer / file
        if contents is None:
            source.unlink()
        else:
            source.write_bytes(contents)
        before = snapshot_files(apple_ci_consumer)
        assert validate(load_apple_ci_config(apple_ci_consumer)) == [message]
        assert snapshot_files(apple_ci_consumer) == before

    @pytest.mark.parametrize('file', ('ci.toml', '.swift-version'))
    @pytest.mark.parametrize(
        'contents',
        (None, b'\xffPRIVATE'),
        ids=('original', 'undecodable'),
    )
    def test_symlink_input(
        self,
        apple_ci_consumer: Path,
        symlink: Callable[[Path, Path], None],
        file: str,
        contents: bytes | None,
    ) -> None:
        """
        Reject symlinked input files even when their targets remain in root.

        Parameters
        ----------
        apple_ci_consumer : pathlib.Path
            Fresh consumer with explicit Apple CI groups, versions, and
            confined input files.
        symlink : collections.abc.Callable[[Path, Path], None]
            Platform-aware creator for caller-owned fixture paths; unsupported
            link operations skip.
        file : str
            Policy or compiler declaration replaced with an in-root symlink.
        contents : bytes or None
            Undecodable target bytes, or None to retain the original contents.

        Notes
        -----
        Reject links before opening either the input or its target, including
        when the target contains undecodable bytes. Preserve every input byte.
        """
        source = apple_ci_consumer / file
        target = apple_ci_consumer / 'original-input'
        source.rename(target)
        if contents is not None:
            target.write_bytes(contents)
        symlink(source, target)
        before = snapshot_files(apple_ci_consumer)
        with patch.object(
            Path,
            'open',
            autospec=True,
            side_effect=Path.open,
        ) as opened:
            assert validate(load_apple_ci_config(apple_ci_consumer)) == [
                'apple-ci-policy: symlinked inputs are not permitted',
            ]
        assert {source, target}.isdisjoint(
            call.args[0] for call in opened.call_args_list
        )
        assert source.is_symlink()
        assert source.resolve() == target
        assert snapshot_files(apple_ci_consumer) == before

    @pytest.mark.parametrize(
        'before,after,message',
        (
            *(
                (before, after, INVALID_VERSIONS)
                for before, after in (
                    ('26.2', 'latest'),
                    ('26.2', '26'),
                    ('26.2', '026.2'),
                    ('current = "26.2"', 'current = true'),
                    ('current = "26.2"', 'current = 26.2'),
                    ('current = "26.2"', 'current = "26.2\\nprivate"'),
                    ('current = "26.2"', '"bad:alias" = "26.2"'),
                )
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
        ),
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
