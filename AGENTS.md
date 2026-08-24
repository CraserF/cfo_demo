# Project rules — read before every task

## Non-negotiables
1. NEVER compute a financial figure yourself. Every number shown to a user must come
   from a SQL query executed by DuckDB. If you find yourself doing arithmetic in your
   head or in prose, stop and write a query instead.
2. Every metric function returns BOTH the result and the exact SQL that produced it.
   The dashboard must be able to display that SQL on demand.
3. SEALED LABELS. The columns `is_fraud`, `is_anomaly`, `fraud_type`, `anomaly_type`
   have been physically removed from the warehouse and quarantined in
   ./data/sealed/labels.parquet. The dataset's own label files are quarantined alongside
   them in ./data/sealed/labels_raw/. EVERYTHING under ./data/sealed/ is OFF LIMITS. Do
   not read it, attach it, join to it, glob it, or reference it in any code outside
   fincon/validate.py. Do not open it "just to check the schema."
   Detection rules must be derived from accounting logic and statistical properties
   only. The only permitted access is via `cli validate --attach-labels`, which I will
   run myself when I choose to.
4. Never invent a column. If a column is >90% null (see data/CAPABILITY.md), do not
   build a view that depends on it. Say so instead.
5. Fail loudly. If a query returns zero rows or a metric can't be computed, surface it
   as an explicit "insufficient data" state in the UI — never a blank panel or a zero.
6. AMOUNT COLUMNS. Build on `debit_amount` / `credit_amount`. `local_amount` reconciles
   to (debit - credit) for only ~80% of lines and no FX transform fixes the rest — it is
   a reconciliation target, not a source. If you use it anywhere, say why in the same turn.
7. FISCAL SCOPE. `fiscal_year` is not single-valued: FY2025 P1-P2 carries 13,811 lines.
   Every view, metric and control states its fiscal scope explicitly. A number that
   silently spans two fiscal years is a defect.
8. GROUP CURRENCY. `exchange_rate` converts transaction currency to the ENTITY's
   functional currency, and is hardcoded 1.0 on home-currency rows. It does NOT convert
   to group currency. Any cross-entity total either applies an entity->group rate you can
   cite, or is labelled as a sum of mixed currencies. Never silently add EUR to SGD.

## Style
- Financial amounts: thousands separators, no decimals above 10k, tabular-nums.
- Currency always labelled. Never mix currencies in one column without a label.
- Red/Amber/Green: RAG thresholds must be defined in one config file, never hardcoded
  inline. An executive will ask "who set that threshold" — I need to answer in one click.
- Write for a CFO, not an analyst. No jargon without a plain-English gloss.

## Working style
- Work in small, verifiable steps. After each module, run it and show me the output.
- Prefer boring, obvious code. This will be read on a projector.
- Do not refactor working code unless asked.

## Harness
- START EVERY TASK by reading docs/INDEX.md. It routes you to what you need.
- All DuckDB access goes through fincon/db.py. Never open a raw connection — queries
  that bypass the logged wrapper are invisible to "show workings" and are a defect.
- Every metric and control is registered via the decorators in fincon/registry.py.
  Never hardcode a list of metrics or controls anywhere.
- Every threshold lives in fincon/config.py with a rationale comment. Never inline.
- After each completed task: append to docs/JOURNAL.md, log any non-obvious choice in
  docs/DECISIONS.md as a new entry (never edit an old one), and update docs/INDEX.md
  if you added a document.
- If you learn something that contradicts a doc, fix the doc in the same turn.
