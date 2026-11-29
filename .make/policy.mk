# policy.mk
# .make
#
# Copyright © 2026 Dagitali LLC. All rights reserved.
#
# Shared repository-policy entry points with consumer-selected command dispatch.
#
# Responsibilities
# - Expose self-checks, commit checks, documentation, and action-pin checks.
# - Keep hosted inspection explicit and separate from ordinary checks.
#
# Maintainer Notes
# - Configure PROJECT_TOOLS_COMMAND before inclusion to select a bounded runner.
# - Default dispatch uses the selected Python interpreter and tooling module.
# - Never choose a default goal, install tools, or modify hosted settings.

# SECTION: VARIABLES

PROJECT_TOOLS_MODULE ?= popo
PROJECT_TOOLS_COMMAND ?= $(PYTHON) -m $(PROJECT_TOOLS_MODULE)
HOSTED_AUDIT_ARGS ?=
SELF_CHECK_COMMAND ?= $(PROJECT_TOOLS_COMMAND) check-all
PRE_COMMIT_CHECK_TARGETS ?= self-check

# !SECTION

# SECTION: PHONY TARGETS

##@ Quality

.PHONY: check-pre-commit
check-pre-commit: $(PRE_COMMIT_CHECK_TARGETS) ## Run configured local pre-commit checks
	@test -n "$(strip $(PRE_COMMIT_CHECK_TARGETS))" || (echo "PRE_COMMIT_CHECK_TARGETS must select repository checks" >&2; exit 2)

.PHONY: check-upstream-manifests
check-upstream-manifests: ## Validate configured upstream provenance and copied bytes
	@$(PROJECT_TOOLS_COMMAND) check-upstream-manifests

.PHONY: github-actions-pins
github-actions-pins: ## Verify remote GitHub Actions use immutable commits
	@$(PROJECT_TOOLS_COMMAND) check-github-actions-pins

# Hosted inspection is an explicit read-only operation, never a routine dependency.
.PHONY: hosted-audit
hosted-audit: ## Audit configured GitHub settings (opt-in, read-only; requires gh)
	@$(PROJECT_TOOLS_COMMAND) audit-github-settings $(HOSTED_AUDIT_ARGS)

.PHONY: self-check
self-check: ## Run the configured repository self-check command
	@test -n "$(strip $(SELF_CHECK_COMMAND))" || (echo "SELF_CHECK_COMMAND must select a repository check command" >&2; exit 2)
	$(SELF_CHECK_COMMAND)

##@ Documentation

.PHONY: docs-markdown
docs-markdown: ## Check Markdown links and anchors
	@$(PROJECT_TOOLS_COMMAND) check-docs

# !SECTION
