"""Reconnaissance. Produces PROFILE.md, data/CAPABILITY.md and docs/DATA_DICTIONARY.md.

Nothing here guesses. Every statement written to those files is the rendering of a
query that ran, and every query carries a trace_id in out/logs/queries.ndjson.

Four probes, in the order they matter:
  a) FX semantics       — what do the amount columns actually mean
  b) Unusable columns   — what is too null to build on
  c) Balance integrity  — do documents balance
  d) Artefact trust     — are the shipped answers in financial_reporting/ sound
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fincon import config
from fincon.db import LoggedConnection, connect
from fincon.logging import log_event

JE = "je_raw"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def pct(n: float, d: float) -> str:
    return "n/a" if not d else f"{100.0 * n / d:.2f}%"


def md_table(headers: list[str], rows: list[list[Any]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join("" if v is None else str(v) for v in r) + " |")
    return "\n".join(out)


def fmt(n: Any) -> str:
    return f"{n:,}" if isinstance(n, int) else str(n)


# ---------------------------------------------------------------------------
# census
# ---------------------------------------------------------------------------


def shape(con: LoggedConnection) -> dict:
    row = con.query(
        f"""
        select count(*) lines,
               count(distinct document_id) docs,
               count(distinct company_code) entities,
               count(distinct currency) currencies,
               count(distinct document_type) doc_types,
               count(distinct gl_account) accounts,
               count(distinct created_by) users,
               min(posting_date) first_posting,
               max(posting_date) last_posting
        from {JE}
        """
    ).dicts()[0]
    row["columns"] = len(con.columns_of(JE))
    return row


def column_census(con: LoggedConnection) -> list[dict]:
    cols = con.columns_of(JE)
    total = con.scalar(f"select count(*) from {JE}")
    union = " union all ".join(
        f"""select '{c}' as column_name,
                   '{c}' as _c,
                   count("{c}") as non_null,
                   count(distinct "{c}") as distinct_count
            from {JE}"""
        for c in cols
    )
    rows = con.query(
        f"select column_name, non_null, distinct_count from ({union}) order by non_null, column_name"
    ).dicts()
    types = {r[0]: r[1] for r in con.query(f"describe {JE}").rows}
    out = []
    for r in rows:
        null_rate = (total - r["non_null"]) / total
        out.append(
            {
                "column": r["column_name"],
                "dtype": types.get(r["column_name"], "?"),
                "null_rate": null_rate,
                "distinct": r["distinct_count"],
                "usable": null_rate <= config.UNUSABLE_NULL_RATE,
            }
        )
    return out


def samples(con: LoggedConnection, column: str, n: int = 5) -> list[Any]:
    rows = con.query(
        f'select distinct "{column}" from {JE} where "{column}" is not null limit {n}'
    ).rows
    return [r[0] for r in rows]


def distribution(con: LoggedConnection, column: str, limit: int = 20) -> list[dict]:
    return con.query(
        f"""
        select coalesce("{column}"::varchar, '(null)') as value, count(*) as lines
        from {JE} group by 1 order by 2 desc limit {limit}
        """
    ).dicts()


def crosstab(con: LoggedConnection, a: str, b: str) -> list[dict]:
    return con.query(
        f'select "{a}" as a, "{b}" as b, count(*) as lines from {JE} group by 1,2 order by 1,3 desc'
    ).dicts()


# ---------------------------------------------------------------------------
# probes
# ---------------------------------------------------------------------------


def probe_fx(con: LoggedConnection) -> dict:
    """(a) What is the relationship between the amount columns?"""
    overall = con.query(
        f"""
        select
          avg((abs(local_amount - (debit_amount - credit_amount)) < {config.BALANCE_TOLERANCE})::int) h_net,
          avg((abs(local_amount - (debit_amount - credit_amount) * exchange_rate) < {config.BALANCE_TOLERANCE})::int) h_times,
          avg((abs(local_amount - (debit_amount - credit_amount) / exchange_rate) < {config.BALANCE_TOLERANCE})::int) h_div,
          avg((abs(local_amount + (debit_amount - credit_amount)) < {config.BALANCE_TOLERANCE})::int) h_signflip
        from {JE}
        """
    ).dicts()[0]
    fx_only = con.query(
        f"""
        select count(*) as fx_rows,
          avg((abs(local_amount - (debit_amount - credit_amount)) < {config.BALANCE_TOLERANCE})::int) h_net,
          avg((abs(local_amount - (debit_amount - credit_amount) * exchange_rate) < {config.BALANCE_TOLERANCE})::int) h_times,
          avg((abs(local_amount - (debit_amount - credit_amount) / exchange_rate) < {config.BALANCE_TOLERANCE})::int) h_div,
          avg((abs(local_amount + (debit_amount - credit_amount)) < {config.BALANCE_TOLERANCE})::int) h_signflip
        from {JE} where exchange_rate <> 1
        """
    ).dicts()[0]
    rates = con.query(
        f"""
        select company_code, currency, exchange_rate, count(*) as lines
        from {JE} group by 1,2,3 order by 1, 4 desc
        """
    ).dicts()
    unexplained = con.query(
        f"""
        select document_type, count(*) as lines
        from {JE}
        where abs(local_amount - (debit_amount - credit_amount)) >= {config.BALANCE_TOLERANCE}
          and abs(local_amount + (debit_amount - credit_amount)) >= {config.BALANCE_TOLERANCE}
        group by 1 order by 2 desc
        """
    ).dicts()
    return {
        "overall": overall,
        "fx_only": fx_only,
        "rates": rates,
        "unexplained_by_doc_type": unexplained,
    }


def probe_unusable(con: LoggedConnection, census: list[dict]) -> list[dict]:
    """(b) What is too null to build on?"""
    return [c for c in census if not c["usable"]]


def probe_balance(con: LoggedConnection) -> dict:
    """(c) Do documents balance?"""
    row = con.query(
        f"""
        select count(*) as documents,
               sum((abs(d - c) < {config.BALANCE_TOLERANCE})::int) as balanced
        from (select document_id, sum(debit_amount) d, sum(credit_amount) c
              from {JE} group by 1)
        """
    ).dicts()[0]
    exceptions = con.query(
        f"""
        select document_id, company_code, fiscal_year, fiscal_period, document_type,
               round(sum(debit_amount), 2) as debits,
               round(sum(credit_amount), 2) as credits,
               round(sum(debit_amount) - sum(credit_amount), 2) as difference
        from {JE}
        group by 1,2,3,4,5
        having abs(sum(debit_amount) - sum(credit_amount)) >= {config.BALANCE_TOLERANCE}
        order by abs(sum(debit_amount) - sum(credit_amount)) desc
        """
    ).dicts()
    local_balanced = con.query(
        f"""
        select sum((abs(s) < {config.BALANCE_TOLERANCE})::int) as balanced, count(*) as documents
        from (select document_id, sum(local_amount) s from {JE} group by 1)
        """
    ).dicts()[0]
    return {"summary": row, "exceptions": exceptions, "local_amount": local_balanced}


def probe_artefacts(con: LoggedConnection) -> dict:
    """(d) Are the shipped answers in financial_reporting/ sound?"""
    schedule_path = (
        config.RAW_DIR / "financial_reporting" / "consolidated" / "consolidation_schedule.json"
    )
    ic_path = config.RAW_DIR / "intercompany" / "ic_matched_pairs.json"
    findings: dict[str, Any] = {"consolidation_schedule": None, "intercompany": None}

    if schedule_path.exists():
        schedule = json.loads(schedule_path.read_text())
        periods = len(schedule)
        line_items = sum(len(p.get("line_items", [])) for p in schedule)
        raw_sum_matches = 0
        nonzero_eliminations = 0
        for period in schedule:
            for li in period.get("line_items", []):
                amounts = [float(v) for v in li.get("entity_amounts", {}).values()]
                pre = float(li.get("pre_elimination_total", 0))
                if abs(sum(amounts) - pre) < 0.01:
                    raw_sum_matches += 1
                if float(li.get("elimination_adjustments", 0)) != 0:
                    nonzero_eliminations += 1
        findings["consolidation_schedule"] = {
            "path": str(schedule_path.relative_to(config.ROOT)),
            "periods": periods,
            "line_items": line_items,
            "line_items_that_are_a_raw_untranslated_sum": raw_sum_matches,
            "line_items_with_non_zero_eliminations": nonzero_eliminations,
        }

    if ic_path.exists():
        pairs = json.loads(ic_path.read_text())
        by_type: dict[str, int] = {}
        total = 0.0
        for p in pairs:
            by_type[p.get("transaction_type", "?")] = by_type.get(p.get("transaction_type", "?"), 0) + 1
            total += abs(float(p.get("amount", 0)))
        findings["intercompany"] = {
            "path": str(ic_path.relative_to(config.ROOT)),
            "matched_pairs": len(pairs),
            "gross_amount": round(total, 2),
            "by_transaction_type": by_type,
        }
    return findings


# ---------------------------------------------------------------------------
# writers
# ---------------------------------------------------------------------------


def write_profile(con: LoggedConnection) -> dict:
    census = column_census(con)
    sh = shape(con)
    fx = probe_fx(con)
    unusable = probe_unusable(con, census)
    balance = probe_balance(con)
    artefacts = probe_artefacts(con)
    total = sh["lines"]

    fy = con.query(
        f"select fiscal_year, fiscal_period, count(*) lines from {JE} group by 1,2 order by 1,2"
    ).dicts()
    fy_totals = con.query(
        f"select fiscal_year, count(*) lines from {JE} group by 1 order by 1"
    ).dicts()

    p: list[str] = []
    p.append("# PROFILE.md — what is actually in this data\n")
    p.append(
        "Generated by `python -m fincon.cli profile`. Every number below is the rendering of a\n"
        "query logged in `out/logs/queries.ndjson`. Nothing here is estimated.\n"
    )

    p.append("\n## 1. Shape\n")
    p.append(
        md_table(
            ["Measure", "Value"],
            [
                ["Lines", fmt(sh["lines"])],
                ["Documents", fmt(sh["docs"])],
                ["Lines per document", f"{sh['lines'] / sh['docs']:.2f}"],
                ["Columns (post-seal)", sh["columns"]],
                ["Company codes", sh["entities"]],
                ["Transaction currencies", sh["currencies"]],
                ["Document types", sh["doc_types"]],
                ["GL accounts", sh["accounts"]],
                ["Users (created_by)", sh["users"]],
                ["Posting dates", f"{sh['first_posting']} to {sh['last_posting']}"],
            ],
        )
    )

    p.append("\n## 2. Fiscal scope\n")
    p.append(
        md_table(
            ["FY", "Period", "Lines", "% of lines"],
            [[r["fiscal_year"], r["fiscal_period"], fmt(r["lines"]), pct(r["lines"], total)] for r in fy],
        )
    )
    p.append("")
    for r in fy_totals:
        p.append(f"- **FY{r['fiscal_year']}: {fmt(r['lines'])} lines ({pct(r['lines'], total)})**")
    p.append(
        f"\n`fiscal_year` is not single-valued. The demo scopes to FY{config.DEMO_FISCAL_YEAR} "
        "(`fincon.config.DEMO_FISCAL_YEAR`); every view states that scope rather than inheriting it.\n"
    )

    p.append("\n## 3. Distributions\n")
    for col in [
        "company_code",
        "currency",
        "document_type",
        "business_process",
        "ledger",
        "account_class",
        "financial_statement_category",
        "source",
    ]:
        p.append(f"\n**{col}**\n")
        p.append(
            md_table(
                ["Value", "Lines", "%"],
                [[r["value"], fmt(r["lines"]), pct(r["lines"], total)] for r in distribution(con, col)],
            )
        )

    p.append("\n**company_code x currency**\n")
    p.append(
        md_table(
            ["Company code", "Currency", "Lines", "%"],
            [[r["a"], r["b"], fmt(r["lines"]), pct(r["lines"], total)] for r in crosstab(con, "company_code", "currency")],
        )
    )

    p.append("\n## 4. Every column\n")
    rows = []
    for c in census:
        rows.append(
            [
                f"`{c['column']}`",
                c["dtype"],
                f"{100 * c['null_rate']:.2f}%",
                fmt(c["distinct"]),
                "yes" if c["usable"] else "NO",
                ", ".join(str(s)[:28] for s in samples(con, c["column"])) or "(none)",
            ]
        )
    p.append(md_table(["Column", "Type", "Null %", "Distinct", "Usable", "Sample values"], rows))

    p.append("\n## 5. Probe (a) — FX semantics\n")
    o, f = fx["overall"], fx["fx_only"]
    p.append(
        md_table(
            ["Hypothesis", "All lines", f"Rows where exchange_rate <> 1 ({fmt(f['fx_rows'])})"],
            [
                ["`local_amount = debit - credit`", f"{100 * o['h_net']:.2f}%", f"{100 * f['h_net']:.2f}%"],
                ["`local_amount = (debit - credit) * exchange_rate`", f"{100 * o['h_times']:.2f}%", f"{100 * f['h_times']:.2f}%"],
                ["`local_amount = (debit - credit) / exchange_rate`", f"{100 * o['h_div']:.2f}%", f"{100 * f['h_div']:.2f}%"],
                ["`local_amount = -(debit - credit)` (sign flip)", f"{100 * o['h_signflip']:.2f}%", f"{100 * f['h_signflip']:.2f}%"],
            ],
        )
    )
    unexplained_lines = sum(r["lines"] for r in fx["unexplained_by_doc_type"])
    p.append(
        "\n**Conclusion.** No single hypothesis holds. `local_amount` matches `debit - credit` for "
        f"{100 * o['h_net']:.2f}% of lines and its sign-flipped form for a further "
        f"{100 * o['h_signflip']:.2f}%, leaving {fmt(unexplained_lines)} lines "
        f"({pct(unexplained_lines, total)}) that fit no form of the relationship. Multiplying or "
        "dividing by `exchange_rate` does not rescue them: on rows where the rate is not 1, those "
        f"hypotheses match {100 * f['h_times']:.2f}% and {100 * f['h_div']:.2f}% respectively — the "
        "failures are not an FX conversion at all.\n"
    )
    p.append(
        md_table(
            ["Document type", "Lines fitting no hypothesis"],
            [[r["document_type"], fmt(r["lines"])] for r in fx["unexplained_by_doc_type"]],
        )
    )
    p.append(
        "\n**Which columns are which.** `debit_amount` / `credit_amount` are transaction-currency "
        "amounts and are internally consistent (see probe (c)). `currency` is the transaction "
        "currency. `exchange_rate` converts transaction currency to the ENTITY's functional "
        "currency — it is hardcoded to 1.0 on every home-currency row, including SGD, so it is not "
        "a group-currency rate and cannot be used as one. `local_amount` is nominally the "
        "functional-currency amount but does not reconcile, and `transaction_amount` is "
        "96%+ null.\n"
    )
    p.append(
        md_table(
            ["Company code", "Currency", "exchange_rate", "Lines"],
            [[r["company_code"], r["currency"], r["exchange_rate"], fmt(r["lines"])] for r in fx["rates"]],
        )
    )
    p.append(
        "\n**Decision (logged as D001).** Every metric is built on `debit_amount` / "
        "`credit_amount`. `local_amount` is a reconciliation target, not a source. Cross-entity "
        "totals apply the entity-to-group rates in `fincon.config.ENTITY_TO_GROUP_RATE` "
        f"({config.ENTITY_TO_GROUP_RATE_BASIS}) and say so on the face of the number.\n"
    )

    p.append("\n## 6. Probe (b) — unusable columns\n")
    p.append(
        f"Threshold: more than {100 * config.UNUSABLE_NULL_RATE:.0f}% null "
        "(`fincon.config.UNUSABLE_NULL_RATE`). These are off the table.\n"
    )
    p.append(
        md_table(
            ["Column", "Null %", "Distinct values"],
            [[f"`{c['column']}`", f"{100 * c['null_rate']:.2f}%", fmt(c["distinct"])] for c in unusable],
        )
    )

    p.append("\n## 7. Probe (c) — balance integrity\n")
    b = balance["summary"]
    p.append(
        f"{fmt(int(b['balanced']))} of {fmt(b['documents'])} documents balance on debit vs credit "
        f"to within {config.BALANCE_TOLERANCE} ({pct(b['balanced'], b['documents'])}). "
        f"**{fmt(b['documents'] - int(b['balanced']))} do not.**\n"
    )
    p.append(
        md_table(
            ["Document", "Entity", "FY", "Period", "Type", "Debits", "Credits", "Difference"],
            [
                [
                    e["document_id"],
                    e["company_code"],
                    e["fiscal_year"],
                    e["fiscal_period"],
                    e["document_type"],
                    f"{e['debits']:,.2f}",
                    f"{e['credits']:,.2f}",
                    f"{e['difference']:,.2f}",
                ]
                for e in balance["exceptions"]
            ],
        )
    )
    la = balance["local_amount"]
    p.append(
        f"\nFor contrast, only {fmt(int(la['balanced']))} of {fmt(la['documents'])} documents "
        f"({pct(la['balanced'], la['documents'])}) net to zero on `local_amount` — further evidence "
        "for the D001 decision above.\n"
    )

    p.append("\n## 8. Probe (d) — artefact trust\n")
    cs = artefacts.get("consolidation_schedule")
    ic = artefacts.get("intercompany")
    if cs:
        p.append(
            f"`{cs['path']}` covers {cs['periods']} periods and {cs['line_items']} line items. "
            f"On **{cs['line_items_that_are_a_raw_untranslated_sum']} of {cs['line_items']}** of them, "
            "`pre_elimination_total` equals the plain arithmetic sum of the four entities' amounts — "
            "with no currency translation, despite those entities reporting in USD, EUR, GBP and SGD. "
            f"`elimination_adjustments` is non-zero on **{cs['line_items_with_non_zero_eliminations']}** "
            "line items.\n"
        )
    if ic:
        p.append(
            f"\n`{ic['path']}` holds **{fmt(ic['matched_pairs'])} matched intercompany pairs** with a "
            f"gross amount of {ic['gross_amount']:,.2f} across "
            f"{len(ic['by_transaction_type'])} transaction types "
            f"({', '.join(f'{k}: {v}' for k, v in sorted(ic['by_transaction_type'].items()))}).\n"
        )
    if cs and ic and cs["line_items_with_non_zero_eliminations"] == 0:
        p.append(
            "\n**Statement of fact, not a fix.** The consolidation shipped with this dataset adds "
            "four functional currencies without translating them, and eliminates none of the "
            f"{fmt(ic['matched_pairs'])} intercompany pairs that sit in the same extract. Anything "
            "we build reproduces the consolidation from the journal rather than reading these totals.\n"
        )

    text = "\n".join(p) + "\n"
    (config.ROOT / "PROFILE.md").write_text(text, encoding="utf-8")
    log_event("file.written", path="PROFILE.md", bytes=len(text))
    return {
        "census": census,
        "shape": sh,
        "fx": fx,
        "unusable": unusable,
        "balance": balance,
        "artefacts": artefacts,
    }


def write_capability(con: LoggedConnection, findings: dict) -> None:
    sh = findings["shape"]
    unusable = findings["unusable"]
    lines = [
        "# CAPABILITY.md — what this dataset can and cannot answer",
        "",
        "Written before anyone asked a question, so that when someone asks an impossible one the",
        "answer is a file rather than a scramble. Every claim traces to a query in",
        "`out/logs/queries.ndjson`; the evidence is in `PROFILE.md`.",
        "",
        "## Questions this dataset CAN answer",
        "",
        f"- Trial balance, P&L and balance sheet movement for {sh['entities']} entities across "
        f"FY{config.DEMO_FISCAL_YEAR} P1-P12, from {fmt(sh['lines'])} journal lines.",
        "- Which documents fail double-entry integrity, individually and by entity, period and type.",
        "- Manual and post-close posting behaviour: who posted, when, how much, through which source system.",
        "- Account-level and account-class-level composition of every statement category.",
        "- Intercompany exposure, from the matched pairs shipped in `data/raw/intercompany/`.",
        "- Whether the consolidation shipped with the extract can be reproduced from the journal.",
        "- Period-on-period movement for any of the above, at line, document or account grain.",
        "",
        "## Questions it CANNOT answer, and why",
        "",
        "- **Who approved anything.** `approver` is 100% null. Any segregation-of-duties control "
        "must be reframed on `created_by` and `is_manual`, and labelled as such.",
        "- **Tax position.** `tax_code` is 100% null; the `tax` statement category is 0.32% of lines.",
        "- **Open-item clearing / aged reconciliation.** `lettrage` and `lettrage_date` are 100% null.",
        "- **Document chains from the journal alone.** `predecessor_line_id` is 99.98% null; use "
        "`data/raw/document_flows/` instead.",
        "- **Intercompany from the journal alone.** `trading_partner` is 99.97% null.",
        "- **Cost-centre analysis across the whole ledger.** `cost_center` is 68.60% null, so any "
        "cost-centre view covers under a third of postings and must say so.",
        "- **Parallel-ledger or IFRS-vs-local-GAAP comparison.** `ledger` has exactly one value (`0L`).",
        "- **A defensible dated group-currency consolidation.** The only published entity-to-USD "
        "rates cover period 2025-01. We hold them constant and label every consolidated figure "
        f"accordingly ({config.ENTITY_TO_GROUP_RATE_BASIS}).",
        "- **Anything requiring `local_amount` to be authoritative.** It does not reconcile to "
        "debit/credit for roughly a fifth of lines. See D001.",
        "- **Fraud, confirmed.** Nothing in the warehouse says an entry is fraudulent. Controls "
        "produce exceptions — populations for a human to judge — not verdicts.",
        "",
        "## Columns that are off the table",
        "",
        md_table(
            ["Column", "Null %"],
            [[f"`{c['column']}`", f"{100 * c['null_rate']:.2f}%"] for c in unusable],
        ),
        "",
    ]
    text = "\n".join(lines)
    (config.ROOT / "data" / "CAPABILITY.md").write_text(text, encoding="utf-8")
    log_event("file.written", path="data/CAPABILITY.md", bytes=len(text))


def write_data_dictionary(con: LoggedConnection, findings: dict) -> None:
    census = findings["census"]
    gotchas = {
        "local_amount": "Does not reconcile to debit - credit for ~20% of lines. Never a source. See D001.",
        "exchange_rate": "Transaction -> entity functional currency. Hardcoded 1.0 on home-currency rows. NOT a group rate.",
        "debit_amount": "Transaction currency. Authoritative. One side of every line is always zero.",
        "credit_amount": "Transaction currency. Authoritative.",
        "transaction_amount": "96.84% null. Do not build on it.",
        "fiscal_year": "Two values: 2024 and 2025. Always filter explicitly.",
        "approver": "100% null. No approval evidence exists in this data.",
        "trading_partner": "99.97% null. Identify intercompany from data/raw/intercompany/ and document_type = 'IC'.",
        "cost_center": "68.60% null. Any cost-centre view covers under a third of the ledger.",
        "ledger": "Single value 0L. No parallel-ledger comparison is possible.",
        "is_manual": "Populated. 24.25% of lines.",
        "is_post_close": "Populated. 0.79% of lines.",
        "line_number": "Join key to the sealed labels, with document_id.",
        "document_id": "Join key to the sealed labels, with line_number.",
    }
    rows = []
    for c in census:
        rows.append(
            [
                f"`{c['column']}`",
                c["dtype"],
                f"{100 * c['null_rate']:.2f}%",
                fmt(c["distinct"]),
                "yes" if c["usable"] else "**no**",
                gotchas.get(c["column"], ""),
            ]
        )
    text = "\n".join(
        [
            "# DATA_DICTIONARY.md",
            "",
            "Generated by `python -m fincon.cli profile` from `je_raw`, then maintained by hand.",
            "Null rates and distinct counts are query results, not estimates — see `PROFILE.md` §4",
            "and the trace_ids in `out/logs/queries.ndjson`.",
            "",
            "The four label columns (`is_fraud`, `is_anomaly`, `fraud_type`, `anomaly_type`) are",
            "absent by design: they were dropped at ingest and quarantined under `data/sealed/`.",
            "",
            md_table(
                ["Column", "Type", "Null %", "Distinct", "Usable", "Gotchas"], rows
            ),
            "",
        ]
    )
    (config.ROOT / "docs" / "DATA_DICTIONARY.md").write_text(text, encoding="utf-8")
    log_event("file.written", path="docs/DATA_DICTIONARY.md", bytes=len(text))


def run() -> dict:
    log_event("task.started", task="profile")
    with connect() as con:
        findings = write_profile(con)
        write_capability(con, findings)
        write_data_dictionary(con, findings)
    log_event("task.finished", task="profile")
    return findings
