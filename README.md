# CFO Live Demo — `fincon`

Financial consolidation & control tool built live on the `VynFi/vynfi-sap-showcase`
SAP-style ERP dataset. See `docs/cfo-demo-prompt-pack.md` for the full run sheet.

**Architecture:** raw CSV/JSON → DuckDB → metric functions (pure SQL) → CLI → dashboard.
The LLM never computes a number.

## Environment

```bash
source .venv/bin/activate          # Python 3.14, deps pinned in requirements.lock.txt
```

Recreate from scratch:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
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
