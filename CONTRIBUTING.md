<!--
CONTRIBUTING.md
popo

Copyright © 2026 Dagitali LLC.  All rights reserved.

Contributor setup, validation, packaging, and review workflow.

Maintainer Notes
- Keep commands synchronized with Make and avoid private or local-only references.
- Keep local links and documented behavior consistent with repository sources.
-->

# Contributing Guidelines

Contributions to source code, tests, documentation, and repository automation are welcome through
GitHub issues and pull requests.  By submitting a contribution, you agree that it may be distributed
under this project's [MIT License].

- [Ways to Contribute](#ways-to-contribute)
- [Development Workflow](#development-workflow)
  - [Development Setup](#development-setup)
- [Protected Branches and PR Routing](#protected-branches-and-pr-routing)
  - [Configurable PR Routing](#configurable-pr-routing)
  - [Release Record Gate](#release-record-gate)
  - [Required Checks](#required-checks)
- [Public API and Type Checking](#public-api-and-type-checking)
- [Local Quality Gates](#local-quality-gates)
  - [GitHub Automation](#github-automation)
- [Testing](#testing)
  - [Distribution Validation](#distribution-validation)
  - [Release Preparation](#release-preparation)
  - [Release Policy](#release-policy)
  - [Recovery Notes](#recovery-notes)
- [Documentation](#documentation)
  - [Documentation Synchronization](#documentation-synchronization)
- [Community Standards](#community-standards)

## Ways to Contribute

Useful contributions include:

- Reproducible bug reports with version and environment details;
- Focused feature proposals that explain the underlying need;
- Tests for public behavior and compatibility contracts;
- Documentation corrections, examples, and accessibility improvements; and
- Code, packaging, security, or automation improvements.

Discuss substantial changes in an issue before investing in an implementation.

## Development Workflow

1. Create a focused topic branch from the appropriate integration branch.
2. Install development dependencies and optionally install hooks with `make hooks`.
3. Implement one cohesive change, including tests and documentation when applicable.
4. Run `make check` and address failures rather than weakening the checks.
5. Update the [changelog] for user-visible behavior.
6. Push the branch and open a pull request using the [pull request template].
7. Merge through GitHub after the configured checks and reviews pass.

Popo uses the organization [pull request template] rather than a local copy.  Its generic checklist
does not replace this project's requirements: review `AGENTS.md`, preserve read-only checks and
consumer-independent policy, and run `make test-distribution test-installation` for packaging
changes.  Verify template injection after the local override removal reaches the default branch.

Package versions are derived from Git tags by `setuptools-scm`; do not add or hand-edit a second
version source.  See the [release policy] and [release archive] for release-affecting changes.

### Development Setup

For a first local session, inspect `git status --short`, run `make dev PY=python3.13` (or
`PY=python3.14`), then `make show-venv` and `make check`.  Optional `make hooks` installs local
hooks after setup.  Use `make help` for focused targets.  The shared [onboarding procedure] supplies
planning and review guidance; this section owns Popo's setup.


Create and activate a virtual environment with Python 3.13 or 3.14, then install the project in
editable mode:

```console
python -m pip install -e '.[dev]'
make check
```

Use focused tests while iterating.  Add an `Unreleased` changelog entry for user-visible changes.
Commits should use Conventional Commits.

Alternatively, run `make dev PY=python3.13` (or `PY=python3.14`) to create `.venv` and install the
development extras.  `make setup` aliases `dev`; `make install` installs only the runtime project,
and `make venv` creates the environment without installing the project.  `make show-venv` reports
the selected paths without creating anything.  Override `VENV_DIR` to choose a dedicated directory.
Existing environments are reused only when their Python major/minor version matches `PY`; mismatches
and unusable paths fail without replacing them.  Explicit installation targets may access the
network.

Setup does not activate the environment.  Make honors an explicit `PYTHON` override, then an
activated virtual environment's `python3`, then the managed environment's interpreter when present,
and otherwise `python3` on PATH.  After `make dev`, plain `make test` and `make check` work without
activation or `PYTHONPATH` overrides.  Pytest includes `src` on its import path, and Make prepends
this checkout's `src` to `PYTHONPATH`.  Distribution installation tests remove that override before
testing installed packages outside the checkout.  The Windows Make targets require a
POSIX-compatible shell and Make, such as Git Bash.

## Protected Branches and PR Routing

Use Engineering's [shared branch protection] and [required-check transitions] for the review
baseline and hosted transition procedure.  Popo's rules below remain authoritative.  These documents
and workflows do not activate hosted protections or authorize changing them.  CI post-push
validation names `main`; pull-request and merge-group validation are not restricted to that branch.
Do not infer fixed GitFlow routes or use local branch-finishing commands in place of reviewed pull
requests.

### Configurable PR Routing

The PR gates workflow validates `PR_TARGET_RULES`.  Unset means `{}`: no target restrictions.  Keys
are exact target branches; `head_pattern` is a required Python regular expression matched against
the entire source name.  Optional `same_repository` defaults to false.  Unknown fields or invalid
configuration fail.  Unlisted targets are unrestricted; fork PRs must match the pattern and are
rejected when `same_repository` is true.  An optional GitFlow-like rule for `main` is:

```json
{"main": {"head_pattern": "(release|hotfix)/.+", "same_repository": true}}
```

Merge groups validate configuration and inherit routing checks from queued PRs.  Require the
verified `Guard pull request target` context on affected branches and rerun queued PR checks when
rules change before relying on enforcement.

### Release Record Gate

`Validate release records` runs for PRs and merge groups.  Every dated changelog release requires
`docs/releases/vMAJOR.MINOR.PATCH.md` headed `# Popo vMAJOR.MINOR.PATCH`; duplicate sections and
invalid calendar dates fail.  Use `release/MAJOR.MINOR.PATCH` with GitFlow so its version-tag prefix
produces the intended tag.  Release and hotfix branch names require the candidate's dated entry,
optionally accepting `v` before the version.  The validator also accepts
`release/prepare-MAJOR.MINOR.PATCH` for compatibility; that form is incompatible with GitFlow's
release-finishing tag construction.  Other work may remain under `Unreleased`; these names do not
impose routing restrictions.

The prepared [release-record ruleset] targets `main` and `develop` without bypass actors.  Inspect
its actual enforcement state.  For an authorized activation, cover `refs/heads/main` and
`refs/heads/develop`, require PRs and the verified `Validate release records` context, and retain
existing protections.  Keep bypass empty unless an explicit recovery exception is approved.  Stage
new requirements disabled until successful hosted results are available, then verify a missing
record blocks a representative PR.  Revalidate queued PRs after changes; merge groups check the
combined history.  Local tests do not establish hosted enforcement.

### Required Checks

The fast PR-gates baseline emits `check (3.13)` and `check (3.14)` for source validation.  Broader
CI candidates are distribution builds, four interpreter/dependency-boundary combinations, and
macOS/Windows clean-install jobs.  Choose exact emitted names from successful hosted runs; preserve
current required contexts during edits.  Both CI and PR gates handle `merge_group`.  Verify all
selected contexts report before enabling a queue.  Manual security, installation, publication, and
post-push SBOM jobs are not universal PR or queue gates.  Use the [workflow map] for current
triggers, matrices, and artifacts.

## Public API and Type Checking

Keep reusable checks independent of any one consumer's repository layout, programming language, or
cloud platform.  Review commands, flags, configuration, diagnostics, and exit codes when changing
public behavior.  Add regression tests for compatibility and error handling, and retain read-only
operation.  Names exported through the package root's `__all__` form its intentional package-level
public API; do not treat internal checker modules as a promised consumer API.

The package ships a `py.typed` marker and runs mypy in strict mode.  When contributing Python code:

- Use syntax supported by the minimum Python version declared in `pyproject.toml`;
- Put each function or method parameter on its own line with a trailing comma, except when the sole
  parameter is `self`; parameterless definitions may remain compact;
- Alphabetize public and protected (`_name`) functions within their logical groups when definition
  order has no behavioral effect; preserve initialization and special-method constraints;
- Alphabetize public and protected classes within logical groups, keeping base classes and evaluated
  annotation dependencies before their dependants;
- Use explicit relative imports within `src/popo/`, including sibling and parent-package imports;
- Keep standard-library, third-party, and test imports absolute, with tests importing `popo` by its
  package name;
- Keep imports at module scope unless a documented circular or optional dependency requires
  deferring them;
- Prefer precise boundary types over `Any` and explain unavoidable dynamic boundaries;
- Keep runtime validation for configuration rules that type checking cannot enforce;
- Avoid importing internal modules in examples when the public CLI is sufficient; and
- Add contract tests when changing public commands or configuration.

Run `make typecheck` locally and include migration guidance for intentional breaking changes.

## Local Quality Gates

For vendored files, run `popo upstream check` (or `make check-upstream-manifests`).  Use `popo
upstream diff` for digest drift and `popo upstream validate` for metadata validation.  Follow
[upstream governance](docs/upstream-manifests.md) before changing manifests or schema copies;
validation does not authorize synchronization, release pin updates, or publishing.

`make check` runs Ruff, mypy, the default regression suite, and popo's own repository checks.  `make
self-check` runs just the repository checks.  The default suite does not build distributions or
install dependencies from the network.

Run `make help` to list available targets.  Plain `make` still runs `check`.  Focused policy targets
are `python-policy`, `dependency-policy`, `github-actions-pins`, and `docs-markdown`.  Use
`release-changelog RELEASE_VERSION=x.y.z` for a dated release entry.  `format-check` is read-only;
`fix` applies Ruff fixes, while `fmt` aliases the existing `format` target.  `lint` continues to
check both lint and formatting.

Tool tables in `pyproject.toml` are ordered alphabetically.  Reusable pytest and Ruff defaults
remain separate from package-specific coverage, typing, and build settings.  Pytest requires 9.1 or
later; the development extra already requires >=9.1.1.  Test paths, import paths, artifact opt-ins,
markers, strict typing, and lint exceptions remain repository policy.  A future shared configuration
repository should provide reusable defaults or templates while preserving each consumer's package
metadata and native policy; the entire Python-package configuration is not an application template.

Ruff owns Python formatting.  The compatibility autopep8 hook reads `[tool.autopep8]` in
`pyproject.toml` for its line length and ignores `E203` so it does not undo Ruff's complex-slice
spacing.  Hook arguments contain execution options; repository formatting policy stays in tool
configuration.  Keep the autopep8 and Ruff line-length settings aligned.

Override `PYTHON` to select an interpreter; tool commands such as `RUFF` and `PYTEST` are also
overridable.  Pass focused pytest options with `TEST_ARGS`, for example:

```console
make test TEST_ARGS='-k changelog'
```

Ordinary checks do not create environments or implicitly install development dependencies; only
explicit setup targets do so.

Run `make hooks` to opt into pre-commit hooks.  The generic `make-check-pre-commit` hook calls `make
check-pre-commit`, which delegates to `make self-check` and retains Make's interpreter selection and
source-path handling.  The former `popo-self-check` hook name remains a runnable alias.  The Ruff
hooks use a pre-commit-managed Python environment and retain filename-based checks.  Their
dependency range matches the development extra in `pyproject.toml`.  The first hook run downloads
the upstream hook environment.  Run all hooks manually with `python -m pre_commit run --all-files`.

Shared hygiene hooks validate JSON syntax and duplicate keys and reject conflict markers even
outside an active merge.  These checks inspect selected files without rewriting them.

Common hook definitions can eventually live in a versioned shared repository's
`.pre-commit-hooks.yaml`; consumer configurations would select those hooks and revisions.  Keep
repository-specific branch restrictions, file filters, tool constraints, and native/security policy
in consumer configuration and Make targets.  Popo's generic Make interface retains its own policy
selection rather than adopting another consumer's application checks.  The current hooks remain
local; no shared repository or hook distribution is introduced by this interface change.

The pre-push stage runs `make check-pre-push`, which delegates to the full local `make check` gate
without building distributions or installing tools.  Run it directly, or exercise the hook with
`python -m pre_commit run make-check-pre-push --hook-stage pre-push --all-files`.  The default
manual hook command above selects pre-commit hooks, not the pre-push stage.  Local hooks provide
early feedback and do not replace hosted required checks.

### GitHub Automation

Dependabot may propose updates to `requirements/lowest.txt`, the minimum-version test fixture.
Before merging an accepted pin increase, raise the corresponding `pyproject.toml` lower bound to
match and document the dropped support for older versions.  Dependabot may not update both files
together; complete that alignment in the same pull request.  Run `make dependency-policy` and the
lowest-dependency tests.  CI must continue rejecting mismatched pins and metadata; do not weaken the
consistency check to accept an update.

The [workflow map] describes automation roles and triggers.  The [CI workflow] defines routine
validation; the [release policy] describes artifact validation and optional publication.  CI uses
released shared Python bootstrap/lifecycle actions and validates dependency integrity before checks.
The [Python setup action] remains available for compatibility.  Workflow changes should pass
`actionlint` as well as `make check`.

PR gates report source coverage on GitFlow pushes and integration PRs.  CI additionally tests
lowest/newest runtime dependency boundaries on Python 3.13 and 3.14, reports branch coverage, and
tests both distributions on macOS and Windows.  To exercise dependency boundaries locally, use
separate disposable virtual environments: install `-e '.[dev]'` with
`--constraint requirements/lowest.txt` for lowest, or `--upgrade --upgrade-strategy eager` for
newest, then run `python -m pip check` and `python -m pytest`.  Report package line and branch
coverage with:

```console
python -m pytest --cov=popo --cov-branch --cov-report=term-missing
```

The [SBOM workflow] and [security workflow] define supplementary inventory generation and manual
dependency auditing.  They require network access and do not publish releases.

For tagged artifact validation, optional GitHub publication, and manual disposable installations,
see the [release policy].  Package-index uploads are separately opt-in; see the
[PyPI publication guide].  No cloud deployment is configured.

## Testing

Add tests for observable behavior and validation failures.  Prefer public CLI behavior and stable
diagnostics over incidental implementation details.  Unit tests must not require cloud credentials
or network access.  Keep artifact installations and optional network-dependent checks separate from
the default deterministic suite.

Tests follow the [test layout]: `unit/` covers isolated checks and automation contracts,
`integration/` covers CLI dispatch and reporting, `meta/repository/` covers deterministic repository
structure/configuration, the remaining `meta/` suite covers built artifacts, and `e2e/` covers clean
installations.  Shared fixtures live in `support/`.  Default discovery includes unit, integration,
and repository meta-tests.  Use `make test-unit`, `make test-integration`, or `make test-repository`
for a focused scope; `tests/conftest.py` assigns matching pytest markers.

### Distribution Validation

- `make dist` builds a wheel and source distribution and runs `twine check`.
- `make test-distribution` builds fresh temporary artifacts and checks their contents.
- `make test-installation` builds fresh temporary artifacts and installs each in a clean virtual
  environment, then exercises the CLI outside the checkout.
- `make check-release` runs all checks against the artifacts in `dist/`.

`make build` aliases `dist`; `make test-full` runs the default suite plus both distribution suites.
`make check-pre-push` aliases the existing local quality gate.  Override `PYTHON_DIST_DIR` to change
the build and release-validation artifact directory.  These local targets do not replace CI's
multi-platform and dependency-boundary matrices.

The root Makefile configures local `.make/common.mk`, `.make/python.mk`, and `.make/policy.mk`
modules, then defines Popo-specific policy, test-layer, and distribution commands.  Shared policy
orchestration retains `SELF_CHECK_COMMAND` for `check-all` and `PRE_COMMIT_CHECK_TARGETS` for commit
prerequisites, defaulting to `self-check`.  Empty selections are rejected.  Set configuration before
including these files.  `CHECK_MAKE_FLAGS` preserves fail-fast checks by default; an explicit `-k`
keeps running independent checks while retaining a failing result.  `HOST_TEST_PATHS` keeps
`test-host` scoped to unit, integration, and deterministic repository meta-tests.  `build` still
selects `dist`; neither `check` nor installed hooks build packages implicitly.  Active environments
retain PATH-based interpreter resolution.  `MANIFEST.in` includes local Make fragments in source
distributions; wheels keep their runtime package contents.  These local includes do not fetch or
execute a remote Makefile.  Canonical sources live in
[Dagitali/.make](https://github.com/Dagitali/.make); copy/check them explicitly using its
`tools/vendor.py` utility.  Retain exact upstream headers and `.make/upstream.json` provenance.
Untagged copies remain labeled unreleased until their bytes match an approved existing tag.

The Makefile also exposes `DIST_BUILD_COMMAND` and `DIST_CHECK_COMMAND` for alternative packaging
commands.  `DISTRIBUTION_TEST_PATH` and `INSTALLATION_TEST_PATH` select the standalone test files;
their corresponding `DISTRIBUTION_TEST_ARGS` and `INSTALLATION_TEST_ARGS` default to `TEST_ARGS`
plus the selected path.  Overriding a complete argument variable replaces that default, so include
the intended test path.  The release gate still tests both artifact layers against the same built
artifacts.

Distribution checks require network access for build and installation dependencies.  When reusing
artifacts, provide a directory containing exactly one wheel and one source distribution:

```console
python -m pytest tests/meta tests/e2e --artifact-dir dist
```

Move stale artifacts out of `dist/` before building a new version.  CI builds once and tests those
same artifacts on each supported Python version.  None of these commands publishes a package or
creates a release.

### Release Preparation

1. Review changes since the previous tag, including pending changes intended for the candidate.
   Keep dependency pins and metadata lower bounds synchronized; do not disable their CI check.
2. Move candidate changes from `Unreleased` into a dated `## [MAJOR.MINOR.PATCH] - YYYY-MM-DD`
   changelog section, leaving `Unreleased` available for subsequent changes.  Keep version headings
   unlinked: retain their brackets for release validation, but put per-version document links only
   in the release archive rather than adding version reference definitions to `CHANGELOG.md`.
3. Create `docs/releases/vMAJOR.MINOR.PATCH.md` from the [release notes template] and update the
   [release archive].  Mark the record planned until the release is finalized, and identify any
   compatibility changes and outstanding validation.  The PR release-record gate requires the
   candidate's dated entry on release/hotfix branches and rechecks versioned documents for all dated
   entries.  Feature work may stay under `Unreleased`.
4. Run `make release-changelog RELEASE_VERSION=vMAJOR.MINOR.PATCH`, `make docs-markdown`, and `make
   check-release`.  Use a fresh `PYTHON_DIST_DIR` if existing artifacts belong to another build.
5. Review the final diff and record validation against the exact candidate checkout without
   embedding its commit SHA in Markdown.  Development builds do not prove the eventual tag's version
   or artifacts; complete hosted checks separately.
6. Follow the [release policy] for separately authorized tagging and optional publication.  Never
   move a released tag or treat documentation preparation as authorization to publish.

### Release Policy

Use Engineering's [Python release guidance] for the shared compatibility, artifact, and recovery
procedure.  Popo is pre-1.0/alpha and follows Semantic Versioning: compatible fixes and
documentation or packaging repairs are patch candidates; new optional capabilities are minor
candidates.  Required migration needs explicit compatibility review and release notes (major after
1.0).  Classify complete behavior changes, including stricter validators and dropped runtimes,
rather than file counts.  No fixed deprecation window or stable-line backport commitment is
established.

Versions derive from Git tags through `setuptools-scm`.  CD accepts annotated `vMAJOR.MINOR.PATCH`
tags reachable from the default branch.  Preserve tag identities.  The tagged tree must contain
current packaging, tests, setup action, and its dated changelog entry; a later passing checkout does
not repair an incompatible historical tag.  Validate `make check`, wheel and sdist metadata with
`twine check`, clean installations, and wheel-version matching to the selected tag.

CD builds once and tests those same distributions, produces a validated runtime SBOM and SHA-256
checksums, and retains workflow artifacts for 14 days.  Records belong in the [release archive];
mark untagged candidates planned and record results against the actual candidate.  CLI compatibility
includes commands, flags, configuration, output, and exit codes.  CD generates GitHub Release notes
rather than reading committed records automatically; reconcile published notes with the record.

Pushes to `develop` publish validated development builds to TestPyPI through a separate
branch-scoped build/upload pair.  The `testpypi` environment must allow `develop`; required
environment reviews still apply.  See the [PyPI publication guide] for Git-derived development
versions and retry rules.

Production delivery follows GitFlow: a main push selects an annotated stable release tag at that
exact commit, or defers to its later tag push.  A tag arriving before its main commit likewise
defers.  Selection requires integration into `main`, never substitutes an older tag, and skips an
already-created GitHub Release on duplicate automatic events.  Failed uploads must be resumed in
their original run rather than redispatching release creation.

GitHub Release creation through environment `release` precedes upload through `pypi`.  Configure
their reviewers and allow both `main` and release-tag refs.  No enabling repository variables are
required.  Manual dispatch retains explicit publication inputs and TestPyPI rehearsal; validation
without publication remains available.  Workflow declarations do not configure hosted protections.

Publication jobs receive only validated artifacts, do not execute tagged project code, and verify
the selected remote tag object and checksums.  Existing releases and package files are not
overwritten; historical releases are not automatically marked latest.  See the
[PyPI publication guide] for publisher setup, environment policies, and recovery.  No workflow
creates release tags or deploys cloud resources.

The manual installation workflow builds the selected checkout's wheel and sdist and tests help,
version, passing checks, and failing checks in disposable environments outside the source tree on
Linux, macOS, and Windows with Python 3.13/3.14.  It does not validate a published package, mutate a
consumer repository, or deploy resources.  See the [workflow map] for configured delivery details.

### Recovery Notes

Use the shared [repository incident procedure] with this project's commands and [release policy].
For dependency-policy failures, compare `pyproject.toml` lower bounds with
`requirements/lowest.txt`; the check compares file contents, not installed versions.  For
repository-contract test `KeyError` failures, confirm the intended configuration before restoring a
key or changing the test.  Use `make show-venv` for environment selection and a fresh
`PYTHON_DIST_DIR` for mixed artifacts.  The source-import fallback in `popo.__version__` does not
establish a release artifact's version.  A tagged tree missing its dated changelog needs a corrected
follow-up version; see the [historical changelog failure].  Do not move the original tag or weaken
validation.

## Documentation

Keep prose concise, use descriptive link text, and wrap code, file names, commands, and identifiers
in backticks.  Update nearby examples and cross-references when behavior or public interfaces
change.  Prefer repository-relative links for local documents and authoritative primary sources for
external technical references.

Document public behavior and decision-relevant constraints rather than restating implementation line
by line.  Keep headings in title case, preserve the official capitalization of tools and products,
and keep table-of-contents labels synchronized with their headings.

Update public usage, configuration, tests, and release notes when their source of truth changes.
Keep documentation language- and platform-neutral where the behavior is reusable.  Use reference
links for shared destinations, and run `make docs-markdown` to validate local targets and anchors.
Do not link public guidance to private notes, local-only files, or generated build output.

Maintain release-aligned records under `docs/releases/` using the [release archive] and
[release notes template].  Keep planned candidates distinct from tagged versions and publication
results; update the archive index when adding a record.

Keep reference-link definitions together at the bottom of each document.  Sort them
lexicographically by destination URL or path exactly as written (case-sensitive), then by label as a
tie-breaker.  Preserve destination casing, fragments, and encoding; do not normalize URLs or rewrite
labels merely to sort them.  This convention applies to anchors, relative paths, and external URLs
alike.

### Documentation Synchronization

Verify claims against executable sources before updating the maintained guides:

| Claim | Source of truth | Documentation to review |
| --- | --- | --- |
| Package metadata, dependencies, Python support | `pyproject.toml` | [README], this guide, [test layout] |
| Contributor commands and environment selection | `Makefile` | [README], this guide, [agent instructions], [test layout] |
| CLI behavior, configuration, diagnostics, exit codes | `src/popo/cli.py`, `src/popo/_commands.py`, `src/popo/reporting.py`, `src/popo/config/`, check implementations, and tests | [README], [changelog] |
| Test layers, fixtures, and selection | `tests/conftest.py`, `tests/support/`, pytest configuration | [test layout], this guide, [agent instructions] |
| Workflow triggers, checks, permissions, artifacts | `.github/workflows/`, setup action | [branch-protection guide], this guide, [release policy] |
| Versioning and release validation | `pyproject.toml`, `Makefile`, CD workflow | [release policy], [release notes template], [changelog] |
| Component ownership and design constraints | CLI, configuration, validators, tests | [architecture], [design guidance] |
| Workflow roles and operational lessons | Workflow YAML, tests, incident evidence | [workflow map], [learnings] |
| Help channels and compatibility expectations | Maintainer decisions and public interface contracts | [support guide], [security policy], [Code of Conduct] |

Search for references to a changed command or behavior, then update the smallest set of affected
guides.  Link to existing explanations instead of creating competing copies.  Run
`make docs-markdown` and inspect the diff for stale project names, private data, and unsupported
claims.  This validates local links and anchors, not external URL availability or factual accuracy.

Documentation-only work must not change code, workflow permissions, repository settings, or release
behavior merely to make prose accurate.  Report conflicting evidence and request a separate change
when resolving it requires implementation or external operations.  Workflow files describe intended
automation; they do not prove hosted protections or environments are configured.

## Community Standards

Follow the [Code of Conduct] in project spaces.  Use the public [issue forms] for bugs, feature
requests, and documentation corrections; the [support guide] explains what to include.  Follow the
[security policy] for sensitive vulnerability reports.  Do not include credentials, private
repository data, or vulnerability details in public issues.

[branch-protection guide]: #protected-branches-and-pr-routing
[release policy]: #release-policy
[Python setup action]: .github/actions/setup-python-project/action.yml
[CI workflow]: .github/workflows/ci.yml
[SBOM workflow]: .github/workflows/sbom.yml
[security workflow]: .github/workflows/security.yml
[agent instructions]: AGENTS.md
[architecture]: ARCHITECTURE.md
[changelog]: CHANGELOG.md
[workflow map]: CI-CD-WORKFLOWS.md
[Code of Conduct]: CODE_OF_CONDUCT.md
[design guidance]: DESIGN.md
[MIT License]: LICENSE
[README]: README.md
[security policy]: SECURITY.md
[support guide]: SUPPORT.md
[PyPI publication guide]: docs/PYPI.md
[release archive]: docs/releases/README.md
[historical changelog failure]: docs/releases/v0.1.3.md
[pull request template]: https://github.com/Dagitali/.github/blob/main/.github/PULL_REQUEST_TEMPLATE.md
[onboarding procedure]: https://github.com/Dagitali/engineering/blob/main/development/onboarding.md
[shared branch protection]: https://github.com/Dagitali/engineering/blob/main/governance/branch-protection.md
[learnings]: https://github.com/Dagitali/engineering/blob/main/learnings/python-and-repository-tooling.md
[Python release guidance]: https://github.com/Dagitali/engineering/blob/main/releases/python-packages.md
[repository incident procedure]: https://github.com/Dagitali/engineering/blob/main/runbooks/repository-ci-incident.md
[required-check transitions]: https://github.com/Dagitali/engineering/blob/main/runbooks/update-required-checks.md
[release notes template]: https://github.com/Dagitali/engineering/blob/main/templates/releases/python-package.md
[issue forms]: https://github.com/Dagitali/popo/issues/new/choose
[release-record ruleset]: https://github.com/Dagitali/popo/rules/24320739
[test layout]: tests/README.md
