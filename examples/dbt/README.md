<!--
README.md
popo/examples/dbt

Copyright © 2026 Dagitali LLC.  All rights reserved.

Offline dbt package-integrity consumer with clearly labeled synthetic fixtures.

Maintainer Notes
- Keep the example independently copyable, including hidden files.
- Preserve offline checks and explicit consumer-owned policy.
-->

# dbt Package Guardrail Example

This example checks acquisition metadata and a checked-in installed-package fixture through Popo's
public CLI.  One profile in [consumer policy] combines documentation, required files, action pins,
dbt package integrity, and local/CI invocation parity.

The Git URL `https://example.invalid/travel-analytics.git` and forty-character `a` revision are
fictional fixture values.  The package version, lock, SQL, and source hashes are hand-authored
example data.  They do not identify a real Git commit, downloaded package, or published release.
The source rows are synthetic airport observations.  Do not run `dbt deps` against this URL.

- [Run Locally](#run-locally)
- [Check Before Installation](#check-before-installation)
- [Detect Drift](#detect-drift)
- [Use in CI](#use-in-ci)
- [Adopt With Real Sources](#adopt-with-real-sources)

## Run Locally

Copy this directory, including hidden files, into a disposable directory outside the Popo checkout.
Use Python 3.13 or 3.14, Git, Make, and a POSIX-compatible shell.

```console
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-guardrails.txt
git init
pre-commit install
git add --all
make guardrails
pre-commit run --all-files --verbose
```

The tool requirements pin a public development commit containing these checks.  That pin is an
existing source revision, without a tagged-release or publication claim.  Review it before adoption,
and replace it with a reviewed containing release commit when appropriate.  Installation can access
the network.  The checks themselves inspect local files and do not install tools.

Successful execution returns zero and prints `PASS: all configured repository checks passed`.
Inspect the selected checks with `popo explain --profile guardrails`.  The hook and [CI workflow]
use the same `make guardrails` command.  Bare `popo check-all` retains legacy defaults and does not
select this profile automatically.

The checked-in `dbt/dbt_packages/sample_travel/` tree stands in for installed dependency bytes.  No
dbt adapter, warehouse, dbt executable, credentials, or external data is needed to run Popo.  This
demonstrates package verification; it does not run SQL or establish dbt runtime compatibility.

## Check Before Installation

```console
make metadata
popo check-dbt-package
```

`make metadata` invokes `check-dbt-package --metadata-only`.  It checks the independent approved
repository, revision declaration, lock agreement, lock bytes, and manifest entries without requiring
installed package files.  The full command additionally checks the installed inventory, hashes,
package name, and version.

In your disposable copy, temporarily move `dbt/dbt_packages/sample_travel/` outside the project.
Metadata-only validation still passes; full validation fails for the missing package.  Restore the
original directory before proceeding.  Neither check downloads files or refreshes expected hashes.

## Detect Drift

Change one input at a time in the disposable copy, run `make guardrails`, then restore it:

| Change | Expected Failure |
| --- | --- |
| Change only the revision in `dbt/packages.yml` | Declaration differs from the reviewed Git pin |
| Add a comment to `dbt/package-lock.yml` | Lock bytes differ from the reviewed lock |
| Edit the installed `models/airport_weather.sql` | Installed shared dbt source differs |
| Add an installed `macros/unreviewed.sql` | Installed shared dbt source differs |
| Add a second command to the `guardrails` recipe | Recipe must be exactly the profile invocation |
| Change the hook or CI invocation | Entry points must delegate to `make guardrails` |

The failure column describes the rejected condition.  The public CLI intentionally emits a redacted
`check_dbt: invalid or unavailable contract inputs (ValueError)` diagnostic for these contract
failures instead of exposing parser details or input values.

The reviewed [pin manifest] binds the fixture lock and source bytes.  Do not regenerate hashes
merely to silence a failure.  Review and approve intended changes independently first.

## Use in CI

When copied to a repository root, the [CI workflow] installs the same pinned tools and runs
`make guardrails`.  It is inert under Popo's `examples/` directory.  No workflow is dispatched by
Popo's checker or acceptance tests.

Installed-artifact tests substitute the wheel or sdist under test for the example's Popo pin.  They
execute Make, an installed pre-commit hook, and the workflow step's command locally, and verify
unchanged consumer source bytes.  These tests do not establish hosted CI success, branch protection,
or installation of the example's remote Git pin.  Static parity alone also does not prove hook
installation, absence of skips, or equivalent tool versions.

## Adopt With Real Sources

Replace the fictional URL and revision in independent policy, declaration, lock, and manifest with a
real approved repository and immutable commit.  Acquire dependencies explicitly using your supported
dbt version and adapter.  Review the actual generated lock and installed resources, then record the
expected hashes and independent package identity through review.

Keep metadata verification before dependency acquisition and full verification afterward.  Keep
native dbt parsing, builds, model tests, warehouse behavior, and recovery tests in the consumer.
Checksums establish matching bytes; they do not authenticate a publisher or prove SQL correctness.
See the [repository tools guide] for the supported contract and trust boundaries.

[CI workflow]: .github/workflows/ci.yml
[pin manifest]: config/dbt-pin.json
[repository tools guide]: https://github.com/Dagitali/popo/blob/main/docs/REPOSITORY_TOOLS.md
[consumer policy]: popo.toml
