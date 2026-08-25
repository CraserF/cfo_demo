# INDEX.md — start every task here

This is a router, not a reading list. Find the row that matches what you are about to do,
read that document, then start.

Rules for everything in `docs/`:

- Written for an agent to navigate, not a human to read cover to cover.
- Every claim about the data cites the query or file that established it.
- If you learn something that contradicts a doc, fix the doc in the same turn.
- No aspirational content. Document what IS, not what is planned.


| Document | Read it when | One-line summary |
|---|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Before writing any module, or when unsure what owns what | Layer diagram, data flow, the 'LLM never computes' rule and what each module must not do. |
| [BUILD_SPEC.md](BUILD_SPEC.md) | Before building the dashboard — it is the single build instruction | Normative assembly spec: what the demo proves, the four-package stack, packs architecture, the three acts, build order, definition of done. |
| [CONTROLS.md](CONTROLS.md) | Before writing or explaining a control | One section per control: plain-English title, CFO explanation, accounting rationale, threshold, false positives. |
| [DATA_DICTIONARY.md](DATA_DICTIONARY.md) | Before using any column | Every column in je_raw: type, null rate, distinct count, usable yes/no, gotchas. |
| [DECISIONS.md](DECISIONS.md) | Before revisiting a choice, and after making a non-obvious one | Append-only decision log. Never edit an entry — supersede it. |
| [DESIGN.md](DESIGN.md) | Before writing any UI | Visual rules: tokens, typography scale, RAG usage, what is banned. |
| [DESIGN_REVIEW.md](DESIGN_REVIEW.md) | After changing the UI, or before showing the page to anyone | Audit of the rendered page against DESIGN.md: twenty-one defects found and fixed, three checks left that need a human by value. |
| [FINDINGS.md](FINDINGS.md) | Before computing anything — every verified number lives here | The consolidation error, the seven control findings with their thresholds, ledger shape, and the cannot-answer list. Never re-derive these. |
| [GLOSSARY.md](GLOSSARY.md) | When a SAP or accounting term appears and you are not certain | GR/IR, ACDOCA, company code, CTA, lettrage, functional vs presentation currency, in plain English. |
| [HANDOFF.md](HANDOFF.md) | First, in any new session | State of play, what is over-built, what to keep, and the data facts not to rediscover. |
| [JOURNAL.md](JOURNAL.md) | At the start of a session, to recover context | Append-only log of what was done, learned, and what remains unknown. |
| [REVIEW.md](REVIEW.md) | Before changing tooling or structure, and when planning the demo run | What to change before demo day and what to leave alone, with the reasoning. |
| [RUNBOOK.md](RUNBOOK.md) | Before running anything, and when something breaks | Every make target and CLI command, with an example and the expected output. |
| [STATUS.md](STATUS.md) | First — when you want to know what is built and what is not | Before/after: what a viewer sees today, every piece and its exact state, how to test each one, and what the live build still has to do. |
| [cfo-demo-prompt-pack.md](cfo-demo-prompt-pack.md) | When you need the demo run sheet | The operator's prompt pack: architecture, prompts 0A-4, data reality check, Appendix A of verified numbers. |

## Outside docs/

| File | Read it when | One-line summary |
|---|---|---|
| [../AGENTS.md](../AGENTS.md) | Before every task | The standing rules. Rule 1: never compute a number yourself. |
| [../PROFILE.md](../PROFILE.md) | Before trusting any column | Full profile of je_raw, including the four probes and their conclusions. |
| [../data/CAPABILITY.md](../data/CAPABILITY.md) | When asked for something that may be impossible | What this dataset can and cannot answer, written before anyone asked. |

Regenerate with `make sync-docs`.
