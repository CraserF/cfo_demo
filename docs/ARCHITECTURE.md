# ARCHITECTURE.md

## The one rule

**The LLM never computes a number.** Every figure that reaches a human is produced by SQL
executed inside DuckDB, logged with a trace_id, and reproducible from that trace_id alone.
The model orchestrates; the tool computes.

If you find yourself doing arithmetic in prose, stop and write a query.

## Layers

```
data/raw/*.csv, *.json        the extract, untouched, read-only
        |
        |  fincon/ingest.py   splits the labels out FIRST, then loads
        v
data/warehouse.duckdb         je_raw — 45 columns, no labels, no transformation
        |
        |  fincon/metrics.py  pure SQL, returns (value, sql)
        |  fincon/controls.py pure SQL, returns (exceptions, sql)
        v
fincon/cli.py                 the surface: ingest, profile, verify, catalogue, logs
        |
        v
app/                          Vite + React. Reads what the CLI wrote. Computes nothing.
```

Quarantined, off to one side, reachable by exactly one module:

```
data/sealed/labels.parquet    the four label columns, keyed on document_id + line_number
data/sealed/labels_raw/       the extract's own label files, moved here at ingest
        ^
        |  fincon/validate.py only, invoked only by `cli validate --attach-labels`
```

## What each module owns, and what it must not do

| Module | Owns | Must not |
|---|---|---|
| `config.py` | Every threshold, path and constant, each with a rationale comment | Contain logic |
| `logging.py` | `out/logs/queries.ndjson`, `out/logs/run.ndjson`, trace_ids | Format for humans — that is the CLI's job |
| `db.py` | The only connection factory. Logs every query, blocks the sealed path | Expose the raw DuckDB connection |
| `registry.py` | The catalogue of metrics and controls | Know what any specific metric does |
| `metrics.py` | Metric functions, each returning value + SQL | Compute in Python, or open its own connection |
| `controls.py` | Control functions, each returning exceptions + SQL | Hardcode a threshold |
| `validate.py` | The only permitted read of `data/sealed/` | Tune anything, or run without an explicit path argument |
| `ingest.py` | Sealing and loading | Transform the data |
| `profile.py` | `PROFILE.md`, `CAPABILITY.md`, `DATA_DICTIONARY.md` | State anything a query did not establish |
| `verify.py` | The verification checks and their evidence | Decide a status the CLI could not reproduce |
| `cli.py` | Presentation for a terminal on a projector | Contain analysis |
| `app/` | Rendering | Compute, derive, or re-aggregate a number |

## Why the seal is physical

The four label columns were dropped at ingest, before the warehouse existed. There is
nothing in `je_raw` to find, so "the agent could not have peeked" is a fact about the
schema rather than a promise about behaviour. `fincon.db` refuses any query mentioning
`data/sealed/` from a caller other than `fincon.validate`, and every attempt is recorded
in `out/logs/run.ndjson` — which check S3 of the verification console reads back in public.

## Why trace_id exists from day one

"Show me the workings" has to be a lookup, not a reconstruction. Every `Result` carries the
trace_id of the query that produced it; `cli logs by-trace <id>` returns the SQL, the
duration, the row count and the caller. Retrofitting this after the metrics exist does not
happen, so it is built before any of them do.
