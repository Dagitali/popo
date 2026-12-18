<!--
README.md
popo/tests

Copyright © 2026 Dagitali LLC.  All rights reserved.

Test layout, selection, and artifact-validation boundaries.

Maintainer Notes
- Keep test paths synchronized with pytest, Make, and hosted workflows.
- Keep default tests independent of package-index access and cloud credentials.
-->

# Tests Overview

Tests are organized by scope, with unit suites mirroring Python source-module paths.  The
[test configuration] in `tests/conftest.py` assigns the matching pytest marker from each test
module's top-level directory.

- [Current Layout](#current-layout)
- [Discovery and Selection](#discovery-and-selection)
- [Dependency Prerequisites](#dependency-prerequisites)
- [Shared Fixtures](#shared-fixtures)
- [Suite Design](#suite-design)
- [Common Commands](#common-commands)

## Current Layout

| Marker | Path | Purpose |
| --- | --- | --- |
| `unit` | `tests/unit/` | Isolated checkers, configuration, Make, and workflow-guard behavior |
| `integration` | `tests/integration/` | CLI dispatch, checker results, and reporting |
| `meta` | `tests/meta/repository/` | Deterministic repository structure and configuration; default |
| `meta` | `tests/meta/test_m_package_artifacts.py` | Built wheel and source-distribution contracts; opt-in |
| `e2e` | `tests/e2e/` | Clean installations and installed CLI behavior |
| None | `tests/support/` | Shared fixtures; not collected as tests |

Within `tests/unit/`, top-level suites cover modules directly under `src/popo/`.  The `checks/`,
`config/`, and `schemas/` subdirectories mirror the corresponding source directories; `repository/`
owns isolated Make and workflow-guard behavior.  Static hook/workflow configuration and the layout
guard live in `tests/meta/repository/`.  Every Python source module, including private helpers and
package initializers, has at least one corresponding unit suite:

| Source | Corresponding unit suite |
| --- | --- |
| `src/popo/cli.py` | `tests/unit/test_u_cli.py` |
| `src/popo/_parser.py` | `tests/unit/test_u_parser.py` |
| `src/popo/checks/docs.py` | `tests/unit/checks/test_u_docs.py` and `test_u_docs_anchors.py` |
| `src/popo/config/__init__.py` | `tests/unit/config/test_u_init.py` |
| `src/popo/schemas/upstream-manifest-v2.schema.json` | `tests/unit/schemas/test_u_upstream_manifest_v2_schema.py` |

Use the source stem after `test_u_`, omitting leading underscores and a trailing `__`, and use
single underscores throughout.  For example, `_parser.py` maps to `test_u_parser.py`, and
`__init__.py` maps to `test_u_init.py`.  Split aspects use `test_u_<normalized-stem>_<aspect>.py` in
the same mirrored directory.  A suite has one primary source owner; shared parity cases may also
exercise collaborators.  Exact or longest matching source stems take precedence over shorter aspect
prefixes; tied normalized owners are rejected.  The repository meta layout suite verifies that every
source module has a suite with test class methods and every source suite has one valid owner.
Bundled JSON schemas have corresponding `schemas/` suites, with hyphens and periods replaced by
underscores in test filenames.  Add the corresponding suite when adding a source module; do not
create empty placeholders.  Path ownership supports navigation and traceability; measured coverage
establishes which lines and branches execute.  Use `--cov-context=test` with pytest-cov to retain
per-test execution contexts.  If the selected coverage core reports unsupported dynamic contexts,
set `COVERAGE_CORE=ctrace` for that contextual run.

- `checks/` mirrors `popo.checks`; larger checker suites may span focused test modules.  Automation
  discovery remains in `checks/test_u_automation.py`; action contracts and shared-target snapshots,
  template metadata/boundaries, and reusable-workflow inputs have separate
  `checks/test_u_automation_actions.py`, `checks/test_u_automation_templates.py`, and
  `checks/test_u_automation_workflows.py` suites.  Discovery tests require complete owned
  diagnostics in full and pins-only modes while allowing native YAML parser detail wording.
  Conflicting categories retain the first category's pin findings.  Cyclic YAML cases use a valid
  reference inside the cycle before a later independent failure, with generic-YAML and workflow
  cases validated independently and all fixture bytes retained.  Action and workflow input-name
  contracts share a parameterized class in the action suite; workflow type/expression checks remain
  in the workflow suite.  Workflow schema/type cases share a harness with original root/discovered
  target layouts, complete diagnostics, and once-only caller/target reads.  Action
  metadata/composite cases share one harness across both YAML suffixes and require one document
  read.  Shared-target snapshots use fresh spies per run and require exactly one read of each caller
  and target before and after a target edit.  Both suites assert complete diagnostics and unchanged
  fixture bytes, including unknown input precedence and sorted unknown names.  Self-reference syntax
  belongs in `checks/test_u_actions.py`, where direct helper results and scanned quoted/unquoted
  references share expectations.  `checks/test_u_automation_self_references.py` covers full and
  pins-only target safety and input contracts with exact findings and ordered, once-only reads.
  Every case reads its caller; only full validation of a safe existing target reads action metadata.
  Escaping-link targets stay inside each test's temporary directory, remain unread by validation,
  and retain their bytes and link text.  Template companion discovery, orphan findings, and
  containment have their own `checks/test_u_automation_template_discovery.py` class suite.  Existing
  escaping templates and undiscovered dangling links retain distinct findings in full and pins-only
  modes; neither may open target contents, and link text and all fixture bytes are retained.
  Discovery suites share the frozen `DiscoveryFault` in `support/discovery.py`: it preserves real
  filesystem results, injects exact-path inspection errors or errors after partial glob results, and
  restores both Path methods on scope exit.  Same-named independent inputs retain their own
  findings.  Metadata and placeholder cases run full and pins-only validation independently and
  retain all consumer bytes.  Metadata success/failure cases share an ASCII-default UTF-8 harness,
  assert exact reads, and prohibit companion reads in pins-only mode.  Owned diagnostics and native
  JSON/regex errors are compared completely using independent parser oracles; missing-companion OS
  errors are compared completely against an independent native read on the current platform.
  Placeholder aliases must match their complete namespace, and full validation requires callable
  target workflows.  File-policy coverage separates required files and inspection failures
  (`checks/test_u_files.py`), header syntax/rules (`checks/test_u_files_headers.py`), source
  inspection/containment (`checks/test_u_files_inputs.py`), and Git/filesystem discovery
  (`checks/test_u_files_discovery.py`).  Header format, identity/purpose, and delimiter cases share
  one read-only harness with exact diagnostics and one source read for successes and failures.
  Header input cases preserve consumer bytes and reject escaping links before reading or applying
  exceptions.  Existing and dangling targets stay within their own pytest fixture directory;
  malformed headers require complete owned diagnostics.  Header preservation cases share
  parameterized setup across `.build`, `.venv`, and `.git`, with and without an unclassified
  sibling.  Malformed Python, undecodable bytes, and forced read failures share a matrix requiring
  one UTF-8 read and unchanged bytes.  Decode-error assertions compare complete native codec wording
  obtained independently from the fixture bytes.  Header discovery compares complete binary Git
  commands and exact source reads, deduplicates reordered NUL-delimited paths, and leaves
  ignored/deleted inputs uninspected.  Required/optional directive cases share a hash-header matrix,
  distinguish malformed directives from missing header content, and require one UTF-8 source read
  with unchanged consumer bytes.  Broken repositories use either metadata directories or
  worktree-style files and must not fall back to walking.  Filename cases retain a real isolated
  Python transport to exercise filesystem encoding and assert the binary subprocess contract
  explicitly.  Non-repository and missing-executable cases independently require local discovery
  without depending on the installed Git tool.  Python and Swift source suites use
  `checks/test_u_python_source.py` and `checks/test_u_swift_source.py`; Python
  callable-documentation and definition-time scope cases live in
  `checks/test_u_python_declarations.py`.  Required-file cases verify ordered inspection after
  failures, exact diagnostics, and unchanged bytes.  Required-file links share one internal/external
  target-kind matrix and prohibit text/binary opens.  Internal file links pass without decoding
  their targets; directory, dangling, and escaping links retain distinct outcomes and stay within
  their owning pytest fixture directories.  Python rule tests assert complete relative diagnostics.
  Their shared acceptance/rejection matrix preserves multiline receiver annotations and covers
  synchronous/asynchronous Python 3.13 generic defaults without execution.  Swift callable cases
  share setup for rejected contracts and accepted Void/Never results, compare complete diagnostics,
  preserve fixture bytes, and cover asynchronous result requirements.  Swift overview/declaration/
  spacing cases compare complete ordered findings; guide repair stages preserve source bytes and
  require exact relative source entries.  Native-parameter tests retain all node identities and AST
  locations without mutation; `checks/test_u_python_signatures.py` checks native receiver/argument
  groups without AST mutation; `checks/test_u_source_validation.py` shares the typed language
  fixture for ordered findings and deferred failures while preserving the independent
  `source.py`/`source.swift` caller labels; `checks/test_u_source_validation_parity.py` covers
  shared limits, guide checks, option names, diagnostics, and evaluation order;
  `checks/test_u_source_declarations_collectors.py` isolates native collector conventions and syntax
  differences; `checks/test_u_source_declarations.py` covers callable requirements and physical
  parameter spans.  Span cases retain their expected layout decisions when declarations and
  endpoints shift together, including missing/duplicate endpoints and earlier parameters;
  `checks/test_u_source_inputs.py` covers shared discovery/reads, lazy inspector consumption, and
  unchanged exception propagation before or after partial output.  Its overlapping-pattern cases use
  real literal/stem/suffix globs and the shared `DiscoveryFault`, retain partial matches after a
  traversal failure, and still discover independent files.  Lazy-consumption cases include zero
  requested findings and requests beyond iterator exhaustion;
  `checks/test_u_source_documentation_guides.py` shares readable/failed guide setup, preserves exact
  Unicode/space/regex-like paths and diagnostic order, and requires one guide read without opening
  selected sources.  Their language cases share the fixture in `tests/support/source_checks.py`.
  Its frozen `SourceCase` class names the domain, filename, validator, and native collector instead
  of relying on positional tuple unpacking.  Shared collection tests use its typed
  `SourceFacts[DeclarationRecord]` return contract; native-only observations stay in concrete
  collector tests.  Shared policy cases assert complete diagnostics and unchanged consumer bytes.
  `checks/test_u_source_documentation.py` covers callable contracts and exact-case parameter
  coverage; `checks/test_u_source_documentation_markup.py` covers comparable NumPy/DocC evidence and
  intentional markup differences; `checks/test_u_source_documentation_presence.py` covers native
  presence switches, optional-documentation spacing, and diagnostic precedence.  Swift spacing
  crosses explicit presence expectations with blank-line and spacing-policy states, including tabs,
  spaces, and newlines, while preserving configuration/declaration object graphs;
  `checks/test_u_source_documentation_evaluation.py` covers evaluation, dialect mapping, and reader
  contracts.  Inapplicable-contract guards run with both Python and Swift policy defaults and
  prohibit markup reads for non-callables, unsupported signatures, and disabled rules.  The runner
  matrix crosses callable/nominal inputs with enabled/disabled overview and declaration policies
  while retaining Swift's independent member switch.  `checks/test_u_python_documentation.py` covers
  NumPy section selection/offsets, including unrequested results and complete evidence records.
  Shared boundary fixtures cover Returns/Yields with original indentation and first-section
  semantics.  `checks/test_u_swift_documentation.py` retains native parameter notation.  Shared
  markup cases vary result and exception content independently, with and without a required result.
  These suites share a unit-only `documentation_case` fixture with a frozen `DocumentationCase`
  containing named markup, policy-domain, and interpreter fields.  `checks/test_u_logs.py` covers
  log diagnostics, artifact roots, exact root selection under resolution failures, and unchanged
  undecodable inputs under both repository and explicit log roots.  Readable, missing, and
  undecodable logs share one literal-rule policy and require exact read counts.  Overlapping rules
  retain their configured order under both declaration orders, independently of sorted filenames and
  line order.  `checks/test_u_test_results.py` verifies result schemas, thresholds, and unchanged
  native mappings; a shared schema/arithmetic matrix rejects every invalid case under both default
  and relaxed thresholds while preserving reports and both policies.
  `checks/test_u_test_results_inputs.py` covers pre-discovery failures and missing, malformed,
  undecodable, or escaping evidence under configured roots, explicit roots, and single-summary
  selection.  Mixed passing/failing reports require sorted, once-only reads whether the failure
  comes first or last; explicit single-summary reads leave siblings untouched.  They share the
  unit-only `passing_result_summary` and `native_result_config` fixtures.  Escaping-report fixtures
  stay within their own pytest directory and must be rejected before reading.
  `checks/test_u_changelog.py` covers calendar boundaries, first-matching-heading semantics, and
  version validation before filesystem inspection.  Its shared input matrix crosses dated/missing
  changelogs with both version-prefix forms, requiring one UTF-8 read for present files and no read
  for missing files, with unchanged fixture bytes.  `checks/test_u_hosted_github_adapter.py` uses a
  fresh mocked process runner to verify complete GET commands for responses and launch failures.  A
  shared response matrix covers sanitized parser-depth failures with either pagination mode and
  retains empty-page semantics without network access.  Hosted audits separate observations
  (`checks/test_u_hosted.py`), evidence parsing and boundaries (`checks/test_u_hosted_evidence.py`),
  and repository-scoped approvals/expiry (`checks/test_u_hosted_exceptions.py`).  Observation and
  evidence suites share the duplicate-checking status helper in `support/hosted.py`.  Observation
  cases compare complete status maps and preserve policy/evidence object graphs.  Approval cases
  cross inclusive expiry boundaries with missing, verified, and inaccessible evidence; expired
  approvals fail even when settings are corrected, and active approvals cannot conceal unavailable
  evidence.
- `schemas/` tests bundled JSON contracts directly, independently of checker reporting.  The
  upstream-manifest schema suite validates conditional state, revision, and tag requirements for
  unreleased, pinned, and tagged provenance without authenticating Git objects.
- `config/` mirrors `popo.config`: project loading and shared loader contracts in
  `config/test_u_project.py`, dependency-layout priority and derived Python defaults in
  `config/test_u_project_discovery.py`, shared calendar parsing in `config/test_u_common.py`, and
  domain-specific modules for automation, files, guardrails, hosted audits, safety, and selection.
  Release-contract rejection cases cover standalone and embedded policy with complete diagnostics;
  standalone precedence remains an independent check against valid embedded policy.  Policy-only
  setup preserves that fallback without creating Git repositories, source trees, or JSON reports;
  each load opens only its selected policy.  Mutation markers are unique, including profile variant
  lines that must not also change legacy evidence settings.  Non-finite artifact literals reach JSON
  compatibility validation, while unknown evidence fields fail schema validation first.  Project
  cases isolate domain failures through independently parameterized loaders, compare complete
  project and automation models, and preserve consumer bytes.  Override and domain-isolation cases
  cover both standalone and embedded policy sources using `PolicyWriter`; complete loader
  diagnostics use independent native TOML details to retain runtime flexibility without allowing
  altered or truncated messages.  A config-scoped `expected_project_config` fixture supplies fresh
  independent project defaults to loader and discovery suites.  Discovery cases compare complete
  models and distinguish malformed or missing dependency metadata from selected-policy errors under
  both policy sources; explicit Python metadata retains dependency-derived compatibility and Ruff
  defaults.  Hosted inventory rejection (`config/test_u_hosted.py`) and exception parsing
  (`config/test_u_hosted_exceptions.py`) exercise both policy sources with shared `PolicyWriter`.
  Exception cases compare complete models, exact repository/check scopes, and literal approval URLs;
  all cases preserve consumer bytes.  Synthetic approval parsing does not verify remote evidence.
  Safety configuration cases (`config/test_u_safety.py`) reuse `PolicyWriter` for both policy
  sources, distinguish absent policy from explicit empty opt-in, and compare complete approval
  models while retaining exact diagnostics and unchanged input bytes.  Accepted scopes cover both
  privileged triggers and literal namespace/Unicode paths.  Apple metadata configuration separates
  general policy rejection (`config/test_u_apple_metadata_policy.py`) from discovery coverage,
  optional assertions, and all-configuration selectors (`config/test_u_apple_metadata.py`).  General
  policy rejection cases cross both policy sources, require exactly one policy open, and assert
  complete loader diagnostics and unchanged policy bytes.  Coverage, extension, and global-selector
  cases also share a parameterized `PolicyWriter` across both sources.  Optional plist values
  compare complete mappings and native types, including false, zero, empty collections, and nested
  values, with exactly one selected UTF-8 policy read.  Apple release policy cases
  (`config/test_u_apple_release.py`) compare complete default and explicit selectors under both
  policy sources, verify that only the policy file is opened, and preserve input bytes.
  `config/test_u_source_checks_logs.py` covers named log rules and the complete `str.splitlines()`
  separator set, independently of checker execution under both policy sources.  Accepted literals
  preserve tabs, Unicode, and regex-like characters without normalization or regex compilation.
  Automation array, log pattern, and Swift version syntax checks compare fixed diagnostics as
  literal strings so unexpected trailing newlines fail.  Python-policy tests share policy setup
  while reporting each rejected parser value and loader independently with exact diagnostics,
  including padded and multiline names.  Accepted settings likewise parameterize each loader
  independently and compare complete models against the shared independent default fixture with
  explicit metadata/tooling overrides.  Exact ordered UTF-8 reads require selected policy followed
  by default metadata, even when they share one path, and input bytes remain unchanged.
  Swift-policy configuration tests (`config/test_u_swift_policy.py`) create only the selected policy
  file under both namespaces, compare complete independent models, and preserve preloaded mappings
  and policy bytes.  Direct parsing must not open files; loading opens only the selected policy.
  Pure version syntax has its own class suite.  Shared source-selection cases use a local frozen
  `SourcePolicyWriter` layered on `PolicyWriter` for Python, Swift, and logs under both standalone
  and embedded policy sources.  Caller overrides remain unchanged, while logs retain valid unrelated
  rules.  Cases check path escaping, malformed includes/excludes, and absent or explicitly empty
  policies with exact diagnostics.  JSON-based TOML fixtures emit Unicode directly so emoji do not
  become invalid surrogate escapes; ordered Unicode exclusions run independently for every domain
  and policy source.  `config/test_u_source_checks_python_source.py` covers Python-specific rule
  switches, positive limits, and guide paths under both policy sources without parsing source files.
  Every boolean switch exercises both values through cases generated from the independent defaults
  table.  Malformed-value cases use that table to reject integers and strings for every boolean
  switch, and booleans and nonpositive values for both integer limits.  Falsey zero values must not
  silently select defaults.  Complete models and native value types are checked against
  independently specified defaults, with only the policy file opened; checker suites retain native
  syntax and diagnostic behavior tests.  Result acceptance policy (`config/test_u_test_results.py`)
  and source architecture policy (`config/test_u_source_boundaries.py`) have separate suites under
  both policy sources.  Threshold cases specify defaults independently and accept zero and positive
  counts, including counts greater than one, without replacing other fields.  Both boolean inputs
  are rejected, and explicit and default thresholds retain native integer types even when boolean
  values would compare equal.  Boundary acceptance shares one matrix through both native loaders for
  common unqualified names, complete models, omitted-field defaults, and exactly one policy open.
  Rejection cases assert complete diagnostics and preserve the intentional Python/Swift difference
  for qualified import and symbol names.  Accepted and rejected policies retain their original
  bytes.
- Actionlint adapter tests separate selection/normalization (`checks/test_u_actionlint.py`),
  temporary source views and cleanup (`checks/test_u_actionlint_view.py`), and dependency/source
  collection (`checks/test_u_actionlint_collection.py`).  Mirror assertions require a mocked tool
  invocation, compare complete normalized bytes, and verify cleanup without installing actionlint.
  Source-view outcomes share live-mirror checks for successful/failed/negative tool return codes and
  launch errors.  Native read spies require exact UTF-8 source calls without a custom counter
  wrapper.  Selection cases compare exact errors and preserve consumer bytes for absent workflows,
  empty or whitespace commands, and combined invalid inputs.  Normalization cases pin complete
  plain/quoted, alias, and block-scalar outputs while retaining scripts, Unicode offsets, and
  LF/CRLF source spans.
- Apple CI suites separate complete resolved documents (`checks/test_u_apple_ci.py`), captured
  inputs and declaration diagnostics (`checks/test_u_apple_ci_inputs.py`), and configuration loading
  (`config/test_u_apple_ci.py`).  Independent output models cover ordinary, expanded, and reduced
  coverage without inferring group size.  One acceptance matrix crosses ordinary/expanded coverage
  with compiler/alias updates and optional-row omissions, preserving complete outputs, rules, and
  input bytes.  Configuration cases exercise both policy sources using policy-only fixtures, compare
  complete matrix models and native boolean types, and require exactly one policy open on success
  and rejection.  Standalone precedence also prohibits embedded-policy reads.  Rejected files share
  parameterized malformed, undecodable, oversized, and missing-input cases with exact redacted
  diagnostics and unchanged remaining bytes.  Symlink cases prohibit opening either the linked input
  or its in-root target, including undecodable targets.  Rule snapshots remain unchanged during
  resolution, and optional-row acceptance is separate from invalid cases.
- Apple native contracts separate project selection boundaries
  (`checks/test_u_apple_project_inputs.py`), bounded byte/XML readers
  (`checks/test_u_apple_inputs.py`), policy loading (`config/test_u_apple_contracts.py`), project
  graphs (`checks/test_u_apple_project.py`), conditional settings
  (`checks/test_u_apple_project_settings.py`), scheme XML and arguments
  (`checks/test_u_apple_project_schemes.py`), test plans and Swift ownership
  (`checks/test_u_apple_project_plans.py`), source catalogs/SVGs
  (`checks/test_u_apple_resources.py`), isolated PNG decoding
  (`checks/test_u_apple_resources_png.py`), and packaged metadata/privacy
  (`checks/test_u_apple_resources_apps.py`).  Native configuration selection
  (`checks/test_u_xcode.py`) crosses project/target owners with subset/exact matching, preserving
  settings identity and object graphs while ignoring unrelated malformed target references.
  Resource cases assert exact diagnostics and unchanged bytes.  Catalog mutations carry complete
  catalog/input diagnostics instead of overloading success markers.  SVG cases retain local fragment
  hrefs and plain/quoted resource URLs, including namespaced hrefs, while rejecting external
  references and mixed-case event attributes.  App acceptance covers XML/binary plists and
  explicit/inferred local/cloud variants; PNG header tests need no project or policy fixture.  A
  shared PNG matrix preserves valid dimensions and rejected headers, verifies checksums after
  mutation, and prohibits decoding invalid or oversized headers for excessive width/height values,
  including maximum unsigned header dimensions.  Symlink cases use the shared platform-aware creator
  so unexpected filesystem failures propagate rather than being skipped.  Missing, existing symlink,
  and dangling symlink inputs run independently.  Reader cases need no project or policy; byte
  limits include the exact boundary, cap the requested read at limit plus one, and close streams on
  acceptance, size rejection, or read failure.  Each size also exercises a read failure that must
  propagate as the original exception without changing input bytes.  Shared XML rejection cases
  cross UTF-8/BOM and unsupported UTF-16/32 encodings with declarations, including mixed-case
  tokens; none may reach the parser.  Configuration cases cover both policy sources, compare
  complete rules, and defer native reads.  Project cases require exact owned diagnostics and
  unchanged fixture bytes; malformed scheme XML stays distinct from well-formed wrong-root XML.
  Conditional settings share one mutation harness for accepted string/array tokens and invalid
  settings in both native configuration orders.  Plan cases cover declared class/struct/actor
  suites, extension order, escaped identifiers, and suite/method selectors without claiming compiler
  or test-runner verification.  Accepted and rejected ownership cases share one source/plan setup;
  selected/skipped selection defects run independently with exact diagnostics and preserved bytes.
- Python-policy checker suites separate local consistency/runtime contracts
  (`checks/test_u_python_policy.py`), shared-input boundaries
  (`checks/test_u_python_policy_inputs.py`), and legacy/scoped workflow declarations and provenance
  (`checks/test_u_python_policy_workflows.py`).  Explicit and fallback runtime cases share one
  parameterized suite: conflicting simulated interpreters prove override precedence, while absent
  and empty overrides use the same boundary cases without changing process-wide version data.
  Local-policy failures compare complete TOML and requirement-parser errors with independent native
  oracles; missing-input cases share a typed field replacement while retaining their diagnostics.
  Shared package/Ruff metadata uses fresh per-run read spies across valid, malformed, and missing
  inputs under both workflow parsers.  Exact read order and complete TOML diagnostics survive edits
  and repairs without changing consumer bytes; independent workflow findings retain parser
  semantics.  Legacy declaration cases share one parameterized test with explicit outcomes for
  literals, comments, environment/matrix expressions, unresolved inputs, and bare unsupported
  versions.  Observation cases share one matrix for text/scoped minor and patch versions and
  unresolved legacy references, comparing complete provenance records and one UTF-8 source read.
  Input-boundary cases preserve legacy read/decode exceptions while requiring scoped readers to
  return sanitized findings; neither reader rewrites existing files or creates missing workflows.
- Release contract tests separate configuration policy (`config/test_u_release_contracts.py`) from
  source fingerprinting (`checks/test_u_release_evidence_fingerprint.py`), shared input rejection
  (`checks/test_u_release_evidence_inputs.py`), evidence records and readiness
  (`checks/test_u_release_evidence.py`), and supplied artifact-report structure
  (`checks/test_u_apple_artifact.py`).  Immutable input cases share domain-specific validators and
  expected diagnostics; record options use a typed dictionary.  Legacy readiness, standalone policy,
  and malformed report sections run independently, and rejected configuration/report inputs retain
  their bytes.  Artifact tests validate supplied claims; native signature verification remains a
  separate caller duty.  Report-structure suites use fresh in-memory policy without Git or
  configuration discovery, assert exact diagnostics, and preserve report and rule object graphs on
  acceptance and rejection.  Cloud membership cases share preparation while keeping each outcome
  independent; mixed arrays containing a required service still reject non-string members, including
  unhashable values, with the exact owned diagnostic.  Fingerprint tests use explicit v1 byte
  vectors rather than querying Git to derive expected selections; clean-source requirements run
  independently.  Controlled listings cover sorting/deduplication and exact read-only Git arguments.
  Missing pathspecs fail before Git, and existing/dangling symlink targets are never hashed.  Report
  inputs preserve peer policy selections.  A shared invalid-input matrix covers JSON root shapes,
  undecodable/BOM-prefixed bytes, nested duplicate keys, and all non-finite constants, including
  unused metadata.  Each selected report is read once and all fixture bytes remain unchanged.  CLI
  Git-error redaction belongs in the release-contract integration suite.
- Upstream-copy suites separate manifest integrity and schema checks (`checks/test_u_upstream.py`)
  from customization review deadlines (`checks/test_u_upstream_reviews.py`) and policy loading
  (`config/test_u_upstream.py`).  Exact ordered diagnostics preserve coverage findings after invalid
  manifests.  A shared rejection matrix covers malformed/duplicate-key JSON, primitive roots, and
  invalid manifest fields without leaking source details or changing consumer bytes.  Review
  boundaries use a fixed date, including same-day acceptance.  Configuration cases reuse
  `PolicyWriter` for both policy sources, compare complete models without copied files, and retain
  consumer bytes.  Symlink cases use the platform-aware shared creator.
  `checks/test_u_upstream_sources.py` reuses the isolated Git helper from `support/inventory.py`.
  Native object cases assert complete diagnostics, preserve Git metadata and consumer bytes, and
  distinguish committed blobs from changed worktree/index contents.  Mapping preconditions have
  separate cases that prohibit Git execution, including when verification is not requested.
- Boundary checker suites separate native diagnostic/read-reuse contracts
  (`checks/test_u_source_boundaries_contracts.py`) from import matching and symbol reporting
  (`checks/test_u_source_boundaries.py`).  Immutable native cases parameterize the class suites;
  overlapping layers assert one parse and reuse of the same parsed object for ownership and
  per-layer findings, with exact redacted decoding diagnostics and unchanged source bytes.
  Read-reuse cases share ordered initial/refreshed stages with a fresh spy per call; readable
  siblings remain available after empty, readable, or undecodable shared inputs, with every selected
  path read exactly once across overlapping layers.  `checks/test_u_swift_boundaries.py` uses a
  frozen `BoundaryProject` with named layer source paths and a shared read-only assertion covering
  consumer files and escaping-link targets.  Its targets stay inside each test's temporary
  directory; exact diagnostics distinguish local type ownership, extensions, and explicit symbol
  bans across independent directory layouts.  One core-dependency matrix covers these outcomes,
  local typealias ownership, and combined violations with import-before-symbol diagnostic ordering.
  Native import/regex and structural ownership cases share that fixture instead of repeating
  boundary configuration in `checks/test_u_swift_syntax.py`.  Signature continuations and selective
  import classification live with their owner in `checks/test_u_swift_declarations.py`; syntax
  suites retain parsing, masking, offsets, recovery, and documentation-line selection.
- Dependency checker suites separate normalized comparisons (`checks/test_u_dependencies.py`) from
  malformed/missing inputs and diagnostic ordering (`checks/test_u_dependencies_inputs.py`).
  Comparison modes and trailing comments share one parameterized harness.  Exact-name comparisons
  cross spelling variants with matching declarations and version, extras, marker, and URL-hash
  drift.  Tests assert complete Popo-owned diagnostics, source paths, and native parser details
  supplied independently by `tomllib` and `packaging`.  Native wording may vary with the interpreter
  or dependency version; truncated or altered details still fail.  Rejected and undecodable inputs
  retain their bytes, and comparison cases use descriptive IDs.  Shared `DependencyWriter` instances
  write raw metadata and requirements without loading, parsing, or resolving declarations.  Exact
  read-call assertions preserve metadata validation order: malformed TOML, project tables, and
  dependency arrays stop before reading an undecodable requirements file; requirement-level errors
  still collect ordered diagnostics from both files.  Missing-input cases prohibit reads of an
  existing partner.  UTF-8 URL cases retain non-BMP characters instead of emitting invalid TOML
  surrogate escapes.
- Simulator tests separate runtime/device selection (`test_u_simulators.py`) from JSON and inventory
  rejection (`test_u_simulators_inputs.py`).  Profile loading and standalone precedence live in
  `config/test_u_apple_simulators.py`: both policy sources compare complete models, retain literal
  names, enforce exact redacted diagnostics, and preserve policy bytes.  Invalid profile cases
  mutate exactly one uniquely marked setting.  Rejected inventory cases assert exact diagnostics and
  unchanged inputs; configuration mutations verify their source text.  Selection cases share fresh
  loaded profiles and verify unchanged policy models and files at teardown.  Numeric cases compare
  complete whitelisted records.  Independent large-profile expectations cover native and qualified
  runtimes for devices and supported types; forward and reversed inventory orders run as separate
  cases.
- Source inventory tests separate Git collection and fixture isolation (`test_u_inventory.py`) from
  rendered evidence and CLI errors (`test_u_inventory_documents.py`).  A unit-only
  `expected_inventory_files` fixture shares immutable committed-file expectations.  Tests compare
  complete JSON/SPDX documents, independently derived file identifiers, checksums and relationship
  targets, canonical UTC timestamps and UUID namespaces, and executable/link modes.  Both formats
  cover literal Unicode names and reject invalid names before collection.  Malformed Git responses
  carry explicit expected diagnostics; symlink cases cover dangling and existing external targets
  without changing their bytes.
- Workflow tests separate document permissions/publication contracts
  (`tests/meta/repository/test_m_workflows.py`) from locally executed guards
  (`repository/test_u_workflow_guards.py`).  The cross-layer `workflow` fixture supplies a frozen
  callable `WorkflowLoader` from `support/workflows.py`; each call reads fresh string-valued YAML.
  Tag fixtures reuse isolated Git setup without templates, then verify emitted tag identity,
  detached checkout, and unchanged refs.  Python cases share a local frozen callable `WorkflowGuard`
  that selects exactly one script, bounds execution, and checks fixture bytes on success or failure.
  Tag-script selection also requires one matching step.  Routing cases distinguish malformed rules
  from optional same-repository restrictions; these tests never dispatch hosted workflows or publish
  releases.
- Coverage suites separate aggregation, selection, rendering, and native duplicate contracts
  (`test_u_coverage.py`) from malformed exports, reader failures, and invalid options
  (`test_u_coverage_inputs.py`).  Explicit adapter cases preserve LLVM additive metrics and Xcode
  best-count selection.  Complete public documents and tables retain no private paths;
  accepted/rejected reports remain unchanged, and measured zero coverage runs independently of zero
  executable totals.  Invalid UTF-8 retains the reader's redacted JSON diagnostic.
- `test_u_parser.py` covers construction-time root capture and isolated repeatable argument defaults
  through the existing parser factory, without running checks.
- `repository/test_u_makefile.py` covers target/command contracts;
  `repository/test_u_makefile_environment.py` covers interpreter selection and safe environment
  management.  Their unit-only `make` fixture supplies a frozen callable `MakeRunner` from
  `support/make.py`, with current-environment sanitization and bounded subprocess execution for
  every call.  Interpreter stubs use independent fixture paths, and installation dry runs compare
  complete managed-interpreter commands for explicit POSIX and Windows layouts.  Rejected
  environment reuse preserves existing directories, files, symlinks, and target bytes; these cases
  never install tools or replace the checkout's environment.
- Artifact composition tests (`test_u_artifact_report.py`) share a frozen callable `CapturedReport`
  retaining fresh policy and typed request defaults.  Each call checks policy and consumer bytes on
  success or failure.  Request, signing, and override rejection cases require exact owned
  diagnostics; accepted overrides compare complete reports.  Both plist formats preserve supplied
  claims with or without final detail-log newlines and unrelated observations; native verification
  remains an explicit caller duty.
- Release-draft tests (`test_u_release_draft.py`) share fresh explicit input arguments, compare
  complete pending/waived records against independent variant expectations, and require exact
  rejection diagnostics.  Forward/reversed gate declarations retain sorted output.  Mutating a draft
  leaves the policy and a separately generated draft unchanged; drafts never establish readiness.
- Native Apple release identity tests (`test_u_apple_release.py`) retain exact target/configuration
  selection, literal agreement before normalization, and explicit tag matching.  Malformed version
  and build values are tested in either selected configuration; normalization runs in forward and
  reversed selection order.  Complete returned identities and unchanged native object graphs are
  checked after both successful validation and rejected inputs.
- Reporting and shared-support tests mirror their modules at the unit root.  Make and executed
  workflow-guard suites live under `repository/`; static hook/workflow policy suites live under
  `tests/meta/repository/`.  `test_u_reporting.py` covers ordered command results, text/JSON
  envelopes, and aggregate status using shared independent expectations.
  `test_u_support_reporting.py` isolates single-pass text reporting: its local iterable rejects
  truthiness, length queries, and repeated iteration requests.  Iterator and print failures
  propagate unchanged, preserving partial output where applicable and leaving later diagnostics
  unconsumed after a print failure.  `tests/meta/repository/test_m_pre_commit.py` selects exactly
  one hook within its configured repository, preserving intentional remote/local ID reuse.  Hook
  YAML and package metadata are parsed once and verified unchanged at module teardown.  Ruff
  dependency selection uses the parsed package name and requires one canonical requirement; hook
  contracts are inspected without installation or execution.  `test_u_support.py` separates
  discovery and release normalization class suites; `test_u_init.py` owns installed-version lookup
  and source-import fallback cases.  Discovery expectations are independent of glob traversal and
  retain native path-case rules; matching symlinks remain unopened, and empty-input cases preserve
  their bytes and existence.  Synthetic metadata cases preserve complete installed version strings
  and intentional exports, retain the source-import fallback, and propagate unexpected lookup
  errors.  They do not establish a release tag or installed-artifact version.

Source and repository-behavior suites inherit the `unit` marker.  Repository structure and
configuration suites inherit `meta`; shared fixtures remain available across layers.  Checker tests
may construct or load configuration to exercise a validator; configuration-only validation belongs
in `config/`.

Across `tests/`, prefer strings for ordinary pytest parameter-name declarations, using
comma-separated names for multiple arguments.  Tuples are appropriate when they make long
declarations easier to read.  This is a readability convention, not a performance optimization.
Preserve single-argument unpacking semantics: `'value'` treats each case as its value, while
`('value',)` expects each ordinary case to wrap that value in a one-element sequence.

Unit suites use tuples for literal outer case and ID collections, including named tables.  Preserve
payload types, including mutable lists used as invalid inputs.  Generated tables may use
comprehensions.

## Discovery and Selection

Use `test_u_*.py` for unit modules, `test_i_*.py` for integration modules, `test_e_*.py` for e2e
modules, and `test_m_*.py` for meta modules.  These prefixes reduce cross-layer module-name
collisions and remain compatible with pytest's default `test_*.py` discovery.  Function and method
names continue to use `test_`.  Keep package directories and the configured
`--import-mode=importlib`: unit subpackages can still have matching basenames, such as their
automation test modules.

`make test` and plain pytest collect unit, integration, and deterministic repository meta-tests.
`make test-host` selects the same three paths; `make test-repository` selects only
`tests/meta/repository/`, and `make test-unit` remains unit-only.  Artifact tests remain opt-in
because building and installing distributions may access package indexes.

Selecting `tests/` explicitly collects all test layers.  Marker filters operate only on the selected
paths: `python -m pytest -m meta` runs repository meta-tests from default discovery, whereas
selecting `tests/meta/` also includes the artifact suite.  Use `make test-distribution` for
artifact-only checks.  No CDK synthesis, deployment, or cloud credentials are involved.

## Dependency Prerequisites

Install the project and development tools with `make dev PY=python3.13` (or `PY=python3.14`), or
install `-e '.[dev]'` in an active supported Python environment.  Default tests do not require cloud
credentials or package-index access.  Artifact tests may download build and installation
dependencies; see the [contributing guide] for isolated environments and dependency boundaries.

## Shared Fixtures

The [test configuration] registers [artifact fixtures], hosted-policy, and guardrail fixtures as
pytest plugins.  Both artifact layers reuse one wheel and one sdist per session, either from
`--artifact-dir` or an isolated temporary build.  The directory must contain exactly one wheel and
one sdist before `twine check` runs.  Archive assertions share an explicit package-file contract
across both formats while retaining source-only documentation, tests, and build files.  Member names
must be unique; wheel metadata and console-entry records must each be unique and share one
distribution directory.  Inspection never extracts archives into the checkout.  Installation tests
remove source-path overrides and exercise the installed CLI outside the checkout.

The installer suite in `e2e/test_e_installers.py` exercises local wheel and sdist files through pip,
pipx, and uv.  Pinned installer tools live in a separate temporary environment; each case owns its
application environment and tool homes.  Console/module versions, help, and failing checks are
verified outside the checkout.  These tests do not upload to a package index or configure accounts.

Use the session-scoped `repository_root` fixture for project-level fixture needs.  Keep fixtures at
the narrowest useful scope and put cross-layer helpers in `support/`.  Do not add empty layers for
infrastructure or examples that this project does not have.

Automation, file-policy, selection, and Apple release configuration tests share the frozen callable
`PolicyWriter` in `support/policies.py`.  It writes complete embedded tables/array tables or one
explicit domain's contents, removing the root header and namespace prefixes from standalone table
headers.  Values remain unchanged; this fixture transform does not parse or merge arbitrary TOML.
Automation array suites parameterize keys directly and retain duplicates and declaration order for
all six settings under both policy sources, including interleaved values that would change under
sorting.

File-policy configuration cases compare complete owned diagnostics for invalid rules, tables,
preservation exceptions, and required paths.  Malformed-template syntax details come from an
independent native formatter oracle.  Successful loads compare complete models with explicit default
fields, ordered selections, and preservation reasons under both policy sources; fixture bytes remain
unchanged.

Selection tests (`unit/config/test_u_selection.py`) specify baseline checks independently, compare
complete plans, and require exact diagnostics; named profiles override even invalid default
selections.  Authoritative input and standalone precedence cases live separately in
`unit/config/test_u_common_consumer_policy.py`, preserving unreadable-policy and no-fallback
boundaries.  Settings reads and plan loading run independently for malformed TOML, standalone
precedence, directory/dangling inputs, and undecodable bytes.  Cases require one selected UTF-8
read, complete settings or plans, native TOML diagnostics and chained causes, and unchanged fixture
bytes and symlink targets; malformed metadata cannot be used as a fallback.

Keep helpers used by one unit module in that module.  Fixtures shared only by unit modules belong in
`tests/unit/conftest.py`; register cross-layer fixtures from `support/` in the root conftest.  The
unit-only `headers` fixture shares a function-scoped consumer policy and restores its simulated
Git-unavailable boundary independently for each case.  The `python_policy` and
`unresolved_python_reference` fixtures provide independent policy inputs and workflow expressions
for Python-policy checker suites, without running validation during fixture setup.
`support/symlinks.py` provides the unit/integration `symlink` fixture, preserving directory targets
on Windows and skipping only unavailable operations or permission restrictions.  Relative directory
targets are classified against the link's parent without changing stored target text; isolated
fixture regressions live in `unit/repository/test_u_symlink_fixture.py`.  Unexpected filesystem
errors propagate.

Inventory and release fixtures share the frozen `GitRunner` in `support/git.py`.  Each command
filters inherited Git overrides, ignores system/global configuration, and disables hooks, signing,
and terminal prompts while retaining ordinary process settings.  Existing adapters preserve stripped
UTF-8 inventory output with universal newlines and exact release bytes.  Release consumers also
isolate ambient Git settings for fingerprint calls made by the source under test.

## Suite Design

Start each Python module docstring with its actual dotted `:mod:` identity and `module.` (or
`package.` for an initializer), followed by a blank line and a scope sentence.  Suite summaries
begin with `Unit tests for`, `Integration tests for`, `End-to-end tests for`, or `Meta tests for`.
Unit suites name their mirrored source module where applicable; schema and repository automation
suites name their contract instead.  Fixture modules describe their shared pytest or test-support
role.  Put additional purpose, isolation boundaries, and maintainer guidance under one optional
NumPy-style `Notes` section, preserving the documentation details.  Keep docstring lines within 79
characters, including indentation.

Use the module docstring as the single home for descriptive file documentation.  Integrate unique
responsibilities and maintainer guidance into its `Notes` section rather than repeating them in a
file header comment.  Preserve required license notices, shebangs, encoding declarations, and
tooling directives as comments where applicable.

Group related scenarios into plain pytest `Test*` classes with instance methods; use fixtures rather
than constructors or shared mutable class state.  Alphabetize classes, methods, and fixtures within
logical groups, preserving fixture/hook sections and definition-time dependencies.  Put each
function or method parameter on its own line with a trailing comma, including `self` when other
parameters exist.  Only a sole `self` parameter may remain inline; parameterless definitions remain
compact.  Parameterize inputs that share a contract so each scenario has independent setup and
failure reporting; reserve loops for assertions about one result.  Check fields of one returned
configuration together rather than recreating it for each field.  Assert specific diagnostics, not
merely a nonempty result.  For complete collections, assert expected names, counts, and order rather
than using predicates that also pass on empty output.  For mutation cases, verify the source marker
exists before replacing it.  Compare file-byte snapshots when checking that validation preserves
consumer inputs, including rejected configurations.  For read-only AST helpers, compare structural
snapshots including source locations as well as node identities and traversal order.  The
`write_file` fixture supplies a frozen callable `FileWriter` that creates temporary UTF-8 repository
files with a root retained per fixture instance.  Keep domain-specific policy fixtures local to
their test module unless multiple layers use them.  Hosted policy/API fixtures and shared status
assertions live in `tests/support/hosted.py`, with prefixed fixture names and function scope so
mutable API responses remain isolated.  Hosted configuration cases belong in `unit/config/`,
GET-adapter and observation cases in `unit/checks/`, and public CLI reporting in `integration/`.
Python boundary consumers in `tests/support/python_boundaries.py` share inert source and policy
cases across native checker unit tests and direct/aggregate CLI integration tests.  A frozen
`PythonBoundaryCase` names the root and complete expected findings; both layers reject extra
diagnostics and preserve their order.  Cases include combined import/symbol failures and imports
reported before earlier symbol locations.  Unit cases cover relative imports and path-derived
ownership for flat/src modules and package initializers, with unchanged fixture bytes throughout.

Use shared generic records and protocols for comparable native facts while retaining concrete types
for language-specific observations.  Wrap collaborators imported from their defining module, and
patch the name where the checker looks it up; incidental imports are not module exports.  Keep
parameterized expectations explicit instead of deriving them from scenario names.

Apple metadata CLI tests separate explicit file contracts (`integration/test_i_apple_metadata.py`)
from discovery and all-configuration scope (`integration/test_i_apple_metadata_discovery.py`).
Their consumer roots and external symlink targets share one pytest-owned case directory.  Cases
guard text mutations, compare complete public JSON/text output, and verify that escaped targets
remain unread and unchanged.  Shared native literals and expected messages live in
`support/apple_metadata.py`.  Unit read-cache cases (`unit/checks/test_u_apple_metadata_reads.py`)
share ordered damaged/repaired stages repeated after success, preserve all fixture bytes or input
absence, and require one read per path/adapter.  Interleaved plist and Xcode rules over the same
path run in both adapter orders, keeping successful and failed parses independent while later
validation calls inspect repaired inputs afresh.  Policy acceptance and rejection run in both rule
orders for each adapter, so cached documents cannot bypass rule-local checks or poison later
successful policies.

Integration scenarios use focused class suites and immutable outer parameter tables; mutable CLI
argument values remain local to their scenarios.  Release-draft and captured-artifact report cases
share `PolicyWriter` for standalone policy setup, preserving literal values when removing embedded
table namespaces.  Invalid-usage input guards intercept `Path.open`, covering text, binary, and
streamed reads.  Process-launch guards intercept `subprocess.Popen`, covering convenience calls such
as `run` and `check_output` as well as direct launches.

Upstream CLI dispatch shares one command/format/state matrix with independent consumers for
baseline, checksum drift, and malformed manifests.  Complete JSON/text expectations distinguish
metadata-only validation from byte checks, retain ordered schema/coverage failures, and expose
digests only for explicit diff output.  Mutated cases first run successfully so repeated calls must
reread changed inputs.  Every invocation preserves all consumer bytes.

Apple CI integration cases apply ordinary/expanded coverage only to matrix output; direct and
profiled checks run once each.  Complete version, ordered row, and native-report expectations retain
success-then-damage rereads, forbid subprocess launches, and preserve GitHub output absence and all
consumer bytes after each call.

Parameterized CLI-format fixtures in `integration/conftest.py` cover default text, explicit text,
and JSON independently for hosted and native commands; invalid configuration must fail before the
observer runs.  A shared function-scoped selection factory in that conftest configures individual,
explicit aggregate, and profile dispatch for a caller-supplied consumer root.  Source-command
success and missing-input cases use separate consumers and byte snapshots; YAML text/file parser
cases use a parameterized fixture so failures are reported independently.  Toolchain suites likewise
isolate scoped workflow states and CI preference modes.  Swift compiler observations share
accepted/rejected cases without requiring Python metadata; independent CI expectations distinguish
preferred, supported, and unsupported declarations with stable diagnostic ordering and an
external-tool execution guard.  Shared workflow version tests separate complete
observation/provenance contracts (`checks/test_u_toolchain_policy.py`) from malformed documents,
missing declarations, and unsupported references (`checks/test_u_toolchain_policy_inputs.py`).
Resolution never borrows environment or matrix values from sibling jobs; roles come from the caller,
and each workflow retains its original bytes.  Missing, undecodable, and permission-denied Swift
inputs assert exact diagnostics and unchanged input bytes.  Swift policy permission cases require
one read per local, manifest, and workflow input in that order, including after a failed read.
Escaping symlink cases retain consumers and outside targets within one pytest-owned directory,
verify that rejected targets stay unopened, and compare all fixture bytes.  Loader defaults are
tested under `config/`.  Subprocess tests use timeouts; Make runs against a temporary copy of the
Makefile, and Make and Git fixtures exclude inherited tool configuration where it can change the
result.  Synthetic inventory Git commands discard inherited `GIT_*` controls and disable
system/global configuration, preserving ordinary process settings such as `PATH`.  The Make runner
derives configurable variables from the copied Makefile and strips caller overrides such as
`TEST_ARGS`; pass deliberate overrides as Make command arguments instead.  Header-policy unit
fixtures simulate missing Git by default, with explicit subprocess outcomes for inventory cases.
Required-file and header-policy cases use separate class suites.  Configuration cases share a writer
for standalone and embedded policy tables, including array tables.  Directive presence, optional
schema preambles, required maintainer notes, and rule ordering are parameterized with fresh
consumers and file-byte snapshots, including rejected inputs.  Actionlint unit tests inspect the
temporary source view during the mocked tool call and check cleanup after successful execution, tool
failure, and process-launch failure.

Installed-CLI scenarios share a module-scoped environment per artifact, but each consumer check gets
its own temporary project.  Help and version checks exercise both the console script and module
entry point for each artifact.  Shared class-level entry-point cases also run Markdown and file
policies through both interfaces, without a pass-through Boolean fixture.  Passing and failing
policy cases compare complete command output and all consumer-file bytes after checking.  Installed
inventory cases verify committed text/binary checksums and revision bindings in JSON and SPDX,
despite staged and worktree edits.  Standalone-profile cases assert complete selected-check results.
Version output must equal the selected artifact filename version rather than merely parse as a
version.  Coverage is diagnostic; no reduced threshold masks regressions.

E2e scenarios use class suite instance methods and immutable outer parameter tables.  Installed
release-contract cases share console/module selection at class scope, retaining independent consumer
inputs and both distribution formats.

`e2e/conftest.py` supplies artifact installations shared by the e2e modules, with the process helper
in `support/installation.py`.  `make test-installation` selects the entire e2e directory, including
the [consumer examples].  `support/examples.py` parameterizes Swift, Python, Python CDK, dbt, and
Markdown consumers, copies their maintained inputs, and supplies independent drift cases to
integration and installed execution tests.  Each consumer's own pinned hook runner is selected for
that example.  The latter install the example's pinned pre-commit runner alongside the wheel or
sdist under test, put installed commands on PATH, and clear inherited Make/Git/hook overrides.  Each
case owns a disposable consumer.

Integration example cases share a function-scoped guardrails/JSON argument fixture.  It returns a
fresh list for the CLI contract; command execution, diagnostics, and byte snapshots remain explicit
in each test.

Consumer adoption tests execute Make, a Git commit through an actually installed pre-commit hook,
and the workflow step's command locally.  Matching cases pass; documentation failures fail every
caller; recipe, hook-argument, CI-command, and working-directory drift fail Make and Git-hook
execution with specific diagnostics.  Source-byte comparisons exclude disposable Git metadata and
keep tool caches outside consumers.  These tests require Git, Make, and a POSIX shell and run on
Linux/macOS; Windows skips these examples while retaining native installed-CLI tests.  Integration
tests also reject changed Python-version and dependency declarations in Python/CDK consumers while
their wiring remains valid.  Application tests and CDK synthesis are separate optional commands in
each example.  Local execution does not establish hosted workflow results, installation from the
examples' Git pins, or branch enforcement.

The dbt and Markdown examples also carry independent domain mutations through the public CLI, Make,
installed hooks, and local workflow commands. dbt metadata-only checks pass without the installed
fixture, while full checks reject missing bytes.  Markdown copies initialize a temporary Git index
so Title Case and reference-policy failures exercise tracked files.  Artifact contracts verify that
source distributions retain every new example input, including hidden wiring.

Guardrail contract fixtures live in `tests/support/guardrails.py` and serve configuration, checker,
and CLI tests.  Cases cover non-Python consumers, explicit profiles, structured results, root
containment, and independently reported Make/hook/workflow drift without executing those inputs.
Guardrail configuration cases compare complete defaults, exact identifier/path diagnostics, and
unchanged policy snapshots.  Invalid settings, self-inspecting profiles, and escaping symlinks run
under both standalone and embedded policy, sharing `PolicyWriter` with the snapshot cases.  Their
dangling/existing symlink targets stay within each test's pytest-owned directory and must be
rejected before opening the outside file.  Profile validation reuses one configuration read and
preserves the entire decoded mapping.  Make-comment regressions distinguish harmless separators from
extra commands; hook cases retain strict YAML boolean typing and select mutation inputs
independently of expected diagnostics.  Missing-input cases cover every nonempty combination with
exact native errors and one read per Make/hook/workflow input in that order.  Malformed-YAML cases
isolate hooks, workflows, and both; native parser errors, owned duplicate-key errors, and invalid
contract shapes have complete ordered expectations.  Shared parameterized fixtures prepare matching,
Make, hook, and workflow cases for standalone, default-selection, and self-inspecting profile
commands.  In-process and installed tests give each combination a fresh consumer.
`support/files.py` provides recursive byte snapshots, including nested files, for read-only
comparisons; these snapshots do not record empty directories or file metadata.

Linked-heading tests (`checks/test_u_docs_linked_headings.py`) share the UTF-8 fixture writer,
compare exact owned diagnostics, and preserve all consumer bytes.  Their visible-text matrix
includes emphasis, inline code, titled links, image labels, and document-local references.  Every
form runs alone and after a plain heading to verify shared duplicate counters; parser reuse remains
isolated between documents in either inspection order.

Markdown destination tests live in `unit/checks/test_u_docs.py`; heading collisions, explicit
anchors, and per-run target caching live in `checks/test_u_docs_anchors.py`.  Cache cases cross dot,
encoded, and symlink aliases with single/multiple sources, then edit the target to require fresh
anchors on the next validation run.  Initial, unchanged, and edited stages each use a fresh spy and
require one canonical target scan, preserving fixture bytes and complete findings.  Markdown suffix
casing covers existing/missing fragments.  Non-Markdown fragment cases share existing/missing file
setup and require exactly one source Markdown open; binary and UTF-8 targets remain unopened and
retain their bytes.  Source discovery and exclusions are in `checks/test_u_docs_discovery.py`;
eligible directories must be scanned exactly once without fixing filesystem enumeration order, and
native symlink target text is preserved alongside fixture bytes.  File links, directory links with
and without Markdown suffixes, and dangling links share setup and retain independent targets.
Traversal/symlink boundaries are in `checks/test_u_docs_containment.py`.  Rejected traversal/symlink
cases require exactly one source open and no target/anchor reads, including independently encoded
dots and separators.  Escaping symlinks cross readable, undecodable, and dangling targets;
containment precedes missing-target diagnostics, and native link target text remains unchanged.
Containment cases share independent link/image/reference templates and create only the selected
symlink.  Explicit external Markdown destinations remain unopened when the source set is fixed, with
consumer bytes and link identity preserved.  Separate discovery cases retain exactly one lexical
source-symlink read and propagate invalid UTF-8 errors, preserving the documented distinction
between source selection and link-target confinement.  Reference/image cases live in
`checks/test_u_docs_references.py`, where wrapped, titled, and spaced destinations cross unused
standalone definitions with explicit full link/image references.  Accepted and rejected
reference/image syntax shares target setup, including full and collapsed image references with
normalized or undefined labels.  Symlink cases require exactly one source-document open and verify
unread existing and dangling external targets.  Fence/comment/anchor syntax lives in
`checks/test_u_docs_syntax.py`.  Shared anchor templates cross HTML attribute names and quote
styles.  Fence cases carry their own IDs and independent expected physical line numbers;
backtick/tilde variants cover mismatched, longer, and unclosed delimiters while preserving input
bytes.  Discovery cases use an independent expected exclusion list and assert traversed directory
scopes, so implementation edits cannot silently remove case coverage.  Maintained GitHub/lookalike
paths share a source-selection matrix beside generated/vendor inputs; only the maintained source is
read once as UTF-8, and complete diagnostics and fixture bytes are preserved.  Lexical discovery
retains symlink matches; resolved confinement applies to explicit link destinations.  Containment
cases preserve both consumer and external fixture bytes, and missing-root checks verify no directory
is created.  The split preserves the original scenarios and detailed method documentation.

Safety regression suites separate workflow trust/approval policy (`checks/test_u_safety.py`), npm
manifest/lockfile contracts (`checks/test_u_safety_npm.py`), and cyclic/shared aliases with failure
isolation (`checks/test_u_safety_traversal.py`).  The workflow matrix distinguishes native YAML
parse failures from exact policy diagnostics without inspecting source strings to choose assertions.
Its case IDs stay independent of raw workflow text, and complete native YAML errors come from a
separate safe parse.  Exception cases cross both privileged triggers, inclusive/future/expired
reviews, trigger removal, and direct head checkout: approvals never authorize privileged checkout,
and combined findings retain their order.  Escaping workflow targets remain unopened whether their
bytes are readable or undecodable. npm shape/lockfile cases share one harness with exact ordered
reads and independent native JSON error details.  Drift cases use explicit ordered diagnostics,
including simultaneous root/resolved mismatches. npm matrices share one immutable dependency-group
list and require complete drift diagnostics.  Safety traversal cases reuse the scoped
`DiscoveryFault` and cover empty and interrupted glob results with independent, same-named
workflows.  Failed-pattern partial inventories are discarded; later workflows and npm pairs retain
their ordered findings.  Byte snapshots cover all workflow, manifest, and lockfile fixtures,
including recursive and shared aliases.

Shared YAML traversal tests cover deep parsed containers, depth-first order, caller-supplied visited
sets, and repeated aliases.  Checker tests separately verify cyclic YAML input, retained policy
diagnostics, and unchanged source bytes.  Mapping/sequence cycle text is parameterized directly,
preserving explicit case IDs and independent workflow-policy selections.  Traversal depth tests
construct Python containers directly so parser limits do not mask walker bugs.  Parser cases share a
frozen `YamlParser` fixture selecting text or file input.  File cases verify byte preservation even
when parsing raises, and both interfaces check exact owned errors and mapping labels.  One rejection
matrix checks default/custom labels for top-level and nested key errors; native parser details are
compared with an independent safe-loader result.  Scalar-type expectations and cyclic-alias identity
have separate cases, including mixed-case booleans and YAML words that must remain strings.

## Common Commands

After installing development dependencies:

```console
make test
make test-unit
make test-unit UNIT_TEST_ARGS="tests/unit/checks"
make test-unit UNIT_TEST_ARGS="tests/unit/config"
make test-unit UNIT_TEST_ARGS="tests/unit/schemas"
make test-unit UNIT_TEST_ARGS="tests/unit/repository"
make typecheck MYPY=".venv/bin/python -m mypy tests/unit/checks"
make test-integration
make test-repository
make test-distribution
make test-installation
make test-full
python -m pytest -m integration
python -m pytest tests/meta tests/e2e --artifact-dir dist
python -m pytest --cov=popo --cov-branch --cov-context=test --cov-report=term-missing
```

See the [contributing guide] for setup and dependency prerequisites.

[contributing guide]: ../CONTRIBUTING.md
[consumer examples]: ../examples/README.md
[test configuration]: conftest.py
[artifact fixtures]: support/artifacts.py
