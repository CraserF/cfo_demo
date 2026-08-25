# DESIGN_REVIEW.md — audit of the rendered page

Audited 2026-08-25 against `docs/DESIGN.md`. Split into what was wrong and has been fixed,
and what is still worth doing. Nothing here is speculative — every item was found by
reading the components or the data behind them.

---

## Fixed in this pass

### 1. The contributions waterfall did not reconcile (severity: high)

It summed all eighteen consolidation categories into one figure per entity — adding balance
sheet to income statement — then placed the 609m FX total beside entity bars that differed
by 158m. Nothing on the chart tied to anything.

Now per-category: **as filed + each entity's translation effect = translated**, exactly, by
construction (`entity_amount × (rate − 1)`). The USD parent's step is nil, which is the
point: none of the error starts at home.

### 2. Negative categories rendered upside down (severity: high)

Four of the six categories are credit balances. Payables is −4.3bn, so its bars hung below
the axis and the waterfall read downwards. Bars are now normalised to magnitude so every
category rises from a common base; **the labels keep the real sign**, and the caption says
so when the category is a credit balance. The arithmetic is linear, so the bridge still
reconciles in normalised space.

### 3. No base line (severity: medium)

The chart floated with no zero reference. The category axis now draws a 1px `--color-ink`
base line and the value axis is pinned to `min: 0`, so every bar visibly starts from the
same place.

### 4. Colour used as decoration (severity: medium)

Both charts coloured bars red for negative values. DESIGN.md reserves colour for status, and
a negative variance is a direction, not a status — the bar already shows it. Both charts now
use one accent, `--color-ink` for totals and `--color-ink-subtle` for the parent's nil step.

### 5. No keyboard focus styles at all (severity: medium, accessibility)

There were none. Anyone not using a mouse got whatever the browser chose against a warm
canvas. Added a `:focus-visible` accent ring with offset, tightened for `summary`.

### 6. Two of three masthead anchors were dead (severity: medium)

They pointed at `attention` and `position`, ids that no longer existed after the sections
were renamed. The links silently did nothing. Now five anchors, all verified against the ids
the components actually render.

### 7. Verification skipped the section-header pattern (severity: low)

Every other section opens with an eyebrow and a serif `h2`. Verification went straight to
group `h3`s, so it read as an appendix rather than the third act.

### 8. A caption style repeated as an inline override (severity: low)

`className="label" style={{textTransform:"none", letterSpacing:0, maxWidth:"7Xch"}}` appeared
five times with three different max-widths. Now one `.note` class — which is also why the
line lengths are now consistent.

### 9. One off-scale font size (severity: low)

A chart axis used 12px. The scale is 11 / 13 / 15 / 20 / 32 / 48. Moved to 13.

### 10. Identifiers were formatted as money (severity: medium)

`Findings.tsx` formatted every numeric cell with `formatMoney`, so `gl_account` 400490
rendered as "400,490" and `line_number` as a currency figure. Identifier and count columns
are now detected by name and rendered plainly; `tail_share` renders as a percentage;
booleans render as Yes/No rather than "true".

### 11. Chart labels ignored the page's typography (severity: low)

Bar labels fell back to ECharts' default sans at 12px, so chart numbers did not match the
tables beside them. A shared `barLabel()` helper now applies the page font at the micro size
with tabular figures.

---

### 19. Text that failed contrast, in the place it mattered most (severity: high)

`--color-ink-subtle` measured **2.61:1** against the canvas — below the 4.5 small text needs
and below the 3.0 anything needs. It was carrying the line under every finding's figure, the
currency labels on the statement columns, and the empty-state message, so that text was
effectively invisible.

Two changes. The token moved to `#8B8B93` (3.24:1) and is now reserved for non-essential
marks — em dashes, nil markers, disclosure carets. Every piece of text a reader actually has
to read moved to `--color-ink-muted`, which measures 5.06:1. Contrast was checked against all
three surfaces, not just the white one.

### 20. The page was written for whoever built it (severity: high)

`trace_id`, "Called by: fincon.cube.headline", "Column census — usable columns vs columns too
null to use", "eliminations are zero on all 216 line items while 158 of 158 intercompany
pairs match on reference where document_type = 'IC'". All of it on screen, in front of a CFO.

Rewritten throughout, from the reader's side of the table: the twelve check names, the group
headings, every caveat, the Show workings dialog, the masthead, the footer. "Entity" became
"company"; "translated" is now explained as converting a currency; the dialog is headed *How
this number was worked out* and says the query can be re-run by anyone.

### 21. Nothing said why an entry had been flagged (severity: high)

The first question in the room is "why did it pick those?" and the page had no answer — the
thresholds lived in a config file. Each control now carries a `rule` in plain words, shown
inside the finding: *"Entries typed in by hand worth 10,000,000 USD or more. Below that there
are thousands of them, and a list nobody can read is not a control."*

### 18. The waterfall left its middle bars hanging (severity: medium)

Grounding the axis at zero fixed the two end bars and did nothing for the steps. The
translation effects are 11-19% of the category totals, so floating them on top of a
full-height total rendered them as slivers near the top of the chart with empty space
underneath — Cash and Revenue especially.

It is no longer a waterfall. The two totals are stated as figures, and the effects are drawn
on their own scale with every bar rising from the base line. Height is magnitude so nothing
hangs; the label carries the direction with an arrow rather than colour, since direction is
information here and DESIGN.md keeps colour for status.

### 12. "Value at risk" stacked incomparable quantities (severity: high)

The ranked list put 9.3bn (large manual entries) beside 467k (unbalanced documents) in one
column headed "at risk". A reader going top-down would conclude manual entries matter twenty
thousand times more than broken double-entry, which is not what those numbers mean. Each
control now carries a `measure` stating what its own figure counts — "Excess paid if every
duplicate is real", "Amount by which the entries fail to balance" — printed under the number,
and the note says the column does not rank across rows.

### 13. Finding nothing was reported as a failure (severity: high)

`insufficient_data` was set to `exception_count == 0`, which collapsed two different states:
a control that ran against 634,990 lines and found nothing, and a control that could not run
at all. DESIGN.md requires those be distinct, and the second is the one that matters.

Now three states. `insufficient_data` means the tested population was empty. A control that
ran and found nothing reports its **observed maximum** against the threshold — forcing the
manual-materiality control to return nothing produces:

> Ran against 634,990 lines and found nothing above the threshold. The largest manual entry
> was 441,008,359, below where the threshold is set. That is a result, not a zero.

This was found by doing what item C asked for: raising a threshold until a control went
empty and looking at what came out. Both previous builds shipped this bug unseen.

### 14. The formatter could not be tested (severity: medium)

`format.ts` imported the cube at module load, so every number-formatting rule in DESIGN.md
was unverified. The cutoff is now injected once from `cube.meta` by `main.tsx` instead, which
makes the module pure. `app/tests/format.test.ts` asserts sixteen cases at the boundary —
including that 10,000 loses its decimals, 9,999.50 keeps them, and negatives are
parenthesised rather than signed. Wired into `make test`.

### 15. No print stylesheet (severity: medium)

A CFO's instinct with a page like this is to print it or send a PDF. Added `@media print`:
white ground, static header, controls hidden, `break-inside: avoid` on cards, figures and
sections, and **evidence expanded rather than collapsed** — a printed page of closed
disclosures proves nothing.

### 16. Four entity columns forced a scrollbar (severity: medium)

The statement table scrolled horizontally, which is correct behaviour and a fumble waiting to
happen on stage. The reader can now drop to the entities they care about; at least one stays
selected.

### 17. Uniform section rhythm flattened the argument (severity: low)

Every section had identical padding, giving Act 1 the same weight as the statements that
support it. Act 1 now has more air above and below.

---

## Still worth doing, in order of value

### A. Nobody has tested this at a projector's aspect and distance
The density target in DESIGN.md is "an executive gets the top of the page in 30 seconds".
That has never been checked on anything but a laptop. **Test at 1280x800 from three metres
back** before the day. Content is 1180px plus 64px of gutter, so it fits 1280 without a
horizontal scrollbar — but fitting and being readable at distance are different questions,
and only one of them has been answered.

### B. `prefers-reduced-motion` is honoured but has never been switched on
The rule is in the built CSS, verified. Nobody has run the page with the setting enabled.

### C. The print stylesheet has never been printed
Same shape of gap as B: the CSS is correct and survives minification, but no one has opened
a print preview.
