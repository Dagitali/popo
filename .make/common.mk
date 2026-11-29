# common.mk
# .make
#
# Copyright © 2026 Dagitali LLC. All rights reserved.
#
# Language-independent Make help and configured workflow aggregation.
#
# Responsibilities
# - Compose consumer-selected checks, formatting, and builds without tool setup.
# - Retain independent check execution and propagate failed verification.
#
# Maintainer Notes
# - Set consumer defaults and optional HELP_DETAILS before including this file.
# - No language modules, project paths, or policy commands are imported here.
# - Source rewrites require explicit targets; no target downloads or publishes.

# SECTION: VARIABLES

DEFAULT_TARGET ?= help
HELP_TARGET_WIDTH ?= 22
CHECK_TARGETS ?= lint test self-check
CHECK_MAKE_FLAGS ?= --no-print-directory -k
FORMAT_TARGETS ?=
FORMAT_CHECK_TARGETS ?=
LINT_TARGETS ?=
FIX_TARGETS ?=
BUILD_TARGETS ?=
HELP_DETAILS ?=

.DEFAULT_GOAL := $(DEFAULT_TARGET)

# !SECTION

# SECTION: PHONY TARGETS

##@ Utilities

.PHONY: help
help: ## Show targets and consumer-provided configuration notes
	@awk 'BEGIN {FS=":.*##"; printf "Usage: make <TARGET>\n"} \
	/^## / {note=substr($$0, 4)} \
	/^[a-zA-Z0-9_-]+:$$/ {if (note) printf "  %-*s %s\n", $(HELP_TARGET_WIDTH), substr($$0, 1, length($$0)-1), note; note=""} \
	/^[a-zA-Z0-9_-]+:.*##/ {printf "  %-*s %s\n", $(HELP_TARGET_WIDTH), $$1, $$2} \
	/^##@/ {printf "\n%s\n", substr($$0, 5)}' $(MAKEFILE_LIST)
	@$(HELP_DETAILS)

##@ Quality and Build Orchestration

# Source rewrites are explicit and never dependencies of ordinary checks.
.PHONY: build
build: $(BUILD_TARGETS) ## Build configured local outputs without publishing
	@test -n "$(strip $(BUILD_TARGETS))" || (echo "BUILD_TARGETS must select local build outputs" >&2; exit 2)

.PHONY: check
check: ## Run the configured ordinary quality gate
	@test -n "$(strip $(CHECK_TARGETS))" || (echo "CHECK_TARGETS must select ordinary checks" >&2; exit 2)
	+$(MAKE) $(CHECK_MAKE_FLAGS) $(CHECK_TARGETS)

.PHONY: fix
fix: $(FIX_TARGETS) ## Apply safe fixes for configured languages
	@test -n "$(strip $(FIX_TARGETS))" || (echo "FIX_TARGETS must select configured language targets" >&2; exit 2)

.PHONY: fmt
fmt: format ## Alias for explicit source formatting

.PHONY: format
format: $(FORMAT_TARGETS) ## Format configured languages; modifies source files
	@test -n "$(strip $(FORMAT_TARGETS))" || (echo "FORMAT_TARGETS must select configured language targets" >&2; exit 2)

.PHONY: format-check
format-check: $(FORMAT_CHECK_TARGETS) ## Check configured formatting without edits
	@test -n "$(strip $(FORMAT_CHECK_TARGETS))" || (echo "FORMAT_CHECK_TARGETS must select configured language targets" >&2; exit 2)

.PHONY: lint
lint: $(LINT_TARGETS) ## Check configured languages without modifying source
	@test -n "$(strip $(LINT_TARGETS))" || (echo "LINT_TARGETS must select configured language targets" >&2; exit 2)

.PHONY: verify
verify: check ## Alias for check

# !SECTION
