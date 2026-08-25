"""The seven controls. One SQL statement each, over the journal.

Every ORDER BY carries a deterministic tiebreaker. Without one, ties — and round-number
postings produce thousands of them — come back in whatever order DuckDB feels like, so the
sample shown on screen changes between runs. A figure you rehearsed against has to still be
there on the day.

Every threshold comes from fincon.config, where the distribution that set it is recorded.
Nothing here has ever seen a label: detection is accounting logic and statistical
properties only, which is what makes the sealed-envelope comparison meaningful.

Each control carries a `rule`: the reason it picked what it picked, in words a CFO can
challenge, shown on screen next to the finding. "Who set that threshold" is the first
question in the room and it should not need a config file to answer.

Each control also carries a `measure`: one line saying what its own number counts. They are
not the same quantity — an out-of-balance amount and the value of entries under review are
different things, and stacking them in one column invites a reader to rank them against each
other. None of them is a loss estimate, and none may be described as one on screen.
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
        "rule": "Every line posted to a suspense account and still sitting there at year end. There is no threshold — money in suspense at year end is a finding on its own.",
        "measure": "Unexplained balance sitting in suspense",
        "keys_sql": FJ + """
            select document_id, line_number from fj
            where category = 'suspense' order by document_id, line_number
        """,
        "title": "Money parked in suspense at year end",
        "severity": SEVERITY_HIGH,
        "explanation": (
            "A suspense account is a holding pen for postings nobody has classified yet. "
            "Anything still sitting there at year end is a number that has not been "
            "explained, and it is in your balance sheet."
        ),
        "sql": FJ + """
            select entity_code, gl_account, min(account_description) as account,
                   count(*) as lines,
                   round(sum(signed_amount_group), 2) as amount_group
            from fj where category = 'suspense'
            group by entity_code, gl_account
            order by abs(sum(signed_amount_group)) desc, entity_code, gl_account
        """,
    },
    {
        "id": "duplicates",
        "rule": f"Same company, same account, same day, same amount — but two different document numbers, and worth at least {config.CONTROL_DUPLICATE_FLOOR:,.0f} {config.GROUP_CURRENCY}.",
        "observed_max_sql": FJ + """
            select max(n) as v from (
                select count(distinct document_id) as n from fj
                group by entity_code, gl_account, posting_date, abs(signed_amount_group))
        """,
        "observed_max_label": "most documents sharing one amount, account and day",
        "measure": "Excess paid if every duplicate is real",
        "keys_sql": FJ + f"""
            select document_id, line_number from fj
            where abs(signed_amount_group) >= {config.CONTROL_DUPLICATE_FLOOR}
              and (entity_code, gl_account, posting_date, abs(signed_amount_group)) in (
                select entity_code, gl_account, posting_date, abs(signed_amount_group)
                from fj
                where abs(signed_amount_group) >= {config.CONTROL_DUPLICATE_FLOOR}
                group by 1, 2, 3, 4
                having count(distinct document_id) > 1)
            order by document_id, line_number
        """,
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
                   string_agg(distinct document_id, ', ' order by document_id) as document_ids,
                   round(any_value(abs(signed_amount_group)), 2) as unit_amount,
                   round(any_value(abs(signed_amount_group))
                     * (count(distinct document_id) - 1), 2) as amount_group
            from fj
            where abs(signed_amount_group) >= {config.CONTROL_DUPLICATE_FLOOR}
            group by entity_code, gl_account, posting_date, abs(signed_amount_group)
            having count(distinct document_id) > 1
            order by any_value(abs(signed_amount_group))
                     * (count(distinct document_id) - 1) desc,
                     entity_code, gl_account, posting_date
        """,
    },
    {
        "id": "unbalanced",
        "rule": "Any document where the debits and the credits do not agree, to the nearest cent.",
        "measure": "Amount by which the entries fail to balance",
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
                   round(sum(debit_amount), 2) as debits, round(sum(credit_amount), 2) as credits,
                   round(sum(signed_amount_group), 2) as amount_group
            from fj
            group by entity_code, document_id
            having abs(sum(debit_amount) - sum(credit_amount)) >= {config.BALANCE_TOLERANCE}
            order by abs(sum(debit_amount) - sum(credit_amount)) desc, document_id
        """,
    },
    {
        "id": "material_manual",
        "rule": f"Entries typed in by hand worth {config.CONTROL_MANUAL_MATERIALITY:,.0f} {config.GROUP_CURRENCY} or more. Below that there are thousands of them, and a list nobody can read is not a control.",
        "observed_max_sql": FJ + """
            select round(max(abs(signed_amount_group)), 2) as v from fj where is_manual
        """,
        "observed_max_label": "largest manual entry",
        "measure": "Value of the manual entries flagged",
        "title": "Large entries typed in by hand",
        "severity": SEVERITY_HIGH,
        "explanation": (
            "Manual postings skip the checks an automated interface enforces. Size is what "
            "makes one worth a second look."
        ),
        "sql": FJ + f"""
            select entity_code, document_id, line_number, gl_account,
                   min(account_description) as account,
                   posting_date, created_by,
                   round(sum(signed_amount_group), 2) as amount_group
            from fj
            where is_manual
            group by entity_code, document_id, line_number, gl_account, posting_date, created_by
            having abs(sum(signed_amount_group)) >= {config.CONTROL_MANUAL_MATERIALITY}
            order by abs(sum(signed_amount_group)) desc, document_id, line_number
        """,
    },
    {
        "id": "post_close",
        "rule": "Every entry the accounting system itself marked as posted after the period had been closed.",
        "measure": "Value posted after the period closed",
        "keys_sql": FJ + """
            select document_id, line_number from fj
            where is_post_close order by document_id, line_number
        """,
        "title": "Entries booked after the period was closed",
        "severity": SEVERITY_MEDIUM,
        "explanation": (
            "Postings made into a period after it had been shut. Some are legitimate; a "
            "concentration of them is where a late adjustment hides from review."
        ),
        "sql": FJ + """
            select entity_code, document_type,
                   count(distinct document_id) as documents, count(*) as lines,
                   round(sum(abs(signed_amount_group)), 2) as amount_group
            from fj where is_post_close
            group by entity_code, document_type
            order by sum(abs(signed_amount_group)) desc, entity_code, document_type
        """,
    },
    {
        "id": "period_end",
        "rule": f"Companies where more than {config.CONTROL_TAIL_SHARE:.0%} of the month's hand-typed value lands in the last {config.CONTROL_TAIL_DAYS} days. In a normal month those days would carry about a tenth.",
        "observed_max_sql": FJ + f"""
            select round(max(sh), 4) as v from (
              select entity_code,
                     sum(case when day(posting_date)
                                >= day(last_day(posting_date)) - {config.CONTROL_TAIL_DAYS - 1}
                              then abs(signed_amount_group) else 0 end)
                       / nullif(sum(abs(signed_amount_group)), 0) as sh
              from fj where is_manual group by 1)
        """,
        "observed_max_label": "highest entity tail share",
        "measure": "Manual value landing in the final days",
        "keys_sql": FJ + f"""
            select document_id, line_number from fj
            where is_manual
              and day(posting_date) >= day(last_day(posting_date)) - {config.CONTROL_TAIL_DAYS - 1}
              and entity_code in (
                select entity_code from (
                  select entity_code,
                         sum(case when day(posting_date)
                                    >= day(last_day(posting_date)) - {config.CONTROL_TAIL_DAYS - 1}
                                  then abs(signed_amount_group) else 0 end)
                           / nullif(sum(abs(signed_amount_group)), 0) as sh
                  from fj where is_manual group by 1)
                where sh >= {config.CONTROL_TAIL_SHARE})
            order by document_id, line_number
        """,
        "title": "Value concentrated in the last days of the period",
        "severity": SEVERITY_MEDIUM,
        "explanation": (
            "A close that happens in the final seventy-two hours is a close nobody had time "
            "to review. This shows which entities push their manual value to the wire."
        ),
        "sql": FJ + f"""
            select entity_code,
                   round(sum(case when day(posting_date)
                              >= day(last_day(posting_date)) - {config.CONTROL_TAIL_DAYS - 1}
                            then abs(signed_amount_group) else 0 end)
                     / nullif(sum(abs(signed_amount_group)), 0), 6) as tail_share,
                   round(sum(case when day(posting_date)
                              >= day(last_day(posting_date)) - {config.CONTROL_TAIL_DAYS - 1}
                            then abs(signed_amount_group) else 0 end), 2) as amount_group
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
        "id": "account_names",
        "rule": f"Accounts carrying more than {config.CONTROL_ACCOUNT_NAMES_MAX} different descriptions. Three accounts here use two names, which is ordinary. Four use over a hundred.",
        "observed_max_sql": FJ + """
            select max(n) as v from (
                select count(distinct account_description) as n from fj group by gl_account)
        """,
        "observed_max_label": "most descriptions on one account",
        "measure": "Value posted to accounts nobody can define",
        "title": "Accounts used as dumping grounds",
        "severity": SEVERITY_MEDIUM,
        "explanation": (
            "A general ledger account should mean one thing. These carry hundreds of "
            "different descriptions on the same account number, which means nobody can say "
            "what is actually in them — and they are in your balance sheet."
        ),
        "keys_sql": FJ + f"""
            select document_id, line_number from fj
            where gl_account in (
                select gl_account from fj group by 1
                having count(distinct account_description) > {config.CONTROL_ACCOUNT_NAMES_MAX})
            order by document_id, line_number
        """,
        "sql": FJ + f"""
            select entity_code, gl_account,
                   count(distinct account_description) as distinct_names,
                   count(*) as lines,
                   min(account_description) as example_name,
                   round(sum(abs(signed_amount_group)), 2) as amount_group
            from fj
            where gl_account in (
                select gl_account from fj group by 1
                having count(distinct account_description) > {config.CONTROL_ACCOUNT_NAMES_MAX})
            group by entity_code, gl_account
            order by count(distinct account_description) desc,
                     sum(abs(signed_amount_group)) desc,
                     entity_code, gl_account
        """,
    },
    {
        "id": "round_numbers",
        "rule": f"Amounts that are an exact multiple of {config.CONTROL_ROUND_MULTIPLE:,.0f}. Genuine transactions rarely land on a round number.",
        "measure": "Value of the round-number entries",
        "title": "Suspiciously round amounts",
        "severity": SEVERITY_MEDIUM,
        "explanation": (
            "Real transactions rarely land on an exact multiple of a hundred thousand. "
            "Estimates, accruals and fabrications do."
        ),
        "sql": FJ + f"""
            select entity_code, document_id, line_number, gl_account,
                   min(account_description) as account, posting_date, is_manual,
                   round(sum(signed_amount_group), 2) as amount_group
            from fj
            where abs(signed_amount) > 0
              and abs(signed_amount) % {config.CONTROL_ROUND_MULTIPLE} = 0
            group by entity_code, document_id, line_number, gl_account, posting_date, is_manual
            order by abs(sum(signed_amount_group)) desc, document_id, line_number
        """,
    },
]


def run(con: LoggedConnection, spec: dict) -> dict:
    """Execute one control and return a renderable finding, with its receipt.

    A control that legitimately finds nothing still reports — it never renders as a zero.

    `sample` is the 50 rows that travel to the browser. `keys` is EVERY line-level key, for
    the freeze: scoring against a 50-row sample would measure the sample, not the control.
    Controls that aggregate to entity or account level have no keys, and say so.
    """
    res = con.query(spec["sql"])
    df = res.df()
    rows = df.to_dict(orient="records")
    total = con.query(
        f"select round(sum(abs(amount_group)), 2) as v, count(*) as n from ({spec['sql']})"
    )
    value_at_risk, count = (total.rows[0][0] or 0.0), total.rows[0][1]

    # The population actually tested. A control that returns nothing against a real
    # population found nothing; a control with no population could not run. Those are
    # different states and the UI renders them differently.
    population = con.scalar(FJ + "select count(*) from fj")

    observed_max, observed_label = None, None
    if count == 0 and spec.get("observed_max_sql"):
        observed_max = con.query(spec["observed_max_sql"]).rows[0][0]
        observed_label = spec.get("observed_max_label")
    if spec.get("keys_sql"):
        # The display grain is an aggregate, so the keys come from a second query naming
        # the underlying lines. Without it this control could never be scored.
        keyed = con.query(spec["keys_sql"]).df().to_dict(orient="records")
    else:
        keyed = [
            {k: r[k] for k in ("document_id", "line_number") if k in r}
            for r in rows
            if "document_id" in r
        ]
    return {
        "keys": keyed,
        "id": spec["id"],
        "title": spec["title"],
        "severity": spec["severity"],
        "explanation": spec["explanation"],
        "exception_count": count,
        "value_at_risk": value_at_risk,
        "currency": config.GROUP_CURRENCY,
        "measure": spec["measure"],
        "rule": spec["rule"],
        "columns": list(df.columns),
        "sample": rows[: config.CONTROL_SAMPLE_ROWS],
        "trace_id": res.trace_id,
        "population": population,
        "observed_max": observed_max,
        "observed_max_label": observed_label,
        # Could not run at all — nothing to test. NOT the same as running and finding
        # nothing, which is a result and reports its observed maximum instead.
        "insufficient_data": population == 0,
    }
