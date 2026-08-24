# GLOSSARY.md

SAP and accounting terms that appear in this dataset, in plain English. Written so a
non-accountant gets it, because half the room is not an accountant either.

## Structure

**Company code** — SAP's legal entity. This dataset has four: 1000 (USD), 2000 (EUR),
2100 (GBP), 3000 (SGD). "Entity" and "company code" mean the same thing here.

**ACDOCA** — SAP's universal journal: one table holding every posting, replacing the
separate ledgers older SAP versions kept. `je_raw` is an extract in that shape.

**Ledger** — a parallel set of books, used to report under two standards at once (say IFRS
and local GAAP). This dataset has exactly one, `0L`, the leading ledger. No comparison is
possible.

**Cost centre / profit centre** — where a cost lands and where a result is measured.
`cost_center` is 68.60% null here, so cost-centre views cover under a third of the ledger.

**Business process (O2C, P2P, R2R, H2R, A2R)** — order-to-cash (sales), procure-to-pay
(purchasing), record-to-report (the close), hire-to-retire (payroll), acquire-to-retire
(fixed assets).

## Documents

**Journal entry / document** — one balanced set of postings, identified by `document_id`.
A document has several lines; this dataset averages 3.71.

**Document type** — SAP's two-letter code for what kind of posting it is. The ones that
matter here: **DR** customer invoice, **KR** vendor invoice, **SA** general ledger,
**HR** payroll, **AA** asset accounting, **IC** intercompany, **WE** goods receipt,
**KZ**/**DZ** vendor and customer payments.

**GR/IR (goods received / invoice received)** — the holding account between receiving goods
and receiving the invoice for them. A balance that sits there too long means one of the two
never arrived.

**Post-close entry** — a posting made after the period was closed. Legitimate ones exist;
a lot of them, made manually, is what an auditor looks at first. Flagged here as
`is_post_close` (0.79% of lines).

**Lettrage** — the French accounting practice of matching open items against each other
(clearing an invoice against its payment). 100% null in this extract.

## Money

**Debit and credit** — the two sides of every entry. In this dataset exactly one side of
each line is populated and the other is zero.

**Transaction currency** — the currency the transaction happened in (`currency`).

**Functional currency** — the currency the entity keeps its books in. 1000 USD, 2000 EUR,
2100 GBP, 3000 SGD.

**Presentation / group currency** — the currency the group reports in. USD here.

**Exchange rate** — in this extract, `exchange_rate` converts transaction currency to the
entity's *functional* currency, and is hardcoded to 1.0 on home-currency rows. It does not
translate to group currency. See [DECISIONS.md](DECISIONS.md) D002.

**CTA (cumulative translation adjustment)** — the equity line that absorbs the difference
created by translating a foreign subsidiary at different rates for different items. Present
in `accounting_standards/fx/currency_translation_results.json` as `cta_amount`.

**Elimination** — removing intercompany transactions when consolidating, so the group does
not count a sale from one subsidiary to another as revenue. Zero eliminations are applied in
the shipped consolidation; see D003.

**Trial balance** — every account with its net debit or credit, summing to zero. The
starting point for any statement.

## Assurance

**Control** — a procedure that catches or prevents an error. Here: a query that returns an
exception population for a human to judge.

**Exception** — a row that failed a control. Not a verdict, and never described as fraud.

**COSO / ISA / PCAOB / SOX** — the control framework and audit standards the extract's
`internal_controls/` and `audit/` artefacts are modelled on.

**Segregation of duties** — the same person should not both create and approve a
transaction. Cannot be tested in this extract: `approver` is 100% null.
