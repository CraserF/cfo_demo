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

## Still worth doing, in order of value

### A. Nobody has tested this at a projector's aspect and distance
The density target in DESIGN.md is "an executive gets the top of the page in 30 seconds".
That has never been checked on anything but a laptop. **Test at 1280×800 from three metres
back** before the day — it is the only environment that matters and the cheapest thing on
this list.

### B. Value at risk mixes incomparable magnitudes
The ranked list puts 9.3bn (large manual entries) next to 467k (unbalanced documents). Both
are "value at risk" but they mean different things — one is the value of entries reviewed,
the other the size of an error. A CFO reading top-down concludes manual entries are 20,000×
more important than broken double-entry. Consider splitting the column, or ranking within
severity only and dropping the cross-control comparison.

### C. No empty state has ever been seen
DESIGN.md requires a distinct style for "this does not exist yet", and `Findings.tsx` has the
branch, but every control currently returns rows. **Force one to return nothing and look at
it** — this is exactly the class of bug that made B4 and B5 wrong for an entire build.

### D. The statement table is wide and will scroll on a projector
Four entity columns plus labels. It scrolls horizontally inside its container, which is
correct, but a horizontal scrollbar on stage is a fumble waiting to happen. Consider
dropping to two entities at narrow widths, or letting the reader pick.

### E. Number formatting is not verified against the rule
DESIGN.md says thousands with no decimals above `DECIMALS_CUTOFF` (10,000), whole units
below. `formatMoney` implements it, but no test asserts it and no one has checked the
boundary on screen.

### F. Section rhythm is uniform where it should not be
Every section is `py-14` with a rule between. That is even, but it gives Act 1 — the point
of the page — the same weight as the statements. Consider more air above and below the
consolidation, less between the supporting sections.

### G. `prefers-reduced-motion` is honoured but untested
`theme.css` disables the row animation and the caret transition. Nobody has run the page with
the setting on.

### H. No print stylesheet
A CFO's instinct with a page like this is to print it or PDF it. Today that would produce
whatever the browser improvises: the dark sunken panels would waste toner and the charts
would break across pages.
