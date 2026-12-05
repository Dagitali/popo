"""
:mod:`tests.unit.checks.test_u_release_contracts` module.

Test release policy, fingerprint framing, and redacted input boundaries.
"""

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pytest

from popo.checks import apple_artifact, release_evidence
from popo.cli import main
from popo.config import ConfigurationError
from popo.config.release_contracts import ReleaseContractConfig, load_release_config
from tests.support.files import snapshot_files
from tests.support.release_contracts import git

# SECTION: NAMED TUPLES


class ReleaseInput(NamedTuple):
    """
    Pair each report boundary with independent diagnostic expectations.

    Attributes
    ----------
    domain, filename : str
        Consumer policy domain and its configured root-relative JSON input.
    validate : collections.abc.Callable
        Public offline validator for the selected domain.
    noun : str
        Record or report terminology in missing-input diagnostics.
    invalid_reason, shape_reason : str
        Redacted reasons for malformed JSON and non-object payloads.
    """

    domain: str
    filename: str
    validate: Callable[[ReleaseContractConfig], list[str]]
    noun: str
    invalid_reason: str
    shape_reason: str


# !SECTION


# SECTION: CONSTANTS


RELEASE_INPUTS = (
    pytest.param(
        ReleaseInput(
            'release-evidence',
            'Evidence/candidate.json',
            release_evidence.validate,
            'record',
            'invalid or unreadable evidence/source input',
            'record must be an object',
        ),
        id='release-evidence',
    ),
    pytest.param(
        ReleaseInput(
            'apple-artifact',
            'Reports/export.json',
            apple_artifact.validate,
            'report',
            'invalid or unreadable artifact report',
            'artifact report must be an object',
        ),
        id='apple-artifact',
    ),
)


# !SECTION


# SECTION: TESTS


class TestReleaseConfiguration:
    """Verify strict embedded and standalone release policies."""

    @pytest.mark.parametrize('domain', ('release-evidence', 'apple-artifact'))
    @pytest.mark.parametrize('text', ['', '[{domain}]\nunknown = true\n'])
    def test_missing_unknown_and_standalone_policy(
        self,
        release_consumer: Path,
        domain: str,
        text: str,
    ) -> None:
        """
        Standalone configuration takes precedence without an implicit merge.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        domain : str
            Consumer-owned release-evidence or apple-artifact policy domain.
        text : str
            Consumer policy text selecting the missing, malformed, or
            standalone configuration case.
        """
        standalone = release_consumer / 'popo.toml'
        standalone.write_text(text.format(domain=domain), encoding='utf-8')
        before = snapshot_files(release_consumer)
        with pytest.raises(ConfigurationError):
            load_release_config(release_consumer, domain)
        assert snapshot_files(release_consumer) == before

    @pytest.mark.parametrize('domain', ('release-evidence', 'apple-artifact'))
    def test_nonfinite_policy_values(
        self,
        release_consumer: Path,
        domain: str,
    ) -> None:
        """
        Reject TOML non-finite numbers even inside nested literal rules.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        domain : str
            Consumer-owned release-evidence or apple-artifact policy domain.
        """
        policy = release_consumer / 'pyproject.toml'
        contents = policy.read_text(encoding='utf-8')
        if domain == 'apple-artifact':
            marker = 'CFBundleIdentifier = "com.example.app"'
            assert marker in contents
            contents = contents.replace(marker, marker + ', nested = {value = nan}')
        else:
            contents += '\n[tool.popo.release-evidence.extra]\nvalue = nan\n'
        policy.write_text(contents, encoding='utf-8')
        before = snapshot_files(release_consumer)
        with pytest.raises(ConfigurationError):
            load_release_config(release_consumer, domain)
        assert snapshot_files(release_consumer) == before

    @pytest.mark.parametrize(
        'domain,old,new',
        (
            (
                'release-evidence',
                'legacy-variant = "cloud"',
                'legacy-variant = "missing"',
            ),
            ('release-evidence', '["sync"]', '["unknown"]'),
            ('release-evidence', 'sources = ["Sources"]', 'sources = ["../outside"]'),
            (
                'release-evidence',
                'artifact-reject = ["placeholder", "TODO"]',
                'artifact-reject = ["["]',
            ),
            ('apple-artifact', 'team = "ABCDEFGHIJ"', 'team = "invalid"'),
            ('apple-artifact', 'reports = ["Reports/*.json"]', 'reports = []'),
            ('apple-artifact', 'variant = "cloud"', 'variant = "local"'),
        ),
    )
    def test_strict_configuration(
        self,
        release_consumer: Path,
        domain: str,
        old: str,
        new: str,
    ) -> None:
        """
        Reject unsafe paths, invalid variant references, and duplicate
        profiles.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        domain : str
            Consumer-owned release-evidence or apple-artifact policy domain.
        old : str
            Original consumer policy text selected for mutation.
        new : str
            Replacement policy text exercising strict configuration validation.
        """
        policy = release_consumer / 'pyproject.toml'
        contents = policy.read_text(encoding='utf-8')
        assert old in contents
        policy.write_text(contents.replace(old, new), encoding='utf-8')
        before = snapshot_files(release_consumer)
        with pytest.raises(ConfigurationError):
            load_release_config(release_consumer, domain)
        assert snapshot_files(release_consumer) == before


class TestReleaseFingerprint:
    """Verify worktree framing, selection, and redacted Git failures."""

    @pytest.mark.parametrize(
        'change',
        (
            'unchanged',
            'untracked',
            'modified',
            'deleted',
            'staged',
            'ignored',
            'outside',
        ),
    )
    def test_fingerprint_v1_bytes(
        self,
        release_consumer: Path,
        change: str,
    ) -> None:
        """
        Match the original framing for tracked/untracked bytes and deletions.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        change : str
            Named source-tree change whose fingerprint behavior is checked.
        """
        root = release_consumer
        source = root / 'Sources/input.txt'
        if change == 'untracked':
            (root / 'Sources/new name.txt').write_bytes(b'new\x00bytes')
        elif change in ('modified', 'staged'):
            source.write_bytes(b'changed\n')
            if change == 'staged':
                git(root, 'add', 'Sources')
        elif change == 'deleted':
            source.unlink()
        elif change == 'ignored':
            (root / '.gitignore').write_text('Sources/ignored\n', encoding='utf-8')
            (root / 'Sources/ignored').write_text('ignored', encoding='utf-8')
        elif change == 'outside':
            (root / 'unselected').write_text('not selected', encoding='utf-8')
        names = (
            git(
                root,
                'ls-files',
                '--cached',
                '--others',
                '--exclude-standard',
                '-z',
                '--',
                'Sources',
            )
            .decode()
            .split('\0')
        )
        digest = hashlib.sha256()
        for name in sorted(set(filter(None, names))):
            path = root / name
            data = path.read_bytes() if path.is_file() else b'<deleted>'
            digest.update(name.encode() + b'\0' + len(data).to_bytes(8, 'big') + data)
        config = load_release_config(root, 'release-evidence')
        assert release_evidence.fingerprint(config) == digest.hexdigest()
        if change in ('untracked', 'modified', 'deleted', 'staged'):
            with pytest.raises(ValueError, match='uncommitted'):
                release_evidence.fingerprint(config, require_committed=True)
        else:
            assert (
                release_evidence.fingerprint(config, require_committed=True)
                == digest.hexdigest()
            )

    def test_git_and_selection_failures_are_redacted(
        self,
        release_consumer: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Keep raw Git diagnostics and absolute paths out of source reports.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        capsys : pytest.CaptureFixture[str]
            Capture public standard output and error without changing command
            behavior.
        """
        (release_consumer / '.git').rename(release_consumer / 'git-metadata')
        assert (
            main(['release-source-fingerprint', '--root', str(release_consumer)]) == 1
        )
        output = capsys.readouterr()
        assert output.out == ''
        assert output.err == (
            'error: release-source-fingerprint: invalid configuration or sources\n'
        )

    def test_symlink_sources_are_rejected(
        self,
        release_consumer: Path,
        symlink: Callable[[Path, Path], None],
    ) -> None:
        """
        Avoid hashing the contents of a linked external source.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        symlink : collections.abc.Callable[[Path, Path], None]
            Platform-aware creator for caller-owned fixture paths; unsupported
            link operations skip.
        """
        source = release_consumer / 'Sources/input.txt'
        source.unlink()
        symlink(source, release_consumer / 'pyproject.toml')
        with pytest.raises(ValueError, match='symlink'):
            release_evidence.fingerprint(
                load_release_config(release_consumer, 'release-evidence'),
            )


@pytest.mark.parametrize('release_input', RELEASE_INPUTS)
class TestReleaseInputs:
    """Verify required explicit inputs and redacted report diagnostics."""

    def test_explicit_input_is_required_without_discovery(
        self,
        release_consumer: Path,
        release_input: ReleaseInput,
    ) -> None:
        """
        An opt-in policy without input paths cannot pass an aggregate check.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        release_input : ReleaseInput
            Named policy domain, input filename, validator, and independent
            diagnostic expectations.
        """
        policy = release_consumer / 'pyproject.toml'
        contents = policy.read_text(encoding='utf-8')
        for setting in (
            'records = ["Evidence/*.json"]\n',
            'reports = ["Reports/*.json"]\n',
        ):
            assert setting in contents
            contents = contents.replace(setting, '')
        policy.write_text(contents, encoding='utf-8')
        config = load_release_config(release_consumer, release_input.domain)
        before = snapshot_files(release_consumer)
        noun = release_input.noun
        assert release_input.validate(config) == [
            f'{release_input.domain}: explicit {noun} '
            f'or configured {noun}s are required',
        ]
        assert snapshot_files(release_consumer) == before

    @pytest.mark.parametrize('contents', ('{', '{"key":1,"key":2}', '"private-value"'))
    def test_malformed_inputs_are_redacted(
        self,
        release_consumer: Path,
        release_input: ReleaseInput,
        contents: str,
    ) -> None:
        """
        Never expose raw malformed payloads through validation findings.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        release_input : ReleaseInput
            Named policy domain, input filename, validator, and independent
            diagnostic expectations.
        contents : str
            Raw replacement input used to exercise parsing, size, or decoding
            boundaries.
        """
        (release_consumer / release_input.filename).write_text(
            contents,
            encoding='utf-8',
        )
        config = load_release_config(release_consumer, release_input.domain)
        before = snapshot_files(release_consumer)
        reason = {
            '{': release_input.invalid_reason,
            '{"key":1,"key":2}': 'duplicate JSON key',
            '"private-value"': release_input.shape_reason,
        }[contents]
        assert release_input.validate(config) == [f'{release_input.domain}: {reason}']
        assert snapshot_files(release_consumer) == before

    def test_nonfinite_reports_fail(
        self,
        release_consumer: Path,
        release_input: ReleaseInput,
    ) -> None:
        """
        Reject nonstandard JSON constants even in unused metadata fields.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        release_input : ReleaseInput
            Named policy domain, input filename, validator, and independent
            diagnostic expectations.
        """
        source = release_consumer / release_input.filename
        record = json.loads(source.read_text(encoding='utf-8'))
        record['unused'] = float('nan')
        source.write_text(json.dumps(record), encoding='utf-8')
        config = load_release_config(release_consumer, release_input.domain)
        before = snapshot_files(release_consumer)
        assert release_input.validate(config) == [
            f'{release_input.domain}: {release_input.invalid_reason}',
        ]
        assert snapshot_files(release_consumer) == before

    def test_required_discovery_cannot_silently_skip(
        self,
        release_consumer: Path,
        release_input: ReleaseInput,
    ) -> None:
        """
        Missing configured reports fail rather than producing an empty pass.

        Parameters
        ----------
        release_consumer : pathlib.Path
            Committed synthetic source tree with explicit evidence policy and
            independent JSON reports.
        release_input : ReleaseInput
            Named policy domain, input filename, validator, and independent
            diagnostic expectations.
        """
        (release_consumer / release_input.filename).unlink()
        config = load_release_config(release_consumer, release_input.domain)
        before = snapshot_files(release_consumer)
        assert release_input.validate(config) == [
            f'{release_input.domain}: configured pattern matched no inputs',
        ]
        assert snapshot_files(release_consumer) == before


# !SECTION
