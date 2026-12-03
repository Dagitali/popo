"""
:mod:`tests.unit.checks.test_u_release_contracts` module.

Test evidence bindings, fingerprint compatibility, and artifact report rules.
"""

import hashlib
import json
from collections.abc import Callable
from pathlib import Path

import pytest

from popo.checks import apple_artifact, release_evidence
from popo.config import ConfigurationError
from popo.config.release_contracts import load_release_config
from tests.support.release_contracts import artifact, evidence, git

# SECTION: TESTS


class TestReleaseContracts:
    """
    Verify release evidence and artifact contracts with isolated fixtures.
    """

    def test_absent_optional_team_and_present_false_debug_flag(
        self,
        release_consumer: Path,
    ) -> None:
        """
        Allow any valid team when unpinned and explicit Boolean false flags.
        """
        config = load_release_config(release_consumer, 'apple-artifact')
        del config.rules['team']
        report = artifact()
        report['signature']['teamIdentifier'] = 'ZYXWVUTSRQ'
        report['entitlements']['get-task-allow'] = False
        apple_artifact.validate_report(report, config.rules)

    @pytest.mark.parametrize(
        'section,key,value',
        (
            ('signature', 'verified', False),
            ('signature', 'verified', 1),
            ('signature', 'adhoc', True),
            ('signature', 'adhoc', 0),
            ('signature', 'teamIdentifier', 'bad'),
            ('signature', 'teamIdentifier', 'ZYXWVUTSRQ'),
            ('info', 'CFBundleIdentifier', 'private-value'),
            ('info', 'CFBundleSupportedPlatforms', ['iPhoneSimulator']),
            ('info', 'CFBundleSupportedPlatforms', ['MacOSX', 'iPhoneOS']),
            ('info', 'LSMinimumSystemVersion', '27.1'),
            ('info', 'StorageMode', 'cloud'),
            ('entitlements', 'app-sandbox', 1),
            ('entitlements', 'app-sandbox', False),
            ('entitlements', 'get-task-allow', True),
            ('entitlements', 'get-task-allow', 'true'),
            ('entitlements', 'get-task-allow', 1),
            ('entitlements', 'cloud-services', []),
        ),
    )
    def test_artifact_report_contracts(
        self,
        release_consumer: Path,
        section: str,
        key: str,
        value: object,
    ) -> None:
        """
        Reject wrong metadata, profiles, teams, and debug entitlement types.
        """
        config = load_release_config(release_consumer, 'apple-artifact')
        report = artifact()
        report[section][key] = value
        with pytest.raises(ValueError):
            apple_artifact.validate_report(report, config.rules)

    @pytest.mark.parametrize('value', (None, [], 1, 'CloudKit', ['Other'], [1]))
    def test_cloud_membership(
        self,
        release_consumer: Path,
        value: object,
    ) -> None:
        """
        Require actual string-array membership rather than substring matches.
        """
        config = load_release_config(release_consumer, 'apple-artifact')
        report = artifact()
        report['variant'] = report['info']['StorageMode'] = 'cloud'
        report['entitlements']['cloud-services'] = value
        with pytest.raises(ValueError):
            apple_artifact.validate_report(report, config.rules, 'cloud')
        report['entitlements']['cloud-services'] = ['CloudKit']
        apple_artifact.validate_report(report, config.rules, 'cloud')

    @pytest.mark.parametrize('status', ('pending', 'failed'))
    def test_drafts_remain_incomplete(
        self,
        release_consumer: Path,
        status: str,
    ) -> None:
        """
        Allow a draft structurally without declaring distribution readiness.
        """
        config = load_release_config(release_consumer, 'release-evidence')
        record = evidence('a' * 64)
        record['status'] = 'draft'
        record['evidence']['build']['status'] = status
        release_evidence.validate_record(record, config.rules)
        with pytest.raises(ValueError, match='incomplete'):
            release_evidence.validate_record(record, config.rules, require_ready=True)

    @pytest.mark.parametrize(
        'options',
        (
            {'version': '1.2.1'},
            {'build': 8},
            {'variant': 'cloud'},
            {'source_digest': 'b' * 64},
        ),
    )
    def test_explicit_identity_binding(
        self,
        release_consumer: Path,
        options: dict,
    ) -> None:
        """
        Compare caller-selected identities without inferring current releases.
        """
        config = load_release_config(release_consumer, 'release-evidence')
        with pytest.raises(ValueError):
            release_evidence.validate_record(
                evidence('a' * 64),
                config.rules,
                **options,
            )

    @pytest.mark.parametrize('domain', ('release-evidence', 'apple-artifact'))
    def test_explicit_input_is_required_without_discovery(
        self,
        release_consumer: Path,
        domain: str,
    ) -> None:
        """
        An opt-in policy without input paths cannot pass an aggregate check.
        """
        policy = release_consumer / 'pyproject.toml'
        policy.write_text(
            policy.read_text()
            .replace('records = ["Evidence/*.json"]\n', '')
            .replace('reports = ["Reports/*.json"]\n', ''),
        )
        config = load_release_config(release_consumer, domain)
        validator = release_evidence if domain == 'release-evidence' else apple_artifact
        assert validator.validate(config)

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
            (root / '.gitignore').write_text('Sources/ignored\n')
            (root / 'Sources/ignored').write_text('ignored')
        elif change == 'outside':
            (root / 'unselected').write_text('not selected')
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
            assert release_evidence.fingerprint(config, require_committed=True)

    @pytest.mark.parametrize(
        'mutation',
        ('missing', 'extra', 'unwaivable', 'waiver-artifact', 'failed', 'pending'),
    )
    def test_gate_completeness(
        self,
        release_consumer: Path,
        mutation: str,
    ) -> None:
        """
        Never promote omitted, failed, pending, or unauthorized waived gates.
        """
        config = load_release_config(release_consumer, 'release-evidence')
        record = evidence('a' * 64)
        if mutation == 'missing':
            del record['evidence']['build']
        elif mutation == 'extra':
            record['evidence']['extra'] = record['evidence']['build'].copy()
        elif mutation == 'unwaivable':
            record['evidence']['build'] = record['evidence']['sync'].copy()
        elif mutation == 'waiver-artifact':
            record['evidence']['sync']['artifact'] = 'artifacts/unverified'
        else:
            record['evidence']['build']['status'] = mutation
        with pytest.raises(ValueError):
            release_evidence.validate_record(record, config.rules)

    def test_git_and_selection_failures_are_redacted(
        self,
        release_consumer: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """
        Keep raw Git diagnostics and absolute paths out of source reports.
        """
        from popo.cli import main

        (release_consumer / '.git').rename(release_consumer / 'git-metadata')
        assert (
            main(['release-source-fingerprint', '--root', str(release_consumer)]) == 1
        )
        output = capsys.readouterr()
        assert str(release_consumer) not in output.out + output.err
        assert 'fatal:' not in output.out + output.err

    @pytest.mark.parametrize(
        'field,value',
        (
            ('status', 'unknown'),
            ('notes', ''),
            ('notes', 7),
            ('build', True),
            ('build', 6),
            ('sourceDigest', 'b' * 64),
            ('artifact', ''),
            ('artifact', 'placeholder/private'),
            ('artifact', None),
            ('recordedAt', '2026-11-30T10:00:00'),
            ('recordedAt', 'private-invalid-date'),
            ('recordedAt', None),
        ),
    )
    def test_invalid_passing_gates(
        self,
        release_consumer: Path,
        field: str,
        value: object,
    ) -> None:
        """
        Require real source/build bindings and timezone-bearing timestamps.
        """
        config = load_release_config(release_consumer, 'release-evidence')
        record = evidence('a' * 64)
        record['evidence']['build'][field] = value
        with pytest.raises(ValueError):
            release_evidence.validate_record(record, config.rules)

    @pytest.mark.parametrize(
        'field,value',
        (
            ('schemaVersion', True),
            ('schemaVersion', 4),
            ('appName', 'private-value'),
            ('version', '01.2.0'),
            ('version', 1),
            ('build', True),
            ('build', 0),
            ('status', 'published'),
            ('minimumOS', {}),
            ('storageMode', 'unknown'),
            ('sourceDigest', 'a' * 63),
            ('sourceDigest', 7),
            ('evidence', []),
        ),
    )
    def test_invalid_record_fields(
        self,
        release_consumer: Path,
        field: str,
        value: object,
    ) -> None:
        """
        Reject malformed identities without depending on consumer app names.
        """
        config = load_release_config(release_consumer, 'release-evidence')
        record = evidence('a' * 64)
        record[field] = value
        with pytest.raises(ValueError):
            release_evidence.validate_record(record, config.rules)

    def test_legacy_records_cannot_claim_current_readiness(
        self,
        release_consumer: Path,
    ) -> None:
        """
        Retain legacy structure acceptance while rejecting current source
        claims.
        """
        config = load_release_config(release_consumer, 'release-evidence')
        for options in ({'require_ready': True}, {'source_digest': 'a' * 64}):
            with pytest.raises(ValueError, match='source binding'):
                release_evidence.validate_record(
                    evidence('a' * 64, schema=1),
                    config.rules,
                    **options,
                )

    @pytest.mark.parametrize(
        'domain,filename',
        (
            ('release-evidence', 'Evidence/candidate.json'),
            ('apple-artifact', 'Reports/export.json'),
        ),
    )
    @pytest.mark.parametrize('contents', ('{', '{"key":1,"key":2}', '"private-value"'))
    def test_malformed_inputs_are_redacted(
        self,
        release_consumer: Path,
        domain: str,
        filename: str,
        contents: str,
    ) -> None:
        """Never expose raw malformed payloads through validation findings."""
        (release_consumer / filename).write_text(contents)
        config = load_release_config(release_consumer, domain)
        validator = release_evidence if domain == 'release-evidence' else apple_artifact
        findings = validator.validate(config)
        assert findings and 'private-value' not in str(findings)

    @pytest.mark.parametrize('value', (None, [], True, 2))
    def test_malformed_report_sections(
        self,
        release_consumer: Path,
        value: object,
    ) -> None:
        """Reject malformed top-level report and section structures."""
        config = load_release_config(release_consumer, 'apple-artifact')
        with pytest.raises(ValueError):
            apple_artifact.validate_report(value, config.rules)
        for field in ('info', 'entitlements', 'signature', 'schemaVersion', 'variant'):
            report = artifact()
            report[field] = value
            with pytest.raises(ValueError):
                apple_artifact.validate_report(report, config.rules)

    @pytest.mark.parametrize('domain', ('release-evidence', 'apple-artifact'))
    def test_missing_unknown_and_standalone_policy(
        self,
        release_consumer: Path,
        domain: str,
    ) -> None:
        """
        Standalone configuration takes precedence without an implicit merge.
        """
        standalone = release_consumer / 'popo.toml'
        for text in ('', f'[{domain}]\nunknown = true\n'):
            standalone.write_text(text)
            with pytest.raises(ConfigurationError):
                load_release_config(release_consumer, domain)

    @pytest.mark.parametrize('domain', ('release-evidence', 'apple-artifact'))
    def test_nonfinite_policy_values(
        self,
        release_consumer: Path,
        domain: str,
    ) -> None:
        """Reject TOML non-finite numbers even inside nested literal rules."""
        policy = release_consumer / 'pyproject.toml'
        if domain == 'apple-artifact':
            policy.write_text(
                policy.read_text().replace(
                    'CFBundleIdentifier = "com.example.app"',
                    'CFBundleIdentifier = "com.example.app", nested = {value = nan}',
                ),
            )
        else:
            policy.write_text(
                policy.read_text()
                + ('\n[tool.popo.release-evidence.extra]\nvalue = nan\n'),
            )
        with pytest.raises(ConfigurationError):
            load_release_config(release_consumer, domain)

    @pytest.mark.parametrize(
        'domain,filename',
        (
            ('release-evidence', 'Evidence/candidate.json'),
            ('apple-artifact', 'Reports/export.json'),
        ),
    )
    def test_nonfinite_reports_fail(
        self,
        release_consumer: Path,
        domain: str,
        filename: str,
    ) -> None:
        """Reject nonstandard JSON constants even in unused metadata fields."""
        source = release_consumer / filename
        record = json.loads(source.read_text())
        record['unused'] = float('nan')
        source.write_text(json.dumps(record))
        config = load_release_config(release_consumer, domain)
        validator = release_evidence if domain == 'release-evidence' else apple_artifact
        assert validator.validate(config)

    @pytest.mark.parametrize('schema', (1, 2, 3))
    @pytest.mark.parametrize('variant', ('local', 'cloud'))
    def test_record_schema_compatibility(
        self,
        release_consumer: Path,
        schema: int,
        variant: str,
    ) -> None:
        """Preserve historical structure checks and modern source bindings."""
        config = load_release_config(release_consumer, 'release-evidence')
        release_evidence.validate_record(
            evidence('a' * 64, schema=schema, variant=variant),
            config.rules,
        )

    @pytest.mark.parametrize(
        'domain,path',
        (
            ('release-evidence', 'Evidence/candidate.json'),
            ('apple-artifact', 'Reports/export.json'),
        ),
    )
    def test_required_discovery_cannot_silently_skip(
        self,
        release_consumer: Path,
        domain: str,
        path: str,
    ) -> None:
        """
        Missing configured reports fail rather than producing an empty pass.
        """
        (release_consumer / path).unlink()
        config = load_release_config(release_consumer, domain)
        validator = release_evidence if domain == 'release-evidence' else apple_artifact
        assert validator.validate(config)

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
        """
        policy = release_consumer / 'pyproject.toml'
        policy.write_text(policy.read_text().replace(old, new))
        with pytest.raises(ConfigurationError):
            load_release_config(release_consumer, domain)

    def test_symlink_sources_are_rejected(
        self,
        release_consumer: Path,
        symlink: Callable[[Path, Path], None],
    ) -> None:
        """Avoid hashing the contents of a linked external source."""
        source = release_consumer / 'Sources/input.txt'
        source.unlink()
        symlink(source, release_consumer / 'pyproject.toml')
        with pytest.raises(ValueError, match='symlink'):
            release_evidence.fingerprint(
                load_release_config(release_consumer, 'release-evidence'),
            )


# !SECTION
