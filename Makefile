# fincon — every command the demo needs, in one place. Documented in docs/RUNBOOK.md.
PY := .venv/bin/python
NPM := npm --prefix app

.DEFAULT_GOAL := help
.PHONY: help setup ingest profile verify test dev build preview catalogue logs sync-docs sync-instructions export-static freeze clean-out

help:  ## List the targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[1m%-20s\033[0m %s\n", $$1, $$2}'

setup:  ## venv + pip install + npm install
	python3 -m venv .venv
	$(PY) -m pip install -r requirements.txt
	$(NPM) install
	$(NPM) run vendor-fonts

ingest:  ## Split the labels out, quarantine them, build the warehouse
	$(PY) -m fincon.cli ingest

profile:  ## Write PROFILE.md, data/CAPABILITY.md, docs/DATA_DICTIONARY.md
	$(PY) -m fincon.cli profile

verify:  ## Run the integrity checks, write out/verification.ndjson
	$(PY) -m fincon.cli verify

test:  ## Prove the seal can fail (4 tests)
	$(PY) -m tests.test_seal

dev:  ## Start the Vite dev server on :5173 (stays up for the whole session)
	$(NPM) run dev

build:  ## Type-check and build the frontend into out/static/app
	$(NPM) run build

preview:  ## Serve the built bundle on :4173, same API endpoints as dev
	$(NPM) run preview

catalogue:  ## List every registered metric and control
	$(PY) -m fincon.cli catalogue

logs:  ## Tail the query log
	$(PY) -m fincon.cli logs tail

sync-docs:  ## Regenerate docs/INDEX.md from the docs directory
	$(PY) scripts/sync_docs.py

sync-instructions:  ## Copy AGENTS.md -> CLAUDE.md and .github/copilot-instructions.md
	cp AGENTS.md CLAUDE.md
	mkdir -p .github && cp AGENTS.md .github/copilot-instructions.md
	@echo "Instruction files synced from AGENTS.md"

export-static:  ## Break-glass: single self-contained HTML with the data cube inlined
	$(PY) -m fincon.cli export-static

freeze:  ## Freeze the exception set and commit it before the reveal
	$(PY) -m fincon.cli verify --stagger-ms 0
	git add -A out/exceptions out/verification.ndjson
	git commit -m "freeze: exception set and verification state before the reveal"

clean-out:  ## Delete generated output. Never touches data/ or docs/.
	rm -rf out/logs/*.ndjson out/verification.ndjson out/verification-plan.json out/static/*
