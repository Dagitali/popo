# python.mk
# .make
#
# Copyright © 2026 Dagitali LLC. All rights reserved.
#
# Reusable Python environment, style, and host-test entry points.
#
# Responsibilities
# - Preserve explicit setup, environment reuse, and read-only check boundaries.
#
# Maintainer Notes
# - Include through the root Makefile after setting consumer defaults.
# - Keep project paths and verification composition in the root Makefile.
# - Never select the default goal, download includes, or publish artifacts.

# SECTION: VARIABLES

PY ?= python3
MINIMUM_PYTHON_VERSION ?= 3.13
MAXIMUM_PYTHON_VERSION ?= 3.15
VENV_DIR ?= .venv

# Generic Python consumers can use either virtual-environment layout.
# Windows paths use Make's forward-slash spelling, including drive roots.
ifeq ($(OS),Windows_NT)
VENV_BIN := $(VENV_DIR)/Scripts
VENV_PYTHON := $(VENV_BIN)/python.exe
ACTIVE_ENV_PYTHON := $(VIRTUAL_ENV)/Scripts/python.exe
VENV_ROOT := $(if $(or $(filter /%,$(firstword $(VENV_DIR))),$(findstring :/,$(VENV_DIR))),$(VENV_DIR),$(CURDIR)/$(VENV_DIR))
else
VENV_BIN := $(VENV_DIR)/bin
VENV_PYTHON := $(VENV_BIN)/python
ACTIVE_ENV_PYTHON := $(VIRTUAL_ENV)/bin/python
VENV_ROOT := $(if $(filter /%,$(firstword $(VENV_DIR))),$(VENV_DIR),$(CURDIR)/$(VENV_DIR))
endif

# Explicit overrides win, followed by active, managed, and PATH interpreters.
ifneq ($(strip $(VIRTUAL_ENV)),)
PYTHON ?= "$(ACTIVE_ENV_PYTHON)"
else ifneq ($(shell test -x "$(VENV_PYTHON)" && echo yes),)
PYTHON ?= "$(VENV_PYTHON)"
else
PYTHON ?= python3
endif
PYTEST ?= $(PYTHON) -m pytest
RUFF ?= $(PYTHON) -m ruff
PRE_COMMIT ?= $(PYTHON) -m pre_commit
PIP_INSTALL_FLAGS ?= --disable-pip-version-check
PYTHON_FORMAT_PATHS ?= .
TESTS_DIR ?= tests
HOOK_INSTALL_ARGS ?=
PYTHON_LINT_PATHS ?= $(PYTHON_FORMAT_PATHS)
HOST_TEST_PATHS ?= "$(TESTS_DIR)"
HOST_TEST_ARGS ?=

# !SECTION

# SECTION: PHONY TARGETS

##@ Python Tooling

.PHONY: check-python-runtime
check-python-runtime: ## Validate the bootstrap interpreter version
	@$(PY) -c 'import sys; minimum=tuple(map(int, "$(MINIMUM_PYTHON_VERSION)".split("."))); maximum=tuple(map(int, "$(MAXIMUM_PYTHON_VERSION)".split("."))); sys.exit(0 if minimum <= sys.version_info[:2] < maximum else "Python >=$(MINIMUM_PYTHON_VERSION),<$(MAXIMUM_PYTHON_VERSION) is required")'

.PHONY: dev
dev: venv ## Install pinned development tools; network access, no hooks
	"$(VENV_PYTHON)" -m pip install $(PIP_INSTALL_FLAGS) $(DEV_INSTALL_ARGS)
	"$(VENV_PYTHON)" -m pip check

.PHONY: fix-python
fix-python: ## Apply safe Ruff fixes to Python code
	$(RUFF) check --fix $(PYTHON_LINT_PATHS)

.PHONY: format-python
format-python: ## Format Python code and apply safe Ruff fixes
	$(RUFF) format $(PYTHON_FORMAT_PATHS)
	$(RUFF) check --fix $(PYTHON_LINT_PATHS)

.PHONY: format-python-check
format-python-check: ## Check Python formatting without edits
	$(RUFF) format --check $(PYTHON_FORMAT_PATHS)

.PHONY: hooks
hooks: ## Install optional Git hooks separately from setup
	$(PRE_COMMIT) install $(HOOK_INSTALL_ARGS)

.PHONY: lint-python
lint-python: ## Run Python lint and formatting checks
	$(RUFF) check $(PYTHON_LINT_PATHS)
	$(RUFF) format --check $(PYTHON_FORMAT_PATHS)

.PHONY: setup
setup: dev ## Alias for dev

.PHONY: show-venv
show-venv: ## Report selected environment paths and interpreters
	@printf '%s\n' 'VENV_DIR = $(VENV_DIR)' 'VENV_BIN = $(VENV_BIN)' \
	  'PY = $(PY)' 'VENV_PYTHON = $(VENV_PYTHON)' 'PYTHON = $(PYTHON)'

.PHONY: test-host
test-host: ## Run Python tooling tests against disposable fixtures
	$(PYTEST) $(HOST_TEST_ARGS) $(HOST_TEST_PATHS)

.PHONY: venv
venv: check-python-runtime ## Create or reuse a matching environment; never replace it
	@test -n "$(strip $(VENV_DIR))" && test "$(abspath $(VENV_DIR))" != "$(CURDIR)" && test "$(abspath $(VENV_DIR))" != / || \
	  (echo "VENV_DIR must name a dedicated environment directory" >&2; exit 2)
	@if [ -e "$(VENV_DIR)" ] || [ -L "$(VENV_DIR)" ]; then \
	  if [ -L "$(VENV_DIR)" ] || [ ! -f "$(VENV_DIR)/pyvenv.cfg" ] || [ ! -x "$(VENV_PYTHON)" ]; then \
	    echo "Existing VENV_DIR is not a usable virtual environment; choose another directory" >&2; exit 2; \
	  fi; \
	  current="$$("$(VENV_PYTHON)" -c 'import sys; print("%s.%s" % sys.version_info[:2]) if sys.prefix != sys.base_prefix else sys.exit("Existing environment is incompatible: not a virtual environment")')" || exit 2; \
	  requested="$$($(PY) -c 'import sys; print("%s.%s" % sys.version_info[:2])')" || exit 2; \
	  if [ "$$current" != "$$requested" ]; then \
	    echo "Existing environment is incompatible: Python $$current; requested $$requested. Choose another PY or VENV_DIR; nothing was replaced." >&2; exit 2; \
	  fi; \
	  echo "Using existing environment: $(VENV_DIR)"; \
	else $(PY) -m venv "$(VENV_DIR)"; fi

# !SECTION
