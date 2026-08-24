# CONTROLS.md

One section per control. Nothing is registered yet — controls arrive in Prompt 1 Part C.
This file is the template and the standing requirements, so a control cannot be added
without the CFO-facing half of it existing too.

## What every control must have before it counts as built

| Field | Why it exists |
|---|---|
| **id** | Stable handle. Appears in exception files and in the dashboard. |
| **Plain-English title** | Read aloud in the room. No SAP vocabulary. |
| **CFO explanation** | What the exposure is, in money and in consequence. Not a description of the test. |
| **Accounting rationale** | Why this pattern is a concern to a controller. Cites a standard or a control objective where one applies. |
| **Threshold and where it is configured** | A name in `fincon/config.py`, never a literal. "Who set that number" must be answerable in one click. |
| **Known false-positive modes** | The situations where this fires legitimately. An exception population with no stated false positives has not been thought about. |

## Constraints that apply to all of them

- Detection is derived from accounting logic and statistical properties only. No control has
  ever seen a label; see [DECISIONS.md](DECISIONS.md) D004.
- Every control returns the exception rows *and* the SQL that found them.
- A control that cannot run — because a column it needs is too null — says so explicitly.
  It does not return zero. See `data/CAPABILITY.md` for what is off the table.
- Amounts come from `debit_amount` / `credit_amount` (D001), and cross-entity amounts are
  translated and labelled (D002).

## Populations already known to exist

From `PROFILE.md`, before any control is written — useful for sizing, and for knowing when a
control's output is implausible:

| Population | Size | Note |
|---|---|---|
| Documents that do not balance | 21 | Listed individually in PROFILE.md §7 |
| Manual postings | 157,310 lines (24.25%) | Too large to be an exception population on its own |
| Post-close postings | 5,114 lines (0.79%) | |
| Manual **and** post-close | 832 lines (0.13%) | A defensible size for a control |
| Intercompany matched pairs | 158 | From `data/raw/intercompany/ic_matched_pairs.json` |
| Consolidation line items with zero eliminations | 216 of 216 | See D003 |

## What is not available for a control

`approver` is 100% null, so no segregation-of-duties control can be built on approver vs
preparer. Reframe on `created_by` and `is_manual`, and say on the face of it that approval
evidence does not exist in this extract. Same for `tax_code`, `lettrage`, `lettrage_date`
(all 100% null) and `trading_partner` (99.97% null).
