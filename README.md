<!--
README.md
popo

Copyright © 2026 Dagitali LLC.  All rights reserved.

Project overview, supported checks, setup, and documentation entry points.

Maintainer Notes
- Keep examples aligned with the CLI and configurable consumer policy.
- Keep local links and documented behavior consistent with repository sources.
- Keep badge targets aligned with package metadata and workflow filenames.
-->

# popo

[![Release][release badge]][GitHub releases]
[![Python][Python badge]][Python support]
[![License][license badge]][MIT License]
[![CI][CI badge]][CI workflow]
[![PR Gates][PR gates badge]][PR gates workflow]

Your project’s rules.  Enforced.

`popo` is an extensible, read-only repository policy checker for software projects.  It gives local
development, pre-commit hooks, and continuous integration (CI) the same commands and exit codes.

- [Getting Started](#getting-started)
- [At a Glance](#at-a-glance)
- [Release Status](#release-status)
- [Features](#features)
- [Architecture](#architecture)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quickstart](#quickstart)
- [Configuration](#configuration)
  - [Automation Contracts](#automation-contracts)
  - [Hosted Settings Audit](#hosted-settings-audit)
- [Design Boundaries](#design-boundaries)
- [Development](#development)
- [Support Popo](#support-popo)
- [PyPI Publication](#pypi-publication)
- [License](#license)
- [Contributing](#contributing)
- [Documentation](#documentation)
  - [User Documentation](#user-documentation)
  - [Community Health](#community-health)
  - [Maintainer Docs](#maintainer-docs)

## Getting Started

To get started:

- Review the supported toolchain in [Requirements](#requirements).
- Install a selected tag or local checkout as described in [Installation](#installation).
- Run a repository check with the [Quickstart](#quickstart).
- Adapt [Configuration](#configuration) to the repository being checked.
- Follow [Development](#development) and [Developer onboarding] to work on Popo itself.

## At a Glance

- Run the same checks locally, in pre-commit hooks, and in CI.
- Inspect the current repository or select another with `--root`.
- Configure consumer policy independently of Popo's own development settings.
- Compare dependency names consistently across case, dots, underscores, and hyphens.
- Receive diagnostics for malformed dependency project tables; safety approvals require quoted
  `YYYY-MM-DD` expiry dates.
- Validate optional ports in hosted approval URLs without fetching evidence.
- Validate repository files without modifying them or requiring cloud credentials.

## Release Status

[Popo v0.25.0][release record] adds reusable file-manifest, locked-source, and installed dbt package
checks, opt-in Markdown style, and explicit hook/bootstrap operations.  Runnable dbt and Markdown
[consumer examples] demonstrate the new policies through Make, hooks, and CI.  Ordinary checks
remain read-only; setup and network operations require explicit commands.  See the
[repository tools guide] for configuration and adoption boundaries.  Release documentation is
written in released form; tagging, hosted validation, and publication remain separate evidence.

Popo is a pre-1.0 package with alpha development status.  Review the [changelog] and
[release archive] for compatibility changes and release status.  The release badge reports Git tags;
it does not establish successful artifact publication.  The [release archive] records historical
validation gaps and follow-up corrections.  GitHub Release and package-index publication are
separate operations: validated `develop` pushes upload development builds to TestPyPI, while
annotated releases integrated into `main` publish to GitHub and then production PyPI.  See the
[release policy] and [PyPI publication guide].

CI/CD uses a fast GitFlow push/PR baseline and broader package validation on integration PRs, with
shared Python bootstrap and lifecycle actions.  See the [Workflow map] for triggers and the
[release policy] for the separately gated delivery process.

## Features

- [Offline simulator inventory selection](docs/apple-simulators.md) (added in v0.22.0): configurable
  device/type profiles, numeric runtime selection (including hardware-qualified identifiers), and
  read-only JSON reporting without native tools.
- [Apple CI policy and matrices](docs/apple-ci-policy.md) (added in v0.21.0): strict declarations,
  configurable coverage rules, and JSON matrix resolution without native tools.
- [Apple project and resource contracts](docs/apple-contracts.md): configured Xcode relationships,
  source icons/layers, and explicit packaged metadata/privacy agreement, inspected without native
  tools.
- [Release evidence and artifact reports](docs/release-contracts.md): source-bound records,
  compatible worktree fingerprints, and offline Apple signing-report contracts.  A read-only draft
  reporter (added in v0.23.0) emits configured pending evidence without creating files.  A
  captured-artifact reporter (added in v0.24.0) normalizes supplied plists/signing claims with
  explicit policy overrides.
- [Upstream manifest governance](docs/upstream-manifests.md): offline schema, provenance,
  copied-file integrity, intentional customization reviews, and optional local immutable-source
  verification.
- [Apple release identity](docs/apple-release-identity.md) reporting (added in v0.16.0) with exact
  target/configuration selection, numeric normalization, and optional explicit tag comparison;
- Opt-in [Apple metadata checks](docs/apple-metadata.md) (added in v0.15.0) for typed plist
  expectations and explicit Xcode target/configuration settings, rejecting malformed project syntax
  without native tools or value disclosure; shared input reads, including failures, are cached
  within each check.  Extensions added in v0.17.0 cover all declared configurations, typed optional
  expectations, forbidden key patterns, and explicit discovered-file rule coverage;
- Read-only LLVM/Xcode [coverage summaries], with explicit source selections, memory-efficient
  duplicate aggregation, and aggregate Markdown/JSON output; generation does not run tests or impose
  percentage gates (added in v0.14.0);
- Native test-summary acceptance in v0.12.0 and configurable Python/Swift layer boundaries; Python
  module ownership supports flat and `src/` layouts, including modules named `src.py`.  Overlapping
  layers share input reads within a check.  Import policies are indexed per evaluation, retaining
  Python dotted-descendant matching and Swift exact matching.  See
  [result and boundary checks](docs/result-and-boundary-checks.md);
- Opt-in Python and Swift source conventions, documentation contracts, and redacted log checks; the
  v0.13.0 Swift backend distinguishes declarations from imports through Tree-sitter concrete syntax
  without a Swift installation; quoted Python return annotations follow unquoted rules, log-root
  errors stay redacted, and log patterns must be nonblank single-line literals.  Source/log include
  and exclude patterns share root-confinement validation with setting-specific diagnostics.  Shared
  source/log/result inspection yields findings without an intermediate aggregate list; source
  validation reuses its result list across ordered inspection stages.  Callable documentation rules
  are evaluated independently when enabled.  Source guides retain exact selected-path matching.
  Python generator contracts include yields in enclosing-scope definition expressions.  See
  [source and log checks](docs/source-and-log-checks.md) for v0.11.0 scope and configuration;
- Opt-in Swift compiler, package tools-version, and scoped CI declaration checks; see
  [Swift toolchain policy](docs/swift-policy.md);
- Committed Git source inventories in JSON or source-only SPDX 2.3; see [source inventories];
- Local Markdown inline links/images, reference definitions, and heading or explicit HTML anchors,
  including collision-aware suffixes for repeated headings, with undefined full/collapsed labels and
  conflicting definitions rejected.  Angle-wrapped local destinations accept optional double-quoted
  titles, including paths with spaces and fragments.  Malformed URLs and invalid decoded local paths
  are reported without skipping later links.  Fenced/inline code and HTML comments are excluded,
  targets cannot escape the repository, and fragment validation applies only to Markdown; generated
  and vendored sources such as `node_modules` are pruned during discovery;
- Opt-in required-file and configurable header checks in the v0.8.0 release scope; see
  [file policies];
- Language-neutral standalone policy, explicit check profiles, JSON results, and local/CI guardrail
  parity.  Guardrail entry points and profile selection use one configuration snapshot; see the
  [guardrail guide];
- Named remote GitHub Actions references pinned to full commit SHAs, with both YAML suffixes
  discovered in one directory traversal;
- Configurable automation contracts for local workflows/actions, composite steps, and templates;
- Dependency metadata synchronized with requirements or constraints files, including commented pins;
- Opt-in npm root and literal resolved-pin checks for integer lockfile versions 2/3, including
  prerelease/build metadata;
- Python-version policy across package metadata, tool configuration, and workflows, including inline
  and block-list version matrices; and
- Dated changelog entries with ASCII `MAJOR.MINOR.PATCH` release versions.

Guardrail parity keeps reading Make recipes across non-recipe comments, accepting comment-only
separators without allowing them to hide extra commands.  The runnable [consumer examples] cover AWS
CDK (Python only), dbt package integrity, tracked Markdown style, Python, and Swift, each with its
own explicit policy, Make target, local Git hook, and CI workflow.  Shared installed-artifact tests
exercise the actual callers and intentional drift while retaining language-specific dependency and
Python-policy checks.

Python-policy checks report unresolved environment or matrix version references even alongside valid
declarations; package and embedded Ruff settings are validated from the same metadata read.

Popo's PR workflow checks dated changelog entries against versioned release documents and validates
candidate versions on release/hotfix branches.  Hosted required-check configuration is needed to
block merges; see [workflow map] for the validation boundary.

Test modules use scope prefixes (`test_u_`, `test_i_`, `test_e_`, and `test_m_`) to reduce
cross-layer namespace collisions; see [test layout] for discovery and selection.

## Architecture

Local commands, hooks, and CI invoke the same CLI.  It selects the repository root, loads consumer
configuration for checks that need it, and dispatches through native adapters to the relevant
checker.  Checkers inspect repository files and return findings; shared reporting prints text
`PASS`/`FAIL` messages or versioned JSON and returns `0` for successful native checks or `1` for
reported failures.  Text diagnostics stream in check/finding order without a flattened copy;
duplicates and blank messages remain failures.  Invalid command-line arguments are handled
separately by the argument parser.  External actionlint and hosted-audit commands retain their
separate reporting contracts.

Configuration models and loaders live in the `popo.config` subpackage, organized by dependency,
Python-policy, automation, file/header, safety, hosted-audit, guardrail, and selection settings.
Existing `popo.config` imports remain available through explicit package exports.

Keeping command dispatch, configuration, checks, and reporting separate allows reusable validation
without embedding a consumer's build or deployment process.  See [Architecture] for component
ownership and [Design] for compatibility and evolution rules.

## Requirements

- Python 3.13 or 3.14 (`.python-version` selects Python 3.13 for compatible local version managers).
- `packaging>=26.3,<27`, installed automatically with Popo; older versions are not supported.
- `PyYAML>=6.0.3,<7`, installed automatically for YAML-based checks.
- Make and a POSIX-compatible shell for the development targets; see the
  [contributing guide] for Windows setup.
- No cloud account or credentials are required to run repository checks.

## Installation

Choose an existing tag from [GitHub tags] and replace `vMAJOR.MINOR.PATCH` below with that tag.
Installing directly from Git requires Git on PATH:

```console
python -m pip install "popo @ git+https://github.com/Dagitali/popo.git@vMAJOR.MINOR.PATCH"
```

Install from a local checkout into your chosen Python environment:

```console
python -m pip install .
```

For an editable installation with development tools, see [Development](#development).

## Quickstart

Run a command from the repository it should inspect:

```console
popo check-docs
popo explain
popo check-guardrail-parity
popo check-required-files
popo check-file-headers
popo check-python-source
popo check-swift-source
popo check-swift-policy
popo check-logs
popo check-github-actions-pins
popo check-automation-contracts
popo check-repository-safety
popo check-actionlint
popo check-dependency-boundaries
popo check-python-policy
popo check-release-changelog v1.2.3
popo check-all
popo source-inventory --revision HEAD --name Example > source-inventory.json
```

Repository-check and inventory commands accept `--root`.  The `coverage-summary` command (added in
v0.14.0) instead takes an explicit exported report and source-selection patterns; see
[coverage summaries].  The equivalent module entry point is `python -m popo`.

`source-inventory` reads committed Git blobs and reports malformed blob responses without including
raw header text or source bytes in diagnostic messages; see [source inventories].  Hashing uses
read-only buffer views; the complete Git batch remains in memory.

`check-all` defaults to the documentation, action-pin, dependency, and Python-policy checks.
Explicit `checks` or `--profile NAME` replace that selection; see the [guardrail guide] for Swift,
CDK, and other consumers.  Native offline commands accept `--format json`; `popo explain` describes
the selection without running checks.  Release changelog validation is separate and requires the
release version to check.  Automation contracts are included when the consumer explicitly configures
`[tool.popo.automation]`.  Required-file and header checks are enabled only by their consumer
tables.  Repository safety checks are similarly opt-in through `[tool.popo.safety]`; see the
[safety settings reference].  Available since v0.6.0.

File checks retain dangling symlinks for containment checks and report required-file path errors
without skipping later entries.  Header discovery preserves carriage returns, line feeds, and
Unicode in Git filenames.  See the [file policies] guide for discovery and preservation rules.

## Configuration

Consumer policy can live in standalone `popo.toml` or `[tool.popo]` in `pyproject.toml`.  Standalone
policy takes precedence without merging; paths remain relative to the inspected root.  Python
package metadata remains in `pyproject.toml`.  See the [guardrail guide] for language-neutral usage.

```toml
[tool.popo.dependencies]
metadata = "pyproject.toml"
requirements = "requirements/lowest.txt"
mode = "minimum-constraints"

[tool.popo.python-policy]
metadata = "pyproject.toml"
requires-python = ">=3.13,<3.15"
python-version = "3.13"
python-version-file = ".python-version"
ruff-config = "pyproject.toml"
ruff-target-version = "py313"
mypy-python-version = "3.13"
workflow-directory = ".github/workflows"
```

Dependency modes are:

- `minimum-constraints`: every runtime dependency must have a lower bound and matching
  `name==version` constraint.
- `exact`: project dependencies and installer requirements must be semantically identical.

When dependency configuration is absent, `popo` selects the first complete pair: root
`pyproject.toml` with `requirements/lowest.txt`, root `pyproject.toml` with `requirements.txt`, then
`infra/pyproject.toml` with `infra/requirements.txt`.  Detection checks file existence without
parsing contents and stops at the first match.  If no pair exists, the root minimum-constraints
layout remains the default without creating files.

### Automation Contracts

`popo check-automation-contracts --root .` validates parsed YAML, duplicate keys, local
workflow/action input contracts, composite-step structure, template metadata, and immutable remote
references.  Use `--pins-only` to skip input, composite, and metadata checks; parsing and local
target resolution still run.  The older `check-github-actions-pins` command remains available and
also recognizes valid revision-free self references.  Parsed YAML traversal visits shared mappings
once and handles recursive aliases; safety checks retain diagnostics without recursion crashes.  The
traversal stack grows with nesting depth rather than sibling count.  Automation and safety discovery
failures are reported while independent patterns and checks continue.  Orphan template-metadata
discovery failures also retain findings from later directories.

See the [automation settings reference] for command boundaries and validation rules.  Configure
discovery and policy in the consuming repository, without importing Popo internals:

```toml
[tool.popo.automation]
workflow-globs = [".github/workflows/*.yml"]
action-globs = ["actions/*/action.yml"]
template-globs = ["workflow-templates/*.yml"]
yaml-globs = [".github/ISSUE_TEMPLATE/*.yml"]
local-repositories = ["example/automation"]
template-placeholder-refs = ["REPLACE_WITH_RELEASE_SHA"]
```

All settings are arrays of strings.  Only `workflow-globs` has a nonempty default, as shown above;
other settings default to `[]`.  Omitted settings inherit model defaults; explicit empty arrays
remain empty, and malformed supplied values never fall back to defaults.  Patterns are root-relative
and must each match a file.  Use `[]` to disable a category.  Add `.yaml` patterns if used by your
repository.  `yaml-globs` validates syntax only.  Invalid settings, unreadable files, and escaping
paths fail validation.

Local `./` and same-repository `$/` references, plus configured `owner/repository` aliases, resolve
against the current checkout, never against historical or remote commits.  Calls reject
unknown/missing required inputs and literal workflow input type mismatches; expression values are
not evaluated.  Composite actions require names, descriptions, and nonempty steps with exactly one
of `run` or `uses`; `run` steps require shells.  Templates require matching UTF-8 `.properties.json`
files with names/descriptions and valid optional categories/filePatterns; orphan metadata is
reported.

Placeholder refs are exact tokens without whitespace, `@`, or `/`.  Placeholder exemptions apply
only to configured template files referencing existing targets through a configured local alias.
They never exempt ordinary workflows or third-party actions.  Like the existing pin checker, local
and `docker://` references are exempt from SHA pinning.  No commands are executed, sources
rewritten, or network requests made.  Commit existence, container immutability, expression
evaluation, secrets, outputs, and the complete GitHub schema are outside this check; retain
actionlint and hosted tests.  YAML mapping keys must be strings; `on` remains a string, while only
`true` and `false` are interpreted as booleans.

Same-repository references must be nonempty, revision-free paths without traversal.  Native contract
validation checks containment, target existence, and supplied inputs directly without rewriting or
copying source.  GitHub executes `$/` at the running workflow/action revision; Popo inspects the
supplied checkout and does not prove remote or historical revision availability.

`popo check-actionlint --root .` runs an already-installed actionlint against a disposable
compatibility view.  It selects configured workflow/template globs by default, or explicit
root-relative/absolute in-root paths.  For example:

```console
popo check-actionlint --root . --actionlint 'actionlint -color' .github/workflows/ci.yml
```

The view contains only selected automation, referenced local targets, and existing implicit linter
configuration.  Each automation file is read once, and validation and normalization use the same
text snapshot.  Repeated references share one pending entry while retaining last-reference-first
priority.  Real self-reference YAML values become local paths for older actionlint versions; script
text, duplicate-key rejection, source files, and native contract validation are preserved.
Diagnostics on both streams map back to source paths, including when temporary directories use
symlinked paths, and the exact linter exit status is returned.  The command never installs tools or
executes workflow commands; it is separate from `check-all` and requires no consumer schema changes.
It does not make GitHub Enterprise Server support `$/`; that is a hosted-platform limitation.

### Hosted Settings Audit

`popo audit-github-settings --root . --format json` reads explicit `[tool.popo.hosted]` expectations
through authenticated GitHub CLI GET requests.  It checks private reporting, secret scanning/push
protection, labels, default-branch CODEOWNERS, and required check contexts from effective rules plus
legacy protections.  Malformed or parser-depth-limited CLI JSON remains unavailable evidence;
malformed required-check objects cannot establish confirmed absence.  See the [hosted audit guide]
for configuration, exceptions, evidence limits, and exit behavior.  This opt-in command is excluded
from `check-all` and ordinary `make check`; those checks remain offline.

Repository review ownership is declared in [CODEOWNERS](.github/CODEOWNERS), with one default owner
for all paths.  Required code-owner approval depends on hosted branch rules; adding the file does
not enable that enforcement.

## Design Boundaries

All checks are read-only.  `popo` does not deploy infrastructure, modify repositories, or contact
GitHub.  The Markdown checker validates repository-local links only.

Consumer projects own their policy choices, branching model, and deployment lifecycle.  Python- and
GitHub-specific checks are available, but the tool does not require a particular cloud platform.
Passing repository checks does not establish that hosted branch protections are enabled or that a
release has been published.

## Development

From the Popo checkout, create `.venv`, install development dependencies, and run the local quality
gate:

```console
make dev PY=python3.13
make check
```

Use `PY=python3.14` instead when developing with Python 3.14.  Make selects the managed environment
when no virtual environment is active; activation is not required for `make test` or `make check`.
An explicit `PYTHON` override takes precedence.

The root Makefile configures required local `.make/common.mk`, `.make/python.mk`, and
`.make/policy.mk` includes.  [Dagitali/.make](https://github.com/Dagitali/.make) owns the canonical
sources; `.make/upstream.json` records selected module hashes and explicitly unreleased provenance
until a verified tag exists.  Refresh and verify copies using its offline `tools/vendor.py` utility.
Common recipes select project-owned formatting, checks, and builds; the Python module owns safe
environment setup and tool commands.  The policy module dispatches shared documentation, action-pin,
and opt-in hosted checks through `PROJECT_TOOLS_COMMAND`, which defaults to the selected Python
interpreter and `PROJECT_TOOLS_MODULE`.  `SELF_CHECK_COMMAND` defaults to the selected policy
command plus `check-all`, and `PRE_COMMIT_CHECK_TARGETS` defaults to `self-check`; both reject empty
selections.  Popo retains `check` as its default, fail-fast source gates, and separate artifact
layers.  `make test-host` explicitly selects unit, integration, and deterministic repository
meta-tests; packaging and installation tests remain opt-in.  Make consumes local copies without
network access.  Source distributions include all three fragments so their contributor commands
remain usable.

Unit tests mirror every Python module in `src/popo/` under `tests/unit/`, including private helpers
and package initializers.  Its `checks/`, `config/`, and `schemas/` folders correspond to the source
directories.  Focused suites use the normalized source stem and add `_<aspect>`; isolated Make and
workflow-guard behavior lives under `tests/unit/repository/`.  Repository structure, hook
configuration, and workflow policy live under `tests/meta/repository/` and remain in the default
gate.  Its layout check requires a corresponding unit suite for each source module.  Independent
parameterized scenarios and isolated subprocess fixtures keep failures reproducible; see the
[test layout] for selection and shared-fixture conventions.

When optional hooks are installed, the pre-push stage runs `make check-pre-push` (the full local
quality gate).  It does not install dependencies, build distributions, or publish artifacts.

Alternatively, activate your own supported Python environment and install in editable mode:

```console
python -m pip install -e '.[dev]'
make check
```

Since v0.17.2, tool tables in `pyproject.toml` are alphabetized and pytest requires 9.1 or later.
Reusable pytest/Ruff defaults remain separate from repository-specific metadata, discovery, and
policy.

Run `make check` for lint, types, regression tests, and repository-policy checks.  Use `make hooks`
to install optional hooks.  Since v0.17.1, their shared `make check-pre-commit` interface runs
repository policy; pre-push runs the full quality gate.  Python naming hooks cover nested test trees
while excluding shared support modules; hygiene hooks validate JSON and detect leftover conflict
markers.  Use `make check-release` to also build and test the wheel and source distribution in clean
environments.  See the [contributing guide] for Windows paths, environment overrides, network
requirements, and other setup and focused-check targets.

## Support Popo

Help improve Popo through reproducible bug reports, small consumer examples, tests, documentation,
and reviewed contributions.  Use the [support guide] for help and reporting details, the
[security policy] for vulnerabilities, and the [Code of Conduct] for participation standards.

The [roadmap] describes readiness considerations without promising delivery dates or new features.
Consumer adoption is useful evidence when it identifies reusable needs without exposing private
repository data.

## PyPI Publication

The delivery workflow publishes validated `develop` pushes to TestPyPI through Trusted Publishing,
then independently downloads and verifies the published development version.  Its workflow summary
links the source commit and TestPyPI version and records the verification result.  Annotated
releases integrated into `main` publish to GitHub and then production PyPI.  Manual validation and
tagged TestPyPI rehearsals remain available.  Each index requires its own matching publisher
definition; publication uses environment controls rather than enabling variables.  Until the first
approved release is available there, use the Git-tag or local-checkout installation paths above.
After the first PyPI release, the intended installation command is:

```console
python -m pip install popo
```

For isolated CLI use after publication, use `pipx install --python python3.13 popo` or
`uv tool install --python 3.13 popo`.  Both require a supported Python runtime.  See the
[PyPI publication guide] for account setup, first publication, and installer verification.
Production publication follows the reviewed GitFlow release process; see the [release policy].

## License

This project is licensed under the [MIT License].

## Contributing

Code and codeless contributions are welcome.  Follow the [contributing guide] for development,
testing, documentation, hooks, and pull-request expectations.  Reproducible bug reports, usage
feedback, and documentation corrections are useful contributions alongside code changes.

## Documentation

### User Documentation

- [Documentation index]: Guides, scope, and local documentation validation.
- [Configuration reference]: All consumer settings, defaults, and command boundaries.
- [API guidance]: Public interface boundaries and compatibility review.
- [Adoption playbook]: Introduce checks and migrate existing consumer policy with baseline evidence.
- [Architecture] and [Design]: Components, integration boundaries, and configuration-change review.
- [References]: Canonical sources, upstream tooling documentation, and format references.
- [Configuration](#configuration): Consumer repository settings and dependency modes.

### Community Health

- [Contributing guide]: Development workflow, quality gates, and GitHub automation.
- [Issue forms]: Structured bug reports, feature requests, and documentation corrections.
- [Code of Conduct]: Participation and moderation.
- [Security policy]: Sensitive reporting and validation limits.
- [Support guide]: Supported interfaces and versions, help channels, and useful report contents.

Do not include credentials, private repository data, or vulnerability details in public issues.

Popo also uses Dagitali's organization pull request template rather than a local copy.  The
[contributing guide] retains project-specific packaging checks and read-only validation
requirements.  Verify inherited PR-template injection after integration; local checks do not
establish it.

Popo uses Dagitali's inherited organization issue forms and chooser configuration instead of local
copies.  They provide bracketed title prefixes, required bug-report version/environment context,
optional classification, blank issues, and support/security navigation.  Popo's own support and
security policies remain authoritative for this project.  Hosted inheritance must be verified after
the removal of local overrides reaches the default branch; local checks do not prove chooser
behavior.  Retaining a local issue form or `config.yml` would replace the inherited set.

### Maintainer Docs

Shared engineering procedures and blank templates live in Dagitali Engineering; see the
[engineering guidance] for the replacement map and local ownership boundaries.

- [Developer onboarding]: First local checks, repository orientation, and CLI learning path.
- [Test layout]: Test layers, selection, shared fixtures, and artifact boundaries.
- [Testing guide]: Focused checks, dependency boundaries, and installation validation.
- [Agent instructions]: Repository rules for automated coding agents.
- [Workflow map]: CI/CD roles, triggers, and publication boundaries.
- [Learnings]: Shared tooling lessons; Popo-specific recovery notes remain in the contributor guide.
- [Roadmap]: Current foundations and evidence needed for future scope decisions.
- [Branch protection]: Configurable PR routing, required checks, and hosted-setting boundaries.
- [Changelog]: Project change history.
- [Release archive]: Release-aligned scope, compatibility, and validation records.
- [Release policy]: Artifact validation and publication safeguards.
- [Release checklist]: Preparation, validation, and separately authorized tagging and publication.
- [Release playbook]: Evidence and closeout checklist for maintainers.

Dependabot version-update pull requests target `develop` for GitHub Actions, Python dependencies,
and pre-commit hooks.  Security-update pull requests target the default branch.  GitHub reads
`.github/dependabot.yml` from the default branch; merge configuration changes there to activate
them.

Release validation, opt-in GitHub publication, and disposable installation tests are documented in
the [release policy].

Python source checks interpret signature annotations and parameter layout separately from
callable-body documentation requirements, using native AST nodes without executing consumer code.

CLI argument construction is separate from command execution, with fresh parser state and
construction-time root defaults for each invocation.

Markdown anchor validation uses visible link/image labels in linked headings.  One CommonMark parser
is reused per document, with reference definitions kept local; missing anchors still fail and
duplicate headings retain their numbered suffixes.  Angle-wrapped link and image destinations,
including titled links, do not become part of the visible heading anchor.  Each surviving heading
space becomes one hyphen, including repeated spaces left by removed punctuation.  GitHub fragments
such as `#build--matrix` therefore remain valid; an incorrectly collapsed fragment is rejected
unless it names a heading.

Consumer repository checks, explicit GUI-safe hook installation, and disposable bootstrap
verification are described in the [repository tools guide].

[Python support]: #requirements
[agent instructions]: AGENTS.md
[Architecture]: ARCHITECTURE.md
[changelog]: CHANGELOG.md
[Workflow map]: CI-CD-WORKFLOWS.md
[workflow map]: CI-CD-WORKFLOWS.md
[Code of Conduct]: CODE_OF_CONDUCT.md
[contributing guide]: CONTRIBUTING.md
[Branch protection]: CONTRIBUTING.md#protected-branches-and-pr-routing
[release policy]: CONTRIBUTING.md#release-policy
[Release checklist]: CONTRIBUTING.md#release-preparation
[Design]: DESIGN.md
[MIT License]: LICENSE
[roadmap]: ROADMAP.md
[security policy]: SECURITY.md
[support guide]: SUPPORT.md
[Configuration reference]: docs/CONFIGURATION.md
[automation settings reference]: docs/CONFIGURATION.md#automation-settings
[PyPI publication guide]: docs/PYPI.md
[Documentation index]: docs/README.md
[repository tools guide]: docs/REPOSITORY_TOOLS.md
[API guidance]: docs/api/README.md
[coverage summaries]: docs/coverage-summaries.md
[engineering guidance]: docs/engineering.md
[file policies]: docs/file-policies.md
[guardrail guide]: docs/guardrails.md
[hosted audit guide]: docs/hosted-audit.md
[Adoption playbook]: docs/playbooks/adopt-popo.md
[release archive]: docs/releases/README.md
[release record]: docs/releases/v0.25.0.md
[safety settings reference]: docs/repository-safety.md
[source inventories]: docs/source-inventory.md
[consumer examples]: examples/README.md
[References]: https://github.com/Dagitali/engineering/blob/main/REFERENCES.md
[Developer onboarding]: https://github.com/Dagitali/engineering/blob/main/development/onboarding.md
[Learnings]: https://github.com/Dagitali/engineering/blob/main/learnings/python-and-repository-tooling.md
[Release playbook]: https://github.com/Dagitali/engineering/blob/main/playbooks/release.md
[Testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
[CI workflow]: https://github.com/Dagitali/popo/actions/workflows/ci.yml
[CI badge]: https://github.com/Dagitali/popo/actions/workflows/ci.yml/badge.svg?branch=main
[PR gates workflow]: https://github.com/Dagitali/popo/actions/workflows/pr.yml
[PR gates badge]: https://github.com/Dagitali/popo/actions/workflows/pr.yml/badge.svg
[Issue forms]: https://github.com/Dagitali/popo/issues/new/choose
[GitHub releases]: https://github.com/Dagitali/popo/releases
[GitHub tags]: https://github.com/Dagitali/popo/tags
[Python badge]: https://img.shields.io/badge/python-3.13%20%7C%203.14-blue.svg
[license badge]: https://img.shields.io/github/license/Dagitali/popo.svg
[release badge]: https://img.shields.io/github/v/tag/Dagitali/popo?label=release
[test layout]: tests/README.md
