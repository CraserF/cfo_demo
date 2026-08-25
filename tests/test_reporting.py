"""The reporting tables ingest loaded, and the two facts the demo opens on.

Both facts are claims made on stage in front of a CFO. They get a test.
"""

from __future__ import annotations

from fincon import config
from fincon.db import connect

FAILURES: list[str] = []


def check(name: str, got: object, want: object) -> None:
    ok = got == want
    FAILURES.append(name) if not ok else None
    print(f"{'ok  ' if ok else 'FAIL'} {name}: got {got!r}, want {want!r}")


def main() -> int:
    with connect(why="test: reporting tables") as con:
        check("stmt_line rows", con.scalar("select count(*) from stmt_line"), 1392)
        check("cons_shipped rows", con.scalar("select count(*) from cons_shipped"), 864)
        check(
            "statements cover 4 entities x 12 periods",
            con.scalar(
                "select count(*) from (select distinct entity_code, fiscal_period from stmt_line)"
            ),
            48,
        )
        # The demo says "it eliminates nothing". That is a testable claim.
        check(
            "shipped consolidation eliminates nothing",
            con.scalar("select sum(abs(elimination_adjustments)) from cons_shipped"),
            0.0,
        )
        # And "it adds four currencies without translating". If the shipped total ever
        # equals the translated total, the premise of Act 1 has gone away.
        rates = " ".join(
            f"when '{k}' then {v}" for k, v in config.ENTITY_TO_GROUP_RATE.items()
        )
        error = con.scalar(
            f"""
            select round(sum(abs(translated)) - sum(abs(shipped)), 0) from (
                select period, account_category,
                       any_value(pre_elimination_total) as shipped,
                       sum(entity_amount * case entity_code {rates} end) as translated
                from cons_shipped group by 1, 2)
            """
        )
        print(f"ok   FX error reproduces from the warehouse: {error:,.0f} USD")
        if abs(error - 609_304_768) > 1:
            FAILURES.append("FX error does not match FINDINGS.md F2")

    print(f"\n{'FAILED: ' + ', '.join(FAILURES) if FAILURES else 'all checks passed'}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
