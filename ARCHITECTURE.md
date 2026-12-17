<!--
ARCHITECTURE.md
popo

Copyright © 2026 Dagitali LLC.  All rights reserved.

System context, component ownership, execution flow, and trust boundaries.

Maintainer Notes
- Keep claims grounded in repository sources and preserve consumer-owned policy.
- Link to detailed guidance rather than maintaining competing copies.
-->

# Architecture

The `apple_release.py` command (added in v0.16.0) validates selected native release fields through
`config/apple_release.py`.  Apple metadata and release identity share `checks/_xcode.py` reference
resolution and the existing OpenStep reader; consumers use public CLI reports rather than internals.

The Apple metadata boundary (added in v0.15.0) uses `config/apple_metadata.py` for explicit consumer
contracts and `checks/apple_metadata.py` for read-only plist/Xcode validation.  The private
`checks/_openstep.py` reader parses an explicit subset without evaluating build settings.

Popo is a read-only repository-policy CLI.  It inspects a consumer-selected directory and reports
findings; the consumer owns its files, policy values, CI integration, and any remediation.

- [System Context](#system-context)
- [Repository Architecture](#repository-architecture)
- [Execution Flow](#execution-flow)
- [Optional Integrations](#optional-integrations)
- [Automation Architecture](#automation-architecture)
- [Trust Boundaries](#trust-boundaries)
- [Change Impact and Sources of Truth](#change-impact-and-sources-of-truth)

## System Context

Editors, terminals, hooks, and CI invoke the same installed `popo` command or `python -m popo` entry
point.  Python is the implementation runtime; documentation and automation checks can inspect
projects implemented in other languages.  Dependency and Python-policy checks require their
documented Python-specific inputs.

```mermaid
flowchart LR
    caller[Terminal, editor, hook, or CI] --> cli[CLI dispatch]
    settings[Consumer configuration] --> cli
    cli --> checks[Read-only validators]
    files[Repository files] --> checks
    checks --> result[Diagnostics and exit status]
    result --> caller
```

## Repository Architecture

Apple project/resource contracts use `config/apple_contracts.py` for strict consumer-owned rules,
`checks/_apple_inputs.py` for bounded confined inputs, and dedicated project/resource validators.
They reuse existing OpenStep and Swift syntax readers.  Artifact inspection is explicit and
independently confined; no native tool execution or built-in consumer identity is introduced.  See
[Apple contracts](docs/apple-contracts.md) for scope and staged adoption.

| Component | Source | Responsibility |
| --- | --- | --- |
| Entry points | `src/popo/__main__.py`, `src/popo/cli.py` | Dispatch commands and return statuses; retain the `create_parser` import |
| Argument construction | `src/popo/_parser.py` | Build isolated parsers by command family, capture root defaults, and share the native adapter registry without executing checks |
| Native commands | `src/popo/_commands.py` | Adapt offline checks and share their handler registry between individual and aggregate dispatch |
| Configuration | `src/popo/config/` | Load consumer settings and domain-specific defaults; separate Python/Swift policy loading from parsing |
| Validators | `src/popo/checks/` | Inspect files and return findings; automation contracts reuse successful YAML reads within a run while validating each caller independently |
| Source and artifact inputs | `src/popo/checks/_source_inputs.py` | Confine opt-in discovery, deduplicate selections, and share redacted UTF-8 inspection across source/log/result checks |
| Toolchain declarations | `src/popo/checks/_toolchain_policy.py` | Share scoped workflow observations; Python separates local/workflow findings, while Swift collects typed observations before comparison |
| Source validation | `src/popo/checks/_source_validation.py` | Share discovery, guide checks, and file reads; language-specific `_source_findings` owns parsing and convention checks |
| Source declarations | `src/popo/checks/_source_declarations.py`, `_python_declarations.py`, `_python_signatures.py`, `_swift_declarations.py`, `_python_syntax.py`, `_swift_syntax.py` | Collect immutable shared facts through Python AST and Tree-sitter Swift syntax with bounded contract/recovery rules |
| Source documentation | `src/popo/checks/_python_documentation.py`, `_swift_documentation.py`, `_source_documentation.py` | Interpret NumPy/DocC notation into immutable callable evidence and share contract, width, file-limit, and guide checks |
| Actionlint compatibility | `src/popo/checks/actionlint.py` | Share per-run source snapshots and reference resolution across normalization/dependency collection; validate afresh on later runs |
| Shared YAML | `src/popo/checks/_yaml.py` | Parse restricted safe YAML and traverse mappings once for automation, actionlint, and safety checks |
| Shared support | `src/popo/support.py` | Discover automation paths, normalize releases, and report text results |
| Coverage generation | `src/popo/coverage.py` | Normalize exported LLVM/Xcode metrics and render aggregate Markdown/JSON without native-tool execution; separate from check profiles |
| Native reporting | `src/popo/reporting.py` | Preserve check identities and emit aggregate text or versioned JSON |
| Package contract | `src/popo/__init__.py`, `src/popo/py.typed` | Version lookup, intentional exports, and typing marker |
| Verification | `tests/` | Unit, CLI integration, distribution, and clean-install contracts |
| Documentation | Root Markdown and `docs/` | Public guidance, examples, runbooks, and historical records |

Unit suites mirror `src/popo/` beneath `tests/unit/`, with one or more source-owned suites per
Python module.  The `checks/`, `config/`, and `schemas/` directories sit directly under that unit
root.  Isolated Make/workflow-guard behavior lives in `tests/unit/repository/`; repository structure
and configuration contracts live in `tests/meta/repository/` and run by default.  The [test layout]
defines the naming contract, its automatic guard, and precise layer boundaries.  Package metadata,
dependencies, supported Python versions, and tool configuration belong in `pyproject.toml`.

## Execution Flow

1. Parse a command and its options, including the inspected root.
2. For commands that need policy, load standalone `popo.toml`, otherwise `[tool.popo]` in
   `pyproject.toml`.  Resolve check selection for `check-all` and `explain`.
3. Inspect supported files and collect diagnostics without rewriting inputs.
4. Report `PASS` or `FAIL` and return the command's documented status.

`check-all` runs an explicit selection or profile when supplied; otherwise it retains baseline
checks and configured opt-in domains.  `explain` reports this selection without invoking validators.
Native offline reporting supports text and versioned JSON with ordered check identities.  Aggregate
execution uses the same native adapters directly, without rebuilding the CLI parser; adapters own
defaults for optional check-specific arguments.  Release-changelog validation requires an explicit
version and remains separate.  Configuration failures are reported; some I/O and decoding exceptions
propagate.  The [configuration reference] and source docstrings describe individual command
boundaries.

## Optional Integrations

Consumers can invoke individual checks from their existing hooks or CI and select their own roots
and policy values.  Explicit selections can include automation contracts without a table, retaining
standalone workflow defaults.  Legacy aggregate defaults include automation only when its table is
present.  The [adoption playbook] explains how to evaluate a checker alongside existing controls
before replacing them.

Popo's contributor Make targets and hooks describe this repository's development environment.
Consumers need not adopt its branch names, dependency ranges, coverage policy, or release process.

## Automation Architecture

Repository automation separates PR routing, source checks, artifact validation, dependency auditing,
and publication.  The [workflow map] owns triggers and job responsibilities; the [release policy]
owns tagged-artifact validation and publication safeguards.  A passing consumer check does not
establish that repository automation ran or that hosted rules enforce its result.

## Trust Boundaries

Offline checks inspect files without executing referenced automation or fetching remote code.  The
explicit hosted audit makes authenticated GitHub GET requests; the actionlint adapter launches an
already-installed external validator in a disposable compatibility tree.  Guardrail parity inspects a
declared literal Make/hook/workflow invocation chain; it does not prove arbitrary shell equivalence
or hosted execution.  This does not make Popo a general filesystem sandbox or a complete parser for
every format.  Consumers choose the checkout, execution environment, permissions, and policy.  See the
[security policy] for limitations.

Source checks, artifact validation, and external publication are separate activities.  The [workflow
map] describes the configured automation; the [release policy] owns publication safeguards.

## Change Impact and Sources of Truth

Trace changes from CLI/configuration to validators, tests, and maintained documentation.  Use the
[change-impact map] to identify affected surfaces and [design guidance] to assess compatibility.
Current source and tests establish behavior; historical notes preserve the evidence for their
specific versions.

Upstream governance separates `config/upstream.py` consumer selection, `checks/upstream.py` offline
contracts and copied bytes, and `_upstream_sources.py` explicit local Git-object verification.
`schemas/upstream-manifest-v2.schema.json` is packaged data, with its Engineering provenance in root
`upstream.json`.  Validation never fetches or synchronizes files.  See the [capability
guide](docs/upstream-manifests.md) for trust and migration boundaries.

Release contracts separate consumer acceptance policy from native execution.  Evidence validation
reads supplied records; explicit fingerprint requests inspect configured Git/worktree inputs using
compatibility-preserving framing.  Apple artifact checks inspect report claims, not signature truth.
The standalone `release_draft.py` composer shares the evidence validator and emits pending records
from explicit inputs and configured applicability; it never inspects source truth or writes files.
The standalone `artifact_report.py` composer normalizes captured plists and signing observations,
uses narrow in-memory policy overrides, and validates supplied claims without proving signature
truth.  Native tools, extraction, verification, historical/candidate selection, and publication
remain outside these validators.  See the [release-contract guide](docs/release-contracts.md).

Apple CI contracts separate `config/apple_ci.py` selector/group rules from `checks/apple_ci.py`
declaration validation and pure matrix resolution.  The registered check uses standard reporting;
the standalone JSON command emits resolved versions and matrices.  Native execution and GitHub
environment writes remain caller-owned.  See the [Apple CI guide](docs/apple-ci-policy.md).

Offline simulator selection separates `config/apple_simulators.py` profile loading from the pure
`simulators.py` engine and standalone CLI input/output.  Inputs are supplied JSON, with no native
inventory discovery, subprocesses, or mutation.  Installed-device and supported-type selection share
consumer matching rules; empty lookup results remain distinct from malformed inputs.  See the
[simulator guide](docs/apple-simulators.md).

[workflow map]: CI-CD-WORKFLOWS.md
[release policy]: CONTRIBUTING.md#release-policy
[design guidance]: DESIGN.md
[security policy]: SECURITY.md
[configuration reference]: docs/CONFIGURATION.md
[change-impact map]: docs/architecture/change-impact-map.md
[adoption playbook]: docs/playbooks/adopt-popo.md
[test layout]: tests/README.md
