# CAPABILITY.md — what this dataset can and cannot answer

Written before anyone asked a question, so that when someone asks an impossible one the
answer is a file rather than a scramble. Every claim traces to a query in
`out/logs/queries.ndjson`; the evidence is in `PROFILE.md`.

## Questions this dataset CAN answer

- Trial balance, P&L and balance sheet movement for 4 entities across FY2024 P1-P12, from 648,801 journal lines.
- Which documents fail double-entry integrity, individually and by entity, period and type.
- Manual and post-close posting behaviour: who posted, when, how much, through which source system.
- Account-level and account-class-level composition of every statement category.
- Intercompany exposure, from the matched pairs shipped in `data/raw/intercompany/`.
- Whether the consolidation shipped with the extract can be reproduced from the journal.
- Period-on-period movement for any of the above, at line, document or account grain.

## Questions it CANNOT answer, and why

- **Who approved anything.** `approver` is 100% null. Any segregation-of-duties control must be reframed on `created_by` and `is_manual`, and labelled as such.
- **Tax position.** `tax_code` is 100% null; the `tax` statement category is 0.32% of lines.
- **Open-item clearing / aged reconciliation.** `lettrage` and `lettrage_date` are 100% null.
- **Document chains from the journal alone.** `predecessor_line_id` is 99.98% null; use `data/raw/document_flows/` instead.
- **Intercompany from the journal alone.** `trading_partner` is 99.97% null.
- **Cost-centre analysis across the whole ledger.** `cost_center` is 68.60% null, so any cost-centre view covers under a third of postings and must say so.
- **Parallel-ledger or IFRS-vs-local-GAAP comparison.** `ledger` has exactly one value (`0L`).
- **A defensible dated group-currency consolidation.** The only published entity-to-USD rates cover period 2025-01. We hold them constant and label every consolidated figure accordingly (closing rate, period 2025-01, held constant across FY2024).
- **Anything requiring `local_amount` to be authoritative.** It does not reconcile to debit/credit for roughly a fifth of lines. See D001.
- **Fraud, confirmed.** Nothing in the warehouse says an entry is fraudulent. Controls produce exceptions — populations for a human to judge — not verdicts.

## Columns that are off the table

| Column | Null % |
|---|---|
| `approver` | 100.00% |
| `auxiliary_account_label` | 100.00% |
| `auxiliary_account_number` | 100.00% |
| `lettrage` | 100.00% |
| `lettrage_date` | 100.00% |
| `tax_code` | 100.00% |
| `predecessor_line_id` | 99.98% |
| `trading_partner` | 99.97% |
| `assignment` | 99.87% |
| `value_date` | 98.28% |
| `transaction_amount` | 96.84% |
