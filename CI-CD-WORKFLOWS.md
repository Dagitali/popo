<!--
CI-CD-WORKFLOWS.md
popo

Copyright © 2026 Dagitali LLC.  All rights reserved.

Workflow roles, triggers, validation layers, and publication boundaries.

Maintainer Notes
- Keep claims grounded in repository sources and preserve consumer-owned policy.
- Link to detailed guidance rather than maintaining competing copies.
-->

# CI/CD Workflow Map

Workflow YAML is authoritative.  This map explains responsibilities without claiming that hosted
branch rules, environment reviewers, or publication settings are enabled.

- [Workflow Overview](#workflow-overview)
- [PR Gates and CI](#pr-gates-and-ci)
  - [PR Gates](#pr-gates)
  - [CI](#ci)
- [Security and Inventory](#security-and-inventory)
  - [Security Checks](#security-checks)
  - [SBOM](#sbom)
- [Disposable Installation Test](#disposable-installation-test)
- [Release Validation and Publication](#release-validation-and-publication)
- [How the Workflows Interact](#how-the-workflows-interact)
- [Required Checks and Local Validation](#required-checks-and-local-validation)

## Workflow Overview

| Workflow | Trigger | Responsibility |
| --- | --- | --- |
| [PR gates] | GitFlow branch pushes, PRs and merge groups targeting `main`/`develop` | Source quality, coverage, optional branch routing, and release records |
| [CI] | PRs and merge groups targeting `main`/`develop`, manual dispatch | Dependency-boundary, distribution, and installation validation |
| [Security] | Manual dispatch | Audit resolved runtime dependencies |
| [SBOM] | Pushes and PRs targeting `main`/`develop`, manual dispatch | Generate a validated dependency inventory |
| [Installation] | Manual dispatch | Exercise disposable installations across platforms |
| [CD] | `develop`/`main` pushes, `v*.*.*` tag pushes, manual dispatch | Publish development builds to TestPyPI and annotated main releases to GitHub, then PyPI |

Python jobs reuse the released [Python bootstrap action] and [Python lifecycle action].  The local
[Python setup action] remains a compatibility wrapper; current workflows use the shared actions
directly.  Existing newer checkout/upload/download pins are retained.  PR routing checks use event
metadata without a checkout or token permissions.  Remote actions are pinned to full commit SHAs,
and jobs declare their required token permissions.

## PR Gates and CI

### PR Gates

PR gates run `make check` and coverage on Python 3.13/3.14 for pushes to `main`, `develop`, and
feature, bugfix, release, hotfix, chore, ci, and docs branch families.  PRs and merge groups
targeting `main`/`develop` run the same baseline.  Routing is skipped for push events.  PR gates
validate `PR_TARGET_RULES`; an unset value imposes no routing restrictions.  Popo does not require
GitFlow branch names.  Merge groups validate configuration and rely on queued PRs for routing
checks.  A separate `Validate release records` job checks that every dated changelog section has an
existing versioned document with the matching heading.  Release/hotfix branches using
`release/MAJOR.MINOR.PATCH` or `hotfix/MAJOR.MINOR.PATCH` (optionally with `v`) must also have their
candidate's dated entry.  Other source names retain the configured routing policy and may accumulate
changes under `Unreleased`.  Merge groups recheck the combined tree's release history and inherit
candidate-version checks from queued PRs.  Release-record checks use a checkout with
`contents: read` and credentials disabled; they never execute release documents or publish.  The
[branch-protection guide] defines required-check activation.

### CI

The source gate in PR gates includes deterministic repository meta-tests.  Broader CI builds and
validates both distribution formats on Python 3.13 and 3.14, exercises both lowest/newest dependency
boundaries, and tests installations on macOS and Windows.  The shared lifecycle build phase runs
`python -m build` and `python -m twine check`; Popo then exercises its own artifact and installation
contracts against those exact files.  Artifact tests on Linux/macOS also exercise the
[consumer examples] for Swift, Python, and Python CDK through Make, an installed Git hook, and each
workflow's command using wheel and sdist installations.  Windows keeps native installed-CLI coverage
and skips these POSIX examples.  Executing the workflow command locally does not establish that the
consumer workflow ran on GitHub.

CI may download dependencies; it does not deploy resources or publish packages.  Local validation
does not establish hosted platform success.

## Security and Inventory

### Security Checks

The manual security job installs runtime dependencies and an isolated auditor, then runs `pip-audit`
without automatic fixes.  Advisory queries disclose dependency names and versions to the service
used by the tool.  Findings are uploaded when available, including after a failed audit.

### SBOM

The SBOM job inventories the installed project, runtime dependencies, and bootstrap tools while
keeping development extras and the generator separate.  It validates CycloneDX output and retains it
as a short-lived workflow artifact.  An inventory is not proof that dependencies are safe.

## Disposable Installation Test

The manual installation workflow builds and tests the selected checkout on Linux, macOS, and Windows
with Python 3.13 and 3.14.  It creates temporary environments and exercises the installed CLI
outside the source tree.  Despite its `deployment-test.yml` filename, it performs no cloud
deployment and does not test an already-published package.

## Release Validation and Publication

For release artifacts, CD verifies an existing annotated release tag, its reachability from the default branch, a matching
dated changelog entry, and the built wheel version.  It validates source, builds both distributions,
tests those artifacts, and produces checksums and an SBOM.

A separate `develop-build` job handles pushes to `develop`: validate the pushed SHA and annotated
Git history, derive a unique public `.dev` version using Git/SCM and run identity, run the source
gate, and test the built distributions.  Only a successful build unlocks `develop-publish`, which
verifies the artifact manifest and uploads to TestPyPI using environment `testpypi`.  This path
needs neither production-enabling variable and has no production upload or GitHub Release step.  Its
build job is read-only; OIDC permission belongs only to its artifact-only upload job.  After upload,
`develop-verify` downloads the exact TestPyPI wheel and checks its checksum, installed version,
dependencies, and CLI.  Its workflow summary records the source commit, development version, package
link, and verification result even when verification fails.  The [PyPI publication guide] covers
version derivation, environment policy, and retry behavior.

For production, `select-release` finds an annotated release tag at the pushed main commit or
validates the pushed version tag's integration into `main`.  Untagged main pushes and tags arriving
before their main commit defer publication.  The complementary GitFlow event completes selection;
the selector never substitutes an older tag.  Production events serialize, and a duplicate event
skips an already-created GitHub Release.  A failed GitHub lookup stops selection.

The selected tag object is pinned and rechecked during the build and before publication.  GitHub
Release creation through environment `release` must succeed before production upload through
environment `pypi`.  No enabling repository variables are needed.  Manual dispatch retains explicit
GitHub/index publication inputs and TestPyPI rehearsal; manual publication must run from the default
branch.  Recover failed uploads through the original run's artifacts.  See the
[PyPI publication guide] for the exact sequence and environment/tag policies.  No workflow creates
release tags.

## How the Workflows Interact

PR routing and CI report independently; success in one does not replace the other.  SBOM generation
is supplementary and follows integration-branch pushes, PRs, or manual dispatches.  Dependency
auditing and disposable installation are explicitly selected workflows rather than prerequisites for
every PR.

Release validation reads the selected tag instead of treating current-branch CI as evidence about
that tag.  Publication jobs consume the artifacts from their successful validation job.  Creating a
workflow file does not enable hosted protection or authorize publication.

## Required Checks and Local Validation

The source contexts remain `check (3.13)` and `check (3.14)` when moving from CI to PR gates.
Retain `Validate release records` and `Guard pull request target` as policy contexts.  Select any
additional required check names from observed hosted results according to the
[branch-protection guide].  Manual security/installation jobs and post-push or release jobs are not
universal PR gates.  Use the [required-check runbook] when coordinating renamed results and hosted
rules.

Run `make check` for the default source gate, `make docs-markdown` for local Markdown links, and
artifact targets from the [testing guide] when needed.  Hosted checks remain distinct from these
local results.

[Python setup action]: .github/actions/setup-python-project/action.yml
[CD]: .github/workflows/cd.yml
[CI]: .github/workflows/ci.yml
[Installation]: .github/workflows/deployment-test.yml
[PR gates]: .github/workflows/pr.yml
[SBOM]: .github/workflows/sbom.yml
[Security]: .github/workflows/security.yml
[branch-protection guide]: CONTRIBUTING.md#protected-branches-and-pr-routing
[release policy]: CONTRIBUTING.md#release-policy
[PyPI publication guide]: docs/PYPI.md
[consumer examples]: examples/README.md
[required-check runbook]: https://github.com/Dagitali/engineering/blob/main/runbooks/update-required-checks.md
[Python bootstrap action]: https://github.com/Dagitali/python-bootstrap
[Python lifecycle action]: https://github.com/Dagitali/python-project-lifecycle
[testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
