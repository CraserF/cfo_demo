# REVIEW.md — what to change before the demo, and what to leave alone

> **Superseded, 2026-08-25.** Written before the consolidation pivot. Its tooling verdicts
> still hold; its description of the dashboard does not. See `docs/STATUS.md`.


Written after running Prompts 0A–0C and a full Prompt 1 dress rehearsal over the real data.
Ordered by what it buys you on stage, not by engineering taste. Each item says whether it is
**done**, **worth doing before demo day**, or **after**.

The bar for any change between now and the demo: does it reduce the chance of dead air, a
wrong number, or a blank screen? If not, it is an after.

---

## 1. The harness now absorbs boilerplate the live prompt was writing

**Done, on `main`.**

The Prompt 1 rehearsal spent its first minutes inventing plumbing rather than accounting:
a result type for metrics, a result type for controls, a runner that maps an id to a
function. All of it is generic, none of it is the interesting part, and all of it was
happening while a room watched.

Moved into Phase 0:

| Now in the harness | What the live prompt no longer writes |
|---|---|
| `registry.MetricResult` | value + sql + trace_id + currency + as_of + caveats |
| `registry.ControlResult` | id, severity, exception count, value at risk, sample, `exception_keys()` |
| `registry.run_metric` / `run_control` / `run_all_controls` | the dispatch layer |
| `cli metrics run` / `cli controls run` | `--format`, `--show-sql`, `--explain`, rich rendering |
| `cli freeze` | Part G, including the exception file writes |
| `ControlResult.insufficient_data` | the "cannot be tested" state, first class |

Act 1 now consists of writing views, nine metric functions and fourteen control functions.
That is the part worth watching.

**Watch for:** the empty states are now load-bearing. `cli controls run --all` with an empty
catalogue exits 1 and says the catalogue is empty rather than printing a clean summary of
nothing. That is deliberate — see item 3.

## 2. Split Prompt 1

**Done, in the pack. Decide before the run.**

Seven parts is the largest single block in the run sheet, and Part C is where a threshold
pass may be needed — on our run, three controls returned nothing on the first attempt. Split:

- **1A — A, B, E**: the model, the metrics, and the assertions. Visible payoff: a balance
  sheet that foots on screen.
- **1B — C, D, F, G**: controls, CLI surface, validation harness, freeze.

Run 1A live, take questions, then 1B. 1B is also the half you can pre-run the night before
and re-run live on a single control if the room is impatient.

## 3. A check that has only been seen green has not been tested

**Done: `tests/test_verify.py`.**

After the first freeze the console reported "0 exceptions" next to 90,136, and "not yet
frozen" one commit after freezing. B4 counted a JSON key nothing writes; B5 grepped for a
word the commit message does not contain. Both had only ever run against an empty repo,
where "nothing here" is accidentally the right answer.

The console is the credibility device for the whole demo. It now has tests that run each
check against artefacts in the shape the tool actually produces, and the rehearsal checklist
says to run `make freeze` once and look at the console afterwards.

## 4. Materialise `fct_journal` if any metric is slow on the laptop

**Before demo day. Measure first.**

Every view recomputes on each query. On this machine the joins are cheap — the metrics
return in tens of milliseconds — but the demo laptop is the one that matters. Measure with:

```bash
.venv/bin/python -m fincon.cli logs slowest --n 10
```

If anything exceeds ~500 ms, change `fct_journal` from a view to a table in
`fincon/model.py` and re-run `make model`. Nothing else needs to change: it is one keyword.
Do not do this speculatively — a table goes stale after re-ingest, a view cannot.

## 5. `npm ci`, not `npm install`

**Before demo day. One-line change.**

`make setup` runs `npm install`, which is free to resolve a different tree than the one that
was tested. The lockfile is committed; use it:

```make
$(NPM) ci
```

Same argument as `requirements.lock.txt`, which we already do on the Python side.

## 6. Look at the rendered page

**Before demo day. Not automatable from here.**

The browser extension was not connected during this build, so the shell and the verification
console have been verified over HTTP, through the type checker and through a production
build — but nobody has looked at them. Open the URL `make dev` prints,
and check the three things a screenshot would have caught: fonts loading from
`public/fonts/`, the stagger being readable rather than instant, and the seal group reading
as the heaviest thing on the page.

Worth adding after the demo: one Playwright smoke test that loads the page, clicks the
button, and asserts twelve rows appear. It is the only category of failure the current test
suite cannot see.

## 7. Split `controls.py` when it grows past a screen

**After.**

The rehearsal put fourteen controls in one 700-line file. It works, but it is read on a
projector. Post-demo, split by theme with the registry auto-importing:

```
fincon/controls/__init__.py     imports the submodules so registration happens
fincon/controls/integrity.py    C01, C02, C09
fincon/controls/timing.py       C03, C05, C06, C12
fincon/controls/pattern.py      C07, C08, C11, C13
fincon/controls/concentration.py C04, C14
fincon/controls/subledger.py    C10
```

Same for `metrics.py` if it grows past the nine.

## 8. SQL in files rather than f-strings

**After. Tempting, and wrong for now.**

`fincon/sql/c09_fx_inconsistency.sql` loaded by name would give syntax highlighting, cleaner
diffs, and a nice line for the room: "the evidence is a file you can read". It also adds a
layer of indirection at exactly the moment an agent is writing new SQL live, and the
`--show-sql` output is already the file's content in effect. Revisit when the control set
stops changing.

## 9. Tooling: what is worth switching

| Change | Verdict |
|---|---|
| **`uv` instead of venv + pip** | **After.** 10–50× faster installs and a real lockfile, but `make setup` currently works and is proven on this machine. Switching in demo week trades a known-good path for a faster unknown one. |
| **`ruff`** | **Before demo day.** Two minutes to add, catches dead imports and unused variables that read badly when projected. `ruff check fincon tests` in `make test`. |
| **`pytest`** | **Optional.** The hand-rolled `__main__` runners print a readable narrative — "S1 with is_fraud reintroduced: fail" — which is worth something when tests are shown on stage. The tests use plain asserts, so `pytest tests/` works today for CI without changing them. Keep both. |
| **`mypy` / `ty`** | **After.** The code is 1,500 lines with obvious types. Low yield before a demo. |
| **`polars`** | **No.** DuckDB is doing the work; pandas only carries frames to the renderer. |
| **`dbt`** | **No.** Six views. The build step costs more than it returns. |
| **Pre-commit hook** | **Before demo day.** One hook running the seal grep (`grep -riE "is_fraud\|is_anomaly\|fraud_type\|anomaly_type" fincon/ --exclude=validate.py`) turns rule 3 from a promise into a mechanism. |
| **CI** | **After**, and only if the repo gets a remote. |

## 10. How to run the prompts for the best demo

Sequencing, from what the rehearsal showed:

1. **Everything through 0C the day before.** Non-negotiable — see the pack. The room should
   open on data that is already there.
2. **Run `make freeze` in rehearsal, then look at the console.** This is the step that
   caught the two broken checks. It is also the only way to see B4 and B5 in their green
   state before the day.
3. **Rehearse the failure state.** `.venv/bin/python -m tests.test_seal` shows S1 going red
   on purpose. Show it once, live, early — a verification screen that has only ever been
   green is theatre, and the room knows it.
4. **Split Prompt 1** as above.
5. **Rehearse one drill-through end to end**: a number on the dashboard → its trace_id →
   `cli logs by-trace <id>` → the SQL. That path is the whole argument of the demo, and it
   should be muscle memory rather than a search.
6. **Have the three findings ready as answers, not as slides.** The consolidation that
   eliminates nothing (D003), the amount fields that disagree (D001), the year that is never
   closed (D009). Each is a question the tool answers in one command.
7. **For a genuine bake-off**, use a fresh session and the clean-room checkout in
   `BAKEOFF.md`. The rehearsal on `trial-prompt-1` is a quality sample, not a discovery
   test: the session that ran it already knew every answer.

## 11. What not to change

- **The seal.** It works, it is enforced in `db.py`, it has tests, and it is the single most
  persuasive thing in the demo.
- **The trace_id spine.** Built before any metric, which is the only reason it is complete.
- **`empty` as a first-class status.** The console showing five empty rows at minute two is
  the setup for the same screen at minute twenty-two.
- **The hand-rolled test runners.** They read well out loud.
- **Views over tables**, unless item 4's measurement says otherwise.
