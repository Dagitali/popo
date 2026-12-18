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
| Delivery | GitHub Release must succeed before production PyPI | Manual gates remain pending approval of tag-triggered publication |
| Documentation | Markdown validation stays in the source gate | No Sphinx/Read the Docs configuration or unrelated documentation site added |

No Codecov token, conda release, or cloud deployment was introduced.  CLI/package metadata and
Git-derived versions are unchanged.  The release job and OIDC upload job still consume validated
artifacts without checking out or executing tagged project code.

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
verified earlier in this setup; a later refresh required password confirmation again.  Production
has no pending publisher for project `popo`.  See the [PyPI guide].  Neither project was uploaded
during this task.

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

All three Popo environments (`testpypi`, `pypi`, and `release`) currently have no required reviewers
and no deployment branch policy.  This matches the reference's unrestricted index environments, but
does not fulfill Popo's documented manual-publication setup.  Publication variables remain unset.
Environment policy must be chosen together with the final delivery model.

## Pending Decisions

Automatic approval review blocked switching release-tag pushes from validation-only to automatic
GitHub Release and production PyPI publication.  That change would make a future valid release-tag
push initiate public uploads after validation.  It has not been applied.

The proposed final model is:

1. A pushed annotated `vMAJOR.MINOR.PATCH` tag must belong to `main` history and match the dated
   changelog and built metadata.
2. Build and test one artifact pair, generate the SBOM and checksums, then publish a GitHub Release.
3. Publish those same verified wheel/sdist files to production PyPI using environment `pypi` and its
   saved trusted publisher.
4. Retain manual validation and a separately selected TestPyPI rehearsal.  Prevent replacement of
   existing releases or package files, and keep tags immutable.

This model would remove the two `ENABLE_*_PUBLISHING` variable gates, which are absent from the
reference delivery flow.  Review the proposed change together with environment/tag restrictions
before activation.  It must not run against historical tags as part of this alignment task.

## Validation and Integration

Use `make check`, `actionlint`, and the artifact/installation targets from the [testing guide].
Focused regressions check GitFlow push coverage, PR/merge-queue scope, the shared build phase,
isolated SBOM generation, manual publication guards, tag integrity, and upload checksums.  Hosted
Linux/Windows/Python 3.13 results remain distinct from local Python 3.14/macOS results.

Review changes on `feature/align-etlplus-ci-cd` and integrate through the approved GitFlow process.
No PR, commit, push, merge, release tag, GitHub Release, or package upload is created implicitly.
Recheck publisher identities and environment policies immediately before the first upload.

[workflow map]: ../CI-CD-WORKFLOWS.md
[PyPI guide]: ../docs/PYPI.md
[reference workflows]: https://github.com/Dagitali/ETLPlus/tree/main/.github/workflows
[policy validation]: https://github.com/Dagitali/popo/actions/runs/49261472924
[source validation]: https://github.com/Dagitali/popo/actions/runs/49959756001
[testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
