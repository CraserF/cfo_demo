# fincon — every command the demo needs, in one place. Documented in docs/RUNBOOK.md.
PY := .venv/bin/python
NPM := npm --prefix app

.DEFAULT_GOAL := help
.PHONY: single dashboard cube help setup ingest profile verify lint hooks test controls dev build preview catalogue logs sync-docs sync-instructions export-static freeze clean-out

help:  ## List the targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[1m%-20s\033[0m %s\n", $$1, $$2}'

setup:  ## venv + pip install + npm install
	python3 -m venv .venv
	$(PY) -m pip install -r requirements.txt
	$(NPM) ci
	$(NPM) run vendor-fonts

ingest:  ## Split the labels out, quarantine them, build the warehouse
	$(PY) -m fincon.cli ingest

profile:  ## Write PROFILE.md, data/CAPABILITY.md, docs/DATA_DICTIONARY.md
	$(PY) -m fincon.cli profile

verify:  ## Run the integrity checks, write out/verification.ndjson
	$(PY) -m fincon.cli verify

lint:  ## Dead imports, unused names, obvious bugs. Config in pyproject.toml.
	$(PY) -m ruff check fincon tests scripts

hooks:  ## Install the pre-commit hook that enforces the seal
	install -m 755 scripts/hooks/pre-commit .git/hooks/pre-commit
	@echo "Pre-commit hook installed: the seal grep now runs on every commit."

test:  ## Run every test module in tests/ (seal, plus whatever Prompt 1 adds)
	@for f in tests/test_*.py; do \
		m=$$(basename $$f .py); \
		echo "--- tests.$$m ---"; \
		$(PY) -m tests.$$m || exit 1; \
	done
	@echo "--- app/tests/format.test.ts ---"
	@node --experimental-strip-types app/tests/format.test.ts 2>/dev/null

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

single:  ## One emailable HTML file — no server, no network, no attachments
	$(MAKE) dashboard
	$(PY) -m fincon.cli single-file

dashboard:  ## Build the offline bundle — open out/static/app/index.html with wifi off
	$(PY) -m fincon.cli export-cube
	$(NPM) run build
	@echo "Open: $(PWD)/out/static/app/index.html"

cube:  ## Export app/src/data/cube.json from the warehouse
	$(PY) -m fincon.cli export-cube

export-static:  ## Break-glass: single self-contained HTML with the data cube inlined
	$(PY) -m fincon.cli export-static

controls:  ## Run every registered control and summarise (empty until Prompt 1)
	$(PY) -m fincon.cli controls run --all

freeze:  ## Freeze the exception set and commit it, before any label is opened
	$(PY) -m fincon.cli verify --stagger-ms 0
	$(PY) -m fincon.cli freeze

clean-out:  ## Delete generated output. Never touches data/ or docs/.
	rm -rf out/logs/*.ndjson out/verification.ndjson out/verification-plan.json out/static/*
