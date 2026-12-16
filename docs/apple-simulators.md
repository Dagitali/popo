<!--
apple-simulators.md
popo/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Read-only simulator inventory selection and staged adoption.

Maintainer Notes
- Keep native inventory capture, preparation, and booting outside selection.
- Use fictional profiles and distinguish metadata from live readiness.
-->

# Apple Simulator Inventory Selection

The `apple-simulator-select` command (added in v0.22.0) selects from supplied CoreSimulator JSON.  It
runs on non-Apple hosts and never invokes native tools, discovers devices, downloads runtimes,
creates simulators, boots devices, or writes files.  Inventory availability is a claim in the
supplied data, not proof of current readiness.

- [Configuration](#configuration)
- [Input and Output](#input-and-output)
- [Staged Adoption](#staged-adoption)

## Configuration

Use standalone `popo.toml` or embedded `[tool.popo.apple-simulators]` settings.  Standalone policy
replaces embedded settings without merging.  Profile names are explicit; there are no built-in phone,
tablet, platform, or release assumptions.

```toml
[tool.popo.apple-simulators.profiles.compact]
platform = "iOS"
minimum-version = "26.0"
maximum-version-exclusive = "27.0"
name-prefix = "Phone"
exclude-prefixes = ["Phone Duo"]
exclude-contains = ["Max", "Plus"]
runtime-order = "latest"

[tool.popo.apple-simulators.profiles.wide]
platform = "iOS"
minimum-version = "26.0"
name-prefix = "Phone"
contains-any = ["Max", "Plus"]
exclude-prefixes = ["Phone Duo"]
runtime-order = "name-first"
```

`platform`, `minimum-version`, `name-prefix`, and `runtime-order` are required per profile.  The
exclusive maximum is optional.  Name matching uses case-sensitive literal prefixes/substrings, with
no regular-expression or shell evaluation.  Empty optional matcher arrays impose no condition;
nonempty `contains-any` requires at least one matching fragment.  Exclusions always apply.  Unknown
settings, duplicate matcher entries, invalid profile names, control characters, unsupported version
syntax, and empty/reversed ranges fail with redacted diagnostics.

`latest` first chooses the newest numeric runtime, then the least name/identifier.  `name-first`
chooses the least name/identifier across allowed runtimes for compatibility with existing selectors.
It does not imply the latest runtime.  Remaining supported-type ties use numeric runtime, then
runtime identifier.  Input object/list ordering never resolves identity ambiguity.  Keep layout
distinctions in consumer policy; device names alone do not establish screen dimensions.

## Input and Output

```sh
popo apple-simulator-select --root . --inventory inventory.json --profile compact --os 26.10
popo apple-simulator-select --root . --inventory - --profile wide --kind device-type --os 26.10
```

Files must be confined root-relative ordinary files without symlink components.  `--inventory -`
reads standard input.  Both forms are bounded to eight MiB, require UTF-8 JSON objects, and reject
duplicate keys, non-finite numbers, and numeric overflow.  There is no implicit inventory capture.

Device selection accepts a `devices` object keyed by CoreSimulator runtime identifiers.  Relevant
entries require nonblank names, canonical hyphenated UUIDs, and boolean `isAvailable` values.  If a
`runtimes` array is supplied, each relevant device runtime must have consistent identifier/version
metadata and boolean availability.  Valid, explicitly unavailable devices may reference removed
runtimes absent from that array; available devices still require matching metadata.  Unavailable
devices or runtimes do not match.  Duplicate device UUIDs fail, including case variants.  Unrelated
platform entries are not interpreted as candidates.

Runtime identifiers may include a hardware qualifier, such as `iOS-26-2-iPhone19-4`.  Selection
compares only the numeric release (`26.2`) and preserves the full identifier in output and metadata
lookups.  Qualifiers contain an alphabetic hardware family, a positive model number, and a numeric
variant; arbitrary suffixes remain invalid.  Supplied version metadata must still agree with the
release in the identifier.  Qualified and ordinary runtimes remain distinct inventory identities.

`--kind device-type` reads available `runtimes` and their `supportedDeviceTypes` arrays.  Types
require names and CoreSimulator device-type identifiers.  Duplicate identifiers within one runtime
fail; the same supported type may legitimately occur across different runtimes.  This lookup supports
consumer-owned preparation without fabricating UUIDs for types or creating any device.

A two-component `--os` request selects exactly that minor family, including patches.  A three-part
request selects exactly that patch.  Both must intersect the profile's permitted version range.
Omitting `--os` uses the profile's explicit runtime ordering.  Numeric comparison keeps `26.10` after
`26.2`; prefix matching is never used for version selection.

Successful device output contains only `kind`, `name`, `platform`, `runtime`, `os`, and `udid`.
Device-type output uses `identifier` instead of `udid`.  Extra inventory fields, including data/log
paths, are not returned.  Selected names and identifiers may still be private: retain inventories and
selection results as local diagnostics rather than committing them as public evidence.

Success returns zero with one JSON document.  No match returns one with empty stdout.  Explicit
`--allow-empty` instead returns zero with JSON `null` for a valid lookup with no match; malformed
input still fails.  Preparation callers should use that distinction rather than interpreting every
error as permission to download or create a device.  Usage errors return two.  Diagnostics never echo
inventory contents, configured values, or absolute input paths.

The command is a standalone reporter, excluded from aggregate check profiles.  It does not append
GitHub environment outputs or authenticate inventory freshness.

## Staged Adoption

1. Declare consumer profiles without changing the active published dependency or native scripts.
2. Capture synthetic inventories and invoke the development public CLI explicitly.  Verify exact
   requests, missing matches, numeric ordering, distinct layouts, and legacy tie-breaking.  Use
   `name-first` where compatibility requires it; do not silently change existing runtime policy.
3. After a containing release is published, pin its reviewed immutable commit and replace duplicated
   selection with public CLI calls.  Never import private package modules from consumers.
4. Keep native inventory capture, downloads, creation, boot/readiness checks, environment variables,
   and job-output writing in consumer adapters.  Validate input before mutation, preserve native
   failures, and use supported-type selection for explicitly requested preparation.
5. Retain consumer integration/preparation tests.  Move exhaustive generic JSON, profile, version,
   duplicate-ID, and deterministic-selection tests into Popo.

The normal source and installed-package CI suites exercise selection on captured JSON without native
tooling.  Those tests do not establish hosted Xcode availability, actual simulator booting, or
platform-specific preparation success.  Native orchestration remains separately tested.
