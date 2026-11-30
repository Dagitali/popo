<!--
apple-contracts.md
popo/docs

Copyright © 2026 Dagitali LLC. All rights reserved.

Offline, consumer-owned Apple project, asset, and packaged-metadata contracts.

Maintainer Notes
- Keep project identities and product policy in consumer configuration.
- Distinguish static inspection from compilation, signing, and runtime evidence.
-->

# Apple Project and Resource Contracts

`popo check-apple-project` validates Xcode relationships and selected test references. `popo
check-apple-resources` validates configured icons and optional packaged app metadata. Both commands
are offline and read-only: they do not launch Xcode, build/sign apps, boot simulators, fetch
schemas, or change source and artifact files. They accept `--root` and standard `--format text|json`
reporting, with zero for success, one for findings/configuration failures, and two for parser
errors. These optional capabilities were introduced in v0.19.0; an older pinned CLI cannot run these
commands.

Consumer policy belongs in `[tool.popo.apple-project]` and `[tool.popo.apple-resources]`, or
`[apple-project]` and `[apple-resources]` in standalone `popo.toml`. Standalone policy takes
precedence without merging. Tables auto-select their checks only under legacy configured-domain
selection. Explicit check lists and profiles must name the desired commands themselves. Consumers
without these tables keep their existing check selection.

- [Project Relationships](#project-relationships)
- [Resource Contracts](#resource-contracts)
- [Explicit App Inspection](#explicit-app-inspection)
- [Inspection and Support Boundaries](#inspection-and-support-boundaries)
- [Adoption and Test Ownership](#adoption-and-test-ownership)

## Project Relationships

```toml
[tool.popo.apple-project]
project = "Example.xcodeproj/project.pbxproj"
schemes = ["Example.xcodeproj/xcshareddata/xcschemes/*.xcscheme"]
test-plans = ["*.xctestplan"]

[tool.popo.apple-project.targets]
Example = ["Sources"]
ExampleUITests = ["UITests"]

[tool.popo.apple-project.test-sources]
ExampleUITests = ["UITests/**/*.swift"]

[[tool.popo.apple-project.scheme-arguments]]
path = "Example.xcodeproj/xcshareddata/xcschemes/Example.xcscheme"
arguments = ["--disposable"]

[[tool.popo.apple-project.settings-rules]]
target = "Example"
condition = {setting = "SWIFT_ACTIVE_COMPILATION_CONDITIONS", token = "CLOUD_MODE"}
enabled = {INFOPLIST_FILE = "Config/Cloud.plist", StorageMode = "cloud"}
disabled = {INFOPLIST_FILE = "Config/Local.plist", StorageMode = "local"}
```

Project and target membership are required. Scheme, plan, test-source, argument, and settings rules
are optional; when supplied, each source glob must match ordinary input files. Unknown configuration
fields, unsafe paths, duplicate argument rules, and rules for unselected targets fail configuration
validation. Input discovery is sorted and deduplicated, not silently skipped.

The validator follows the root project's native targets, product references, synchronized group
references, and each selected target's actual configuration list. It rejects ambiguous native names
and duplicate configuration names. Conditional rules inspect exact whitespace-separated compilation
tokens, also accepting native string arrays; a partial token match does not select a branch.
Expected build-setting values compare both primitive type and literal value.

Scheme buildable references must resolve to native targets and the configured project; a supplied
BlueprintName must agree. Required test arguments must be enabled within TestAction. Test-plan
target identifiers/names/container references must agree, and duplicate plan targets fail.

For explicitly selected test-source targets, selected and skipped references must name a declared
Swift class/struct/actor and an owned method. Popo's existing Swift syntax parser includes methods
in extensions and excludes text hidden in comments, strings, unrelated types, and nested functions.
This is declaration inspection, not Swift compilation, inheritance resolution, overload matching,
macro expansion, or validation of a test's executable behavior. No consumer Swift is executed.

```sh
popo check-apple-project --root .
popo check-apple-project --root . --format json
```

## Resource Contracts

```toml
[[tool.popo.apple-resources.icon-sets]]
path = "Assets.xcassets/AppIcon.appiconset"
slots = [
  {idiom = "mac", size = "16x16", scale = "1x"},
  {idiom = "mac", size = "16x16", scale = "2x"},
]

[[tool.popo.apple-resources.layered-icons]]
path = "Brand.icon"
minimum-layers = 2
view-box = "0 0 1024 1024"
forbidden-elements = ["image", "text", "script", "style", "foreignObject"]
```

Slot lists are exact consumer expectations, not a built-in Apple design specification. Include all
required idioms, platforms, sizes, scales, and appearances. An appearance has `appearance` and
`value` strings; appearance ordering does not change slot identity. Popo rejects duplicate slots,
missing/extra slots, missing files, unreferenced PNGs, and pixel dimensions inconsistent with size
and scale. Fractional point sizes are supported when scale produces exact whole pixels, without
floating-point rounding. The current PNG contract is deliberately limited to opaque, noninterlaced,
8-bit RGB: other PNG encodings fail rather than being silently misinterpreted. It checks chunk CRCs,
the header, end marker, decoded byte count, and row filter values.

Layered icons use `icon.json` groups/layers and an `Assets/` directory. Paths must reference unique
SVG files, with no missing or extra assets. Every layer must use the configured SVG viewBox and
exclude the configured element names. Event handlers and external resource links are rejected; local
fragment references are permitted. XML document-type/entity declarations are rejected. Inspection
does not render artwork or establish its appearance, readability, branding quality, or platform
acceptance. A source catalog check does not prove that a build packaged those icons.

```sh
popo check-apple-resources --root .
```

## Explicit App Inspection

```toml
[tool.popo.apple-resources.app]
privacy-manifest = "Sources/PrivacyInfo.xcprivacy"
expected = {CFBundleIdentifier = "org.example.product", ITSAppUsesNonExemptEncryption = false}
minimum-os = {keys = ["MinimumOSVersion", "LSMinimumSystemVersion"], expected = "27.0"}
variants = {local = {StorageMode = "local"}, cloud = {StorageMode = "cloud"}}
```

```sh
popo check-apple-resources --root . --app /explicit/Example.app --variant local
```

App artifacts are never discovered or built implicitly. Their explicit directory is a separate read
boundary, so it may be outside the consumer checkout. Both flat iOS and macOS Contents layouts are
supported. Exactly one Info.plist and one packaged PrivacyInfo.xcprivacy must be present at the
supported locations; ambiguity fails rather than selecting whichever is found first.

Configured Info.plist fields compare primitive types and literal values, keeping Boolean false
distinct from integer zero. Every present configured minimum-OS key must match, and at least one
must exist. An explicit variant must be configured and match; otherwise any configured variant may
match. `--variant` without `--app` fails. Privacy manifests are compared structurally with primitive
types retained and dictionary ordering ignored. Source privacy policy still belongs to
`check-apple-metadata`; this command verifies packaged agreement, not the correctness of an app's
privacy disclosures.

Without `--app`, configured icon/layer checks still run and the source privacy plist is inspected,
but no packaged-app claim is made. A policy containing only an app contract requires an explicit
artifact and cannot silently pass through aggregate source checks. Explicit app inspection needs an
app policy; unknown variants fail. App values and raw file contents are not printed.

## Inspection and Support Boundaries

Inputs use root-relative POSIX paths. Absolute paths, traversal, drives, controls, and symlinked
components fail. Required missing files, malformed XML/JSON/plists, duplicate JSON keys, and empty
glob matches fail. Files are read with an eight-MiB bound; decoded PNG rows have a 64-MiB cap and
bounded decompression. These limits fail inspection rather than skipping validation. Inspection is
not an atomic snapshot against concurrent filesystem changes.

The commands run on Popo's supported Python platforms without Xcode, codesign, or simulator
services. They do not validate signatures, entitlements, provisioning, app-store acceptance, runtime
UI/accessibility, live CloudKit behavior, or distribution readiness. Those remain separate, explicit
checks. Signed-export and native orchestration scripts are not moved into these commands.

## Adoption and Test Ownership

The first extraction comes from Taiscora's project/resource validators. App names, group paths,
configuration values, required icon slots, privacy source, and compiled variants remain consumer
policy. Popo reuses its existing OpenStep/Swift readers rather than publishing private parser APIs.
Generic unit, malformed-input, CLI, and installed wheel/sdist tests belong with Popo. Consumers
retain integration tests for their configured contracts and native build/resource behavior.

Stage adoption while preserving the existing immutable policy pin. Test explicit development or
isolated-artifact invocations separately from ordinary gates; never silently replace a pinned CLI
with a sibling checkout or invent an unpublished release reference. After the maintainer publishes a
reviewed compatible release, update the consumer pin, integrate the new commands and explicit
artifact arguments, verify equivalent positive/negative checks, and only then remove redundant local
validators and generic tests. Do not refresh historical release evidence to make the cutover pass.
See the [configuration guide] for normal check selection and the [architecture] for ownership.

[architecture]: ../ARCHITECTURE.md
[configuration guide]: CONFIGURATION.md
