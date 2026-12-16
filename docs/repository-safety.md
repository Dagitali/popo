<!--
repository-safety.md
popo/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Read-only local safety policy.

Maintainer Notes
- Keep generic checks separate from consumer policy and hosted evidence.
- Do not describe static checks as a sandbox or complete dependency audit.
-->

# Repository Safety

`popo check-repository-safety --root .` requires explicit `[tool.popo.safety]` configuration.
Default `check-all` selection includes it when configured; explicit check lists and profiles can
omit it.  Available since v0.6.0.  Checks read local files only, return one for failures, and never
install packages, execute workflow commands, or change settings.  The [CLI guide] covers other
checks.

- [Configuration](#configuration)
- [Workflow Trust Boundaries](#workflow-trust-boundaries)
- [npm Consistency](#npm-consistency)

## Configuration

```toml
[tool.popo.safety]
workflow-globs = [".github/workflows/*.yml"]
exceptions = []
npm-pairs = [
  { manifest = "source/package.json", lockfile = "locked/package-lock.json" },
  { manifest = "locked/package.json", lockfile = "locked/package-lock.json" },
]
```

All arrays default to empty.  Every workflow pattern must match; include `.yaml`, templates, and
additional paths explicitly.  Paths and resolved symlinks must remain inside the repository.
Unknown keys, malformed configuration, duplicate YAML keys, and unreadable inputs fail.  A discovery
error produces a diagnostic while independent workflow patterns and npm pairs are still checked.

## Workflow Trust Boundaries

`pull_request_target` and `workflow_run` are denied by default because they can create privileged
execution boundaries.  Allow only a reviewed workflow/trigger pair with a nonempty owner, reason,
approver, and quoted ISO expiry date in canonical `YYYY-MM-DD` form (compact and ISO week dates are
rejected):

```toml
[[tool.popo.safety.exceptions]]
workflow = ".github/workflows/triage.yml"
trigger = "pull_request_target"
owner = "responsible-maintainer"
reason = "Reviewed metadata-only triage; no untrusted checkout or artifacts executed"
approved-by = "independent-reviewer"
expires = "2026-11-07"
```

This is a schema example, not an approved exception.  Exact paths only; duplicate scopes, expired
reviews, and unused exceptions fail.  Approval authenticity is a review responsibility.  Review
permissions, secrets, checkout refs, artifact trust, and every action's behavior before approving an
exception.  Do not execute pull-request head code or untrusted artifacts in a privileged context.
Direct pull-request head references in `actions/checkout` also fail in privileged workflows, even
with an exception; indirect checkout and artifact flows still require review.  Expiry uses the UTC
calendar date.

Direct `${{ github.event.pull_request... }}`, issue, comment, or discussion interpolation in `run`
commands fails even with an exception.  Pass needed data through environment variables and quote
shell expansions.  Caller-supplied reusable-workflow command inputs remain intentionally trusted and
are not prohibited.  These bounded checks are not complete taint analysis: indirect expressions,
alternate event contexts, and third-party action behavior require review or a dedicated security
analyzer.

Parsed YAML mappings are visited once even when shared or cyclic aliases are present.  Safety checks
continue past recursive aliases to inspect subsequent scripts and checkouts without duplicate
diagnostics for a shared mapping.  The iterative traversal does not remove YAML-parser limits.

Workflow checkout and run-script observations share one cycle-safe YAML traversal.  Recursive aliases
terminate, shared mappings are inspected once, and identical scripts on separate mappings retain
separate findings.  Trigger, checkout, and script findings keep their established order.

## npm Consistency

Each pair compares manifest name/version and dependency, development, and optional-dependency
specifications against the `packages[""]` root of an npm v2/v3 lockfile.  The `lockfileVersion`
field must be integer `2` or `3`; floating-point and string lookalikes are rejected.  Exact version
pins also require a matching top-level `node_modules` version.  Literal core, prerelease,
build-metadata, and combined prerelease/build pins use exact text comparison; version precedence is
not evaluated.  Configure both the committed manifest and any source manifest copied into its
directory by CI.  This catches fixture drift without reimplementing npm's resolver or implicitly
updating a lockfile.  Findings collected before malformed metadata remain in the report, and an
error in one pair does not prevent later pairs from being checked.

Ranges, peer resolution, workspaces, transitive graphs, and platform-specific optional packages are
not fully validated.  Preserve `npm ci` and runtime fixture checks in hosted CI.  A successful
static check does not prove installation or synthesis succeeds.

[CLI guide]: ../README.md
