"""The scorer, against a SYNTHETIC fixture. Never against the real labels.

The real answer key is opened once, by a human, on the day. A test that reads it would
make the seal a story rather than a fact — and test_seal.py would be lying.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import duckdb

from fincon import config, validate

FAILURES: list[str] = []


def check(name: str, got: object, want: object) -> None:
    ok = got == want
    if not ok:
        FAILURES.append(name)
    print(f"{'ok  ' if ok else 'FAIL'} {name}: got {got!r}, want {want!r}")


def main() -> int:
    tmp = Path(tempfile.mkdtemp())
    labels = tmp / "fake_labels.parquet"

    # 100 lines. Lines 0-9 are fraud. A control flagging exactly those scores 100%.
    con = duckdb.connect()
    con.execute(
        """
        create table l as
        select 'DOC' || i as document_id, 1 as line_number,
               (i < 10) as is_fraud, (i < 20) as is_anomaly
        from range(100) t(i)
        """
    )
    con.execute(f"copy l to '{labels}' (format parquet)")
    con.close()

    frozen = {
        "frozen_at": "2026-08-25T00:00:00+00:00",
        "fiscal_year": 2024,
        "group_currency": "USD",
        "controls": [
            {
                "id": "perfect", "title": "Flags exactly the fraud", "severity": "high",
                "exception_count": 10, "value_at_risk": 1.0, "insufficient_data": False,
                "trace_id": "t1",
                "exceptions": [{"document_id": f"DOC{i}", "line_number": 1} for i in range(10)],
            },
            {
                "id": "useless", "title": "Flags clean lines only", "severity": "low",
                "exception_count": 10, "value_at_risk": 1.0, "insufficient_data": False,
                "trace_id": "t2",
                "exceptions": [{"document_id": f"DOC{i}", "line_number": 1} for i in range(50, 60)],
            },
            {
                "id": "aggregate", "title": "No line-level keys", "severity": "medium",
                "exception_count": 4, "value_at_risk": 1.0, "insufficient_data": False,
                "trace_id": "t3", "exceptions": [],
            },
        ],
    }
    original = validate.FROZEN
    frozen_path = tmp / "exceptions_frozen.json"
    frozen_path.write_text(json.dumps(frozen))
    validate.FROZEN = frozen_path
    card_path = validate.SCORECARD
    validate.SCORECARD = tmp / "scorecard.json"
    try:
        card = validate.score(labels)
    finally:
        validate.FROZEN, validate.SCORECARD = original, card_path

    by_id = {c["id"]: c for c in card["controls"]}
    check("population", card["population"], 100)
    check("base rate", card["base_rate_fraud"], 0.1)
    check("perfect control precision", by_id["perfect"]["precision_fraud"], 1.0)
    check("perfect control lift", by_id["perfect"]["lift_vs_base_rate"], 10.0)
    check("useless control precision", by_id["useless"]["precision_fraud"], 0.0)
    check("aggregate control not scored as zero", by_id["aggregate"]["scoreable"], False)
    check("scorecard names the labels file", Path(card["labels"]).name, "fake_labels.parquet")

    # The seal must still be intact: nothing here touched data/sealed/.
    check("real labels untouched", str(labels).startswith(str(config.SEALED_DIR)), False)

    print(f"\n{'FAILED: ' + ', '.join(FAILURES) if FAILURES else 'all checks passed'}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
