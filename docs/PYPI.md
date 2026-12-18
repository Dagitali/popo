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

The workflow supports OIDC Trusted Publishing to TestPyPI and PyPI.  It does not upload on tag
pushes.  Account setup and publication are separate maintainer actions.  The configured distribution
name is `popo`; its availability or ownership must be confirmed before the first upload.

- [Prepare the Accounts](#prepare-the-accounts)
- [Configure GitHub](#configure-github)
- [Delivery Alignment](#delivery-alignment)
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

In repository Settings, create environments `testpypi` and `pypi`.  Restrict deployments to `main`
and configure required reviewers for publication.  Configure the existing `release` environment for
GitHub Release approval as described in the [release policy].  These settings are not created by
workflow YAML; confirm they are available and enabled in the repository.

Set repository variable `ENABLE_PYPI_PUBLISHING` to exactly `true` after configuring the publishers.
Production also requires `ENABLE_RELEASE_PUBLISHING=true`.  Keep the PyPI variable disabled until
the package name, publisher identity, and environment protections are ready.

The publication job has `id-token: write` and `contents: read`, downloads the validated artifact
bundle, rechecks the annotated tag object, and verifies SHA-256 values.  Only its wheel and sdist
are copied into the upload directory.  SBOM and checksum files remain GitHub release assets.  The
job does not check out or execute tagged project code.

## Delivery Alignment

The [delivery alignment record] distinguishes local workflow changes from live repository and
publisher configuration.  Source checks run on GitFlow pushes, broader package checks run before
integration, and shared Python actions handle bootstrap and build phases.  These changes preserve
the manual upload controls below.

Tag-triggered GitHub Release and production PyPI publication is a proposed follow-up requiring
explicit approval.  Do not assume a tag push publishes, or enable the two publication variables
before the production publisher and environment controls have been verified.  With manual
publication, environment restrictions must allow the dispatch branch (`main`).  A future tag-based
policy must instead allow release tags; a branch-only `main` rule would reject tag deployments even
when the tagged commit belongs to `main`.

## Rehearse on TestPyPI

Prepare the reviewed changes on a feature branch from `develop`, then use a GitFlow release branch
such as `release/0.25.1`.  Use only the version after `release/`; a name such as
`release/prepare-0.25.1` causes GitFlow to generate the wrong release tag.  Keep v0.25.0 immutable.
Versions remain derived from real annotated Git tags through setuptools-scm.

After review and integration, create and push the annotated release tag using the normal release
process.  Tag pushes validate only.  Once this workflow is on `main`, manually run **Continuous
Delivery (CD)** from `main` with:

| Input | Value |
| --- | --- |
| `release_tag` | The existing annotated tag, for example `v0.25.1` |
| `publish` | `false` |
| `publish_pypi` | `true` |
| `pypi_repository` | `testpypi` |

Approve the `testpypi` environment request.  The run builds and tests the tagged distributions
before uploading.  A real TestPyPI upload is an explicit publication action, not a local test.  For
an installation rehearsal, obtain dependencies from production PyPI, then install the exact TestPyPI
package with `--no-deps --index-url https://test.pypi.org/simple/`.  Avoid combining indexes through
`--extra-index-url` merely to resolve the rehearsal's dependencies.

## Publish to PyPI

Manually dispatch the same workflow from `main`, selecting the reviewed existing tag,
`publish=true`, `publish_pypi=true`, and `pypi_repository=pypi`.  Both enabling variables must be
true.  Approve the `release` and `pypi` environment requests.  Production upload waits for
successful GitHub Release creation in that run; both destinations consume the same validated
artifact pair.

A missing opt-in, enabling variable, or default-branch selection blocks publication.  Existing
GitHub Releases and existing package files are not overwritten.  The workflow does not create tags.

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
