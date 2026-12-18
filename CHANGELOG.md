<!--
CHANGELOG.md
popo

Copyright © 2026 Dagitali LLC.  All rights reserved.

Public history of user-visible changes and compatibility corrections.

Maintainer Notes
- Preserve released entries and group pending changes under Unreleased.
- Keep local links and documented behavior consistent with repository sources.
- Keep version headings unlinked; the release archive owns per-version links.
-->

# Changelog

This file records concise, user-visible changes.  The [release notes archive] indexes detailed
scope, compatibility, validation evidence, and release status; shared guidance lives in its
[reading guide].

The format is based on [Keep a Changelog], and this project follows [Semantic Versioning].

- [Unreleased](#unreleased)
- [\[0.25.1\] - 2026-12-18](#0251---2026-12-18)
- [\[0.25.0\] - 2026-12-16](#0250---2026-12-16)
- [\[0.24.8\] - 2026-12-12](#0248---2026-12-12)
- [\[0.24.7\] - 2026-12-12](#0247---2026-12-12)
- [\[0.24.6\] - 2026-12-09](#0246---2026-12-09)
- [\[0.24.5\] - 2026-12-08](#0245---2026-12-08)
- [\[0.24.4\] - 2026-12-03](#0244---2026-12-03)
- [\[0.24.3\] - 2026-12-03](#0243---2026-12-03)
  - [Fixed](#fixed)
- [\[0.24.2\] - 2026-12-03](#0242---2026-12-03)
  - [Fixed](#fixed-1)
- [\[0.24.1\] - 2026-12-01](#0241---2026-12-01)
  - [Fixed](#fixed-2)
- [\[0.24.0\] - 2026-12-01](#0240---2026-12-01)
  - [Added](#added)
- [\[0.23.0\] - 2026-12-01](#0230---2026-12-01)
  - [Added](#added-1)
- [\[0.22.0\] - 2026-12-01](#0220---2026-12-01)
  - [Added](#added-2)
- [\[0.21.0\] - 2026-11-30](#0210---2026-11-30)
  - [Added](#added-3)
- [\[0.20.0\] - 2026-11-30](#0200---2026-11-30)
  - [Added](#added-4)
  - [Changed](#changed)
- [\[0.19.0\] - 2026-11-29](#0190---2026-11-29)
  - [Added](#added-5)
  - [Changed](#changed-1)
- [\[0.18.0\] - 2026-11-29](#0180---2026-11-29)
  - [Added](#added-6)
  - [Changed](#changed-2)
- [\[0.17.3\] - 2026-11-29](#0173---2026-11-29)
  - [Changed](#changed-3)
  - [Fixed](#fixed-3)
- [\[0.17.2\] - 2026-11-07](#0172---2026-11-07)
  - [Changed](#changed-4)
- [\[0.17.1\] - 2026-11-06](#0171---2026-11-06)
  - [Changed](#changed-5)
  - [Fixed](#fixed-4)
- [\[0.17.0\] - 2026-11-05](#0170---2026-11-05)
  - [Added](#added-7)
  - [Changed](#changed-6)
- [\[0.16.0\] - 2026-11-05](#0160---2026-11-05)
  - [Added](#added-8)
  - [Changed](#changed-7)
- [\[0.15.0\] - 2026-11-04](#0150---2026-11-04)
  - [Added](#added-9)
  - [Changed](#changed-8)
  - [Fixed](#fixed-5)
- [\[0.14.0\] - 2026-10-31](#0140---2026-10-31)
  - [Added](#added-10)
  - [Changed](#changed-9)
  - [Fixed](#fixed-6)
- [\[0.13.0\] - 2026-10-29](#0130---2026-10-29)
  - [Added](#added-11)
  - [Changed](#changed-10)
  - [Fixed](#fixed-7)
- [\[0.12.0\] - 2026-10-27](#0120---2026-10-27)
  - [Added](#added-12)
  - [Changed](#changed-11)
  - [Fixed](#fixed-8)
- [\[0.11.0\] - 2026-10-26](#0110---2026-10-26)
  - [Added](#added-13)
  - [Changed](#changed-12)
  - [Fixed](#fixed-9)
- [\[0.10.0\] - 2026-10-25](#0100---2026-10-25)
  - [Added](#added-14)
- [\[0.9.1\] - 2026-10-24](#091---2026-10-24)
  - [Added](#added-15)
  - [Changed](#changed-13)
  - [Fixed](#fixed-10)
- [\[0.9.0\] - 2026-10-24](#090---2026-10-24)
  - [Added](#added-16)
  - [Changed](#changed-14)
  - [Fixed](#fixed-11)
- [\[0.8.2\] - 2026-10-23](#082---2026-10-23)
  - [Fixed](#fixed-12)
- [\[0.8.1\] - 2026-10-23](#081---2026-10-23)
  - [Changed](#changed-15)
  - [Fixed](#fixed-13)
- [\[0.8.0\] - 2026-10-23](#080---2026-10-23)
  - [Added](#added-17)
  - [Changed](#changed-16)
- [\[0.7.0\] - 2026-10-22](#070---2026-10-22)
  - [Added](#added-18)
  - [Changed](#changed-17)
- [\[0.6.6\] - 2026-10-08](#066---2026-10-08)
  - [Changed](#changed-18)
- [\[0.6.5\] - 2026-10-08](#065---2026-10-08)
  - [Removed](#removed)
- [\[0.6.4\] - 2026-10-07](#064---2026-10-07)
  - [Removed](#removed-1)
- [\[0.6.3\] - 2026-10-07](#063---2026-10-07)
  - [Fixed](#fixed-14)
- [\[0.6.2\] - 2026-10-07](#062---2026-10-07)
  - [Fixed](#fixed-15)
- [\[0.6.1\] - 2026-10-07](#061---2026-10-07)
  - [Changed](#changed-19)
- [\[0.6.0\] - 2026-10-07](#060---2026-10-07)
  - [Added](#added-19)
- [\[0.5.2\] - 2026-10-06](#052---2026-10-06)
  - [Changed](#changed-20)
  - [Fixed](#fixed-16)
- [\[0.5.1\] - 2026-10-06](#051---2026-10-06)
  - [Changed](#changed-21)
- [\[0.5.0\] - 2026-10-06](#050---2026-10-06)
  - [Added](#added-20)
- [\[0.4.1\] - 2026-10-04](#041---2026-10-04)
  - [Fixed](#fixed-17)
- [\[0.4.0\] - 2026-10-04](#040---2026-10-04)
  - [Added](#added-21)
- [\[0.3.7\] - 2026-10-01](#037---2026-10-01)
  - [Changed](#changed-22)
- [\[0.3.6\] - 2026-10-01](#036---2026-10-01)
  - [Added](#added-22)
- [\[0.3.5\] - 2026-10-01](#035---2026-10-01)
  - [Changed](#changed-23)
- [\[0.3.4\] - 2026-10-01](#034---2026-10-01)
  - [Changed](#changed-24)
- [\[0.3.3\] - 2026-09-30](#033---2026-09-30)
  - [Changed](#changed-25)
- [\[0.3.2\] - 2026-09-30](#032---2026-09-30)
  - [Fixed](#fixed-18)
- [\[0.3.1\] - 2026-09-30](#031---2026-09-30)
  - [Changed](#changed-26)
- [\[0.3.0\] - 2026-09-30](#030---2026-09-30)
  - [Added](#added-23)
  - [Changed](#changed-27)
  - [Fixed](#fixed-19)
- [\[0.2.4\] - 2026-09-27](#024---2026-09-27)
  - [Changed](#changed-28)
- [\[0.2.3\] - 2026-09-27](#023---2026-09-27)
  - [Changed](#changed-29)
- [\[0.2.2\] - 2026-09-26](#022---2026-09-26)
  - [Changed](#changed-30)
- [\[0.2.1\] - 2026-09-26](#021---2026-09-26)
  - [Fixed](#fixed-20)
- [\[0.2.0\] - 2026-09-26](#020---2026-09-26)
  - [Added](#added-24)
  - [Changed](#changed-31)
  - [Fixed](#fixed-21)
- [\[0.1.5\] - 2026-09-24](#015---2026-09-24)
  - [Added](#added-25)
  - [Removed](#removed-2)
- [\[0.1.4\] - 2026-09-24](#014---2026-09-24)
  - [Added](#added-26)
  - [Fixed](#fixed-22)
- [\[0.1.3\] - 2026-09-24](#013---2026-09-24)
  - [Changed](#changed-32)
- [\[0.1.2\] - 2026-09-24](#012---2026-09-24)
  - [Changed](#changed-33)
  - [Removed](#removed-3)
  - [Fixed](#fixed-23)
- [\[0.1.1\] - 2026-09-24](#011---2026-09-24)
  - [Added](#added-27)
  - [Changed](#changed-34)
- [\[0.1.0\] - 2026-09-24](#010---2026-09-24)
  - [Added](#added-28)
  - [Changed](#changed-35)
  - [Fixed](#fixed-24)

## Unreleased

## [0.25.1] - 2026-12-18

- Report development publication provenance and verification outcomes in the workflow summary,
  linking the source commit and exact TestPyPI package version.
- Verify uploaded development wheels from TestPyPI in a separate read-only installation job,
  checking exact versions, artifact hashes, dependencies, and CLI entry points.  Clarify the first
  development trial without creating release tags or triggering production delivery.
- Publish annotated releases integrated into `main` to GitHub and then PyPI, coordinating separate
  GitFlow branch/tag pushes, pinning selected tag objects, and avoiding duplicate automatic
  releases.  Retain manual validation and TestPyPI rehearsals without repository-variable gates.
- Publish validated `develop` pushes to TestPyPI with unique Git-derived development versions,
  checksum-verified artifacts, and retry-safe artifact selection.  Keep release and production
  publication separate from development delivery.
- Align CI stages with the shared Python delivery approach: run source checks on GitFlow pushes,
  keep broader distribution and dependency validation on integration PRs, generate SBOMs on both
  integration branches, and reuse pinned Python bootstrap/lifecycle actions.  Preserve manual
  publication inputs, tag verification, checksums, and wheel/sdist installation coverage.
- Add explicit, environment-gated TestPyPI/PyPI Trusted Publishing of validated distributions,
  installer smoke checks for pip, pipx, and uv, and package-index setup and recovery guidance.  Keep
  Git-derived versions and immutable published files.

## [0.25.0] - 2026-12-16

- Add independently copyable dbt and Markdown consumers with explicit profiles, pinned tool inputs,
  shared Make/hook/CI entry points, synthetic dbt fixtures, and installed-artifact drift checks.
  Preserve Git-tracked Markdown coverage and package the examples in source distributions.
- Standardize Markdown prose with Oxford commas and two spaces between adjacent sentences while
  preserving code, links, and reference definitions.
- Align reviewed dbt fixture hashes with canonical YAML document markers, preserving the acquisition
  metadata and installed package semantics.
- Exclude local environments and native build caches from source distributions, and verify the
  packaged example inputs, hidden wiring, and generated-file exclusions in artifact contracts.
- Add opt-in CommonMark Title Case, brand exceptions, reference ordering, and footer policy to
  `check-docs`, preserving existing default behavior and its success-message contract.
- Add explicit `check-file-manifest`, `check-uv-sources`, and `check-dbt-package` commands for
  reviewed byte contracts, approved locked sources, and installed shared SQL integrity.
- Add explicit GUI-safe hook installation, registry inventory export, and disposable
  default/alternate bootstrap verification through `python -m popo.repository_tools`.
- Keep ordinary checks read-only and retain consumer-owned identities, paths, and immutable pins.
  Reject malformed native-check inputs through structured configuration diagnostics.
- Preserve reference footers in bootstrap commit probes and verify immutable inputs after hook
  commits as well as after installation and validation.
- Standardize internal relative imports, multiline signatures, logical ordering, module overviews,
  and typed NumPy docstrings; align test-module summaries with the suite conventions.
- Document consumer migration and pre-install source-validation boundaries without inventing release
  pins or changing dependency declarations, Python support, or publication controls.

## [0.24.8] - 2026-12-12

- Restore repository-local CODEOWNERS with one default owner for all paths; keep required code-owner
  approval enforcement separate from ownership routing.

## [0.24.7] - 2026-12-12

- Preserve each surviving heading space in Markdown anchor IDs, including spaces around removed
  punctuation.  Accept GitHub-compatible repeated-hyphen fragments while continuing to reject
  missing IDs and allocate duplicate-heading suffixes.
- Add regression coverage for literal repeated spaces, punctuation removal, linked/code headings,
  duplicate-anchor collisions, missing fragments, and preservation of inspected files.
- Refresh Code of Conduct header guidance and formatting without changing participation standards,
  reporting instructions, or moderation policy.

## [0.24.6] - 2026-12-09

- Raise the `markdown-it-py` runtime minimum from 4.0.0 to 4.3.0, keeping the `<5` upper bound, and
  align package metadata with the lowest-dependency pin updated by PR #17.  The dependency release
  includes fixes for pathological Markdown parsing performance and CommonMark correctness; requiring
  it makes those upstream fixes part of Popo's supported dependency baseline.
- Preserve existing Popo commands, configuration, and Python support.  Dependency resolution now
  excludes `markdown-it-py` 4.0.x through 4.2.x; environments constraining those versions must
  update.

## [0.24.5] - 2026-12-08

- Normalize unit-test filenames to single underscores, including focused suite aspect separators,
  and update module references and source-ownership checks.
- Mirror every Python source module under `tests/unit/`, retain source names in split suites, keep
  `checks/`, `config/`, and `schemas/` directly under the unit root, separate repository behavior
  tests, and enforce source-to-unit ownership during validation.
- Classify static repository structure, hook, and workflow policy as meta-tests, preserve their
  default execution, and add `make test-repository` without enabling artifact builds by default.
- Fix heading anchors for angle-wrapped Markdown link and image destinations, including titled
  links, by parsing inline labels before stripping HTML-like text.
- Encapsulate Python callable signature analysis in an immutable class, separating annotation,
  receiver, and parameter-layout rules from declaration/body collection.
- Separate argument construction into a command-family parser builder, preserving CLI help,
  defaults, command order, handlers, and the `popo.cli.create_parser` entry point.
- Reuse one CommonMark parser per inspected Markdown document while preserving document-local
  references, visible heading labels, and duplicate anchors.
- Simplify output-command dispatch through a shared handler lookup without changing command-specific
  error handling or reports.
- Organize the remaining standalone unit tests into fixture-driven class suites without changing
  their scenarios or parameterization.
- Consolidate repeated fixture setup and test expectations, preserve deterministic offline test
  boundaries, and expand regression coverage across unit, integration, repository, and installed
  package suites.
- Restore valid single-line TOML inline tables in shared Apple contract fixtures.
- Normalize Python test module docstrings and integrate descriptive file-header guidance into their
  Notes sections while retaining tooling directives and documentation details.
- Restore the missing historical v0.24.4 changelog entry and release record without changing its
  tag.

## [0.24.4] - 2026-12-03

- Update the Commitizen pre-commit hook from v4.19.3 to v4.20.1 and the Ruff pre-commit hook from
  v0.17.4 to v0.17.6.  Runtime package behavior and dependencies are unchanged.
- This retrospective entry records the existing v0.24.4 tag; it does not repair or establish that
  historical tag's delivery validation or publication.

## [0.24.3] - 2026-12-03

### Fixed

- Restore the missing dated v0.24.2 changelog section and release record, and add the v0.24.3 hotfix
  record so release validation can find the required versioned documentation.  Preserve the original
  v0.24.2 tag and its historical CD failure; the correction applies to subsequent releases.

## [0.24.2] - 2026-12-03

### Fixed

- Derive Markdown heading anchors from visible inline/reference link and image labels instead of
  destinations; preserve duplicate-anchor numbering and missing-anchor rejection.  Declare
  `markdown-it-py>=4.0.0,<5` as a runtime dependency with matching minimum constraints.

## [0.24.1] - 2026-12-01

### Fixed

- Accept hardware-qualified CoreSimulator runtime identifiers in offline device/type selection;
  preserve their full identities, numeric OS matching, metadata consistency, and strict rejection of
  malformed input.  Allow valid, explicitly unavailable devices to reference removed runtimes
  without metadata, while rejecting available devices with missing metadata.

## [0.24.0] - 2026-12-01

### Added

- Add read-only `apple-artifact-report` normalization of captured plist/signature observations with
  explicit verification claims and narrow in-memory identity overrides; retain strict inputs,
  redacted failures, caller-owned native verification, and installed-package regression coverage.

## [0.23.0] - 2026-12-01

### Added

- Add read-only `release-evidence-draft` JSON reporting from explicit release inputs and configured
  identity, gates, and variant applicability; retain pending status, redacted failures, and
  caller-owned file creation without native tools or source-state claims.

## [0.22.0] - 2026-12-01

### Added

- Add read-only `apple-simulator-select` for captured device and supported-type inventories,
  configurable literal profiles, numeric runtime ranges/order, bounded inputs, filtered metadata,
  explicit empty lookups, and redacted diagnostics.  Keep native preparation and booting outside
  Popo; cover source and installed commands and document staged adoption.

## [0.21.0] - 2026-11-30

### Added

- Add configurable `check-apple-ci-policy` declaration validation and read-only `apple-ci-matrix`
  JSON resolution, with explicit profiles, runtime aliases, and ordinary/expanded coverage rules.
  Keep native execution and GitHub output writes outside Popo; add installed-artifact regressions
  and a reusable adoption guide.

## [0.20.0] - 2026-11-30

### Added

- Add opt-in `check-release-evidence` for configurable release identities, acceptance gates,
  historical schemas, source bindings, and variant-specific gate applicability.  Integrate with
  explicit check lists, profiles, standard text/JSON reports, and existing exit-code conventions.
- Add `release-source-fingerprint` with compatible git-worktree-v1 framing for selected tracked,
  untracked, staged/unstaged, and deleted inputs; optionally require committed selected sources.
- Add `check-apple-artifact` for explicit metadata, entitlement, platform/variant, and
  signing-report contracts.  Preserve typed values, reject debug/ad-hoc claims, and keep native
  signature verification separate from report inspection.
- Add strict configuration, bounded inputs, redacted diagnostics, adoption guidance, and unit,
  integration, and installed-package tests.  Package the new runtime modules, guide, and fixtures.

### Changed

- Use platform-aware symlink fixtures and rename disposable Git metadata in new failure tests,
  avoiding unsupported symlink creation and read-only object deletion on restricted hosts.
- Keep package documentation independent of individual consumers and their adoption status.

## [0.19.0] - 2026-11-29

### Added

- Add opt-in `check-apple-project` and `check-apple-resources` commands with consumer-owned Xcode
  project, source artwork, and packaged metadata/privacy contracts.  Support configured aggregate
  checks, named profiles, and standard text/JSON reports and exit codes.
- Validate native target membership, conditional build settings, scheme references and test
  arguments, test-plan references, and explicitly selected Swift test declarations.
- Validate configured icon slots, bounded opaque RGB PNG inputs, layered SVG assets, and explicitly
  supplied app bundles' identity, minimum OS, storage variant, and privacy-manifest agreement.
- Document adoption, supported formats, trust boundaries, and release-gated consumer migration;
  exercise generic contracts through unit, integration, and installed-command tests.

### Changed

- Include all Python tests and fixtures in source distributions, including newly added files in a
  preparation checkout.  Reuse existing OpenStep and Swift parsers without new runtime dependencies.

## [0.18.0] - 2026-11-29

### Added

- Add read-only `upstream validate`, `status`, `check`, and checksum `diff` commands, plus
  `check-upstream-manifests` for configured aggregate checks, profiles, and text/JSON reporting.
- Add a bundled Engineering v2 JSON Schema, immutable-reference contracts, SHA-256 checks, reviewed
  local customizations, copied-file coverage, and optional local Git-object verification.
- Package the schema and its provenance, exercise installed wheel/sdist commands, and document
  adoption, migration, trust boundaries, and synchronization as a separate operation.

### Changed

- Migrate contributor Make provenance to manifest v2, retaining explicitly unreleased source
  identities.  Existing consumers without upstream policy keep their previous check selection.
- Add jsonschema and its development typing stubs; align the four updated runtime minimums with the
  lowest-dependency constraints: jsonschema 4.26.0, packaging 26.4, PyYAML 6.0.4, and tree-sitter
  0.27.0.  Accept tree-sitter versions below 0.28; tree-sitter-swift remains >=0.7.4,<0.8.
- Update pre-commit hooks to Commitizen 4.19.3, Ruff 0.17.4, and mypy 2.4.1.

## [0.17.3] - 2026-11-29

### Changed

- Consolidate contributor Make workflows into locally vendored common, Python, and policy modules,
  with canonical-source checksums, configurable self-check and commit-check selection, and explicit
  empty-selection failures; preserve ordinary quality gates and separate artifact tests.

### Fixed

- Include required Make modules, provenance metadata, and release records in source distributions,
  including newly prepared release notes that have not yet been committed.

## [0.17.2] - 2026-11-07

### Changed

- Alphabetize Python tool tables and distinguish reusable pytest/Ruff defaults from package and
  consumer policy; align pytest's minimum with 9.1 within the existing >=9.1.1 development
  constraint, preserving packaging, discovery, coverage, typing, and lint rules.
- Document shared-configuration boundaries while retaining project-specific metadata, source
  layouts, warning policy, and native application checks.

## [0.17.1] - 2026-11-06

### Changed

- Generalize repository hooks behind `make check-pre-commit`, retaining self-check behavior and the
  former hook alias; separate shared Python hooks from repository gates, support nested test trees
  with helper exclusions, and share Ruff dependency constraints through a YAML anchor.
- Move autopep8 line-length policy into `pyproject.toml`, preserving Ruff-compatible formatting;
  document shared-hook packaging boundaries while retaining repository-specific security, branch,
  tool-version, and native-check policy.

### Fixed

- Validate committed JSON syntax and duplicate keys and detect conflict markers outside active
  merges through shared pre-commit hygiene hooks, without rewriting inputs.

## [0.17.0] - 2026-11-05

### Added
- Extend opt-in Apple metadata checks with all-configuration scope, typed optional expectations,
  required-anywhere keys, forbidden key patterns, and explicit discovered-file rule coverage; keep
  directory discovery confined, nonrecursive, read-only, and failure-redacted.

### Changed

- Reuse compiled key patterns in policy contradiction checks and metadata validation, combine
  positive-key sets directly, and stream expected values without tuple copies, preserving validation
  order, substring matching, and diagnostics.
- Consolidate metadata configuration and CLI suites into their existing modules with focused
  classes, preserving cases and docstrings; assert ordered JSON diagnostics and command/pass fields
  and guard aggregate-check process creation through Popen.

## [0.16.0] - 2026-11-05

### Added

- Add standalone `apple-release-identity` text/JSON reporting with exact native target/configuration
  selection, agreed numeric version/build normalization, explicit tag matching, and value-redacted
  failures; share confined literal paths and Xcode reference resolution with Apple metadata checks.

### Changed

- Track release version/build pairs together and avoid temporary intersection sets and redundant
  target validation, preserving literal agreement, diagnostic order, normalization, and existing
  metadata selection behavior.
- Consolidate release policy, identity, CLI, and installed-command tests with named mutations, exact
  diagnostics, explicit UTF-8 fixtures, independent text/JSON failures, and unchanged-file
  assertions; retain both entry points and wheel/sdist installation coverage.

## [0.15.0] - 2026-11-04

### Added

- Add opt-in `check-apple-metadata` for typed XML/binary plist expectations and explicit Xcode
  target/project configuration contracts, with confined paths, value-redacted diagnostics, and
  text/JSON reports through direct invocation or explicit `check-all` profiles.

### Changed

- Reuse decoded Apple metadata and failed reads/parses within each validation run; index Xcode
  configurations once while preserving selection order, native settings identities, and independent
  rule findings.  Compile native boundary identifier patterns once per policy load without changing
  Python dotted-name or Swift identifier rules.
- Consolidate class-based Apple metadata suites with named parameterized cases, exact ordered
  diagnostics, unique policy mutations, isolated parser/configuration responsibilities, and
  read-only assertions; share platform-aware symlink fixtures across unit and integration tests.

### Fixed

- Reject unquoted OpenStep structural delimiters as scalar values or dictionary keys while retaining
  quoted punctuation; verify empty policies, assertion-free rules, ambiguous configuration names,
  symlink escapes, and fresh reads of repaired inputs on subsequent validation runs.

## [0.14.0] - 2026-10-31

### Added

- Add read-only `coverage-summary` with LLVM/xccov adapters, POSIX source selection, aggregate
  Markdown/JSON output, and redacted failures; keep it outside check profiles without a percentage
  gate.

### Changed

- Stream source inspection and text reporting, reuse boundary-read caches, bound source-guide
  matching, and mask Swift noncode with translation tables; preserve diagnostic order, duplicates,
  Unicode positions, LF boundaries, JSON schemas, and exit codes.
- Simplify callable documentation checks, scoped Python/Swift toolchain normalization, dependency
  layout discovery, automation defaults, and YAML traversal while preserving native language rules,
  scope precedence, provenance, lazy selection, explicit empty arrays, and cycle/alias handling.
- Consolidate and parameterize configuration, source, Markdown, dependency, npm, safety, and hosted
  policy tests with named cases, exact diagnostics, unique mutation markers, and read-only
  assertions; retain native Python/Swift differences, validation precedence, and documented fixture
  contracts.
- Strengthen CLI, reporting, and guardrail tests with independent success/failure scenarios,
  complete text/JSON assertions, explicit-root and relative-override checks, redaction,
  process-launch guards, and unchanged-input checks across repository and artifact roots.
- Split the oversized source-parity suite into focused modules with shared Python/Swift fixtures;
  expand coverage for documentation rules, iterator failures, source-guide reads, toolchain
  literals, standalone-policy precedence, header preambles, Markdown anchors, and npm specification
  shapes.

### Fixed

- Resolve actionlint temporary views before execution so both output streams map canonicalized paths
  back to sources through symlinked temporary roots, avoiding duplicate macOS `/private` prefixes
  while preserving validator status and source files.
- Correct Python generator documentation requirements for yields in nested defaults, decorators, and
  class-header expressions without attributing nested callable bodies to their enclosing scope.
- Aggregate coverage records by distinct selected path, preserving LLVM addition, Xcode best-count
  selection, adapter-specific zero-total handling, and record-validation error precedence.

## [0.13.0] - 2026-10-29

### Added

- Integrate `tree-sitter>=0.26.0,<0.27` and `tree-sitter-swift>=0.7.4,<0.8`, with synchronized
  minimum constraints and a shared Swift concrete-syntax view for source and boundary checks.
  Recognize same-line declarations/imports, mask regex literals, preserve UTF-8 character locations,
  and attach documentation to its declaration.  Retain bounded callable analysis and lexical
  recovery for grammar errors without running the Swift compiler or consumer code.

### Changed

- Standardize Python/Swift declaration, signature, documentation, and boundary adapters through
  structural protocols, immutable observations, and shared fact factories.  Align helper names and
  parameter/result/exception docstrings while retaining Python AST traversal, NumPy Returns/Yields/
  Raises, DocC Returns/Throws, Swift spacing and unsupported-signature rules, native ownership and
  import matching, and language-specific parsing/recovery behavior.
- Share Python syntax parsing, docstring spans, and redacted syntax findings through
  `_python_syntax.py`; name the Swift view `ParsedSwiftSource`.  Centralize parameter-layout,
  documentation presence/contract, import-boundary, and symbol evaluation while retaining receiver,
  annotation, generator, explicit-raise, throws/rethrows, and alias/token semantics.
- Stream source discovery, Markdown references, documentation matches, and native syntax scans; reuse
  immutable evidence and source offsets, and skip disabled-rule analysis.  Preserve diagnostic
  order, partial traversal results, Unicode/CRLF locations, duplicate handling, and read-only checks.
- Prune ignored Markdown source directories before traversal instead of scanning generated/vendor
  trees and filtering afterward; retain sorted results and lexical symlink/directory selection.
- Discover both automation YAML suffixes in one traversal, avoiding duplicate directory scans and an
  intermediate combined tuple while preserving native case and symlink matching.
- Reuse automation YAML reads, actionlint reference resolutions, and boundary ownership observations
  within each validation run, with fresh reads on later runs.  Resolve scoped workflow environment
  references through read-only views while retaining precedence and validation of every scope.
- Deduplicate pending actionlint source paths while preserving last-reference-first priority, cycle
  handling, single reads, and first-error precedence.
- Index import-boundary policy names once per evaluation and match dotted ancestors without scanning
  every configured name; preserve exact Swift matching and diagnostic order.
- Share UTF-8 input/error orchestration across source, log, and test-result checks, canonical
  calendar dates across approval loaders, and cycle-safe workflow safety traversal.  Simplify
  slotted hosted records, JSON decoding, configuration key checks, and malformed dependency-metadata
  fallbacks; retain expiry policy, sanitized evidence, finding order, and propagated read/decode
  errors.  Yield shared inspection findings incrementally, avoiding intermediate aggregate and
  per-file log/result finding lists while retaining public list results.  Reuse source-validation
  result lists across limit, documentation, and convention stages; accept single-pass inspectors.
- Hash committed inventory blobs through read-only buffer views, preserving checksums, batch
  validation, path ordering, and memory limits; avoid whole-file copies during Swift lexical scans.
- Alphabetize Python functions and methods while preserving fixture dependencies; complete NumPy
  docstrings with parameter, result, and propagated-exception contracts within 79 columns.  Condense
  changelog history into consistently ordered conventional subsections.
- Consolidate deterministic class-based tests with parameterized policy/language/input matrices,
  isolated fixtures, fresh exception instances, and precise platform-capability skips.  Strengthen
  exact ordered/redacted diagnostics, configuration precedence, threshold and version boundaries,
  parser non-execution, symlink containment, input snapshots, aggregate continuation, actionlint
  cleanup, and installed-artifact reporting coverage.  Move log configuration cases into their own
  suite, reuse UTF-8 writers, and cover every line-separator spelling with read-only snapshots.
  Replace redundant log-root error helpers with signature-checked mocks that verify the selected
  root and preserve fixture bytes after failures.  Verify test-result overrides fail before
  discovery or reads, cover every root-selection mode, and assert that explicit summaries are read
  once without opening sibling reports.  Use immutable changelog expectations and exact version
  diagnostics; exercise leap-century dates, duplicate-heading precedence, and version rejection
  before filesystem inspection.  Share isolated GitHub process mocks, compare complete adapter
  responses and GET invocations, and extend pagination failure/redaction cases without network
  access.  Consolidate workflow/composite-action pinning regressions into named parameterized cases,
  preserving mutable-tag diagnostics, local/container exemptions, and uppercase-SHA acceptance.
  Separate accepted and rejected Python workflow-parser settings with shared policy fixtures and
  independent loader cases, including malformed booleans, numbers, arrays, and tables.  Reuse a
  UTF-8 source-selection policy writer with portable path escaping, and verify malformed
  include/exclude arrays consistently across Python, Swift, and log configuration.  Check guardrail
  default fields together to avoid repeated consumer setup, and preserve policy file snapshots when
  validating configuration-read reuse.  Share expected coverage metric names and replace
  partial/vacuous aggregation assertions with complete ordered metric comparisons, retaining
  independent LLVM and Xcode contracts.  Move shared calendar parsing out of safety-policy tests,
  separate accepted/rejected cases, and cover date bounds, Unicode digits, and trailing whitespace
  independently of approval expiry.  Move Python source-setting rejections into configuration tests,
  remove duplicated escape cases, and check missing-policy diagnostics consistently across Python,
  Swift, and logs.  Verify Python documentation-span collection and native traversal preserve
  complete AST fields and locations, alongside existing identity/order checks; clarify syntax-test
  parameter docs.  Reuse selection-policy byte snapshots, verify exact standalone reads, and provide
  valid fallback metadata when testing malformed standalone precedence; preserve rejected policy
  files.  Consolidate automation array-shape rejection into named cross-setting cases, covering
  invalid scalars and array elements for both policy sources without duplicated one-off scenarios.
  Isolate synthetic inventory Git commands from inherited repository/transport overrides and
  system/global configuration while retaining ordinary process settings and bounded execution.
  Exercise first, last, and multiple failing checks in reporting matrices, preserving aggregate
  status, ordered diagnostics, per-check summaries, and caller-owned result lists.  Share
  file-policy namespace setup across standalone and embedded configuration, including rule and
  exception array tables; preserve all valid/rejected fixture bytes during loader checks.  Merge
  misspelled boundary-layer rules into the shared language matrix, reuse UTF-8 writers, and assert
  that rejected result/boundary configuration leaves consumer files unchanged.  Assert complete
  Markdown reference/image diagnostic lists and exact source lines instead of substring presence;
  preserve fixture bytes for both passing and failing document cases.  Give Swift-policy mutations
  exact diagnostics and isolated failure conditions; retain preferred compiler membership when
  testing normalized duplicates and verify read-only loader failures.

### Fixed

- Treat falsy malformed hosted required-check objects as inaccessible evidence rather than confirmed
  absence, preserving null/omitted compatibility; reject invalid approval URL ports while retaining
  valid explicit hostname/IPv6 ports and sanitized parser-depth failures.
- Require integer npm lockfile versions 2 or 3 instead of accepting floats, and check resolved npm
  pins with build metadata while preserving prerelease and dependency-group comparisons.
- Allocate collision-free Markdown heading suffixes, preserve explicit HTML anchors, and validate
  angle-wrapped local link/image destinations with quoted titles.  Report malformed decoded paths,
  including NULs, without aborting later checks; retain containment and filesystem-error contracts.
- Keep selective Swift imports from being classified as declarations requiring documentation.

## [0.12.0] - 2026-10-27

### Added

- Add opt-in `check-test-results` with an Xcode-summary adapter, configurable acceptance counts,
  explicit artifact selection, and redacted diagnostics.
- Add `check-swift-boundaries` with consumer-named layers, import/symbol restrictions, and shared
  Swift lexical masking.
- Add `check-python-boundaries` with AST-based imports, relative import resolution, and alias-aware
  explicit symbols.  All result/boundary commands support profiles and text/JSON reporting.

### Changed

- Share boundary policy models, confined input reads, and analyzer orchestration through a typed
  protocol while preserving Python AST and Swift lexical dependency semantics.  Share source/log
  pattern validation with setting-specific diagnostics for unsafe selections.  Unify documentation
  iteration, callable-contract dispatch, and post-parse source evaluation; retain native declaration
  types, NumPy/DocC syntax, and language-specific parsing failures.  Clarify Python runtime versus
  Swift compiler observations, simplify result-adapter dispatch, remove redundant boundary aliases,
  and align internal names and docstrings.
- Modernize test suites with isolated policy fixtures, typed language cases, exact diagnostic
  assertions, and stronger read-once contracts.  Keep unit checks in class suites and shared policy
  tests in the configuration layer; preserve comments, docstring details, and complete coverage.

### Fixed

- Correct Python boundary ownership for root-level `src.py` modules without confusing them with a
  `src/` package layout.
- Validate guardrail entry points and their selected profile from one policy snapshot instead of
  rereading configuration during loading.

## [0.11.0] - 2026-10-26

### Added

- Add opt-in `check-swift-policy` with an independent loader, explicit stable compiler selections,
  local version and package-minimum checks, and scoped CI observations without executing Swift.  Add
  an optional shared scoped workflow parser for Python while retaining its legacy default.
- Opt-in `check-python-source`, `check-swift-source`, and `check-logs` commands with consumer-owned
  policies, existing text/JSON reporting, confined input discovery, and redacted log findings.  See
  [source and log checks](docs/source-and-log-checks.md).  Standardize the Swift command and policy
  as `check-swift-source` / `swift-source`.  Share source-size, documentation-width, and
  source-guide checks; add optional Python NumPy and Swift DocC callable documentation checks with
  explicit language-specific syntax limits.  Retain shared configuration loading and read-only,
  redacted input handling.  Separate Python and Swift declaration collection from NumPy/DocC
  interpretation using shared immutable facts.  Standardize policy keys as `documentation-width` and
  `max-file-lines` and use consistent limit diagnostics; replace the earlier option names without
  aliases.

### Changed

- Separate hosted configuration, branch-context parsing, API orchestration, and reporting; index
  approval findings and cache expected checks per repository.  Preserve required-check unions,
  missing/inaccessible evidence, exception scope, expiry order, and immutable replacement semantics.
- Separate CLI inventory/audit adapters from dispatch, share format-option setup, and align native
  Python/Swift command contracts without changing command syntax, streams, exits, or policy defaults.
- Align Python/Swift source orchestration, syntax discovery, declaration construction, signatures,
  parameter observations, file overviews, documentation evidence, and callable requirements through
  shared immutable models and matching helper names.  Retain AST versus lexical analysis, native
  NumPy/DocC markup, generator/raise versus throws/rethrows rules, receiver handling, Swift spacing
  and unsupported signatures, and existing diagnostic order.
- Separate Swift policy parsing and local/workflow observations from loading and comparisons; share
  source-policy defaults and compute per-file documentation settings once.  Preserve
  language-specific opt-ins, version rules, shared metadata reads, and propagated exception
  contracts.
- Separate automation source collection, YAML parsing, and actionlint execution; read each source
  once and assemble compatibility replacements from original spans, preserving anchors and
  locations.  Separate safety discovery/npm comparison and retain findings preceding malformed data.
- Separate dependency metadata parsing, committed-tree/blob processing, Markdown target validation,
  Git header discovery, and header/exception parsing from orchestration.  Reuse log patterns, relative
  paths, and ignored-directory sets while preserving partial results, ordering, checksums,
  first-match rules, containment, and read-only operation.
- Rename `tests/unit/configs/` to `tests/unit/config/` to mirror the source package, updating module
  names, contributor commands, and documentation; align adapter names and source/policy docstrings.

### Fixed

- Read template JSON metadata explicitly as UTF-8 so Unicode names and descriptions validate
  consistently regardless of the machine's default text encoding.  Reject all whitespace in template
  placeholder refs, including tabs, carriage returns, and Unicode whitespace, while preserving valid
  literal tokens and repeated automation discovery patterns.
- Restrict release-version components to ASCII digits, rejecting mixed Unicode digits before
  changelog file inspection while preserving optional `v` prefixes and valid numeric cores.
- Reject log literals containing line separators that cannot match the line-based scanner, including
  trailing separators, instead of silently accepting ineffective diagnostic rules.  Return a
  redacted diagnostic when a selected log root cannot resolve.
- Report malformed Markdown URLs without aborting later links, including inline destinations and
  reference definitions; keep remote checks offline.
- Report orphan template-metadata discovery and companion-inspection errors as redacted findings
  without aborting later files/directories; pins-only mode still skips metadata inspection.  Report
  automation-pattern discovery and file-inspection failures without exposing exception text or
  aborting independent patterns, in both full-contract and pins-only modes.  Report safety workflow
  discovery errors without aborting independent workflow and npm checks.
- Preserve carriage returns and line feeds in Git-discovered header filenames by capturing binary
  NUL-delimited paths, preventing files from being silently omitted during text-mode decoding.
  Redact malformed source-inventory blob headers, including invalid sizes, from failure messages.
- Canonicalize package names in exact dependency comparisons so equivalent case and separator
  spellings do not cause false mismatches; retain version, extras, marker, and URL comparisons.
  Treat quoted Python `None`, `NoReturn`, and `Never` return annotations like their unquoted forms
  when checking documentation, while still requiring documentation for explicit value returns.

## [0.10.0] - 2026-10-25

### Added

- Add explicit `source-inventory --revision` generation in plain JSON or source-only SPDX 2.3,
  sharing committed-blob collection, revision identity, and checksum logic without consumer writes.
  Reject unsupported submodules, preserve symlink text, ignore checkout edits, and require a
  top-level working-tree root.  Keep generation outside check profiles and release approval.

## [0.9.1] - 2026-10-24

### Added

- Add independently runnable consumer examples under `examples/swift/`, `examples/python/`, and
  `examples/cdk/`, with one explicit Popo profile shared by Make, pre-commit, and a complete CI
  workflow.  Shorten the original Swift example path and retain conventional Markdown filenames.

### Changed

- Keep Python minimum dependency constraints and exact Python CDK pins distinct; both examples check
  declared Python/tool policy.  Application tests and local CDK synthesis remain separate from
  credential-free, read-only guardrail execution.
- Parameterize actual Make, installed Git-hook, and workflow-command acceptance tests across all
  three examples using wheels and sdists.  Detect policy failures, entry-point drift, and unchanged
  source bytes; retain deterministic CLI coverage and Python/CDK declaration-drift tests.  Share
  installed-artifact helpers and include all e2e suites in `make test-installation`; keep POSIX
  example execution separate from Windows native-CLI coverage.
- Consolidate guardrail drift cases and hook metadata setup; reuse UTF-8 fixture writers and
  strengthen configuration-error and input-preservation assertions.  Extend dependency-policy cases
  across both comparison modes and automation configuration cases across standalone and Python
  metadata sources.  Isolate header-policy tests from installed Git.

### Fixed

- Inspect actionlint's temporary source view during mocked execution and cover tool failure and
  launch cleanup; restore the launch test's workflow fixture dependency.
- Correct source and test docstrings for exception propagation, returned diagnostics, fixture scope,
  pin syntax, header handling, configuration guarantees, and serialization behavior.  Document
  existing URL-parsing and external-metadata path errors without changing runtime behavior.

## [0.9.0] - 2026-10-24

### Added

- Add standalone `popo.toml`, explicit offline check selection, and named profiles so Swift, CDK,
  and other consumers can use shared checks without Python project metadata; retain legacy defaults.
- Add `explain` for check-selection provenance and versioned JSON results for native offline checks.
  Keep individual check identities and continue after per-domain configuration failures.
- Add opt-in `check-guardrail-parity` to inspect an explicit Make/profile, whole-repository local
  pre-commit hook, and CI-step invocation contract without executing consumer commands.

### Changed

- Separate native check adapters from CLI parsing and share their dispatch registry; run selected
  checks directly instead of rebuilding and reparsing the CLI.  Preserve command defaults and
  diagnostic contracts, and collect pre-commit hook matches in one traversal.
- Expand independent default/text/JSON and installed guardrail scenarios for Make, hook, and workflow
  drift; share diagnostic and byte-snapshot fixtures.  Split Markdown tests by target,
  reference/image, and syntax scope while retaining existing cases and documentation.

### Fixed

- Correct Markdown-check coverage, policy-source, and reporting descriptions, source ownership,
  hosted-audit guidance, and preparation-time release status; clarify docstrings and dot-file
  headers.
- Keep inspecting Make recipes across non-recipe comments: accept comments before a valid recipe and
  reject extra commands previously hidden after comment separators.
- Align autopep8 with Ruff by ignoring `E203`, preventing commit-time formatting conflicts on
  complex slices.

## [0.8.2] - 2026-10-23

### Fixed

- Backfill the missing 0.8.1 changelog entry and release record, and add the 0.8.2 release record
  and archive navigation.  Preserve the immutable 0.8.1 tag and its missing-record validation gap.

## [0.8.1] - 2026-10-23

### Changed

- Stream XML preamble and line-comment header scanning while preserving accepted syntax and consumer
  directives.  Read shared Python-policy package/Ruff metadata once and report each shared input
  failure once.  Share safe YAML loading and iterative mapping traversal across automation,
  actionlint, and safety checks.  Preserve nested traversal order and avoid recursion-limit failures
  in parsed structures.  Consolidate CLI parser setup and configuration string-array validation,
  modernize type aliases, and complete class-based unit suites while preserving consumer-specific
  policy differences.
- Split hosted configuration, adapter, and CLI tests by scope and share hosted-evidence fixtures.
  Exercise both installed CLI entry points for passing and failing Markdown/file policies, verify
  consumer files remain unchanged, and match reported versions to artifact filenames.

### Fixed

- Keep dangling header symlinks in discovery so containment checks run before preservation
  exceptions.  Report required-file resolution/inspection errors without skipping later paths.
- Reject unresolved workflow Python-version references even when another declaration is valid;
  report unresolved expressions as unsupported versions instead of silently skipping them.
- Fix safety-check crashes on recursive YAML aliases and duplicate shell-interpolation diagnostics
  for mappings reused through aliases; continue inspecting later policy violations.
- Report malformed dependency project tables as diagnostics instead of raising an attribute error.
- Require safety-exception expiry strings in canonical `YYYY-MM-DD` form; compact and ISO week dates
  are rejected.  Add regression coverage for malformed policy, hosted evidence, and CLI paths.

## [0.8.0] - 2026-10-23

### Added

- Add opt-in `check-required-files` and `check-file-headers` commands with consumer-owned paths,
  identity templates, comment formats, executable directives, and reasoned preservation exceptions.
  Configured file checks also participate in `check-all`; existing consumers remain unchanged.

### Changed

- Align local Ruff-hook dependency bounds with the existing development extra.

## [0.7.0] - 2026-10-22

### Added

- Extend Markdown validation to local inline images, undefined full/collapsed reference labels, and
  conflicting reference destinations; ignore inline code and HTML comments without losing source
  line numbers.  Keep external destinations offline and local targets within the repository.

### Changed

- Accept verb-oriented `release/prepare-MAJOR.MINOR.PATCH` candidate names while preserving dated
  release-record requirements and the existing release/hotfix naming forms.

## [0.6.6] - 2026-10-08

### Changed

- Replace sixteen local engineering guides, policy files, indexes, and blank templates with Dagitali
  Engineering equivalents; shared Markdown links follow the organization's `main` branch.
  Consolidate Popo-specific setup, recovery, branch routing, release validation, and publication
  safeguards in `CONTRIBUTING.md`; retain community-health files, agent instructions, product
  contracts, test layout, and release history.  Update documentation navigation and policy
  references, and record shared-source ownership and maintenance boundaries in
  `docs/engineering.md`.

## [0.6.5] - 2026-10-08

### Removed

- Remove the local pull request template in favor of Dagitali's organization default, update
  contributor references, and preserve Popo's packaging and read-only validation requirements in
  contributor guidance; hosted template injection remains to be verified after integration.

## [0.6.4] - 2026-10-07

### Removed

- Remove local issue forms and chooser configuration to adopt Dagitali's organization defaults;
  retain blank issues, version/environment context, and Popo-specific support/security policies
  while adopting bracketed titles, optional selectors, and shared reporting navigation.  Point
  contributor/support links to the hosted chooser; displayed inheritance remains to be verified.

## [0.6.3] - 2026-10-07

### Fixed

- Backfill the missing 0.6.2 changelog entry and release record, and add matching 0.6.3 records to
  satisfy release validation while preserving the immutable 0.6.2 tag.

## [0.6.2] - 2026-10-07

### Fixed

- Backfill 0.6.1 release notes, changelog history, and archive navigation; align README and
  historical release status with existing tags while preserving recorded validation gaps.

## [0.6.1] - 2026-10-07

### Changed

- Update Commitizen pre-commit hooks from v4.19.0 to v4.19.1 and mypy hooks from v2.3.1 to v2.4.0
  through Dependabot PR #5, preserving hook settings and Popo runtime behavior.

## [0.6.0] - 2026-10-07

### Added

- Add opt-in `check-repository-safety` and `[tool.popo.safety]` for reviewed privileged-trigger
  exceptions, direct event-data shell interpolation, and npm manifest/lockfile root consistency.
  Include configured safety checks in `check-all` without network access or command execution; full
  dependency-graph validation and workflow trust review remain separate requirements.

## [0.5.2] - 2026-10-06

### Changed

- Normalize historical release records and UTC dates; centralize shared release guidance and link
  versioned highlights to this changelog while preserving historical validation evidence.
- Target `develop` for Dependabot version-update pull requests across GitHub Actions, Python, and
  pre-commit hooks; security-update pull requests continue targeting the default branch.

### Fixed

- Backfill the missing 0.5.1 release record, archive entry, and dated changelog section.

## [0.5.1] - 2026-10-06

### Changed

- Update md-toc from 9.0.0 to 9.1.0 and Ruff pre-commit hooks from v0.16.9 to v0.16.10 through
  Dependabot PR #4, preserving existing hook settings and Popo runtime behavior.

## [0.5.0] - 2026-10-06

### Added

- Add opt-in `audit-github-settings` with explicit `[tool.popo.hosted]` consumer expectations for
  security settings, labels, CODEOWNERS, branch protection, and required check contexts.  Report
  verified settings, confirmed drift, inaccessible evidence, and approved expiring exceptions
  through sanitized text or JSON output with UTC timestamps and evidence URLs.  Add `make
  hosted-audit`, deterministic regression tests, and configuration and adoption guidance.  The
  command requires authenticated `gh` access to github.com, uses only GET requests, and remains
  separate from offline `check-all` and `make check`; no hosted settings are changed.

## [0.4.1] - 2026-10-04

### Fixed

- Backfill the missing 0.4.0 release record, archive entry, and dated changelog section.

## [0.4.0] - 2026-10-04

### Added

- Recognize revision-free `$/` action/workflow references natively in pin and automation contract
  validation, including containment, target, and input checks without source copying.
- Add `check-actionlint` for read-only compatibility with older actionlint versions.  Use parsed
  YAML locations and a disposable automation-only view, retain source diagnostics and exact tool
  exit statuses, and keep external-tool execution separate from `check-all`.

## [0.3.7] - 2026-10-01

### Changed

- Refactor tests into independent parameterized scenarios, simplify fixture naming and repeated
  setup, group automation contracts into cohesive test classes, and expand automation regression
  coverage.  Prevent inherited Make overrides from leaking into tests, reject incomplete artifact
  sets before Twine validation, and limit symlink skips to platform restrictions while preserving
  CLI behavior and test-layer boundaries.
- Prefix unit, integration, e2e, and meta test modules with `test_u_`, `test_i_`, `test_e_`, and
  `test_m_`, respectively, to reduce cross-layer namespace collisions; update Make targets, module
  docstrings, and test-path references while preserving test names and importlib discovery.

## [0.3.6] - 2026-10-01

### Added

- Add a read-only PR and merge-queue gate for dated changelog sections and matching release
  documents, with explicit candidate-version validation on release/hotfix branches.  Document the
  required-check transition for `main` and `develop`; hosted enforcement requires activation after
  successful hosted validation.  Add 12 release-record regression scenarios and synchronize
  contributor, workflow, and branch protection guidance.  Backfill the 0.3.5 release document and
  dated changelog section without changing its existing tag or claiming historical artifact
  validation.  No CLI, consumer-configuration, runtime dependency, or publication behavior changes.

## [0.3.5] - 2026-10-01

### Changed

- Standardize source and test docstrings with NumPy-style contracts, Sphinx references, inline
  parameter literals, and the 79-character line convention; preserve executable behavior.  Document
  fixture isolation, subprocess timeouts, propagated errors, scenario inputs, and automation-loader
  validation boundaries.

## [0.3.4] - 2026-10-01

### Changed

- Update the Commitizen pre-commit hook from `v4.18.1` to `v4.19.0` and Ruff hooks from `v0.16.8` to
  `v0.16.9` through [PR #3], preserving existing hook stages, arguments, and local checks.  No
  runtime dependency, CLI, consumer-configuration, or publication behavior changes.

## [0.3.3] - 2026-09-30

### Changed

- Group unit tests under `checks/` and `configs/` to align with `popo.checks` and `popo.config`,
  preserving test coverage, shared fixtures, and default discovery.  Separate automation
  configuration validation from checker tests, correct its shared-helper import, and update
  test-selection guidance and source-to-test references.

## [0.3.2] - 2026-09-30

### Fixed

- Backfill the dated 0.3.1 changelog entry and release document, add the 0.3.2 candidate record, and
  index both versions in the release archive.  Preserve the existing 0.3.1 tag and distinguish its
  missing release entry from validation of this correction.  No runtime, configuration, dependency,
  workflow, or publication behavior changes.

## [0.3.1] - 2026-09-30

### Changed

- Link onboarding and consumer-adoption guidance directly from the README, expand upstream format
  and automation references, and clarify design, roadmap, and installation-validation guidance
  without changing runtime behavior or project policies.  Clarify consumer integration and
  repository automation boundaries, configuration-change review, and support-topic navigation.
  Repair Code of Conduct attribution links and the pytest reference while retaining existing
  compatibility and publication policies.
- Extend reusable root guidance with distinct workflow roles, agent Git/release responsibilities,
  release-classification criteria, upstream tooling references, and action-pin/version
  troubleshooting.  Preserve existing anchors, configurable routing, publication safeguards, and
  support boundaries.  Align root documentation coverage with reusable project guidance: add
  architecture, design, workflow, security, support, conduct, learnings, references, and roadmap
  guides.  Expand agent orientation and documentation ownership while preserving read-only checking,
  configurable routing, existing validation gates, and opt-in publication.

## [0.3.0] - 2026-09-30

### Added

- Add `check-automation-contracts` and its `--pins-only` mode, with optional consumer-owned
  `[tool.popo.automation]` configuration and opt-in `check-all` integration.  Validate local
  workflow/action inputs, composite steps, YAML, template metadata, and reference pins without
  executing automation or fetching remote code.  Scope configured placeholders to self-targeting
  templates; preserve the existing action-pin command.
- Add PyYAML as a runtime dependency and its matching minimum constraint.

### Changed

- Organize configuration into the `popo.config` subpackage with shared TOML loading and separate
  dependency, Python-policy, and automation modules.  Preserve existing `popo.config` exports,
  policy defaults, and opt-in automation checks.
- Expand configuration, automation, CLI, distribution-content, and clean-install regression
  coverage.

### Fixed

- Repair changelog version links, source references, and the PR status badge; synchronize
  configuration guidance with automation-contract settings and opt-in aggregate checks.

## [0.2.4] - 2026-09-27

### Changed

- Standardize historical release records with consistent scope descriptions, tagged dates, and
  verified tag status while preserving their preparation-time validation evidence.  Link versioned
  notes to dated changelog entries and the release archive without changing runtime, CLI,
  dependency, workflow, or publication behavior.

## [0.2.3] - 2026-09-27

### Changed

- Align agent guidance with existing versioning, public API, docstring, deterministic-test, and
  action-pinning conventions, and map change types to focused validation commands.  Distinguish
  default source checks from artifact creation and clean-installation gates, including the need to
  exercise build-on-demand fixtures rather than only prebuilt artifacts.
- Link the release-note template to the release archive and distinguish candidate evidence from
  tagging and publication.  Standardize release-archive entries with evidence-backed dates and
  consistent separators; label planned preparation dates explicitly and document the convention for
  future entries.
- Expand shared pytest fixture and hook docstrings with inputs, results, exceptions, side effects,
  and isolation boundaries without changing test or runtime behavior.

## [0.2.2] - 2026-09-26

### Changed

- Expand Python docstrings for configuration models and loading, CLI dispatch and exit statuses,
  dependency parsing, Markdown anchors and fences, Python-policy resolution, action pinning,
  changelog validation, automation discovery, and package version lookup.  Clarify defaults, path
  resolution, return values, propagated exceptions, and parser limitations without changing
  executable behavior, consumer configuration, or dependency requirements.

## [0.2.1] - 2026-09-26

### Fixed

- Fix the artifact fixture's build option from `--out-dir` to `--outdir`, restoring distribution and
  clean-installation tests that build their own wheel and source distribution.

## [0.2.0] - 2026-09-26

### Added

- Resolve block-list Python-version matrices in workflow policy checks alongside inline lists,
  validating each resolved version against the consumer's configured support range.  Accept
  whitespace-delimited inline comments in dependency requirements and constraint files while
  preserving URL fragments and rejecting installer directives.
- Validate Markdown reference-link destinations and explicit HTML anchors, including unused
  definitions; broken reference destinations now fail repository checks instead of being ignored.
  Accept plain links to existing directories without requiring a README; retain README anchor
  resolution for directory links with fragments.
- Run the existing local quality gate at the installed pre-push hook stage, using Make's interpreter
  selection rather than requiring a bare `python` executable.
- Expand the public README and documentation with configuration and testing references, onboarding
  and adoption tutorials, API and architecture guidance, release and change-management playbooks,
  incident and required-check runbooks, and reusable evidence and task templates.

### Changed

- Describe the package without restricting consumer projects to Python and expose the maintained
  documentation URL in distribution metadata.  Document the minimum-dependency fixture and shared
  formatting rules; ignore common operating-system metadata and additional coverage outputs without
  importing cloud-specific configuration.
- Raise development-tool minimum versions and align managed Ruff hooks with `ruff>=0.16.9,<0.17`;
  retain Python `>=3.13,<3.15` and the runtime dependency `packaging>=26.3,<27`.  Expand checker
  regression coverage and public docstrings, and clarify the MIT terms in `NOTICE` without changing
  the license.

### Fixed

- Exclude vendored `node_modules` Markdown from source discovery and match build exclusions by path
  component so maintained paths such as `docs/building.md` are no longer silently skipped.  Reject
  local Markdown destinations that resolve outside the selected repository, including encoded parent
  paths and symlinked targets, while retaining valid in-repository parent links.  Validate link
  fragments only for Markdown targets, avoiding decoding failures on binary files; reuse Markdown
  anchors within each check without retaining stale results between runs.  Ignore links and headings
  inside fenced Markdown code examples, including mixed or shorter embedded fence markers, while
  preserving source line numbers in real-link diagnostics.
- Reject remote action references with a missing action name even when their revision is a full
  commit SHA; preserve local-action and container-reference exemptions.

## [0.1.5] - 2026-09-24

### Added

- Add the 0.1.5 release record and update the release archive.

### Removed

- Remove `.github/README.md` so GitHub displays the root `README.md` as the repository homepage
  overview rather than the automation notes.

## [0.1.4] - 2026-09-24

### Added

- Add the 0.1.4 release record and synchronize the release archive with the corrected history.

### Fixed

- Add the missing dated 0.1.3 changelog entry and prepare the 0.1.4 entry required by CD's
  release-changelog gate, without moving or reusing the existing 0.1.3 tag.

## [0.1.3] - 2026-09-24

### Changed

- Update the Commitizen pre-commit hook from v4.18.0 to v4.18.1 and Ruff hooks from v0.16.7 to
  v0.16.8.  This entry was added retrospectively in 0.1.4.  The original 0.1.3 tagged tree lacked a
  dated changelog section, causing CD validation to fail; this correction does not change that tag.

## [0.1.2] - 2026-09-24

### Changed

- Document release preparation and distinguish candidate validation from tagged artifact evidence.

### Removed

- Remove the obsolete Dependabot fixture-exclusion test that failed with `KeyError:
  'exclude-paths'`.

### Fixed

- Correct contributor and release guidance to allow Dependabot fixture updates while requiring
  matching metadata lower bounds before merging; retain the dependency-consistency check.

## [0.1.1] - 2026-09-24

### Added

- Add regression coverage for synchronized minimums, older and newer mismatched pins, and an
  intended Dependabot fixture exclusion.  The missing configuration and obsolete exclusion test are
  addressed by 0.1.2.

### Changed

- Raise the minimum supported `packaging` version to 26.3 and synchronize the lowest-dependency test
  pin.  Versions below 26.3 are no longer supported; the upper bound remains below 27.

## [0.1.0] - 2026-09-24

### Added

- Explicit virtual-environment creation, runtime/development installation, setup alias, and
  environment inspection targets that refuse to replace existing environments.  Discoverable Make
  help, focused policy checks, common formatting/build/test aliases, and overridable tool,
  packaging, and distribution-test commands while preserving the existing local quality gate.
  Repository self-check and distribution validation Make targets, with artifact tests in CI.
- Configurable PR routing, tagged release validation with opt-in GitHub publication, and manual
  cross-platform disposable installation workflows.  Lowest/newest dependency CI, cross-platform
  distribution tests, and branch-coverage reporting.  Standalone CycloneDX SBOM generation and
  manual runtime-dependency vulnerability auditing, with isolated tools, bounded permissions, and
  short-lived report artifacts.
- Initial `popo` command-line interface.  Checks for Markdown links, GitHub Actions pins, dependency
  boundaries, Python-version policy, and release changelog entries.  Declarative configuration
  through `[tool.popo]` in `pyproject.toml`.

### Changed

- Class-based pytest suites with reusable fixtures, independent installed-CLI scenarios, and
  expanded negative-path coverage for configuration, policy, and command dispatch.  Scope-based test
  layers, shared artifact fixtures, automatic layer markers, and focused unit/integration Make
  targets; distribution validation remains opt-in.  Explicit package discovery boundaries and shared
  pytest, Ruff, and coverage configuration conventions, including importlib-based test imports,
  retaining CLI-specific dependencies and test scope.  Checker regression cases and
  wheel/source-distribution contract and clean-install tests.
- Explicit workflow schema comments and updated workflow responsibilities and boundaries.  Shared
  Python setup action, bounded CI jobs, merge-group/manual validation, and full-history checkouts
  for Git-derived package versions.
- Generalized GitHub issue and pull request templates, file headers, dependency-update
  configuration, release-note templates, and portable contributor guidance.  Editor and Git text
  conventions, issue and pull request templates, and opt-in pre-commit hooks adapted from
  `aws-cdk-static-site`.
- Complete the Python module rename to `popo` in packaging, development tooling, documentation, and
  clean-distribution tests.

### Fixed

- Pre-commit no longer requires a bare `python` on PATH: Popo checks use Make and filename-scoped
  Ruff hooks use a managed Python environment.  Make selects the managed Python environment when no
  virtual environment is active, so local tests find the editable package without a `PYTHONPATH`
  workaround.  Source tests and Make checks resolve the local `src` tree explicitly, including on
  macOS when hidden `.pth` files prevent editable-install path discovery.

[release notes archive]: docs/releases/README.md
[reading guide]: docs/releases/README.md#reading-the-records
[PR #3]: https://github.com/Dagitali/popo/pull/3
[Keep a Changelog]: https://keepachangelog.com/en/1.1.0/
[Semantic Versioning]: https://semver.org/spec/v2.0.0.html
