<!--
upstream-manifests.md
popo/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Document offline manifest validation, migration, and review boundaries.

Responsibilities
- Keep provenance, review requirements, and operational authority explicit.

Maintainer Notes
- Preserve local policy, immutable evidence, and read-only validation.
-->

# Upstream Manifests

`popo check-upstream-manifests` is an opt-in offline validator for copied-source provenance, SHA-256
integrity, and intentional local customizations.  Engineering owns the [v2 schema] and
[governance contract]; Popo packages a reviewed copy so validation does not download schemas.

- [Configuration](#configuration)
- [Manifest Contract](#manifest-contract)
- [Source Verification](#source-verification)
- [Migration and Updates](#migration-and-updates)
- [Reporting and Compatibility](#reporting-and-compatibility)

## Configuration

```toml
[tool.popo.upstream]
manifests = [".make/upstream.json"]
include = [".make/*.mk"]
require-pinned = true
```

Standalone `popo.toml` uses `[upstream]` and takes precedence over embedded policy without merging.
Required manifests are distinct literal root-relative paths; coverage globs are optional, but any
configured glob must match inputs.  Selected copied files require manifest coverage.  Unknown policy
keys and malformed selections fail configuration loading.  Pinning defaults to true; only explicit
`require-pinned = false` permits unpublished preparation copies.

The `upstream` table auto-selects this capability under legacy configured-domain selection.
Explicit `checks` lists and named profiles must include `check-upstream-manifests` themselves.
Existing consumers without an upstream table retain their previous checks.  No profile contacts a
service.

```sh
popo upstream validate --root .
popo upstream status --root .
popo upstream check --root .
popo upstream diff --root .
popo check-upstream-manifests --root .
popo check-upstream-manifests --root . --format json
popo check-all --root . --profile governance
```

`validate` checks schema, provenance policy, review dates, coverage, and safe existing paths,
without comparing local file hashes.  `check` and `status` additionally verify local bytes; `diff`
reports expected and observed SHA-256 values for mismatches without printing file contents.  All
four are offline and read-only, use the shared text/JSON result envelope, return zero on success and
one for findings, and accept optional explicit local Git-source verification.  Parser errors return
two.  `check-upstream-manifests` remains the aggregate-check equivalent of `upstream check`;
synchronization is a separate producer operation.

## Manifest Contract

Version 2 requires `$schema`, `schemaVersion`, `upstream`, and a nonempty file list.  Unknown
fields, JSON duplicate keys, unsupported versions, oversized manifests, unsafe paths, symlinked
components, duplicate/case-colliding file ownership, and self-referential entries fail.  Manifest
input is limited to 2 MiB and 10,000 entries.  Files are hashed as bytes; line endings are
significant.  Checks never rewrite source, metadata, reviews, or local Git state.

`upstream.repository` is a credential-free HTTPS repository URL.  `unreleased` requires null
revision and tag.  `pinned` requires a full lowercase Git commit ID and null tag.  `tagged` requires
both a tag and full commit ID; branches and shortened hashes are not pins.  SHA-1 and SHA-256 Git
object IDs are supported.  These declarations alone do not authenticate the repository or source.

Each file has local `path`, source `upstreamPath`, original `upstreamSha256`, and adopted `sha256`.
Local paths are relative to the manifest's parent; source paths are relative to the upstream root.
Hashes are lowercase SHA-256.  The actual local file must match `sha256`.  If the two hashes differ,
a customization record is mandatory; equal hashes must not have one:

```json
{
  "reason": "Retain project-specific configuration",
  "owner": "Platform maintainers",
  "reviewedOn": "2026-11-29",
  "reviewBy": "2027-02-28"
}
```

Review dates must be valid, ordered, and not expired; a future review is rejected.  Renew the review
only after inspecting the actual difference.  Checks emit relative filenames and diagnostic classes,
not copied contents or credential-bearing values.  Only explicit `upstream diff` output includes
expected/observed public SHA-256 values.  Do not put private account paths, financial data, or
tokens in manifests or reports.  File inspection is read-only and rejects detected links; it is not
an atomic snapshot against concurrent filesystem replacement.

## Source Verification

By default, Popo validates declared provenance structure and actual copied bytes offline.  To also
check original bytes against available local Git objects, explicitly supply repository mappings:

```sh
popo check-upstream-manifests --root . \
  --upstream-source 'https://github.com/example/tools=/path/to/reviewed/checkout'
```

Repeat mappings for multiple declared repositories.  Each selected repository needs exactly one
mapping when source verification is requested.  No local path is stored in a manifest.  The checker
reads the exact commit and source blob; a declared tag must resolve to that commit.  Missing
commits, missing blobs, source symlinks, mismatched hashes, and inconsistent tags fail.  Git
replacement objects and inherited Git-directory overrides are disabled; Git operations have bounded
deadlines.  This mode does not fetch, execute copied code, run hooks, apply filters, or modify the
checkout.  Local-object consistency is not remote authentication; source acquisition and trust
remain reviewed operations outside validation.

## Migration and Updates

V1 Make manifests used a `modules` hash map and top-level provenance.  Regenerate exact copies with
the reviewed canonical offline vendor tool, or migrate explicitly after checking recorded hashes.
Move provenance under `upstream`, add the versioned schema identifier, and map each old module to
original/local paths and equal hashes only when bytes really match.  Keep unreleased references
null.  Do not claim HEAD as the identity of uncommitted source files.  For intentional differences,
verify original bytes and add the adopted hash and accountable review record.  Undocumented drift
must fail.

The Make producer emits v2 and refuses to overwrite declared customizations.  Reconcile patches and
review source changes before an explicit copy.  Use Popo for validation; it never synchronizes or
repairs files.  Restore copies, manifests, and compatible policy together when rolling back.

The schema copy bundled in Popo is itself governed by root `upstream.json`.  Its original source is
Engineering; packaged bytes are checked through the same capability.  During coordinated
development, both this schema and Make copies explicitly retain unreleased provenance until approved
canonical commits/releases exist.  This exception does not establish distribution readiness.

## Reporting and Compatibility

Direct, aggregate, profile, and JSON reporting use the normal Popo status model: success is zero,
validation findings are one, and malformed policy is a configuration failure.  Unknown commands in
older Popo versions are not silently supported.  Adding this capability and its schema dependency is
a minor-release candidate; do not amend the historical patch-release record.

Adopt a reviewed immutable Popo revision before adding this command to ordinary CI.  A consumer
pinned to an earlier version may prepare the policy and an explicit future gate, but must report
activation as pending.  Neither local source validation nor a schema file proves hosted enforcement.

[governance contract]: https://github.com/Dagitali/engineering/blob/main/automation/upstream-manifests.md
[v2 schema]: https://github.com/Dagitali/engineering/blob/main/schemas/upstream-manifest-v2.schema.json
