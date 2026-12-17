# Makefile
# popo/examples/dbt
#
# Copyright © 2026 Dagitali LLC. All rights reserved.
#
# Delegate repository guardrails to one explicit Popo profile.

.PHONY: guardrails
guardrails:
	popo check-all --profile guardrails

.PHONY: metadata
metadata:
	popo check-dbt-package --metadata-only
