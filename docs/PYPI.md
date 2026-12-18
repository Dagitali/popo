<!--
PYPI.md
popo/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Account setup, artifact validation, and explicit package-index publication.

Maintainer Notes
- Keep account setup separate from repository changes and actual uploads.
- Preserve Git-derived versions, immutable tags, and explicit publication gates.
-->

# PyPI Publication

The workflow automatically publishes validated `develop` pushes to TestPyPI through OIDC Trusted
Publishing.  Production delivery selects annotated releases from `main`, publishes a GitHub Release,
then uploads the same validated packages to PyPI.  Manual validation and TestPyPI rehearsals remain
available.  Account setup and publication are separate maintainer actions.  The configured
distribution name is `popo`; its availability or ownership must be confirmed before the first
upload.

- [Prepare the Accounts](#prepare-the-accounts)
- [Configure GitHub](#configure-github)
- [Delivery Alignment](#delivery-alignment)
- [Publish Development Builds](#publish-development-builds)
- [Rehearse on TestPyPI](#rehearse-on-testpypi)
- [Publish to PyPI](#publish-to-pypi)
- [Verify Installation](#verify-installation)
- [Recover From Failures](#recover-from-failures)

## Prepare the Accounts

1. Sign in to [PyPI], verify your email, and enable two-factor authentication.  Retain account
   recovery codes privately.  Do the equivalent setup on [TestPyPI], which has separate accounts.
2. Confirm that PyPI permits the `popo` project name, or that your account controls it.  A 404 page
   does not establish availability.  Follow the [name guidance] if the name is unavailable.  Stop
   before uploading if it is rejected; a distribution rename also affects metadata lookup, tests,
   installation instructions, and existing Git dependency declarations.
3. Open account **Publishing** at [PyPI publishing] and add a pending GitHub publisher:

   | Field | Value |
   | --- | --- |
   | PyPI Project Name | `popo` |
   | Owner | `Dagitali` |
   | Repository | `popo` |
   | Workflow Filename | `cd.yml` |
   | Environment | `pypi` |

4. On [TestPyPI publishing], add a separate pending publisher with the same owner, repository,
   filename, and project name, using environment `testpypi`.

A pending publisher creates the project on the first successful upload; it does not reserve a name.
For a project that already exists and is owned by your account, configure its publisher through
project **Manage → Publishing** instead.  No PyPI API token belongs in GitHub secrets.  See the
[pending publisher guide] and [Trusted Publishing guide] for the current account interfaces.

## Configure GitHub

In repository Settings, create environments `testpypi` and `pypi`.  The `testpypi` environment must
permit branch `develop` for automatic development uploads and `main` for manual tagged rehearsals.
Production `pypi` and `release` environments must permit branch `main` and version tags (`v*`)
because either GitFlow event can initiate release delivery.  Preserve existing reviewers; if
required reviewers are configured for `testpypi`, development uploads wait for approval rather than
completing unattended.  Configure production approval as described in the [release policy].  These
settings are not created by workflow YAML; confirm they are available and enabled in the repository.

No `ENABLE_*_PUBLISHING` repository variables are required.  Branch/tag routing, validated
artifacts, and the matching environment determine automatic delivery; manual dispatch retains
explicit publication inputs.  Configure the correct project publisher and environment protections
before integrating or pushing a release tag.  A branch-only `main` environment restriction would
block the version-tag event even when its commit is integrated into `main`.

The tagged publication job has `id-token: write` and `contents: read`, downloads the validated artifact
bundle, rechecks the annotated tag object, and verifies SHA-256 values.  Only its wheel and sdist
are copied into the upload directory.  SBOM and checksum files remain GitHub release assets.  The
job does not check out or execute tagged project code.

## Delivery Alignment

The [delivery alignment record] distinguishes local workflow changes from live repository and
publisher configuration.  Source checks run on GitFlow pushes, broader package checks run before
integration, and shared Python actions handle bootstrap and build phases.  These changes preserve
the manual tagged-upload controls below and add a separate development-only TestPyPI path.

Production uses the same GitHub Release-before-PyPI ordering as the reference delivery workflow.
Popo retains annotated-tag validation, immutable release handling, runtime SBOMs, checksums, and
artifact-only publication jobs.  Source validation never receives OIDC publishing permission.

## Publish Development Builds

After this workflow change is reviewed and integrated into `develop`, pushing a commit to that
branch triggers development delivery in `cd.yml`.  A feature-branch push or PR runs its configured
validation but cannot use this delivery path.  This path creates no GitHub Release or Git tag and
never uploads to production PyPI.

The build checks out the pushed commit with full history, verifies its SHA and clean tracked files,
and requires an annotated Git tag in its history.  `setuptools-scm` determines the next release
base.  If the pushed commit is exactly tagged, development builds advance to the next patch base.
The base is also floored at the next patch after the highest annotated stable release tag reachable
from `main`.  This prevents older tag ancestry on `develop` from producing versions behind the
current release; the workflow does not merge branches or move tags.  The public version is
`<base>.dev<run_id * 1000000 + run_attempt>`; for example, a source base of `0.25.1`, run ID
`12345`, and attempt `1` produces `0.25.1.dev12345000001`.  Attempts must be positive and below one
million, giving each run/attempt a distinct version without a `+local` suffix.

The workflow exports `SETUPTOOLS_SCM_PRETEND_VERSION_FOR_POPO` only in this build job so editable
installation, isolated wheel/sdist builds, and artifact tests agree on the generated version.
Release-tag builds continue using their existing Git version rules.  `setuptools-scm` is included in
development tools because the version guard and its offline regressions invoke its API.

Source quality, dependency checks, Twine validation, artifact metadata agreement, and clean-install
tests must pass before upload.  The upload job receives no source checkout: it verifies the checksum
manifest against the build-job digest, verifies both distribution files, and copies only the wheel
and sdist into the upload directory.  Its OIDC identity is `Dagitali/popo`, `cd.yml`, environment
`testpypi`, matching the publisher for TestPyPI project `popo`.

Rerunning the entire workflow builds a new development version.  Rerunning only a failed upload job
uses the original build's artifact name and bytes, even when the workflow attempt counter changes.
Inspect partial uploads before retrying: existing files are not silently skipped or overwritten.
Concurrency serializes delivery for this branch; GitHub may replace an older pending run when
several pushes arrive while another run is active.

The separate `develop-verify` job checks the uploaded version from a clean environment using the
dependency/index separation described under [TestPyPI rehearsal](#rehearse-on-testpypi).  Do not treat a passing
local build as evidence that an index upload succeeded.

## Rehearse on TestPyPI

For the first development trial, review the current feature branch and complete its local and hosted
CI checks.  Merge it into `develop` through the approved GitFlow process, then push `develop`.
No release branch, version bump, or new tag is needed.  Do not push a release tag for this trial:
integrated release tags initiate production delivery.

In **Continuous Delivery (CD)**, confirm that `develop-build`, `develop-publish`, and
`develop-verify` succeed; production selection/build/publication jobs should be skipped.  Record the
development version and workflow URL.  The final job downloads that exact version from TestPyPI,
compares its wheel checksum with the validated artifact, installs it into a temporary environment,
and checks dependencies and both CLI entry points.  Dependencies resolve separately from production
PyPI; only the exact Popo wheel is downloaded from TestPyPI.  A bounded retry handles index
propagation.  The verification job appends a workflow summary with the source commit, exact
development version, TestPyPI package link, and verification result, including failed or skipped
verification steps.  It has neither OIDC publishing permission nor a source checkout.

For an optional tagged rehearsal later, use an existing annotated tag already reachable from
`main`.  Do not create or push a new tag merely to start a TestPyPI rehearsal.  Once the workflow
is on `main`, manually run **Continuous Delivery (CD)** from `main` with:

| Input | Value |
| --- | --- |
| `release_tag` | An existing annotated release tag |
| `publish` | `false` |
| `publish_pypi` | `true` |
| `pypi_repository` | `testpypi` |

Approve an environment request if reviewers are configured.  For a manual installation check,
resolve dependencies from production PyPI, then install the exact TestPyPI version with `--no-deps`
and `--index-url https://test.pypi.org/simple/`.  Avoid combining indexes through `--extra-index-url`.

## Publish to PyPI

Prepare the release through the reviewed GitFlow process, including its dated changelog entry and
release document.  Production requires an annotated `vMAJOR.MINOR.PATCH` tag, matching distribution
metadata, and a commit reachable from `main`.

When `main` is pushed, the selector considers only annotated stable release tags pointing exactly at
that pushed commit.  It never publishes the nearest older tag.  An untagged push succeeds with
publication deferred.  If the annotated tag arrives later, its push selects that release once
integrated into `main`.  Conversely, a tag arriving before `main` defers until the main push.
Multiple eligible release tags at one main commit require explicit manual selection.

Production runs are serialized.  Before building an automatic release, the selector checks GitHub:
an existing GitHub Release makes a duplicate branch/tag event a no-op.  Authentication or network
errors fail closed rather than being treated as a missing release.  This check does not establish
that PyPI publication succeeded; recover failed index uploads in their original workflow run.

The selected tag object is pinned into the build job and rechecked before both destinations.  Source
quality, release records, Twine validation, clean installations, and tag/version agreement must
pass.  The `release` environment gates GitHub Release creation; only its success unlocks the `pypi`
environment and OIDC upload.  Both jobs consume the same checked artifacts.  Existing files and
GitHub Releases are not overwritten, and historical releases are not automatically marked latest.
No job creates or moves tags.

Manual dispatch from `main` remains available: select an existing tag, `publish=true`,
`publish_pypi=true`, and `pypi_repository=pypi`.  Use both publication inputs as `false` for
validation without publishing.  Do not redispatch release creation for an existing GitHub Release;
rerun the original failed upload job instead.  Required environment reviewers still apply.

## Verify Installation

After confirming that the intended version is available from production PyPI, test from a clean
POSIX shell outside the checkout with Python 3.13 or 3.14:

```console
python3.13 -m venv /tmp/popo-install-check
. /tmp/popo-install-check/bin/activate
python -m pip install 'popo==0.25.1'
python -m pip check
popo --version
popo --help
```

For isolated CLI use, verify `pipx install --python python3.13 'popo==0.25.1'` and
`uv tool install --python 3.13 'popo==0.25.1'` in separate disposable tool homes.  Substitute the
actual published version for the example pin.  Repository artifact tests exercise pip, pipx, and uv
installations of local wheel and sdist files; they do not establish a successful index upload.

## Recover From Failures

If authentication fails before uploading, check the owner, repository, workflow filename,
environment, and pending project name.  After correcting account settings, rerun the failed PyPI job
in the same workflow run so it reuses the validated artifacts and successful GitHub Release job.  Do
not redispatch GitHub Release creation for an existing release.

For a partial upload or an existing package file, inspect the uploaded filenames and hashes before
choosing recovery.  No automatic `skip-existing` behavior hides mismatched files.  Do not move a
release tag or replace a published artifact.  Correct package content through a reviewed new
version.  Artifact retention is finite; recover expired runs through an explicitly reviewed
procedure rather than silently rebuilding and replacing published files.

[delivery alignment record]: ../.github/CI-CD-ALIGNMENT.md
[release policy]: ../CONTRIBUTING.md#release-policy
[name guidance]: https://docs.pypi.org/project-management/choosing-a-name/
[pending publisher guide]: https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/
[Trusted Publishing guide]: https://docs.pypi.org/trusted-publishers/using-a-publisher/
[PyPI]: https://pypi.org/
[PyPI publishing]: https://pypi.org/manage/account/publishing/
[TestPyPI]: https://test.pypi.org/
[TestPyPI publishing]: https://test.pypi.org/manage/account/publishing/
