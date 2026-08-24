"""The verification console's own checks have to be tested against real artefacts.

This exists because two of them were not. After the first freeze, B4 reported "0 exceptions"
next to 90,136 and B5 reported "not yet frozen" one commit after the freeze: B4 counted a
JSON key nothing writes, and B5 grepped for a word the commit message does not contain. Both
had only ever run against an empty repo, where "nothing here" happens to be the right answer.

A check that has only been seen green has not been tested.

Run: .venv/bin/python -m tests.test_verify
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from fincon import config, verify

VALID = {"pass", "fail", "empty", "info"}


def test_every_check_returns_a_valid_shape() -> None:
    for cid, _group, _label in verify.PLAN:
        status, detail, evidence = verify.CHECKS[cid]()
        assert status in VALID, f"{cid} returned status {status!r}"
        assert detail, f"{cid} returned an empty detail string"
        assert isinstance(evidence, str), f"{cid} returned non-string evidence"
    print(f"  all {len(verify.PLAN)} checks returned a valid status, detail and evidence")


def test_b4_counts_what_controls_actually_write() -> None:
    """B4 must read the exception files a control run produces, not a shape nobody writes."""
    original = config.EXCEPTIONS_DIR
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        # Exactly the shape ControlResult.as_dict() produces.
        (tmp / "C01.json").write_text(json.dumps({
            "id": "C01", "exception_count": 21, "insufficient_data": False,
            "exception_keys": [{"document_id": "D1", "line_number": 1}],
        }))
        (tmp / "C10.json").write_text(json.dumps({
            "id": "C10", "exception_count": 0, "insufficient_data": True, "exception_keys": [],
        }))
        config.EXCEPTIONS_DIR = tmp  # type: ignore[misc]
        try:
            status, detail, _ = verify.check_b4()
        finally:
            config.EXCEPTIONS_DIR = original  # type: ignore[misc]
    assert status == "pass", status
    assert "21" in detail, f"B4 did not count the exceptions it was given: {detail}"
    assert "insufficient" in detail.lower(), f"B4 must surface insufficient-data controls: {detail}"
    print(f"  B4 against real control output: {detail}")


def test_b4_is_empty_when_nothing_has_run() -> None:
    original = config.EXCEPTIONS_DIR
    with tempfile.TemporaryDirectory() as tmpdir:
        config.EXCEPTIONS_DIR = Path(tmpdir)  # type: ignore[misc]
        try:
            status, detail, _ = verify.check_b4()
        finally:
            config.EXCEPTIONS_DIR = original  # type: ignore[misc]
    assert status == "empty", f"an empty exceptions directory must read as empty, got {status}"
    print(f"  B4 with nothing run: {status} — {detail}")


def test_b5_matches_the_commit_message_the_run_sheet_specifies() -> None:
    """The freeze message is fixed: 'Exception set frozen prior to label reveal'."""
    import inspect

    source = inspect.getsource(verify.check_b5)
    assert "frozen prior to label reveal" in source, (
        "B5 must grep for the message the freeze actually writes, not the word 'freeze'"
    )
    status, detail, _ = verify.check_b5()
    assert status in {"pass", "empty"}, status
    print(f"  B5 greps the real message; current state: {status} — {detail}")


if __name__ == "__main__":
    tests = [
        test_every_check_returns_a_valid_shape,
        test_b4_counts_what_controls_actually_write,
        test_b4_is_empty_when_nothing_has_run,
        test_b5_matches_the_commit_message_the_run_sheet_specifies,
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
