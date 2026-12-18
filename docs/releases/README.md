<!--
README.md
popo/docs/releases

Copyright © 2026 Dagitali LLC.  All rights reserved.

Index and maintenance guidance for release-aligned records.

Maintainer Notes
- Index records newest first; distinguish planned candidates from tagged versions.
- Record evidence, not assumed publication or validation outcomes.
-->

# Release Notes Archive

This archive indexes Popo's release-aligned records, newest first.  These documents preserve change
scope, compatibility, validation, rollback, and follow-up details where applicable.

Use the [changelog] for concise change history, the [release playbook] for preparation, and the
[release policy] for validation and publication safeguards.

- [0.25 Series](#025-series)
- [0.24 Series](#024-series)
- [0.23 Series](#023-series)
- [0.22 Series](#022-series)
- [0.21 Series](#021-series)
- [0.20 Series](#020-series)
- [0.19 Series](#019-series)
- [0.18 Series](#018-series)
- [0.17 Series](#017-series)
- [0.16 Series](#016-series)
- [0.15 Series](#015-series)
- [0.14 Series](#014-series)
- [0.13 Series](#013-series)
- [0.12 Series](#012-series)
- [0.11 Series](#011-series)
- [0.10 Series](#010-series)
- [0.9 Series](#09-series)
- [0.8 Series](#08-series)
- [0.7 Series](#07-series)
- [0.6 Series](#06-series)
- [0.5 Series](#05-series)
- [0.4 Series](#04-series)
- [0.3 Series](#03-series)
- [0.2 Series](#02-series)
- [0.1 Series](#01-series)
- [Initial Scaffold](#initial-scaffold)
- [Reading the Records](#reading-the-records)
  - [Evidence Boundaries](#evidence-boundaries)
  - [Release Operations](#release-operations)
- [Maintaining the Archive](#maintaining-the-archive)

## 0.25 Series

- [v0.25.1] — 2026-12-18: Verified TestPyPI development delivery, coordinated GitFlow production
  publication, shared CI stages, and clean installer coverage; released-form record, with release
  tagging and production publication separate.
- [v0.25.0] — 2026-12-16: Reusable repository-tool checks, opt-in Markdown style, GUI-safe hooks,
  explicit bootstrap/export operations, and runnable dbt/Markdown consumers, with consistent
  Python/Markdown conventions and verified example packaging; released-form record, with tagging and
  publication separate.

## 0.24 Series

- [v0.24.8] — 2026-12-12: Restore repository-local default code ownership and document its
  separation from hosted approval enforcement; released-form record, with tagging and publication
  separate.
- [v0.24.7] — 2026-12-12: Preserve separator spaces in Markdown heading anchors, with regression
  coverage and Code of Conduct formatting updates; released-form record, with tagging and
  publication separate.
- [v0.24.6] — 2026-12-09: Raise the markdown-it-py runtime minimum and lowest-dependency pin to
  4.3.0 for upstream parsing fixes; released-form record, with tagging and publication separate.
- [v0.24.5] — 2026-12-08: Compatible Markdown heading-anchor fixes, internal refactoring, test-suite
  restructuring, and consistent Python documentation; released-form record, with tagging and
  publication separate.
- [v0.24.4] — 2026-12-03: Commitizen and Ruff pre-commit hook updates; retrospective record for the
  existing tag, with historical validation and publication unverified.
- [v0.24.3] — 2026-12-03: Hotfix restoring the missing v0.24.2 release records and providing the
  dated v0.24.3 entry required by delivery validation; released-form record, with tagging and
  publication separate.
- [v0.24.2] — 2026-12-03: Visible-label Markdown heading anchors and explicit CommonMark runtime
  dependency; retrospective record added in v0.24.3 after the original tag failed CD validation.
- [v0.24.1] — 2026-12-01: Compatible simulator-selection fixes for hardware-qualified runtime
  identifiers and unavailable devices referencing removed runtimes; released-form record, with
  tagging and publication separate.
- [v0.24.0] — 2026-12-01: Captured Apple artifact reports, explicit verification claims, narrow
  in-memory policy overrides, and bounded plist/JSON inputs; released-form record, with tagging and
  publication separate.

## 0.23 Series

- [v0.23.0] — 2026-12-01: Read-only release-evidence draft JSON, explicit release inputs, and
  configured gate applicability; released-form record, with tagging and publication separate.

## 0.22 Series

- [v0.22.0] — 2026-12-01: Read-only simulator device/type selection, configurable profiles, numeric
  runtime rules, and bounded inventory inputs; released-form record, with tagging and publication
  separate.

## 0.21 Series

- [v0.21.0] — 2026-11-30: Configurable Apple CI-policy validation and read-only JSON matrix
  resolution; released-form record, with tagging and publication separate.

## 0.20 Series

- [v0.20.0] — 2026-11-30: Configurable release-evidence validation, compatible source fingerprints,
  and Apple artifact-report contracts; released-form record, with tagging and publication separate.

## 0.19 Series

- [v0.19.0] — 2026-11-29: Read-only Apple project and resource contracts, consumer-owned
  configuration, and complete source-distribution test fixtures; released-form record, with tagging
  and publication separate.

## 0.18 Series

- [v0.18.0] — 2026-11-29: Versioned upstream-manifest governance, read-only validation and
  checksum-diff commands, runtime dependency updates, and refreshed contributor hooks; released-form
  record, with tagging and publication separate.

## 0.17 Series

- [v0.17.3] — 2026-11-29: Shared contributor Make orchestration, preserved verification boundaries,
  and self-contained source-distribution tooling and release records.
- [v0.17.2] — 2026-11-07: Alphabetical tool configuration, aligned pytest minimum, and documented
  shared-default boundaries, preserving packaging and consumer policies.
- [v0.17.1] — 2026-11-06: Generic Make hook interface, reusable Python hook configuration, and
  stronger JSON/conflict-marker hygiene, with existing consumer policies preserved.
- [v0.17.0] — 2026-11-05: Apple metadata all-configuration scope, optional expectations, key
  patterns, and discovered-file coverage, with streamlined validation and consolidated suites.

## 0.16 Series

- [v0.16.0] — 2026-11-05: Standalone Apple release identity reports, shared native configuration
  resolution, and stronger policy/CLI/installation suites; tagging/publication remain separate.

## 0.15 Series

- [v0.15.0] — 2026-11-04: Opt-in Apple plist/Xcode metadata contracts, strict OpenStep parsing,
  shared read caches, and consolidated regression suites; tagging/publication remain separate.

## 0.14 Series

- [v0.14.0] — 2026-10-31: LLVM/Xcode coverage summaries, leaner read-only validation, actionlint
  path corrections, and consolidated test suites; tagging/publication remain separate.

## 0.13 Series

- [v0.13.0] — 2026-10-29: Tree-sitter-backed Swift analysis, native Python/Swift abstraction
  alignment, validation fixes, and streamlined tests/docstrings; tagging/publication remain
  separate.

## 0.12 Series

- [v0.12.0] — 2026-10-27: Native test-summary acceptance, Python/Swift architecture boundaries,
  shared analyzers, and validation refinements; tagging/publication remain separate.

## 0.11 Series

- [v0.11.0] — 2026-10-26: Python/Swift source and log checks, Swift toolchain policy, stricter
  diagnostics, and internal simplification; tagging/publication remain separate.

## 0.10 Series

- [v0.10.0] — 2026-10-25: Add explicit committed-source inventories in JSON and source-only SPDX
  2.3; released-form record, tagging, and publication not performed.

## 0.9 Series

- [v0.9.1] — 2026-10-24: Add AWS CDK (in Python), Python, and Swift consumer examples, strengthen
  regression tests, and correct source/test docstrings; local annotated tag present, publication not
  established by this archive.
- [v0.9.0] — 2026-10-24: Add standalone policy, named check profiles, JSON/explanation output, and
  local/CI guardrail parity; local annotated tag present, publication not established by this
  archive.

## 0.8 Series

- [v0.8.2] — 2026-10-23: Repair 0.8.1 release history and index both records.
- [v0.8.1] — 2026-10-23: Refactor policy checks and suites; retrospective record, tagged tree lacks
  dated release records.
- [v0.8.0] — 2026-10-23: Add opt-in required-file and configurable header checks; local annotated
  tag present, publication not established by this archive.

## 0.7 Series

- [v0.7.0] — 2026-10-22: Extend Markdown reference-label and inline-image validation.

## 0.6 Series

- [v0.6.6] — 2026-10-08: Centralize shared engineering documentation.
- [v0.6.5] — 2026-10-08: Adopt the organization pull request template.
- [v0.6.4] — 2026-10-07: Adopt organization issue templates.
- [v0.6.3] — 2026-10-07: Repair missing 0.6.2 release records.
- [v0.6.2] — 2026-10-07: Release-history backfill and status corrections.
- [v0.6.1] — 2026-10-07: Commitizen and mypy hook updates; retrospective record.
- [v0.6.0] — 2026-10-07: Opt-in repository safety checks.

## 0.5 Series

- [v0.5.2] — 2026-10-06: Dependabot routing and release-history maintenance.
- [v0.5.1] — 2026-10-06: md-toc and Ruff hook updates; retrospective record.
- [v0.5.0] — 2026-10-06: Opt-in GitHub settings audit.

## 0.4 Series

- [v0.4.1] — 2026-10-05: Backfill 0.4.0 release history.
- [v0.4.0] — 2026-10-05: Self-repository references and actionlint compatibility;
  retrospective record.

## 0.3 Series

- [v0.3.7] — 2026-10-02: Test-suite refactoring and artifact isolation.
- [v0.3.6] — 2026-10-01: PR release-record validation and 0.3.5 backfill.
- [v0.3.5] — 2026-10-01: Python docstring completion and conventions.
- [v0.3.4] — 2026-10-01: Commitizen and Ruff hook updates.
- [v0.3.3] — 2026-09-30: Unit-test organization and shared imports.
- [v0.3.2] — 2026-09-30: Backfill 0.3.1 release history.
- [v0.3.1] — 2026-09-30: Root documentation alignment; retrospective record.
- [v0.3.0] — 2026-09-30: Automation contracts and configuration domains.

## 0.2 Series

- [v0.2.4] — 2026-09-27: Historical release-record standardization.
- [v0.2.3] — 2026-09-27: Contributor and test documentation alignment.
- [v0.2.2] — 2026-09-26: Source docstrings and checker contracts.
- [v0.2.1] — 2026-09-26: Artifact-build option correction.
- [v0.2.0] — 2026-09-26: Expanded repository validation and contributor tooling.

## 0.1 Series

- [v0.1.5] — 2026-09-24: Root README selection on GitHub.
- [v0.1.4] — 2026-09-24: Backfill 0.1.3 release history.
- [v0.1.3] — 2026-09-24: Commitizen and Ruff hook updates; retrospective record.
- [v0.1.2] — 2026-09-24: Obsolete Dependabot test removal.
- [v0.1.1] — 2026-09-24: Coordinated packaging minimum and fixture.
- [v0.1.0] — 2026-09-24: Initial repository-policy CLI.

## Initial Scaffold

- [v0.0.0] — 2026-09-21: Repository scaffold; no installable CLI.

## Reading the Records

The [changelog] owns concise, version-specific highlights.  This index provides navigation and
release status; versioned records own detailed scope, compatibility, recorded validation,
limitations, and rollback considerations.  Link to the owning document rather than copying its full
guidance.  The initial scaffold has no dated changelog section and records its highlights here.

### Evidence Boundaries

This index and tagged introductions use UTC dates verified from annotated Git tag metadata,
consistent with the [published tags] page.  Changelog dates may reflect original preparation dates.
Preparation dates and results describe the checkout tested at that time.  Pending historical
checklists are not proof that the eventual tagged artifacts passed.  Retrospective corrections
describe maintained history without modifying the original tagged tree.  Neither a document nor a
tag establishes hosted cross-platform validation, artifact integrity, or publication.  Each record
retains its specific completed checks, failures, skipped checks, and evidence gaps.

### Release Operations

The [release policy] owns validation and publication safeguards; the [release playbook] owns
preparation and closeout steps.  The current workflows publish validated `develop` builds to
TestPyPI and integrated annotated releases to GitHub, then production PyPI.  Manual validation and
tagged TestPyPI rehearsals retain explicit inputs; both indexes require matching publishers and
environments.  No enabling repository variable is required; see the [PyPI publication guide].
Documentation changes do not authorize tagging, publication, or hosted settings changes.  Preserve
existing tags and use reviewed follow-up releases for fixes.  Versioned deployment sections describe
only release-specific effects and rollback considerations.

## Maintaining the Archive

1. Create `docs/releases/vMAJOR.MINOR.PATCH.md` for an agreed release candidate using the
   [release notes template].  Mark untagged candidates as planned; do not infer a release number
   from a development build or a fallback version.
2. Reconcile scope with the candidate's changes and changelog.  Use these main sections in order:
   Highlights, Change Scope, Compatibility and Configuration, Support Boundary, Validation,
   Deployment and Rollback, and Known Limitations and Follow-Up.  Include Breaking Changes and
   Deprecations subsections under Compatibility and Configuration.  Retain specialized subsections
   and include all headings in the contents list.  Preserve historical evidence and distinguish an
   absence of recorded changes from a newly verified compatibility claim.
3. Record the candidate tag without embedding a commit SHA, and distinguish completed checks from
   pending checks.  Never transfer current-checkout validation results to a historical tag.
4. Add the record to this index, newest first, using `version — YYYY-MM-DD: summary` with the date
   from verified tag metadata in UTC for tagged releases.  For untagged candidates, use `version —
   planned, prepared YYYY-MM-DD: summary`; if no date is established, use `undated` rather than
   inventing one.  Keep reference definitions sorted by destination.
5. Run `make docs-markdown`.  Before release, complete the separate gates in the [release policy].

The current CD workflow generates GitHub Release notes; it does not automatically consume these
Markdown records.  Keep published notes consistent with the reviewed record when publication is
authorized.

Keep changes after the latest dated changelog entry in `Unreleased` until the next candidate is
prepared.

[changelog]: ../../CHANGELOG.md
[release policy]: ../../CONTRIBUTING.md#release-policy
[PyPI publication guide]: ../PYPI.md
[release playbook]: https://github.com/Dagitali/engineering/blob/main/playbooks/release.md
[release notes template]: https://github.com/Dagitali/engineering/blob/main/templates/releases/python-package.md
[published tags]: https://github.com/Dagitali/popo/tags
[v0.0.0]: v0.0.0.md
[v0.1.0]: v0.1.0.md
[v0.1.1]: v0.1.1.md
[v0.1.2]: v0.1.2.md
[v0.1.3]: v0.1.3.md
[v0.1.4]: v0.1.4.md
[v0.1.5]: v0.1.5.md
[v0.10.0]: v0.10.0.md
[v0.11.0]: v0.11.0.md
[v0.12.0]: v0.12.0.md
[v0.13.0]: v0.13.0.md
[v0.14.0]: v0.14.0.md
[v0.15.0]: v0.15.0.md
[v0.16.0]: v0.16.0.md
[v0.17.0]: v0.17.0.md
[v0.17.1]: v0.17.1.md
[v0.17.2]: v0.17.2.md
[v0.17.3]: v0.17.3.md
[v0.18.0]: v0.18.0.md
[v0.19.0]: v0.19.0.md
[v0.2.0]: v0.2.0.md
[v0.2.1]: v0.2.1.md
[v0.2.2]: v0.2.2.md
[v0.2.3]: v0.2.3.md
[v0.2.4]: v0.2.4.md
[v0.20.0]: v0.20.0.md
[v0.21.0]: v0.21.0.md
[v0.22.0]: v0.22.0.md
[v0.23.0]: v0.23.0.md
[v0.24.0]: v0.24.0.md
[v0.24.1]: v0.24.1.md
[v0.24.2]: v0.24.2.md
[v0.24.3]: v0.24.3.md
[v0.24.4]: v0.24.4.md
[v0.24.5]: v0.24.5.md
[v0.24.6]: v0.24.6.md
[v0.24.7]: v0.24.7.md
[v0.24.8]: v0.24.8.md
[v0.25.0]: v0.25.0.md
[v0.25.1]: v0.25.1.md
[v0.3.0]: v0.3.0.md
[v0.3.1]: v0.3.1.md
[v0.3.2]: v0.3.2.md
[v0.3.3]: v0.3.3.md
[v0.3.4]: v0.3.4.md
[v0.3.5]: v0.3.5.md
[v0.3.6]: v0.3.6.md
[v0.3.7]: v0.3.7.md
[v0.4.0]: v0.4.0.md
[v0.4.1]: v0.4.1.md
[v0.5.0]: v0.5.0.md
[v0.5.1]: v0.5.1.md
[v0.5.2]: v0.5.2.md
[v0.6.0]: v0.6.0.md
[v0.6.1]: v0.6.1.md
[v0.6.2]: v0.6.2.md
[v0.6.3]: v0.6.3.md
[v0.6.4]: v0.6.4.md
[v0.6.5]: v0.6.5.md
[v0.6.6]: v0.6.6.md
[v0.7.0]: v0.7.0.md
[v0.8.0]: v0.8.0.md
[v0.8.1]: v0.8.1.md
[v0.8.2]: v0.8.2.md
[v0.9.0]: v0.9.0.md
[v0.9.1]: v0.9.1.md
