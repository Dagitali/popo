<!--
README.md
popo/examples/markdown

Copyright © 2026 Dagitali LLC.  All rights reserved.

Tracked Markdown style consumer with local, hook, and CI entry points.

Maintainer Notes
- Keep the example independently copyable, including hidden files.
- Preserve offline checks and explicit consumer-owned policy.
-->

# Markdown Guardrail Example

This documentation-only consumer uses one explicit profile in [consumer policy].  It validates local
links and anchors, required files, action pins, invocation parity, and opt-in Markdown style.  The
[guide] demonstrates brand exceptions, inline code headings, local anchors, and reference links.

- [Run Locally](#run-locally)
- [Track the Documents](#track-the-documents)
- [Detect Drift](#detect-drift)
- [Use in CI](#use-in-ci)
- [Understand the Boundary](#understand-the-boundary)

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

## Track the Documents

The `git init` and `git add --all` steps are required in this disposable copy: opt-in style checks
use Git's tracked `*.md` inventory.  Once a file is tracked, checks read its working-tree content,
including unstaged changes.  Stage each newly added Markdown file so style checks can inspect it.
The staging command changes only your disposable repository, not the original Popo checkout.

The policy enables Title Case, case-sensitive reference ordering by destination then label, footer
placement, and duplicate-label checks.  It explicitly preserves `dbt` and `DuckDB` brand casing.
Reference definitions belong at the bottom of a file; see the [guide] for working examples.

## Detect Drift

Change one input at a time, run `make guardrails`, then restore it:

| Change | Expected Failure |
| --- | --- |
| Change `# Markdown Guardrail Example` to `# markdown guardrail example` | Heading must use Title Case |
| Reverse two reference-definition lines at the bottom of this file | References must be sorted by destination/label |
| Append prose after the reference definitions | Reference definitions must form a footer |
| Append another `[guide]: docs/guide.md` definition | Duplicate reference labels |
| Change a local fragment to `#missing-section` | Anchor does not exist |
| Change the hook, Make recipe, or CI command | Entry points must delegate to the canonical profile |

Keep malformed examples in disposable copies.  Fenced examples and inline code retain their
literal content; Popo does not enforce Title Case inside them.

## Use in CI

When copied to a repository root, the [CI workflow] installs the same pinned tools and runs
`make guardrails`.  It is inert under Popo's `examples/` directory.  No workflow is dispatched by
Popo's checker or acceptance tests.

Installed-artifact tests substitute the wheel or sdist under test for the example's Popo pin.  They
execute Make, an installed pre-commit hook, and the workflow step's command locally, and verify
unchanged consumer source bytes.  These tests do not establish hosted CI success, branch protection,
or installation of the example's remote Git pin.  Static parity alone also does not prove hook
installation, absence of skips, or equivalent tool versions.

## Understand the Boundary

No Python application, dbt runtime, cloud service, or deployment is needed.  Python runs Popo.
Style checks do not query external URLs, verify factual claims, or require identical reference
labels across repositories.  Multiline reference definitions require separate review.

These documents use Oxford commas and two spaces between sentences as editorial conventions.  Popo
does not currently enforce those two conventions.  See the [repository tools guide] for supported
settings and the [guardrail guide] for the invocation-parity boundary.

[CI workflow]: .github/workflows/ci.yml
[guide]: docs/guide.md
[repository tools guide]: https://github.com/Dagitali/popo/blob/main/docs/REPOSITORY_TOOLS.md
[guardrail guide]: https://github.com/Dagitali/popo/blob/main/docs/guardrails.md
[consumer policy]: popo.toml
