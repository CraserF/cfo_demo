# CFO Live Demo — `fincon`

Financial consolidation & control tool built live on the `VynFi/vynfi-sap-showcase`
SAP-style ERP dataset. See `docs/cfo-demo-prompt-pack.md` for the full run sheet.

**Architecture:** raw CSV/JSON → DuckDB → metric functions (pure SQL) → CLI → dashboard.
The LLM never computes a number.

> **New session? Read [docs/HANDOFF.md](docs/HANDOFF.md) first.** It carries the state of
> play, the data facts not worth rediscovering, and an honest account of what is over-built.

## Quick start

Already provisioned. Day-to-day, you need two of these:

```bash
make dev        # Vite dev server on http://127.0.0.1:5173 — leave it running
make verify     # re-run the twelve checks the console displays
```

`make` on its own lists every target.

## Commands

### Frontend

| Command | What it does |
|---|---|
| `make dev` | Vite dev server on **:5173** with HMR. The one to leave running for a whole session. |
| `make build` | `tsc -b` then `vite build` into `out/static/app`. ~400 ms, 230 kB JS. |
| `make preview` | Serves the built bundle on **:4173**. Same `/api/*` endpoints as dev — use it to check the build behaves, not just compiles. |

All three also work directly: `npm --prefix app run dev|build|preview`.

The dev and preview servers expose exactly three endpoints, and nothing else:

| Endpoint | Purpose |
|---|---|
| `GET /api/verification` | Reads `out/verification.ndjson` |
| `GET /api/verification-plan` | The check list, so the console can render it before anything runs |
| `POST /api/verify` | Shells out to `cli verify` |

The UI computes nothing. It renders what the CLI wrote, which is why the screen can never
disagree with the terminal.

### Tool

| Command | What it does |
|---|---|
| `make ingest` | Seals the labels, quarantines `raw/labels/`, builds `je_raw`. ~8 s. |
| `make profile` | Regenerates `PROFILE.md`, `data/CAPABILITY.md`, `docs/DATA_DICTIONARY.md`. |
| `make verify` | The twelve checks, 400 ms stagger, writes `out/verification.ndjson`. Exit 1 on any failure. |
| `make test` | Proves the seal can fail. 4 tests, expect `4/4 passed`. |
| `make catalogue` | Lists registered metrics and controls. Empty until Prompt 1. |
| `make logs` | Last 20 queries with trace_id, caller, duration, row count. |

For scripts and CI, skip the stagger:

```bash
.venv/bin/python -m fincon.cli verify --stagger-ms 0
```

Show the workings behind any number:

```bash
.venv/bin/python -m fincon.cli logs by-trace <trace_id>
.venv/bin/python -m fincon.cli logs slowest --n 10
.venv/bin/python -m fincon.cli logs tail --run     # the run log, not the query log
```

### Housekeeping

| Command | What it does |
|---|---|
| `make lint` | ruff over `fincon`, `tests`, `scripts`. Config in `pyproject.toml`. |
| `make hooks` | Installs the pre-commit hook that enforces the seal and runs ruff. |
| `make sync-docs` | Regenerates `docs/INDEX.md` from what is actually in `docs/`. |
| `make sync-instructions` | Copies `AGENTS.md` to `CLAUDE.md` and `.github/copilot-instructions.md`. Run after any rule change. |
| `make export-static` | Break-glass single-file HTML. Exits 1 until Prompt 2 builds the dashboard. |
| `make freeze` | Verification + exception set committed before the reveal. |
| `make clean-out` | Deletes generated output. Never touches `data/` or `docs/`. |

`docs/RUNBOOK.md` has the same commands with their expected output — check against it when
something looks off.

## Environment

```bash
source .venv/bin/activate          # Python 3.14.6, deps pinned in requirements.lock.txt
```

Recreate from scratch:

```bash
make setup                         # venv + pip install + npm install + vendor fonts
hf download VynFi/vynfi-sap-showcase --repo-type dataset --local-dir data/raw
make ingest && make profile && make verify
```

## Data

Downloaded to `data/raw/` (git-ignored, ~1.9 GB):

```bash
hf download VynFi/vynfi-sap-showcase --repo-type dataset --local-dir data/raw
```

Key inputs:

| Path | Notes |
|---|---|
| `data/raw/journal_entries.csv` | 648,801 JE lines, 49 columns — the main table |
| `data/raw/labels/anomaly_labels.csv` | ground-truth labels (separate file) |
| `data/raw/financial_reporting/` | statements, consolidation, segment, Sankey flows |
| `data/raw/star_schema/fact_je_lines.csv` | pre-built fact table |
| `data/raw/intercompany/`, `subledger/`, `master_data/`, `internal_controls/`, `document_flows/` | Act 2 artefacts |

Verified facts (run against the download, not the docs) live in
`docs/cfo-demo-prompt-pack.md` → "Data reality check". Short version:
- Format is **CSV/JSON — there is no parquet** in the repo. Convert via DuckDB if wanted.
- There is **no `fx/` directory**. FX lives in the JE columns (`currency`, `exchange_rate`,
  `local_amount`, `transaction_amount`) and under `intercompany/`.
- The label columns `is_fraud`, `is_anomaly`, `fraud_type`, `anomaly_type` **are** present
  in `journal_entries.csv` — Prompt 0C splits them into `data/sealed/labels.parquet` and
  drops them before anything is loaded into the warehouse.
- `data/raw/labels/` is a **second copy of the answer key** (12,605 fraud lines / 25,994 anomaly
  lines). Prompt 0C moves it to `data/sealed/labels_raw/`. Until it does, the seal is not a seal.
- `local_amount` ties to `debit_amount - credit_amount` for only 79.7% of lines and no FX transform
  fixes the rest. Build on debit/credit.
- `fiscal_year` spans 2024 **and** 2025 (13,811 lines in FY2025 P1–P2). Scope every view explicitly.
- `exchange_rate` is transaction→entity-functional and hardcoded 1.0 on home-currency rows. Entity→USD
  rates are in `accounting_standards/fx/currency_translation_results.json`, period 2025-01 only.

## Directory layout (pre-Prompt-0)

```
AGENTS.md                 standing rules (synced to CLAUDE.md, .github/copilot-instructions.md)
data/raw/                 downloaded dataset
data/sealed/              labels quarantine — created by Prompt 0C
data/exports/             generated artefacts
build/                    static dashboard output
docs/                     prompt pack; INDEX.md / JOURNAL.md / DECISIONS.md come from Prompt 0A
```

Everything else — `fincon/`, `app/`, `Makefile`, `docs/INDEX.md` — is built by Prompts 0A–0C.
