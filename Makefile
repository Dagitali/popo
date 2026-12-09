# Makefile
# popo
#
# Copyright © 2026 Dagitali LLC. All rights reserved.
#
# Facilitates automation for local development environments.
#
# Responsibilities
# - Automate common local setup, quality, testing, and packaging workflows.
# - Provide stable, discoverable entry points shared by contributors and CI.
#
# Maintainer Notes
# - Keep common target names consistent when their behavior is equivalent.
# - Keep project-specific commands and variables clearly labeled so reusable
#   conventions can be extracted without coupling projects.
# - Prefer overridable variables for paths, interpreters, and outputs.
# - Honor active environments, otherwise prefer the managed environment.
#   Never implicitly install dependencies.
# - Preserve the default check gate and combined lint/format validation.
# - Distribution tests build temporary artifacts unless explicitly given a
#   path.
# - No target publishes packages, deploys resources, or deletes build output.
# - Environment setup is explicit; never replace an existing environment.
#
# References
# - GNU Make documentation:
#   https://www.gnu.org/software/make/manual/make.html
# - GNU Make conventions:
#   https://www.gnu.org/prep/standards/html_node/Makefile-Conventions.html
#
# Common Flows
# $ make help
# $ make dev PY=python3.13
# $ make show-venv
# $ make check
# $ make test
# $ make docs-markdown
# $ make check-release

# SECTION: VARIABLES

### Make ###

DEFAULT_TARGET ?= check
CHECK_MAKE_FLAGS ?= --no-print-directory
CHECK_TARGETS ?= lint typecheck test self-check
BUILD_TARGETS ?= dist
FORMAT_TARGETS ?= format-python
FORMAT_CHECK_TARGETS ?= format-python-check
LINT_TARGETS ?= lint-python
FIX_TARGETS ?= fix-python
HELP_TARGET_WIDTH ?= 22

### Project ###

PROJECT_TOOLS_MODULE ?= popo
TESTS_DIR ?= tests
RELEASE_VERSION ?=
HOSTED_AUDIT_ARGS ?=

### Python ###

# PY bootstraps the managed environment; PYTHON remains the check interpreter.
PY ?= python3
MINIMUM_PYTHON_VERSION ?= 3.13
MAXIMUM_PYTHON_VERSION ?= 3.15

# Retain PATH-based resolution for an already active Python environment.
ifneq ($(strip $(VIRTUAL_ENV)),)
PYTHON ?= python3
endif
MYPY ?= $(PYTHON) -m mypy
PYTHON_BUILD ?= $(PYTHON) -m build
TWINE ?= $(PYTHON) -m twine
PYTHON_FORMAT_PATHS ?= .
PYTHON_DIST_DIR ?= dist

# Local checks use this checkout, even when an editable-install hook is unavailable.
# Distribution installation tests explicitly remove this source-path override.
export PYTHONPATH := $(CURDIR)/src$(if $(PYTHONPATH),$(if $(filter Windows_NT,$(OS)),;,:)$(PYTHONPATH))

### Installation ###

PIP_INSTALL_FLAGS ?= --disable-pip-version-check
RUNTIME_INSTALL_ARGS ?= -e "$(CURDIR)"
DEV_INSTALL_ARGS ?= -e "$(CURDIR)[dev]"

### Packaging (Python) ###

DIST_BUILD_COMMAND ?= $(PYTHON_BUILD) --outdir "$(PYTHON_DIST_DIR)"
DIST_CHECK_COMMAND ?= $(TWINE) check "$(PYTHON_DIST_DIR)"/*

### Testing ###

TEST_ARGS ?=
UNIT_TEST_PATH ?= $(TESTS_DIR)/unit
UNIT_TEST_ARGS ?= $(TEST_ARGS) "$(UNIT_TEST_PATH)"
INTEGRATION_TEST_PATH ?= $(TESTS_DIR)/integration
INTEGRATION_TEST_ARGS ?= $(TEST_ARGS) "$(INTEGRATION_TEST_PATH)"
REPOSITORY_TEST_PATH ?= $(TESTS_DIR)/meta/repository
REPOSITORY_TEST_ARGS ?= $(TEST_ARGS) "$(REPOSITORY_TEST_PATH)"
DISTRIBUTION_TEST_PATH ?= $(TESTS_DIR)/meta/test_m_package_artifacts.py
DISTRIBUTION_TEST_ARGS ?= $(TEST_ARGS) "$(DISTRIBUTION_TEST_PATH)"
INSTALLATION_TEST_PATH ?= $(TESTS_DIR)/e2e
INSTALLATION_TEST_ARGS ?= $(TEST_ARGS) "$(INSTALLATION_TEST_PATH)"

# Host regressions remain separate from artifact and clean-install tests.
HOST_TEST_ARGS ?= $(TEST_ARGS)
HOST_TEST_PATHS ?= "$(UNIT_TEST_PATH)" "$(INTEGRATION_TEST_PATH)" "$(REPOSITORY_TEST_PATH)"

include .make/common.mk .make/python.mk .make/policy.mk

# !SECTION

# SECTION: PHONY TARGETS

##@ Utilities

.PHONY: install
install: venv ## Install runtime dependencies in the managed environment
	"$(VENV_PYTHON)" -m pip install $(PIP_INSTALL_FLAGS) $(RUNTIME_INSTALL_ARGS)

##@ Quality

.PHONY: apple-ci-policy
apple-ci-policy: ## Validate configured Apple CI policy (consumer roots only)
	$(PYTHON) -m $(PROJECT_TOOLS_MODULE) check-apple-ci-policy --root "$(or $(CHECK_ROOT),.)"

.PHONY: check-pre-push
check-pre-push: check ## Run the local pre-push checks

.PHONY: typecheck
typecheck: ## Check Python types using pyproject.toml
	$(MYPY)

.PHONY: dependency-policy
dependency-policy: ## Verify lowest dependency constraints match package metadata
	$(PYTHON) -m $(PROJECT_TOOLS_MODULE) check-dependency-boundaries

.PHONY: python-policy
python-policy: ## Verify the repository-wide supported Python version policy
	$(PYTHON) -m $(PROJECT_TOOLS_MODULE) check-python-policy

.PHONY: release-changelog
release-changelog: ## Verify a dated changelog section (RELEASE_VERSION=x.y.z)
	@test -n "$(strip $(RELEASE_VERSION))" || \
		(echo "RELEASE_VERSION is required" >&2; exit 2)
	$(PYTHON) -m $(PROJECT_TOOLS_MODULE) check-release-changelog "$(RELEASE_VERSION)"

##@ Testing

.PHONY: test
test: ## Run the default regression suite
	$(PYTEST) $(TEST_ARGS)

# Without --artifact-dir the fixtures build fresh artifacts in a temporary directory.
.PHONY: test-distribution
test-distribution: ## Build temporary distributions and verify contents and metadata
	$(PYTEST) $(DISTRIBUTION_TEST_ARGS)

.PHONY: test-full
test-full: test test-distribution test-installation ## Run all available test suites

.PHONY: test-installation
test-installation: ## Build and smoke-test wheel and sdist in clean environments
	$(PYTEST) $(INSTALLATION_TEST_ARGS)

.PHONY: test-integration
test-integration: ## Run CLI dispatch and reporting integration tests
	$(PYTEST) $(INTEGRATION_TEST_ARGS)

.PHONY: test-repository
test-repository: ## Run deterministic repository structure and policy meta-tests
	$(PYTEST) $(REPOSITORY_TEST_ARGS)

.PHONY: test-unit
test-unit: ## Run isolated checker and automation contract tests
	$(PYTEST) $(UNIT_TEST_ARGS)

##@ Packaging

.PHONY: dist
dist: ## Build and validate Python distributions without deleting existing output
	$(DIST_BUILD_COMMAND)
	$(DIST_CHECK_COMMAND)

.PHONY: check-release
check-release: check dist ## Validate source and the same built release artifacts
	$(PYTEST) $(TEST_ARGS) "$(TESTS_DIR)/meta" "$(TESTS_DIR)/e2e" --artifact-dir "$(PYTHON_DIST_DIR)"

# !SECTION
