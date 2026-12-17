<!--
apple-ci-policy.md
popo/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Read-only Apple CI policy and matrix adoption guide.

Maintainer Notes
- Keep declaration validation separate from native execution and output writes.
- Use fictional examples and preserve independent version boundaries.
-->

# Apple CI Policy and Matrices

Added in v0.21.0, this capability provides `check-apple-ci-policy` and `apple-ci-matrix`.  Neither
command invokes Apple tools, starts simulators, downloads runtimes, modifies files, nor writes
GitHub environment outputs.  Validation works on non-Apple hosts.  It checks declarations, not
whether the requested Xcode, devices, or runtimes exist on a runner.

- [Configuration](#configuration)
- [Validation Rules](#validation-rules)
- [Commands and Output](#commands-and-output)
- [Staged Adoption](#staged-adoption)

## Configuration

Use standalone `popo.toml` or embedded `[tool.popo]` settings.  Standalone configuration takes
precedence without merging.  Keep versions and selections in a single declaration file, and keep
consumer rules in Popo configuration.  No coverage group, simulator profile, or version is implicit.

```toml
[tool.popo]
checks = ["check-apple-ci-policy"]

[tool.popo.apple-ci-policy]
policy = "Config/apple-ci.toml"
swift-version-file = ".swift-version"
simulator-profiles = {compact = "iOS", tablet = "iOS", dual = "iOS"}

[tool.popo.apple-ci-policy.generic-selectors]
host = {platform = "macOS", profile = "host"}
sdk = {platform = "iOS", profile = "generic"}

[tool.popo.apple-ci-policy.groups.compile]
coverage = "compile"
generic-selectors = ["host", "sdk"]
allow-runtime = false

[tool.popo.apple-ci-policy.groups.verify]
coverage = "daily"
expanded-coverage = "compatibility"
generic-selectors = ["host"]
allow-runtime = true
```

The referenced declaration file contains only these four top-level fields/tables:

```toml
minimum-macos-version = "26.0.1"
xcode-version = "26.2"

[runtimes]
current = "26.2"
minimum = "26.0"
dual = "26.1"

[coverage]
compile = ["host", "sdk"]
daily = ["compact:current", "tablet:current", "host"]
compatibility = ["compact:minimum", "dual:dual", "tablet:current", "host"]
```

`.swift-version` contains a numeric release such as `6.2.1`.  Host minimum, Xcode, compiler,
simulator versions, and application deployment targets remain independent.  This feature reads no
deployment settings.  The existing Swift-policy check separately checks compiler declarations across
manifests and workflows; use both checks when both contracts matter.

## Validation Rules

- All configuration fields are explicit; unknown fields and invalid types are rejected.
- Names start with an ASCII letter and contain only letters, digits, underscores, or hyphens.
- Paths must be literal repository-relative files.  Symlink components, path traversal, and files
  larger than eight MiB are rejected.
- Versions require numeric `major.minor` or `major.minor.patch` syntax without leading zeroes.
  Runtime aliases are nonempty, named mappings; the compiler file permits surrounding whitespace.
- Generic selectors and simulator profile names must be disjoint.  Each group explicitly permits its
  generic selectors and whether `profile:runtime-alias` selections are allowed.
- Every coverage array must be referenced by a group, nonempty, and valid, including inactive
  expanded variants.  Shared arrays must satisfy every referencing group.
- Duplicate resolved rows are rejected, including aliases resolving to equivalent versions such as
  `26.2` and `26.2.0`.  Distinct profiles remain distinct, even at the same runtime version.
- Expanded mode uses the explicit `expanded-coverage` mapping.  Groups without it retain ordinary
  coverage; there is no suffix-based inference.

## Commands and Output

```sh
popo check-apple-ci-policy --root . --format json
popo apple-ci-matrix --root .
popo apple-ci-matrix --root . --expanded
```

The check uses standard check-result reporting and may be selected in `checks`, a named profile, or
legacy configured-domain selection.  It always validates all variants.  `apple-ci-matrix` is
excluded from check profiles and emits JSON only:

```json
{
  "versions": {
    "minimum-macos-version": "26.0.1",
    "xcode-version": "26.2",
    "swift-version": "6.2.1"
  },
  "matrices": {
    "compile": [
      {"platform": "macOS", "profile": "host", "os": ""},
      {"platform": "iOS", "profile": "generic", "os": ""}
    ],
    "verify": [
      {"platform": "iOS", "profile": "compact", "os": "26.2"},
      {"platform": "iOS", "profile": "tablet", "os": "26.2"},
      {"platform": "macOS", "profile": "host", "os": ""}
    ]
  }
}
```

Rows retain declaration order and original version spelling.  Generic selectors carry empty `os`
strings.  Dictionary order is not an API guarantee.  Success returns zero; invalid configuration or
declarations return one with trusted diagnostics.  Matrix errors emit no partial stdout document.
Argparse usage errors return two.  Failures do not echo input contents or absolute paths.

For source development, `make apple-ci-policy CHECK_ROOT=/path/to/consumer` runs the focused check.
Do not add this target to a repository's default gate without configuring the domain.  The normal
unit/integration and installation CI jobs exercise this capability without native tools.

## Staged Adoption

1. Configure a preview profile containing only `check-apple-ci-policy`; retain current active checks
   and the published dependency until a release containing these commands is available.
2. Invoke the development CLI explicitly outside the consumer environment.  Compare both ordinary
   and expanded JSON matrices with the current resolver, including ordering and distinct layouts.
3. After publication, review and pin the immutable release commit.  Enable the check in local Make
   gates and CI before replacing the resolver.
4. Replace duplicated validation with a subprocess call to the public `apple-ci-matrix` CLI.  Keep
   writing `GITHUB_OUTPUT` in the consumer adapter: export versions directly, and serialize each
   matrix array compactly under its group name.  Check subprocess status and parse the entire JSON
   result before opening the output file.  Do not import private package modules.
5. Keep toolchain selection, simulator inventory, runtime preparation, native test execution,
   artifact collection, workflow-specific outputs, and synchronization outside Popo.

Use a configured Python environment on non-Apple policy jobs as well as Apple jobs.  Do not rely on
a system Python having Popo installed.  This staged approach avoids making an active workflow depend
on an unpublished command or interpreting declared runtime versions as availability evidence.
