<!--
release-contracts.md
popo/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Read-only release evidence, source fingerprints, and Apple artifact reports.

Maintainer Notes
- Keep report inspection separate from native verification and publication.
- Preserve historical source bindings and explicit consumer acceptance policy.
-->

# Release Evidence and Artifact Report Contracts

These opt-in capabilities were introduced in v0.20.0.  They inspect supplied facts without updating
records, generating passing evidence, extracting archives, or running Apple tools.  Older pinned
CLIs cannot run them.  Consumer configuration uses `tool.popo` in `pyproject.toml`, or unprefixed
tables in standalone `popo.toml`, which takes precedence without merging.

- [Release Evidence](#release-evidence)
- [Draft Reports](#draft-reports)
- [Source Fingerprints](#source-fingerprints)
- [Captured Artifact Reports](#captured-artifact-reports)
- [Apple Artifact Reports](#apple-artifact-reports)
- [Selection and Reporting](#selection-and-reporting)
- [Adoption and Verification Boundaries](#adoption-and-verification-boundaries)

## Release Evidence

```toml
[tool.popo.release-evidence]
identity = {appName = "Example", minimumOS = {iOS = "27.0", macOS = "27.0"}}
gates = ["build", "sync"]
variants = {local = ["sync"], cloud = []}
legacy-variant = "cloud"
records = ["Evidence/History/*.json"]
sources = ["Sources", "Tests", "Package.swift"]
artifact-reject = ['placeholder', 'TODO', 'example\.']
```

`check-release-evidence` checks configured records or one exact `--record` path relative to the
consumer root.  Gate names and the gates permitted to be `not_applicable` for each variant are
consumer policy.  All gates must exist; unknown gates fail.  A waived gate must not claim passing
artifacts.  `artifact-reject` contains case-insensitive consumer regular expressions, not built-in
application names or release commitments.

The supported record schemas preserve the existing source-binding format:

- Schema 1 has `schemaVersion`, `appName`, `version`, `build`, `minimumOS`, `status`, and
  `evidence`.  It is historical structure only and cannot satisfy a current source-bound readiness
  request.
- Schema 2 adds `sourceDigest` and passing-gate source bindings.  Schemas 1 and 2 use the configured
  `legacy-variant`; neither may waive gates.
- Schema 3 adds `storageMode`, whose value must name a configured variant.  Only schema 3 can use
  configured `not_applicable` gates.

Versions are numeric `MAJOR.MINOR.PATCH`; builds are positive integers, excluding Booleans.  Record
status is `draft` or `ready`.  Each gate has `status`, nonblank `notes`, and, when passed, a real
`artifact` reference, matching integer `build`, and timezone-bearing ISO timestamp `recordedAt`.
Modern passing gates also require matching `sourceDigest`.  Gate status is `pending`, `failed`,
`passed`, or `not_applicable`.  A ready record cannot contain pending or failed gates.  Validation
checks reference syntax and configured rejection patterns; it does not fetch an artifact or prove
that the referenced acceptance activity happened.

```sh
popo check-release-evidence --root .
popo check-release-evidence --root . --record Evidence/candidate.json \
  --version 1.2.0 --build 7 --variant local --match-source --require-ready
```

`--require-ready` requires one explicit record, expected version/build, expected variant, and
`--match-source`.  It also rejects changes in configured source selections.  This is an evidence
contract check, not release authorization.  Historical/candidate selection, current-build lookup,
report export, and overwrite protection remain the consumer wrapper's responsibility.  The validator
never rewrites a historical fingerprint to match changes.

## Draft Reports

The `release-evidence-draft` reporter (added in v0.23.0) constructs schema-v3 JSON from the existing
`release-evidence` configuration.  All identity inputs are explicit:

```sh
popo release-evidence-draft --root . --version 1.2.0 --build 7 \
  --variant local --source-digest "$SOURCE_DIGEST"
```

The command emits one JSON document to stdout.  Applicable gates start pending; only gates exempted
by the selected configured variant become `not_applicable`.  Notes describe configuration rather
than infer local storage, synchronization, or other deployment semantics.  No gate is passed, no
artifact or timestamp is invented, and even an entirely exempt draft is not a ready release.

The version must have three numeric components, the build must be positive, and the digest must be
64 lowercase hexadecimal characters.  The supplied digest is a claim, not proof of current source
state; obtain it separately through `release-source-fingerprint` and validate source binding when
required.  Variant selection has no implicit default.  Identity metadata and gate policy use
existing standalone/embedded configuration precedence, without merging.

This reporter reads policy only; it does not invoke Git or native tools, inspect existing evidence,
select candidates/history, create files, overwrite reports, or publish.  It is excluded from
aggregate checks and profiles.  Success exits zero; invalid configuration or draft values exit one
with empty stdout and redacted stderr; missing/invalid arguments exit two.  Callers retain explicit
file creation and overwrite protection.  Native capture and signature verification remain outside
Popo; the captured-report command below normalizes supplied observations.

## Source Fingerprints

```sh
popo release-source-fingerprint --root . --format json
popo release-source-fingerprint --root . --require-committed
```

The explicit fingerprint command uses configured Git pathspecs from `sources`.  JSON output is
`{"algorithm":"git-worktree-v1","sourceDigest":"<64 lowercase hexadecimal characters>"}`; text
output is the digest alone.  This reporting command is not an aggregate check.

`git-worktree-v1` preserves the consumer's existing algorithm: Git lists tracked and untracked,
nonignored selected paths; deduplicate and sort their UTF-8 names; hash each name, a NUL byte, an
eight-byte big-endian content length, and exact worktree bytes.  Missing tracked files use the bytes
`<deleted>`.  Staged changes hash worktree bytes, not index blobs.  Changes outside the selection do
not affect the digest or the committed-source check.  Explicit nonempty selections are required.

Git inspection has a 60-second timeout, disables optional index locking and filesystem monitors, and
rejects path listings above 32 MiB.  Files are streamed with a 512 MiB per-file limit, and symlinked
sources are rejected.  File-size/identity/mtime changes detected during hashing fail; this does not
provide an atomic repository snapshot against concurrent changes.  These inspection limits do not
change framing for accepted ordinary inputs.  No tags, records, or Git objects are created or
updated.

## Captured Artifact Reports

The `apple-artifact-report` command (added in v0.24.0) constructs and validates schema-v1 JSON from
captured Info.plist, entitlements, and codesign detail files.  It starts no native tools and does
not verify signatures.  Invoke it only after independently verifying the exact selected artifact:

```sh
popo apple-artifact-report --root . --input-root captured \
  --info Info.plist --entitlements entitlements.plist \
  --signature-details signature-details.log --variant local --signature-verified
```

`--signature-verified` is a required, explicit caller assertion of successful native verification.
The detail log is not proof of that success.  The report retains the supplied claim; an exit-zero
result means the captured claims satisfy effective policy, not that Popo independently authenticated
an artifact.  Keep capture, native verification, artifact association, and retained evidence
together.

Policy comes from the existing `apple-artifact` domain, using normal standalone/embedded precedence.
`--input-root` explicitly selects the captured-file boundary and defaults to `--root`.  Each
filename is root-relative, ordinary, confined, and free of symlink components.  Each file is bounded
to eight MiB.  Expanded report JSON is also bounded to eight MiB before materialization, including
shared binary-plist subtrees and escaped strings.  XML/binary plists preserve JSON-compatible types;
duplicate dictionary keys, nonfinite numbers, and plist-only values such as data or dates fail
rather than being coerced.  Details require UTF-8, exactly one valid signing-team observation, and
no ad-hoc signature marker.

Optional overrides apply to an independent in-memory policy copy:

| Option | Contract |
| --- | --- |
| `--bundle-id` | Replace the declared global expected `CFBundleIdentifier` with a dotted identifier. |
| `--team` | Require the explicit ten-character uppercase alphanumeric signing team. |
| `--cloud-container` | Replace declared container string-array rules for the selected variant only; no rule is invented. |

These options do not override other metadata, entitlement, platform, debug-signing, or signature
requirements.  There are no environment-derived overrides or special variant-name assumptions.  Map
consumer environment variables explicitly at the caller.  No temporary TOML or report file is
created.

Success exits zero with one report JSON document, which can contain private captured metadata and
entitlements.  Treat successful output as private evidence.  Failure exits one with empty stdout and
trusted/value-redacted diagnostics; usage errors exit two.  The command is excluded from aggregate
checks and profiles.  It does not unpack archives, select application bundles, sign, verify native
signatures, write evidence, or publish.  Existing `check-apple-artifact` continues to validate
supplied JSON reports without performing any native verification.

## Apple Artifact Reports

`check-apple-artifact` validates a supplied JSON report of packaged metadata, entitlements, and
signing claims.  **It does not run `codesign`, validate a signature, or authenticate the report.**
The native wrapper must verify the exact artifact first and retain its association with the report.

```toml
[tool.popo.apple-artifact]
# Omit reports to require explicit --report on every direct invocation.
reports = ["Reports/*.json"]
team = "ABCDEFGHIJ" # Optional expected team; a valid team claim is always required.
info = {expected = {CFBundleIdentifier = "com.example.app"}}
entitlements = {not-equal = {"get-task-allow" = true}}

[[tool.popo.apple-artifact.profiles]]
platform = "MacOSX"
variant = "local"
info = {expected = {LSMinimumSystemVersion = "27.0", StorageMode = "local"}}
entitlements = {expected = {"app-sandbox" = true}, forbidden = ["cloud-services"]}
```

An input report has this shape:

```json
{
  "schemaVersion": 1,
  "variant": "local",
  "signature": {"verified": true, "adhoc": false, "teamIdentifier": "ABCDEFGHIJ"},
  "info": {
    "CFBundleIdentifier": "com.example.app",
    "CFBundleSupportedPlatforms": ["MacOSX"],
    "LSMinimumSystemVersion": "27.0",
    "StorageMode": "local"
  },
  "entitlements": {"app-sandbox": true}
}
```

Global and exactly one platform/variant profile must both pass.  The report must claim successful,
non-ad-hoc verification using actual Boolean values and a ten-character uppercase alphanumeric team
identifier.  The expected team is optional.  A report must name exactly one supported platform;
simulator rejection follows the consumer's permitted profiles, not substring matching.

Metadata/entitlement rules support:

- `expected`: typed JSON equality, preserving distinctions between Boolean false and integer zero.
- `forbidden`: keys must be absent, even if their value is empty or false.
- `not-equal`: present values must have the configured primitive/container type and differ from the
  forbidden value.  This rejects ill-typed debug-entitlement claims as well as Boolean true.
- `contains`: required strings must be members of an actual string array, not a substring.

Use separate profiles for platform-specific push keys, local/cloud entitlements, sandboxing, network
access, minimum OS versions, and compiled storage metadata.  No production team, bundle, container,
or cloud configuration is built into Popo.  An explicit `--variant` must match the report.

```sh
popo check-apple-artifact --root . --report Reports/export.json --variant local
```

## Selection and Reporting

Both validators participate in explicit check lists and named profiles.  Configured-domain legacy
selection can auto-select them; consumers using explicit check lists must add them deliberately.  A
domain without configured record/report paths requires an explicit input and cannot silently pass
through an aggregate check.  Empty glob matches, missing files, ambiguous duplicate JSON keys,
symlinked input components, unsafe paths, unreadable data, or inputs above eight MiB fail closed.

Commands accept standard `--root` and `--format text|json` options and use zero for success, one for
findings/configuration failures, and two for parser errors.  Fingerprinting instead emits its
explicit digest document.  Diagnostics omit raw report contents, inspected metadata values, native
stderr, and absolute source paths.  Neither validator has a write/output option.

## Adoption and Verification Boundaries

Implement and test consumer policy before changing the published dependency pin.  Compare
`git-worktree-v1` against the current consumer implementation for actual inputs and regression
fixtures, including untracked files, staged/unstaged changes, and tracked deletions.  Preserve
historical record bytes and identities.  Test profiles and native wrapper wiring independently.

After the maintainer publishes a reviewed compatible release, update the immutable consumer pin,
route only validation/fingerprinting through the public CLI, and remove superseded logic after
parity checks.  Keep native signature checks and archive extraction explicit and separate.  Reject
ambiguous app selections rather than choosing the first discovered bundle.  Preserve existing
consumer environment overrides and report-export safeguards.  Source inspection, evidence claims,
native verification, manual acceptance, and publication are distinct verification boundaries.
