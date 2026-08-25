# JOURNAL.md

Append-only. Terse bullets. What was done, what was learned about the data, what surprised
us, what is still unknown.

---

## 2026-08-24 — Provisioning (pre-Prompt 0)

- venv on Python 3.14.6. Every wheel resolved; no 3.12 fallback needed. Pins in `requirements.lock.txt`.
- Downloaded `VynFi/vynfi-sap-showcase` to `data/raw/`: 206 files, 1.9 GB, public and ungated.
- **Surprise:** no parquet in the dataset at all. CSV + JSON only. The prompt pack said "parquet preferred".
- **Surprise:** no root `fx/` directory. FX translation is at `accounting_standards/fx/currency_translation_results.json`, and covers period 2025-01 only.
- **Surprise:** the answer key ships twice — the four in-table columns *and* `labels/`. Sealing the columns alone would not have been a seal.
- Corrected the prompt pack and added Appendix A (verified distributions) so later prompts do not repeat the wrong assumptions.

## 2026-08-24 — Prompt 0A, harness and knowledge base

- Built `fincon/`: config, logging, db, registry, empty metrics/controls/validate, cli.
- `db.py` refuses any query mentioning `data/sealed/` unless the caller is `fincon.validate`. Found immediately that `ingest` also needs write access to *create* the seal — added `SEAL_WRITER_MODULE` rather than widening the read rule.
- Every query is logged to `out/logs/queries.ndjson` with a trace_id, caller, duration and row count. `cli logs by-trace` turns a number back into its SQL.
- Frontend: Vite 6.4, React 19.2, Tailwind 4.3, Base UI **1.0.0-rc.0** — the 1.5.x in the prompt pack does not exist on npm (D006). IBM Plex vendored locally, six woff2 files, no CDN.
- Panels are discovered with `import.meta.glob`, so adding one never means editing the shell.
- **Still unknown:** whether `audit/unusual_items.json` contains labels. It has not been schema-checked and is treated as sealed-until-inspected.

## 2026-08-24 — Prompt 0B, verification console

- Twelve checks: D1–D4 data, S1–S3 seal, B1–B5 what's been built. One ndjson line each, written as it completes.
- `empty` is a first-class status, styled differently from pass and fail. B1–B5 all return it right now, which is the point.
- The console asks the CLI to run and then reads what it wrote, so the screen can never disagree with the terminal.
- Tested the failure state in `tests/test_seal.py`: reintroduced `is_fraud` into a temp COPY of the warehouse, confirmed S1 goes red, and confirmed `fincon.db` raises `SealViolation` and S3 reports it. The test writes its violation to a throwaway run log so the real one stays clean. 4/4 passing.

## 2026-08-24 — Prompt 0C, ingest, seal and profile

- Ingest: 648,801 label rows sealed to parquet, 5 label files quarantined, 45 columns loaded to `je_raw` in ~8 seconds.
- Profile: PROFILE.md, data/CAPABILITY.md, docs/DATA_DICTIONARY.md, all generated from logged queries.
- Probe (a) result stands: no FX hypothesis holds. 11.65% of lines fit no form of the relationship — D001.
- Probe (b): 11 columns above 90% null in the warehouse. `approver` at 100% null kills segregation-of-duties as designed.
- Probe (c): 21 documents do not balance, listed individually.
- Probe (d): the shipped consolidation is a raw untranslated sum on all 216 line items, with zero eliminations against 158 intercompany pairs — D003. This is the strongest unprompted finding available in Act 2.
- **Still unknown:** what the KR/DR/SA/HR/AA `local_amount` magnitudes actually represent. Not needed for the demo, but it is the one thing in the profile with no explanation.

## 2026-08-24 — End of Phase 0

- `make build` clean: 119 modules, 229 kB JS / 11 kB CSS. `make dev` serves the shell with the console on it.
- Verified the full loop end to end: button -> `POST /api/verify` -> `cli verify` -> `out/verification.ndjson` -> UI. The screen cannot disagree with the terminal because it reads what the terminal wrote.
- **Not done:** nobody has looked at the rendered page yet. The browser extension was not connected, so the visual check is still owed — that is a human job before rehearsal anyway.
- Ready for Prompt 1. `cli catalogue` is empty, B1-B5 are empty, and that is the correct state to open on.

## 2026-08-24 — Post-rehearsal hardening (back on `main`)

- Ported the three Prompt 1 findings into DECISIONS (D007-D009), CAPABILITY and the prompt
  pack's reality check. They are facts about the extract, not about the branch that found them.
- Moved the boilerplate Act 1 had to invent into the Phase 0 harness: `MetricResult`,
  `ControlResult`, `insufficient_data`, generic `run_metric` / `run_control` /
  `run_all_controls`, the `cli metrics` and `cli controls` surfaces with
  `--format/--show-sql/--explain`, and `cli freeze`. Act 1 is now views plus functions.
- Fixed B4 and B5, which had reported "0 exceptions" next to 90,136 and "not yet frozen" one
  commit after the freeze. Added `tests/test_verify.py` so every check is exercised against
  artefacts in the shape the tool actually produces. **The lesson is the finding:** a check
  that has only been seen green has not been tested.
- Added `make lint` (ruff, narrow ruleset), `make hooks` (pre-commit seal grep), `npm ci` in
  setup. The seal grep immediately caught prose in profile.py that named the label columns
  literally — now built from `config.LABEL_COLUMNS`, which is the right source anyway.
- Wrote `docs/REVIEW.md`: what to change before demo day, what to leave alone, and why.
- **Still owed:** nobody has looked at the rendered page. That is item 6 in REVIEW.md and it
  needs a human with a browser.

## 2026-08-25 — the build spec

- Wrote `docs/BUILD_SPEC.md`, 965 lines: one normative file that builds the dashboard in a
  single pass. Structure follows `openai/symphony`'s SPEC.md — RFC 2119 MUST/SHOULD language,
  a preconditions table with a verify command per row, an explicit cube schema, a definition
  of done with the command to check each box. Supersedes PROMPT 2 in the prompt pack.
- **Ran every precondition before shipping the file.** P1-P12 all pass on `750f4dc`. Two
  claims in the draft were wrong and were corrected against reality: the baseline commit
  (HANDOFF says `8d20dc4`; HEAD is `750f4dc`) and the `vite-plugin-singlefile` pin (drafted
  `^2.1.0`; npm latest is `2.3.3`). This is HANDOFF lesson 6 applied before it could cost
  anything.
- Scope cut, recorded in Appendix B with a reason each: 9 metrics -> 6, 14 controls -> 7,
  Sankey / cash flow / constant-currency toggle / trial balance panel / account drilldown /
  all global filters removed. C10 (GR/IR) is the one documented add-back, if Act 1 ends up
  with fewer than five populated rows.
- Checked `flint-chart` on npm rather than assuming: 0.5.1, MIT, zero deps, 42.9 MB unpacked,
  published seven days ago. Specced as a design-time generator only (D012).
- **Still owed, unchanged:** nobody has looked at the rendered page. §14 of the build spec
  now makes that a checkbox with a screenshot attached, including the deliberately-broken
  red-check proof.

## 2026-08-25 — the pivot, and pre-configuring main

- **The first build run failed.** Reached step 6 of 10 in ~35 minutes, wrote 2,500 lines, and
  never wrote a single control — so Act 1, the section the spec called the most important,
  did not exist. Preserved on `build-spec-1`, not merged. Root cause was mine: the build
  order put the payload last, and the spec commissioned design work (authoring SQL, iterating
  thresholds) while calling it assembly.
- **Found the actual demo.** The shipped group consolidation sums SGD + EUR + GBP + USD
  without translating, and `elimination_adjustments` is zero on all 216 line items while 158
  intercompany pairs match in the ledger. FX error alone: **609,304,768 USD**. This is a far
  better story than the anomaly hunt, and the operator was right to push for it.
- **Found why the last two builds' statements looked wrong.** `je_raw` category signs are
  incoherent per entity — assets net negative for two of four. Statements are not derivable
  from the journal. The extract ships them instead, with full presentation metadata.
- **Ingest now loads them:** `stmt_line` (1,392 rows) and `cons_shipped` (864 rows) join
  `je_raw` in the warehouse. Full `make ingest` runs in 8.5 seconds, seal intact, SHA
  unchanged.
- **Thresholds are set and recorded** in FINDINGS.md F3, each with the distribution behind
  it. Person concentration was **cut**: top poster share peaks at 12.1%, so any defensible
  threshold returns zero rows. That panel would have been empty in front of a CFO — exactly
  the failure mode HANDOFF lesson 2 described, caught this time before it cost anything.
- **BUILD_SPEC went from 965 lines to 148**, because the analysis is now committed rather
  than commissioned. AGENTS.md gained a Simplicity budget with hard limits.
- **Still owed:** nobody has looked at a rendered page. Unchanged since Phase 0.
