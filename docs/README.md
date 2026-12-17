<!--
README.md
popo/docs

Copyright © 2026 Dagitali LLC.  All rights reserved.

Navigation for maintained consumer, contributor, and release documentation.

Maintainer Notes
- Link to canonical guidance rather than maintaining duplicate policies.
- Do not imply that Sphinx builds or cloud deployment guides exist for this CLI.
-->

# Documentation

Use this directory for maintained guides and reference material.  Repository governance stays at the
root or under `.github/` so contributors and GitHub can discover its conventional locations.

- [Document Scope](#document-scope)
- [Start Here](#start-here)
- [Validate Documentation](#validate-documentation)
- [Guides](#guides)
- [Topic Indexes](#topic-indexes)
- [Related Repository Documents](#related-repository-documents)

## Document Scope

Reusable procedures and blank templates are linked directly from Dagitali Engineering.  See
[engineering guidance] for the replacement map; this checkout retains Popo-specific documentation.

Guides describe Popo's actual CLI and repository policy.  Consumer configuration is independent of
Popo's development conventions.  Historical release records preserve their preparation context;
current source, tests, workflows, and maintained guides establish present behavior.

The scope intentionally differs from infrastructure projects: consumer cloud operations, deployment
cost estimates, and construct-specific architecture records do not belong here.  API notes describe
Popo's supported interfaces without duplicating generated reference material.  Release records cover
Popo's own history, not another package's versions.  Documentation synchronization remains in
[Contributing] rather than a competing policy file; operational guidance links to the existing
branch-protection and release policies.

## Start Here

| Need | Document |
| --- | --- |
| Summarize exported LLVM/Xcode coverage (v0.14.0) | [Coverage summaries] |
| Install and run the CLI | [Project overview] |
| Try a check and diagnose a failure | [First repository tutorial] |
| Configure a consumer repository | [Configuration reference] |
| Run Swift, Python, CDK, dbt, or Markdown guardrails through local and CI callers | [consumer examples] |
| Adopt checks or replace local scripts | [Adoption playbook] |
| Change a public interface | [Interface evolution] |
| Scope implementation and review work | [Change-impact map] |
| Coordinate a change through validation | [Change management] |
| Substantiate a public technical claim | [Evidence inventory template] |
| Set up development | [Developer onboarding] and [development setup] |
| Choose tests and quality gates | [Testing guide] |
| Prepare a release | [Release playbook] and [release policy] |
| Generate committed-source JSON or SPDX evidence | [Source inventories] |
| Inspect versioned changes | [Changelog] and [release archive] |
| Work with an automated agent | [Agent instructions], [agent workflow], and [task templates] |
| Diagnose CI or release failures | [Incident response] |
| Coordinate required-check changes | [Update required checks] |

## Validate Documentation

After installing development dependencies, run from the repository root:

```console
make docs-markdown
```

This checks local inline-link, inline-image, and single-line reference-definition destinations,
heading anchors, and explicit HTML anchors.  Undefined full/collapsed reference labels and
conflicting reference destinations also fail.  Shortcut references and nested or escaped link syntax
are not fully parsed.  External URL availability and factual accuracy require separate review.  Popo
does not currently configure a Sphinx site or HTML/EPUB build targets.  Markdown is the maintained
documentation format; do not copy generated output from another project.

## Guides

- [Apple release identity](apple-release-identity.md): Native release fields and tag checks
  (v0.16.0).
- [Apple metadata](apple-metadata.md): Typed plist and explicit Xcode settings checks (v0.15.0).
- [Repository safety]: Opt-in offline workflow trust boundaries and npm root consistency.
- [First repository tutorial]: A consumer's first successful check, deliberate failure, and repair.
- [Configuration reference]: Policy sources, check selection, profiles, output formats, domain
  settings, and CLI scope.
- [File policies]: Opt-in required paths and configurable source-header contracts.
- [Shared guardrails]: One explicit check profile delegated through Make, pre-commit, and CI.
- [Swift toolchain policy]: Explicit compiler selections, package minimums, and scoped CI versions.
- [Source inventories]: Explicit Git revisions, JSON/SPDX output, and source-only evidence limits.
- [PyPI publication guide]: Account setup, TestPyPI rehearsal, explicit uploads, and recovery.
- [Hosted settings audit]: Explicit GitHub expectations and the limits of GET-only evidence.
- [Adoption playbook]: Consumer setup, behavioral comparison, CI integration, and migration
  safeguards.
- [Change-impact map]: Source ownership, verification, and documentation affected by a change.
- [Change management]: Classify work and connect implementation, documentation, and release
  evidence.
- [Evidence inventory template]: Optional record of sources, limitations, and disclosure decisions.
- [Testing guide]: Selecting deterministic checks and opt-in artifact validation.
- [Developer onboarding]: First local session, source orientation, and safe consumer checks.
- [Incident response]: Triage and recovery for policy, environment, artifact, and release failures.
- [Update required checks]: Safe transitions and verification of hosted check requirements.
- [Release playbook]: Candidate preparation, validation, authorized publication, and closeout.
- [Release archive]: Detailed records for versioned changes.

## Topic Indexes

- [API notes]: Public-interface boundaries and evolution checklist.
- [Architecture notes]: Component boundaries and change-impact review.
- [Development documentation]: Onboarding, testing, and contributor reference links.
- [Playbooks]: Repeatable maintainer workflows.
- [Runbooks]: Bounded operational diagnosis and recovery.
- [Tutorials]: End-to-end consumer learning paths.

## Related Repository Documents

- [Contributing]: Workflow, tool setup, dependency updates, and review expectations.
- [Documentation synchronization]: Sources of truth and documentation ownership.
- [Branch protection]: Configurable routing and proposed hosted protections.
- [Tests overview]: Authoritative test-layer layout and fixture conventions.

Use reference links sorted by destination and keep file headers and tables of contents current.

[Agent instructions]: ../AGENTS.md
[Changelog]: ../CHANGELOG.md
[Contributing]: ../CONTRIBUTING.md
[Development setup]: ../CONTRIBUTING.md#development-setup
[Documentation synchronization]: ../CONTRIBUTING.md#documentation-synchronization
[Branch protection]: ../CONTRIBUTING.md#protected-branches-and-pr-routing
[release policy]: ../CONTRIBUTING.md#release-policy
[Project overview]: ../README.md
[consumer examples]: ../examples/README.md
[Tests overview]: ../tests/README.md
[Configuration reference]: CONFIGURATION.md
[PyPI publication guide]: PYPI.md
[API notes]: api/README.md
[Architecture notes]: architecture/README.md
[Change-impact map]: architecture/change-impact-map.md
[Coverage summaries]: coverage-summaries.md
[engineering guidance]: engineering.md
[File policies]: file-policies.md
[Shared guardrails]: guardrails.md
[Hosted settings audit]: hosted-audit.md
[Development documentation]: https://github.com/Dagitali/engineering/blob/main/development/README.md
[agent workflow]: https://github.com/Dagitali/engineering/blob/main/development/agent-assisted-workflow.md
[Developer onboarding]: https://github.com/Dagitali/engineering/blob/main/development/onboarding.md
[Interface evolution]: https://github.com/Dagitali/engineering/blob/main/interfaces/evolution-checklist.md
[Change management]: https://github.com/Dagitali/engineering/blob/main/playbooks/change-management.md
[Release playbook]: https://github.com/Dagitali/engineering/blob/main/playbooks/release.md
[Incident response]: https://github.com/Dagitali/engineering/blob/main/runbooks/repository-ci-incident.md
[Update required checks]: https://github.com/Dagitali/engineering/blob/main/runbooks/update-required-checks.md
[task templates]: https://github.com/Dagitali/engineering/blob/main/templates/development-task.md
[Evidence inventory template]: https://github.com/Dagitali/engineering/blob/main/templates/evidence-inventory.md
[Testing guide]: https://github.com/Dagitali/engineering/blob/main/testing/python.md
[Playbooks]: playbooks/README.md
[Adoption playbook]: playbooks/adopt-popo.md
[release archive]: releases/README.md
[Repository safety]: repository-safety.md
[Runbooks]: runbooks/README.md
[Source inventories]: source-inventory.md
[Swift toolchain policy]: swift-policy.md
[Tutorials]: tutorials/README.md
[First repository tutorial]: tutorials/check-first-repository.md
