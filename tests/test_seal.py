"""The seal has to be able to fail, or it is theatre.

Run: .venv/bin/python -m tests.test_seal

Nothing here touches the real sealed labels. The failure case is built by doctoring a
COPY of the warehouse in a temp directory.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

import duckdb

from fincon import config, verify
from fincon.db import SealViolation, connect


def test_s1_passes_on_the_real_warehouse() -> None:
    status, detail, _ = verify.check_s1()
    assert status == "pass", f"S1 should pass on a sealed warehouse, got {status}: {detail}"
    print(f"  S1 on the real warehouse: {status} — {detail}")


def test_s1_fails_when_a_label_column_reappears() -> None:
    original = config.WAREHOUSE
    with tempfile.TemporaryDirectory() as tmp:
        doctored = Path(tmp) / "warehouse.duckdb"
        shutil.copy(original, doctored)
        con = duckdb.connect(str(doctored))
        con.execute("alter table je_raw add column is_fraud boolean default false")
        con.close()
        config.WAREHOUSE = doctored  # type: ignore[misc]
        try:
            status, detail, _ = verify.check_s1()
        finally:
            config.WAREHOUSE = original  # type: ignore[misc]
    assert status == "fail", f"S1 must go red when a label column reappears, got {status}"
    assert "is_fraud" in detail
    print(f"  S1 with is_fraud reintroduced: {status} — {detail}")


def test_db_refuses_to_query_the_sealed_file_and_s3_reports_it() -> None:
    """Both halves in one test, against a throwaway run log.

    The violation must be recorded somewhere for S3 to read it back, and that somewhere
    must not be the real out/logs/run.ndjson — otherwise running the tests would leave a
    permanent red mark on the console the audience sees.
    """
    original_log = config.RUN_LOG
    raised = False
    with tempfile.TemporaryDirectory() as tmp:
        config.RUN_LOG = Path(tmp) / "run.ndjson"  # type: ignore[misc]
        try:
            with connect() as con:
                try:
                    con.query("select count(*) from read_parquet('data/sealed/labels.parquet')")
                except SealViolation as exc:
                    raised = True
                    print(f"  SealViolation raised as expected: {str(exc)[:70]}...")
            status, detail, _ = verify.check_s3()
        finally:
            config.RUN_LOG = original_log  # type: ignore[misc]

    assert raised, "Querying the sealed labels should have raised SealViolation"
    assert status == "fail", "S3 should report the violation it just recorded"
    print(f"  S3 against the throwaway log: {status} — {detail}")


def test_s3_is_clean_on_the_real_run_log() -> None:
    status, detail, _ = verify.check_s3()
    assert status == "pass", f"S3 should be clean on the real run log, got {status}: {detail}"
    print(f"  S3 on the real run log: {status} — {detail}")


if __name__ == "__main__":
    tests = [
        test_s1_passes_on_the_real_warehouse,
        test_s1_fails_when_a_label_column_reappears,
        test_db_refuses_to_query_the_sealed_file_and_s3_reports_it,
        test_s3_is_clean_on_the_real_run_log,
    ]
    failed = 0
    for t in tests:
        print(f"{t.__name__}:")
        try:
            t()
        except AssertionError as exc:
            failed += 1
            print(f"  FAILED: {exc}")
    print()
    print(f"{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
