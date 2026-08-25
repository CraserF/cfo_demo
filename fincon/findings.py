"""The seven controls. One SQL statement each, over the journal.

Every threshold comes from fincon.config, where the distribution that set it is recorded.
Nothing here has ever seen a label: detection is accounting logic and statistical
properties only, which is what makes the sealed-envelope comparison meaningful.

`value_at_risk` is the money the flagged population touches. It is NOT a loss estimate and
must never be described as one on screen.
"""

from __future__ import annotations

from fincon import config
from fincon.db import LoggedConnection

# One row per JE line for FY2024, with a group-currency amount. Every control starts here,
# so the scope is stated once rather than in seven places.
RATE_CASE = "case company_code::varchar " + " ".join(
    f"when '{k}' then {v}" for k, v in config.ENTITY_TO_GROUP_RATE.items()
) + " end"

FJ = f"""
with fj as (
    select company_code::varchar as entity_code,
           document_id, line_number, gl_account, account_description,
           financial_statement_category as category,
           posting_date, document_date, document_type, reference, created_by,
           is_manual, is_post_close,
           debit_amount, credit_amount,
           debit_amount - credit_amount as signed_amount,
           (debit_amount - credit_amount) * {RATE_CASE} as signed_amount_group
    from je_raw
    where fiscal_year = {config.DEMO_FISCAL_YEAR}
)
"""

SEVERITY_HIGH, SEVERITY_MEDIUM = "high", "medium"

# id, title, severity, one sentence a non-accountant understands, and the SQL.
# The SQL must return: entity_code, plus whatever columns make the finding concrete,
# plus `amount_group` so value at risk can be summed in SQL.
CONTROLS: list[dict] = [
    {
        "id": "suspense",
        "title": "Money parked in suspense at year end",
        "severity": SEVERITY_HIGH,
        "explanation": (
            "A suspense account is a holding pen for postings nobody has classified yet. "
            "Anything still sitting there at year end is a number that has not been "
            "explained, and it is in your balance sheet."
        ),
        "sql": FJ + """
            select entity_code, gl_account, any_value(account_description) as account,
                   count(*) as lines,
                   sum(signed_amount_group) as amount_group
            from fj where category = 'suspense'
            group by entity_code, gl_account
            order by abs(sum(signed_amount_group)) desc
        """,
    },
    {
        "id": "duplicates",
        "title": "The same amount posted twice",
        "severity": SEVERITY_HIGH,
        "explanation": (
            "The same entity posting the same amount to the same account on the same day "
            "under two different document numbers. Duplicate payments are the most common "
            "way money leaves a company twice."
        ),
        "sql": FJ + f"""
            select entity_code, gl_account, posting_date,
                   count(distinct document_id) as documents,
                   string_agg(distinct document_id, ', ') as document_ids,
                   any_value(abs(signed_amount_group)) as unit_amount,
                   any_value(abs(signed_amount_group))
                     * (count(distinct document_id) - 1) as amount_group
            from fj
            where abs(signed_amount_group) >= {config.CONTROL_DUPLICATE_FLOOR}
            group by entity_code, gl_account, posting_date, abs(signed_amount_group)
            having count(distinct document_id) > 1
            order by any_value(abs(signed_amount_group))
                     * (count(distinct document_id) - 1) desc
        """,
    },
    {
        "id": "unbalanced",
        "title": "Journal entries that do not balance",
        "severity": SEVERITY_HIGH,
        "explanation": (
            "Debits should equal credits on every document. A double-entry system is "
            "supposed to make this impossible, so each one is a broken interface or a "
            "manual override."
        ),
        "sql": FJ + f"""
            select entity_code, document_id,
                   count(*) as lines,
                   sum(debit_amount) as debits, sum(credit_amount) as credits,
                   sum(signed_amount_group) as amount_group
            from fj
            group by entity_code, document_id
            having abs(sum(debit_amount) - sum(credit_amount)) >= {config.BALANCE_TOLERANCE}
            order by abs(sum(debit_amount) - sum(credit_amount)) desc
        """,
    },
    {
        "id": "material_manual",
        "title": "Large entries typed in by hand",
        "severity": SEVERITY_HIGH,
        "explanation": (
            "Manual postings skip the checks an automated interface enforces. Size is what "
            "makes one worth a second look."
        ),
        "sql": FJ + f"""
            select entity_code, document_id, line_number, gl_account,
                   any_value(account_description) as account,
                   posting_date, created_by,
                   sum(signed_amount_group) as amount_group
            from fj
            where is_manual
            group by entity_code, document_id, line_number, gl_account, posting_date, created_by
            having abs(sum(signed_amount_group)) >= {config.CONTROL_MANUAL_MATERIALITY}
            order by abs(sum(signed_amount_group)) desc
        """,
    },
    {
        "id": "post_close",
        "title": "Entries booked after the period was closed",
        "severity": SEVERITY_MEDIUM,
        "explanation": (
            "Postings made into a period after it had been shut. Some are legitimate; a "
            "concentration of them is where a late adjustment hides from review."
        ),
        "sql": FJ + """
            select entity_code, document_type,
                   count(distinct document_id) as documents, count(*) as lines,
                   sum(abs(signed_amount_group)) as amount_group
            from fj where is_post_close
            group by entity_code, document_type
            order by sum(abs(signed_amount_group)) desc
        """,
    },
    {
        "id": "period_end",
        "title": "Value concentrated in the last days of the period",
        "severity": SEVERITY_MEDIUM,
        "explanation": (
            "A close that happens in the final seventy-two hours is a close nobody had time "
            "to review. This shows which entities push their manual value to the wire."
        ),
        "sql": FJ + f"""
            select entity_code,
                   sum(case when day(posting_date)
                              >= day(last_day(posting_date)) - {config.CONTROL_TAIL_DAYS - 1}
                            then abs(signed_amount_group) else 0 end)
                     / nullif(sum(abs(signed_amount_group)), 0) as tail_share,
                   sum(case when day(posting_date)
                              >= day(last_day(posting_date)) - {config.CONTROL_TAIL_DAYS - 1}
                            then abs(signed_amount_group) else 0 end) as amount_group
            from fj where is_manual
            group by entity_code
            having sum(case when day(posting_date)
                              >= day(last_day(posting_date)) - {config.CONTROL_TAIL_DAYS - 1}
                            then abs(signed_amount_group) else 0 end)
                   / nullif(sum(abs(signed_amount_group)), 0) >= {config.CONTROL_TAIL_SHARE}
            order by 2 desc
        """,
    },
    {
        "id": "round_numbers",
        "title": "Suspiciously round amounts",
        "severity": SEVERITY_MEDIUM,
        "explanation": (
            "Real transactions rarely land on an exact multiple of a hundred thousand. "
            "Estimates, accruals and fabrications do."
        ),
        "sql": FJ + f"""
            select entity_code, document_id, line_number, gl_account,
                   any_value(account_description) as account, posting_date, is_manual,
                   sum(signed_amount_group) as amount_group
            from fj
            where abs(signed_amount) > 0
              and abs(signed_amount) % {config.CONTROL_ROUND_MULTIPLE} = 0
            group by entity_code, document_id, line_number, gl_account, posting_date, is_manual
            order by abs(sum(signed_amount_group)) desc
        """,
    },
]


def run(con: LoggedConnection, spec: dict) -> dict:
    """Execute one control and return a renderable finding, with its receipt.

    A control that legitimately finds nothing still reports — it never renders as a zero.
    """
    res = con.query(spec["sql"])
    df = res.df()
    rows = df.to_dict(orient="records")
    total = con.query(
        f"select sum(abs(amount_group)) as v, count(*) as n from ({spec['sql']})"
    )
    value_at_risk, count = (total.rows[0][0] or 0.0), total.rows[0][1]
    return {
        "id": spec["id"],
        "title": spec["title"],
        "severity": spec["severity"],
        "explanation": spec["explanation"],
        "exception_count": count,
        "value_at_risk": value_at_risk,
        "currency": config.GROUP_CURRENCY,
        "columns": list(df.columns),
        "sample": rows[: config.CONTROL_SAMPLE_ROWS],
        "trace_id": res.trace_id,
        "insufficient_data": count == 0,
    }
