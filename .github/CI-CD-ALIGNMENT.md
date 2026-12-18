<!--
CI-CD-ALIGNMENT.md
popo/.github

Copyright © 2026 Dagitali LLC.  All rights reserved.

Delivery comparison, implemented changes, and remaining activation decisions.

Maintainer Notes
- Keep local changes distinct from live hosted settings and publication evidence.
- Preserve existing review controls and immutable releases.
-->

# CI/CD Alignment

This record compares the [reference workflows] with Popo's delivery configuration, inspected on
December 18, 2026.  The committed reference and pinned action definitions were read from GitHub;
uncommitted reference-checkout changes were excluded.  The [workflow map] remains authoritative for
Popo's local implementation.  Local edits do not change workflows already running on GitHub.

- [Workflow Changes](#workflow-changes)
- [Repository Settings](#repository-settings)
- [Publisher Setup](#publisher-setup)
- [Pending Decisions](#pending-decisions)
- [Validation and Integration](#validation-and-integration)

## Workflow Changes

| Area | Alignment | Preserved Difference |
| --- | --- | --- |
| Fast Feedback | PR gates run source checks on GitFlow pushes and integration PRs/merge groups | One source quality job per supported Python, using Popo's Make gate |
| Broader CI | Distribution, dependency-boundary, and cross-platform tests run on integration PRs/merge groups | Lowest/newest dependencies and both wheel/sdist behavior contracts remain |
| Bootstrap | Same immutable `python-bootstrap` v0.1.3 commit | Compatibility wrapper retained; newer existing checkout/artifact pins retained |
| Build and Inventory | Same immutable `python-project-lifecycle` v0.1.2 commit | Popo's artifact tests, runtime-only SBOM, schema validation, and checksums remain |
| SBOM Triggers | Pushes and PRs targeting `main`/`develop`, plus manual dispatch | Short retention and isolated generator remain |
| Delivery | Validated `develop` pushes publish to TestPyPI; annotated main releases publish to GitHub, then PyPI | Explicit manual validation/rehearsal and immutable artifacts remain |
| Documentation | Markdown validation stays in the source gate | No Sphinx/Read the Docs configuration or unrelated documentation site added |

No Codecov token, conda release, or cloud deployment was introduced.  CLI behavior and tagged
Git-derived versions are unchanged; development tools now include `setuptools-scm` for
development-version derivation and offline tests.  The release job and OIDC upload job still consume
validated artifacts without checking out or executing tagged project code.

## Repository Settings

The following live settings were changed and read back:

- Default workflow token permissions: `read`.
- Workflow permission to approve PR reviews: disabled.
- Secret scanning and secret-scanning push protection: enabled.
- Vulnerability alerts and Dependabot security updates: enabled.

These match the reference repository.  Existing merge methods, branch deletion behavior, admin
bypass settings, and PR review counts were preserved.  `main` requires two approving reviews and
`develop` requires one; both dismiss stale reviews.  Popo's existing code-owner review requirement
on `develop` is retained even though the reference does not require it.

At inspection, required status checks had empty context lists on both branches.  A proposed update
would require the following already-successful contexts, with strict up-to-date checking and the
GitHub Actions app identity (`15368`):

```json
{
  "strict": true,
  "checks": [
    {"context": "check (3.13)", "app_id": 15368},
    {"context": "check (3.14)", "app_id": 15368},
    {"context": "Validate release records", "app_id": 15368},
    {"context": "Guard pull request target", "app_id": 15368}
  ]
}
```

Source contexts were observed successful in [source validation]; policy contexts were observed
successful in [policy validation].  The source job keeps its emitted names after moving to PR gates.
Existing required contexts must be retained if the hosted settings change before activation.

The proposed `PR_TARGET_RULES` repository variable is:

```json
{"main": {"head_pattern": "(?:release|hotfix)/.+", "same_repository": true}}
```

This limits PRs into `main` to this repository's release/hotfix branches.  Other target branches
retain existing routing.  These protected-branch requirements and the routing variable have not been
applied: automatic approval review requires specific authorization for those exact changes.  No
review-count or bypass changes are proposed.

## Publisher Setup

Both indexes must trust owner `Dagitali`, repository `popo`, and workflow filename `cd.yml` for
project `popo`.  TestPyPI uses environment `testpypi`; production uses `pypi`.  TestPyPI was
reverified for project `popo`, repository `Dagitali/popo`, workflow `cd.yml`, and environment
`testpypi` during development-delivery preparation.  Production has no pending publisher for project
`popo`.  See the [PyPI guide].  Neither project was uploaded during this task.

The production `etlplus` project currently has three publisher entries:

| Repository | Workflow | Environment | Assessment |
| --- | --- | --- | --- |
| `Dagitali/ETLPlus` | `cd.yml` | `pypi` | Matches its active publishing workflow |
| `Dagitali/ETLPlus` | `release.yml` | `pypi` | Legacy entry; not changed in this task |
| `Dagitali/popo` | `cd.yml` | `pypi` | Incorrect project binding; grants Popo authority over ETLPlus |

The last entry must be removed from `etlplus`, and the Popo identity must instead be registered for
project `popo` through account Publishing.  Both changes require explicit confirmation before
submission.  All publisher entries were left unchanged during inspection.  OIDC does not require an
API-token secret.

The `testpypi` environment now permits only branch deployments from `develop` and `main`,
verified through the GitHub API.  It has no required reviewers.  The `pypi` and `release`
environments remain without required reviewers or deployment branch policies; production approval
controls remain a separate setup decision.  Publication variables remain unset and are no longer
consumed by either delivery path.  Production environment policies must permit both `main` and
version-tag refs.  The development path verifies the exact uploaded wheel from TestPyPI in a
clean environment after publication, without publishing permissions.

## Pending Decisions

Automatic production delivery was subsequently explicitly authorized and implemented on the feature
branch.  Main pushes select only an annotated stable release tag at that exact commit; untagged
pushes defer to the complementary tag event.  Tag pushes require integration into `main` and defer
when the main push has not arrived.  Serialized automatic runs skip existing GitHub Releases, while
failed uploads are resumed in their original run.  The two enabling-variable gates have been
removed, matching the reference's environment-based delivery controls.

Publisher cleanup and environment approval/tag policies remain hosted setup work.  No historical tag
was pushed or published during this implementation.  Protected-branch required checks and PR-routing
changes described above remain separate pending decisions.

## Validation and Integration

Use `make check`, `actionlint`, and the artifact/installation targets from the [testing guide].
Focused regressions check GitFlow push coverage, PR/merge-queue scope, the shared build phase,
isolated SBOM generation, manual publication guards, tag integrity, and upload checksums.  Hosted
Linux/Windows/Python 3.13 results remain distinct from local Python 3.14/macOS results.

The CI-stage alignment was integrated into `develop`.  Review development-delivery changes on
`feature/publish-develop-to-testpypi` through the approved GitFlow process.  No PR, commit, push,
merge, release tag, GitHub Release, or package upload is created implicitly.  Recheck publisher
identities and environment policies immediately before the first upload.

[workflow map]: ../CI-CD-WORKFLOWS.md
[PyPI guide]: ../docs/PYPI.md
[reference workflows]: https://github.com/Dagitali/ETLPlus/tree/main/.github/workflows
[policy validation]: https://github.com/Dagitali/popo/actions/runs/49261472924
[source validation]: https://github.com/Dagitali/popo/actions/runs/49959756001
[testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
