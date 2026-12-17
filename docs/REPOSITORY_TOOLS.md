<!--
REPOSITORY_TOOLS.md
popo/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Consumer-selected repository checks and explicit setup operations.

Maintainer Notes
- Keep consumer identities and supported workflows in caller policy.
- Keep write/network operations outside check-all.
-->

# Repository Tools

These commands replace copied consumer checkers.  Policies may be embedded under `tool.popo` in
`pyproject.toml`, or placed at the top level of `popo.toml`.  The main CLI is the supported consumer
interface; checker modules remain implementation details.

- [Read-Only Checks](#read-only-checks)
- [Consumer Configuration](#consumer-configuration)
- [Explicit Operations](#explicit-operations)
- [Adoption and Evidence](#adoption-and-evidence)

## Read-Only Checks

| Command | Contract |
| --- | --- |
| `popo check-docs` | Existing link/anchor checks plus opt-in tracked Markdown style |
| `popo check-file-manifest` | Version-1 file hashes, safe paths, and optional independent references |
| `popo check-uv-sources` | Approved PyPI sources, HTTPS artifact hosts, SHA-256 bytes, and declared immutable Git pins |
| `popo check-dbt-package` | Approved Git identity, declaration/lock agreement, and reviewed installed dbt source bytes |

The three new checks are explicitly selectable in `checks` or a named profile; configuring
repository operations does not implicitly execute them.  Use
`check-file-manifest --reference /other/checkout` to compare an independent manifest as well as its
files.  A local hash pass alone does not prove cross-repository parity, publisher identity, or
authenticity.

`check-dbt-package --metadata-only` verifies acquisition inputs before dependency setup.  The full
check also rejects linked packages, unexpected SQL/macros/seeds, and changed project identity.
Checkers do not download packages, synchronize environments, or refresh hashes.

Markdown style is opt-in and inspects Git-tracked `*.md` files.  The Title Case parser handles
CommonMark headings, inline code, and bounded YAML frontmatter.  Consumer brands preserve official
casing.  Reference ordering is case-sensitive by destination then label; footer placement and
case-insensitive duplicate labels are checked for single-line reference definitions recognized by
CommonMark.  Multiline definitions and cross-repository label naming require separate review.  The
existing link checker retains its documented syntax limitations.

The independently copyable [dbt example] exercises metadata-only and full installed-package
validation with synthetic fixtures.  The [Markdown example] demonstrates tracked style policy,
deliberate failures, and the same Make/hook/CI invocation contract.

## Consumer Configuration

```toml
[tool.popo.docs-style]
title-case = true
brands = ["ExampleDB", "dbt"]
reference-order = true
reference-footer = true

[tool.popo.repository-tools]
manifest = "config/file-contract.json"
commit-probe = "CHANGELOG.md"
immutable-inputs = ["pyproject.toml", "uv.lock", "dbt/packages.yml", "dbt/package-lock.yml"]

[tool.popo.repository-tools.git-sources]
policy_tools = "https://example.com/policy-tools.git"

[tool.popo.repository-tools.dbt]
repository = "https://example.com/analytics.git"
package-name = "sample_analytics"
manifest = "config/dbt-pin.json"
project-directory = "dbt"
```

Each approved Git source requires exactly one matching `name @ git+URL@COMMIT` declaration in
project runtime dependencies or a dependency group.  The checker derives its immutable commit from
that declaration rather than duplicating it in tool settings.  Registry packages must use
`https://pypi.org/simple`, with artifacts from `https://files.pythonhosted.org` and SHA-256 hashes.
Other registries, mutable Git refs, and additional local editable projects fail closed.

File contracts use `{"version": 1, "files": {"relative/path": "SHA256"}}`.  Paths must be canonical,
confined, and free of symlinked components; duplicate JSON keys, unknown schema keys, and invalid
hashes fail.  Expected hashes are reviewed policy, never automatically accepted from current files.

The dbt pin manifest records `repository`, `revision`, independent package `version`, `lock_sha256`,
and the exact `files` inventory for `LICENSE`, `dbt_project.yml`, and model/test resources.  Its
schema matches a Git dependency consumer with an installed package under `dbt_packages/NAME`.  The
approved repository and expected package name come from independent caller policy.  It does not
infer authenticity from a checksum or permit a manifest to approve its own arbitrary origin.

## Explicit Operations

```sh
python -m popo.repository_tools install-hooks --root /work/example
python -m popo.repository_tools export-registry-pins --root /work/example --output /tmp/pins.txt
python -m popo.repository_tools verify-bootstrap --root /work/example
```

Hook installation requires pre-commit in the selected virtual environment and uv on PATH.  It
explicitly invokes pre-commit installation and captures interpreter/tool paths in pre-commit and
pre-push hooks.  Reinstall after moving the checkout, environment, or uv.  Plain pre-commit
installation can overwrite these exports.  No hook is installed as a side effect of `check-all`.

Registry export validates sources before writing the explicitly selected output.  It inventories all
registry lock entries for a separate advisory auditor; it performs no advisory network query.

Bootstrap verification requires uv, Git, public source access, and dependency downloads.  It
verifies the configured Git commits anonymously, clones the consumer's committed HEAD into a
disposable directory, then invokes `make install`, `make hooks`, `make check`, all-file pre-commit,
and ordinary Git commits in default and alternate environments.  Hook commits use the OS-default
PATH.  Selected metadata/lock bytes must remain unchanged, including after commits.  It never
commits in the source repository.  Consumers must provide these Make contracts and a tracked
Markdown commit probe.

## Adoption and Evidence

Publish and review an immutable Popo version before changing consumer pins.  Candidate-source tests
do not establish fresh-clone compatibility with an older locked release.  Keep a standard-library
source verifier before the first dependency installation; importing an unverified installation to
approve itself would weaken the bootstrap boundary.  That small initial verifier can be adopted as
reviewed source with provenance, while ordinary installed checks use Popo.

Keep application/framework tests, source selection, and expected data outputs with the consumer.
Move generic parser, integrity, and hook regressions upstream and retain integration controls
proving the installed public commands are wired into local setup and CI.  Advisory checks, hosted
results, and current source availability provide separate evidence from deterministic local checks.

[dbt example]: ../examples/dbt/README.md
[Markdown example]: ../examples/markdown/README.md
