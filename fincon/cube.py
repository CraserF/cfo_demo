"""Export cube.json — the only interface between Python and the browser.

There is no API. The browser reads one static file and computes nothing: every figure it
displays is already here, alongside the trace_id of the query that produced it.

Nothing in this module does arithmetic. Where a number needs deriving, the deriving happens
in SQL and this module carries the result across.
"""

from __future__ import annotations

import json
import subprocess
from typing import Any

from fincon import config
from fincon import findings as findings_mod
from fincon.db import LoggedConnection, Result, connect

CUBE_PATH = config.ROOT / "app" / "src" / "data" / "cube.json"
MAX_BYTES = 2 * 1024 * 1024

# entity_code -> group rate, as a SQL case expression so the multiply happens in DuckDB.
RATE_CASE = "case entity_code " + " ".join(
    f"when '{k}' then {v}" for k, v in config.ENTITY_TO_GROUP_RATE.items()
) + " end"


def _block(res: Result, **extra: Any) -> dict:
    """A renderable block: its rows, and the receipt for them."""
    return {"rows": res.df().to_dict(orient="records"), "trace_id": res.trace_id, **extra}


def consolidation(con: LoggedConnection) -> dict:
    """The hero. What the group reported, what it should have reported, and the gap.

    `shipped` is the extract's own pre_elimination_total — four functional currencies added
    together untranslated. `corrected` applies the published entity->group rates. The
    difference is FX alone; eliminations are a separate line because the shipped
    consolidation's elimination column is zero on all 216 line items (FINDINGS F2).
    """
    return _block(
        con.query(
            f"""
            with per_period as (
                -- pre_elimination_total is stated once per period per category, so it is
                -- collapsed with any_value INSIDE the period grain and only then summed.
                select period, account_category,
                       round(any_value(pre_elimination_total), 2)   as shipped,
                       any_value(elimination_adjustments) as eliminations,
                       round(sum(entity_amount * {RATE_CASE}), 2)   as corrected
                from cons_shipped
                group by period, account_category
            )
            select account_category,
                   round(sum(shipped), 2)                as shipped,
                   round(sum(corrected), 2)              as corrected,
                   round(sum(corrected - shipped), 2)    as variance,
                   sum(abs(eliminations))      as eliminations
            from per_period
            group by account_category
            order by abs(sum(corrected - shipped)) desc
            """
        ),
        currency=config.GROUP_CURRENCY,
        caveats=[
            "As filed is the group's own reported figure. It is the four companies' numbers "
            "added together in their original currencies — dollars, euros, pounds and "
            "Singapore dollars — with no conversion applied.",
            "Translated converts each company's figure into "
            f"{config.GROUP_CURRENCY} first, at the {config.ENTITY_TO_GROUP_RATE_BASIS}. "
            "That is the only rate set this data publishes, and every figure here says so.",
            "Neither column removes trading between the four companies. The group's own "
            "consolidation removed none of it — nil on all 216 lines — even though all 158 "
            "matching intercompany pairs are sitting in the ledger.",
        ],
    )


def bridge(con: LoggedConnection) -> dict:
    """A per-category FX bridge that reconciles exactly.

    as-filed + the sum of each entity's translation effect = translated. The effect for an
    entity is entity_amount * (rate - 1), which is zero for the USD parent — so the chart
    shows, correctly, that none of the error originates in the parent.

    The previous version summed all eighteen categories together, which added balance sheet
    to income statement and produced a total that reconciled to nothing.
    """
    rate_minus_one = "case entity_code " + " ".join(
        f"when '{k}' then {v - 1}" for k, v in config.ENTITY_TO_GROUP_RATE.items()
    ) + " end"
    return _block(
        con.query(
            f"""
            with per_cat as (
                select account_category,
                       round(sum(abs(sum_fx)), 2) as rank_by
                from (
                    select period, account_category,
                           sum(entity_amount * ({rate_minus_one})) as sum_fx
                    from cons_shipped group by 1, 2)
                group by 1
            )
            select c.account_category,
                   c.entity_code,
                   round(sum(c.entity_amount), 2)                        as as_filed,
                   round(sum(c.entity_amount * ({rate_minus_one})), 2)   as fx_effect,
                   round(sum(c.entity_amount * {RATE_CASE}), 2)          as translated
            from cons_shipped c
            join per_cat p on p.account_category = c.account_category
            group by c.account_category, c.entity_code
            order by max(p.rank_by) desc, c.account_category, c.entity_code
            """
        ),
        currency=config.GROUP_CURRENCY,
        caveats=[
            "Each bar is one company: how far its contribution moves once its own currency "
            "is actually converted.",
            f"Converted at the {config.ENTITY_TO_GROUP_RATE_BASIS} — the only rate set this "
            "data publishes.",
            f"Company 1000 already reports in {config.GROUP_CURRENCY}, so converting it "
            "changes nothing. Every other bar is a currency that was never converted.",
        ],
    )


def headline(con: LoggedConnection) -> dict:
    """One row: the numbers the opening sentence is built from."""
    return _block(
        con.query(
            f"""
            with per_period as (
                select period, account_category,
                       round(any_value(pre_elimination_total), 2) as shipped,
                       round(sum(entity_amount * {RATE_CASE}), 2) as corrected
                from cons_shipped group by period, account_category
            )
            select
              (select count(*) from per_period)                            as line_items,
              (select count(distinct entity_code) from cons_shipped)       as entities,
              (select count(distinct account_category) from cons_shipped)  as categories,
              (select sum(abs(elimination_adjustments)) from cons_shipped) as eliminations,
              round(sum(abs(corrected)) - sum(abs(shipped)), 2)             as fx_error
            from per_period
            """
        ),
        currency=config.GROUP_CURRENCY,
    )


def statement(con: LoggedConnection, kind: str, period: int) -> dict:
    """A printable statement: the extract's own line items, entities across the columns.

    Sections, ordering, indents and subtotal flags come from the source (FINDINGS F1) —
    this is presentation metadata, not something we invent.
    """
    return _block(
        con.query(
            """
            select line_code, any_value(label) as label, any_value(section) as section,
                   any_value(sort_order) as sort_order, any_value(indent_level) as indent_level,
                   any_value(is_total) as is_total,
                   sum(case when entity_code = '1000' then amount end) as e1000,
                   sum(case when entity_code = '2000' then amount end) as e2000,
                   sum(case when entity_code = '2100' then amount end) as e2100,
                   sum(case when entity_code = '3000' then amount end) as e3000
            from stmt_line
            where statement_type = ? and fiscal_period = ? and fiscal_year = ?
            group by line_code
            order by any_value(sort_order)
            """,
            [kind, period, config.DEMO_FISCAL_YEAR],
        ),
        caveats=[
            "Each column is in that company's own currency — 1000 in US dollars, 2000 in "
            "euros, 2100 in pounds, 3000 in Singapore dollars. There is deliberately no "
            "total column: adding these four together is precisely the mistake shown above.",
            "The lines, headings and subtotals are exactly as each company reported them. "
            "Nothing here has been re-ordered or re-labelled.",
        ],
    )


def verification() -> list[dict]:
    if not config.VERIFICATION_LOG.exists():
        return []
    return [
        json.loads(line)
        for line in config.VERIFICATION_LOG.read_text().splitlines()
        if line.strip()
    ]


def _strip_keys(findings: list[dict]) -> list[dict]:
    """Line-level keys are for the freeze, not the browser. They would blow the cube budget."""
    return [{k: v for k, v in f.items() if k != "keys"} for f in findings]


def _write_exception_sets(findings: list[dict]) -> list[dict]:
    """Full exception sets land on disk; only the sample travels in the cube.

    Check B4 reads this directory, so "exceptions found" reports what was actually
    produced rather than what the cube happened to inline.
    """
    config.EXCEPTIONS_DIR.mkdir(parents=True, exist_ok=True)
    for f in findings:
        (config.EXCEPTIONS_DIR / f"{f['id']}.json").write_text(
            json.dumps(
                {k: v for k, v in f.items() if k != "sample"} | {"sample": f["sample"]},
                indent=1,
                default=str,
            )
        )
    return findings


def _label_keys(node: Any) -> set[str]:
    """Every label-column name used as a dict key anywhere in the cube."""
    found: set[str] = set()
    if isinstance(node, dict):
        found |= {k for k in node if k in config.LABEL_COLUMNS}
        for v in node.values():
            found |= _label_keys(v)
    elif isinstance(node, list):
        for v in node:
            found |= _label_keys(v)
    return found


def receipts(cube: dict) -> dict:
    """trace_id -> the logged query behind it.

    Resolved out of out/logs/queries.ndjson rather than captured in-process, so "show
    workings" is the same lookup `cli logs by-trace` performs. If the log and the screen
    could ever disagree, the receipt would be worthless.
    """
    wanted = _trace_ids(cube)
    found: dict[str, dict] = {}
    if not config.QUERY_LOG.exists():
        return found
    for line in config.QUERY_LOG.read_text().splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        tid = rec.get("trace_id")
        if tid in wanted:
            found[tid] = {
                "sql": rec.get("sql", ""),
                "duration_ms": rec.get("duration_ms"),
                "row_count": rec.get("row_count"),
                "caller": rec.get("caller"),
            }
    return found


def _trace_ids(node: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(node, dict):
        if isinstance(node.get("trace_id"), str):
            found.add(node["trace_id"])
        for v in node.values():
            found |= _trace_ids(v)
    elif isinstance(node, list):
        for v in node:
            found |= _trace_ids(v)
    return found


def build() -> dict:
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=config.ROOT
    ).stdout.strip()

    with connect(why="export-cube") as con:
        cube = {
            "meta": {
                "commit": commit,
                "fiscal_scope": f"FY{config.DEMO_FISCAL_YEAR} P1-P12",
                "group_currency": config.GROUP_CURRENCY,
                "rate_basis": config.ENTITY_TO_GROUP_RATE_BASIS,
                "decimals_cutoff": config.DECIMALS_CUTOFF,
                "verify_stagger_ms": config.VERIFY_STAGGER_MS,
                "source_rows": con.scalar("select count(*) from je_raw"),
            },
            "headline": headline(con),
            "consolidation": consolidation(con),
            "bridge": bridge(con),
            "balance_sheet": statement(con, "balance_sheet", 12),
            "income_statement": statement(con, "income_statement", 12),
            "findings": _strip_keys(_write_exception_sets(sorted(
                (findings_mod.run(con, spec) for spec in findings_mod.CONTROLS),
                key=lambda f: (f["severity"] != "high", -abs(f["value_at_risk"])),
            ))),
            "verification": verification(),
        }
    cube["receipts"] = receipts(cube)

    # A leak would be a label column appearing as a KEY — an actual column of data. The
    # names also appear as prose inside verification check S1, which exists to state that
    # they are absent; grepping the serialised blob would flag that as a breach.
    leaked = sorted(_label_keys(cube))
    if leaked:
        raise RuntimeError(f"SEAL BROKEN: {leaked} present as data in the cube")

    blob = json.dumps(cube, indent=1, allow_nan=False, default=str)  # dates -> ISO
    if len(blob.encode()) > MAX_BYTES:
        raise RuntimeError(
            f"Cube is {len(blob.encode()):,} bytes, over the {MAX_BYTES:,} budget. "
            "Something is inlining detail that belongs behind a drill."
        )

    CUBE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CUBE_PATH.write_text(blob)
    return {"path": str(CUBE_PATH), "bytes": len(blob.encode()), "blocks": len(cube)}
