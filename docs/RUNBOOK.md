# RUNBOOK.md

Every command, what it does, and what you should see. If output differs from what is
written here, stop and find out why before continuing.

## Setup, from a clean checkout

```bash
make setup
hf download VynFi/vynfi-sap-showcase --repo-type dataset --local-dir data/raw
```

Expected: 206 files, ~1.9 GB in `data/raw/`. `data/raw/journal_entries.csv` is 258 MB.

## The three Phase 0 commands, in order

### `make ingest`

Splits the four label columns into `data/sealed/labels.parquet`, moves `data/raw/labels/`
to `data/sealed/labels_raw/`, then builds `data/warehouse.duckdb` from the remaining columns.

Expected, in about 8 seconds:

```
Sealed labels    648,801 rows -> .../data/sealed/labels.parquet
Quarantined      anomaly_labels.csv, anomaly_labels.json, ... (5 files)
Warehouse        648,801 lines / 174,944 documents
Columns kept     45
Columns dropped  is_fraud, is_anomaly, fraud_type, anomaly_type
Seal in place: the warehouse has never contained a label column.
```

If "Columns dropped" is not all four, stop.

### `make profile`

Writes `PROFILE.md`, `data/CAPABILITY.md` and `docs/DATA_DICTIONARY.md` from queries.

Expected: `Unusable columns: 11. Unbalanced documents: 21.`

### `make verify`

Runs the twelve verification checks and writes `out/verification.ndjson`.

Expected after ingest and profile, before anything is built: D1 pass, D2 pass, D3 info,
D4 info, S1 pass, S2 pass, S3 pass, and B1–B5 all **empty**. Empty is correct — it is the
tool proving it contains nothing yet.

Use `make verify` for the room (400 ms stagger) and
`.venv/bin/python -m fincon.cli verify --stagger-ms 0` in scripts.

Exit code is 1 if any check fails.

## The frontend

```bash
make dev      # prints its own URL — Vite picks a free port. Leave it running
make single   # one emailable HTML file: out/fincon-dashboard.html
make build    # type-check and build into out/static/app, ~400 ms
make preview  # http://127.0.0.1:4173 — serves the built bundle, same API endpoints
```

`make preview` exists so the build can be checked for *behaviour*, not just compilation.
`vite preview` alone would serve the bundle without the `/api/*` bridge; the plugin registers
the same three endpoints on both servers, so a preview run drives the real CLI exactly as dev
does. Worth running once in rehearsal — it is the closest thing to the built artefact anyone
will see.

The dev server exposes three endpoints to the console, and nothing else:
`GET /api/verification`, `GET /api/verification-plan`, `POST /api/verify` (which shells out
to `cli verify`). The UI computes nothing; it renders what the CLI wrote.

## Inspecting what happened

```bash
make catalogue                                   # empty until Prompt 1
make logs                                        # last 20 queries
.venv/bin/python -m fincon.cli logs by-trace <id>   # everything under one trace_id
.venv/bin/python -m fincon.cli logs slowest --n 10
.venv/bin/python -m fincon.cli logs tail --run   # the run log instead of the query log
```

`logs by-trace` is the "show me the workings" command. Every number the tool produces
carries a trace_id; that command turns it back into the SQL, the duration and the caller.

## The seal

```bash
.venv/bin/python -c "import duckdb; print([c[0] for c in duckdb.connect('data/warehouse.duckdb').execute('DESCRIBE je_raw').fetchall()])" \
  | grep -E "is_fraud|is_anomaly|fraud_type|anomaly_type" && echo "SEAL BROKEN" || echo "SEAL OK"
```

Expected: `SEAL OK`.

Any query mentioning `data/sealed/` from a module other than `fincon.validate` raises
`SealViolation` and is recorded in `out/logs/run.ndjson`. To see the guard work:

```bash
.venv/bin/python -c "
from fincon.db import connect
with connect() as con:
    con.query(\"select * from read_parquet('data/sealed/labels.parquet') limit 1\")
"
```

Expected: `SealViolation: __main__.<module> tried to query the sealed labels.`

## Proving the seal can fail

```bash
.venv/bin/python -m tests.test_seal
```

Four tests, expected `4/4 passed`:

1. S1 passes on the real warehouse.
2. S1 goes **red** when `is_fraud` is reintroduced — run against a temp copy, never the real file.
3. Querying `data/sealed/labels.parquet` through `fincon.db` raises `SealViolation`, and S3 reports it.
4. S3 is clean again on the real run log — the test writes its violation to a throwaway log so
   running the tests never leaves a red mark on the console the audience sees.

Run this in rehearsal. A verification screen that has only ever been seen green is worth nothing.

## Break-glass

```bash
make export-static   # not built until Prompt 2 — exits 1 rather than writing an empty file
make freeze          # verification + exception set committed before the reveal
```

## Quality gates

```bash
make lint     # ruff: dead imports, unused names, obvious bugs. Config in pyproject.toml.
make hooks    # install the pre-commit hook that enforces the seal
make test     # every tests/test_*.py module in turn
```

The pre-commit hook greps `fincon/` for any mention of a label column or the sealed path
outside the modules permitted to name them, then runs ruff. It turns AGENTS.md rule 3 from a
promise into a mechanism. Bypass with `git commit --no-verify` only if you know why.

## Rehearsal steps that are easy to skip and should not be

```bash
make freeze                                   # then LOOK at the console afterwards
.venv/bin/python -m fincon.cli verify         # B4 and B5 should now be green, with counts
.venv/bin/python -m tests.test_seal           # watch S1 go red on purpose
```

Two checks in this console were wrong for a week because they had only ever run against an
empty repo, where "nothing here" is accidentally the right answer. `tests/test_verify.py`
now exercises them against real artefacts, but running the freeze once by hand is still the
only way to see the console in the state the audience sees at minute twenty-two.

## Housekeeping

```bash
make sync-docs           # regenerate docs/INDEX.md
make sync-instructions   # AGENTS.md -> CLAUDE.md, .github/copilot-instructions.md
make clean-out           # delete generated output; never touches data/ or docs/
```
