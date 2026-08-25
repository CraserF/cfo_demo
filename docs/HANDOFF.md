# HANDOFF.md — read this first in a new session

> **Superseded in part, 2026-08-25.** Section 4's recommendation (drop the SPA, render from
> Jinja2) and the Act 1 scope it assumes are no longer the plan — see DECISIONS D011, D013,
> D014. **Read `docs/FINDINGS.md` and `docs/BUILD_SPEC.md` first.** Section 5's data facts
> remain true and are consolidated into FINDINGS.md F4. Everything in section 7 still holds,
> and lessons 1 and 2 both recurred.

Written 2026-08-25, after Phase 0 and a full Prompt 1 rehearsal. It says what exists, what is
worth keeping, what is over-built, and what to do next. It is deliberately blunt: the point
is that the next session does not repeat the last one.

---

## 1. Where things stand

| Branch | Commit | What is on it |
|---|---|---|
| `main` | `8d20dc4` | Phase 0 complete: harness, sealed warehouse, verification console, docs. No metrics, no controls, no panels. |
| `trial-prompt-1` | `346cd8f` | A full Act 1 build on top of Phase 0: 6 views, 9 metrics, 14 controls, 90,136 exceptions, frozen commit. |
| `bakeoff-rules-1-5` | `dc1c8a8` | `main` with AGENTS.md rules 6-8 stripped, for testing whether an agent finds the data problems unaided. |

Everything runs. `make test` passes on `main` (8 tests across 2 modules) and on
`trial-prompt-1` (10 across 4). `make lint` is clean. The warehouse is built, the labels are
sealed, and `make verify` is green with B1-B5 empty — which is the correct opening state.

**Nobody has ever looked at the rendered page.** No browser was connected to any of these
sessions. Every claim about the frontend is "it compiles, it serves, it type-checks".

## 2. The honest diagnosis

The tool is good. The app around it is over-built, and the documentation has outgrown the
thing it documents.

| | Lines | For |
|---|---|---|
| Python that does the work (`main`) | 2,324 | ingest, profile, verify, CLI, registry |
| Python that Act 1 adds (`trial-prompt-1`) | 1,466 | 6 views, 9 metrics, 14 controls |
| Frontend source | 529 | **one screen** |
| `app/node_modules` | 66 packages, 185 MB | that same one screen |
| Docs | 3,162 | more lines than the code that does the work |

Three specific over-builds:

**The frontend stack is disproportionate.** Vite + React 19 + Tailwind 4 + Base UI rc.0 +
TanStack Table + ECharts + motion, a dev server, a preview server, and a custom `/api` bridge
that shells out to Python — to render twelve rows of ndjson with an expander on each. The
pack's own comparison table argued for a single self-contained HTML file and then chose the
build step anyway, on the grounds that the toolchain risk gets absorbed off-stage. The risk
did get absorbed. The complexity did not go anywhere.

**The API bridge is the load-bearing bit of cleverness.** A Vite plugin registers three
endpoints on both the dev and preview servers, one of which spawns a detached Python process
that writes a file the browser then polls. It works. It is also three moving parts where the
demo needs one, and it only exists because the console wanted a button.

**The docs describe more process than the project has.** INDEX, ARCHITECTURE, DECISIONS,
CONTROLS, GLOSSARY, DESIGN, RUNBOOK, JOURNAL, REVIEW, BAKEOFF, HANDOFF, plus PROFILE and
CAPABILITY. Nine of them earn their place. The knowledge-base scaffolding was specified for
an agent working across a long session, and it did work for that — but a new reader now has
to be told which four to read, which is what section 6 below is for.

## 3. What is genuinely worth keeping

Do not rebuild these. They are the demo.

1. **The physical seal.** Labels dropped before the warehouse existed, the extract's own
   `labels/` directory moved to `data/sealed/`, `fincon.db` raising `SealViolation` on any
   query that names the quarantine, and `tests/test_seal.py` proving the check goes red.
   This is the single most persuasive thing in the project.
2. **The trace_id spine.** Every query logged with its caller, duration, row count and SQL;
   `cli logs by-trace <id>` turns any number back into the query that made it. Built before
   any metric existed, which is the only reason it is complete.
3. **`fincon/profile.py`** and what it produced. PROFILE.md is the reason the data surprises
   are known rather than discovered live.
4. **The CLI.** `rich` tables read well on a projector. This is the interface that actually
   works today.
5. **The four data findings** in section 5. They cost real time to establish.

## 4. What to do next — the recommendation

**Drop the SPA. Render the dashboard as one self-contained HTML file from Python.**

`cli export-static` was always specified as the break-glass path. Make it the only path:
Jinja2 template, ECharts vendored as one JS file, the data cube inlined as JSON, IBM Plex
woff2 already vendored, tokens already written in `theme.css` and portable as plain CSS. One
command, one file, opens from `file://` with wifi off.

What that buys:

- No dev server, no preview server, no `/api` bridge, no port, no HMR, no `node_modules`.
- The verification console becomes a section of the same page, rendered from
  `out/verification.ndjson` at build time. It loses the live-streaming reveal; it keeps the
  content, the evidence expanders and the ability to go red.
- The demo loop becomes: agent writes a metric → `make dashboard` → Cmd-R. About three
  seconds, and nothing between the tool and the screen.

What it costs, honestly: the streaming reveal on the verification console was a genuinely
good beat, and a static page cannot stagger rows as they land. If that beat matters more
than the simplification, keep a single HTML page with a small inline script that fetches
`verification.ndjson` and reveals rows on a timer — still no framework, still no server.

If you would rather keep React, the smaller fix is to delete the `/api` bridge and have the
build inline the ndjson, so the app is a static bundle with no Python dependency at runtime.
That removes the cleverness without removing the toolchain.

**Second recommendation: keep Act 1 off-stage.** The `trial-prompt-1` build took far longer
than the pack's 8-12 minute estimate, mostly in Part C threshold iteration. Either split
Prompt 1 as `docs/REVIEW.md` §2 describes, or build Act 1 the night before and use the live
window for Act 2 questions against a tool that already works. The demo thesis is "we
compressed the analyst loop to a conversation" — Act 2 demonstrates that better than watching
Part C grind.

## 5. Data facts a new session must not rediscover

All verified against the real download. Full evidence in `PROFILE.md` and the reality-check
section of `docs/cfo-demo-prompt-pack.md`.

| | |
|---|---|
| Shape | 648,801 lines / 174,944 documents / 49 raw columns / 45 in the warehouse |
| Entities | 1000 USD, 2000 EUR, 2100 GBP, 3000 SGD. 1000 is the parent, all 100% owned |
| Scope | FY2024 P1-P12 is 634,990 lines; **FY2025 P1-P2 adds 13,811**. Always filter explicitly |
| Format | CSV + JSON. **No parquet anywhere** |
| `local_amount` | Reconciles to debit − credit for 79.67% of lines, sign-flipped for 8.68%, **11.65% fit no form**. Never a source. Build on `debit_amount` / `credit_amount` |
| `exchange_rate` | Transaction → entity functional. Hardcoded 1.0 on home-currency rows including SGD. **Not a group rate.** Entity→USD rates are in `accounting_standards/fx/currency_translation_results.json`, period 2025-01 only |
| Normal balance sides | **Not honoured.** Revenue nets to a debit of 401.9m over FY2024; cogs nets to a credit of 281.8m. A conventional P&L is not presentable |
| Year-end close | **Never happens.** The balance sheet only foots with the period result shown as its own line. With it, all 12 periods foot to 0.00 and CTA sits at 2.9%-14.0% of assets |
| Intercompany | `trading_partner` is 99.97% null, but `reference` on `document_type='IC'` matches **158 of 158** artefact pairs. Eliminations are real |
| Shipped consolidation | Raw untranslated sum of four functional currencies on all 216 line items, **zero eliminations**. Use it as a finding, never as a source |
| Dead columns | 100% null: `approver`, `tax_code`, `lettrage`, `lettrage_date`, `auxiliary_account_*`. `approver` kills segregation-of-duties as designed |
| Integrity | 21 of 174,944 documents do not balance. Listed individually in PROFILE.md §7 |
| Labels | 12,605 `is_fraud`, 25,994 `is_anomaly` (1.94% / 4.01%). Sealed, and the extract's own `labels/` directory is sealed with them |
| Oddity | February 2024 shows negative consolidated assets (-107.6m). Real in the data. Someone will ask |

## 6. Read these four, ignore the rest until you need them

1. **This file.**
2. `docs/cfo-demo-prompt-pack.md` — the run sheet, its reality-check section, and Appendix A.
3. `PROFILE.md` — what is in the data, with the query behind every claim.
4. `docs/DECISIONS.md` — nine decisions, D001-D009, each with what was tested and what would
   make us revisit.

`docs/REVIEW.md` has the tooling verdicts. `docs/RUNBOOK.md` has every command and its
expected output. The rest is reference.

## 7. Process lessons, in order of how much they cost

1. **A check that has only been seen green has not been tested.** B4 and B5 of the
   verification console were wrong for the whole build and only surfaced when the freeze ran.
   Both had only ever executed against an empty repo, where "nothing here" is accidentally
   the right answer. Anything that reports state needs a test with real artefacts behind it.
2. **Set thresholds from a principle, then look at what came back.** Three controls returned
   nothing on the first run. Two were threshold artefacts, one was a match-key error. The fix
   is to query the distribution before touching the number, and to record what the data
   showed in the rationale comment.
3. **Zero is not a result.** A control that legitimately finds nothing reports the observed
   maximum; a control that cannot run at all reports insufficient data. Both are in the code
   now (`ControlResult.insufficient_data`).
4. **The scaffolding belongs off-stage.** Act 1 spent its opening minutes writing result
   types and a dispatch layer. That is now in the Phase 0 harness, which is where anything
   generic should go before a live prompt runs.
5. **A rehearsal by a session that knows the answers is not a bake-off.** Every finding in
   section 5 was already in this session's context when Prompt 1 ran. `BAKEOFF.md` has the
   clean-room recipe if you want the real measurement.
6. **Verify the environment claims.** The pack specified Base UI 1.5.x, which does not exist
   on npm. Pinned versions get checked, not assumed.

## 8. A prompt to open the new session with

```
Read docs/HANDOFF.md, then docs/cfo-demo-prompt-pack.md and PROFILE.md.

The Python tool is good and stays. The frontend is over-built for what it shows:
delete app/ and replace it with a single self-contained HTML file generated by
`cli export-static` — Jinja2 template, ECharts vendored, data cube inlined, the
verification console rendered as a section of the same page from
out/verification.ndjson. It must open from file:// with wifi off.

Keep: the seal, the trace_id logging, the CLI, PROFILE.md, the design tokens in
app/src/styles/theme.css (port them to plain CSS).

Do not rebuild anything in section 5 of HANDOFF.md — those facts are established.

Show me the file opening in a browser before you call it done.
```
