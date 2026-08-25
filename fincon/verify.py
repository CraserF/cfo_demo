"""The verification console's backend.

Runs a fixed sequence of checks and writes ONE JSON line per check to
out/verification.ndjson as each completes, so the UI can reveal them as they land:

    { id, group, label, status, detail, evidence, ms }

status is one of pass | fail | empty | info.

  pass   the check ran and the answer is the one we want
  fail   the check ran and the answer is not. This screen must be able to go red.
  empty  nothing exists yet, and that is the honest answer — never rendered as a zero
  info   a factual reading with no pass/fail semantics

`evidence` carries the SQL, file path, hash or command that established the result, so
every line on the screen can be expanded into its own proof.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import time
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from fincon import config
from fincon.db import connect
from fincon.logging import log_event, read_ndjson

GROUP_DATA = "What the ledger actually contains"
GROUP_SEAL = "The seal"
GROUP_BUILT = "What this tool has produced"


@dataclass
class Check:
    id: str
    group: str
    label: str
    status: str
    detail: str
    evidence: str
    ms: float

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


# The full list, in order, with no results. The UI renders this greyed out before the
# run so the room can read what is about to be checked.
PLAN: list[tuple[str, str, str]] = [
    ("D1", GROUP_DATA, "The ledger loaded — how many lines, documents, companies and periods"),
    ("D2", GROUP_DATA, "Do the books balance — documents where debits equal credits"),
    ("D3", GROUP_DATA, "Which amount column can be trusted, and how often it agrees"),
    ("D4", GROUP_DATA, "Which fields are actually filled in, and which are empty"),
    ("S1", GROUP_SEAL, "The answer key is not in the ledger — expect NONE FOUND"),
    ("S2", GROUP_SEAL, "The answer key is sealed, and this is its fingerprint"),
    ("S3", GROUP_SEAL, "Has anything opened the sealed answer key? Every attempt is logged"),
    ("B1", GROUP_BUILT, "Figures calculated for this page"),
    ("B2", GROUP_BUILT, "Checks written to run across the ledger"),
    ("B3", GROUP_BUILT, "Sections built on this page"),
    ("B4", GROUP_BUILT, "Findings produced and written down"),
    ("B5", GROUP_BUILT, "Findings locked and timestamped, before the answer key opens"),
]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _rel(path: Path) -> str:
    """Repo-relative path when it is inside the repo, absolute otherwise.

    Evidence strings are read aloud from a projector, so short is better — but a path
    outside the repo (a test fixture, a mounted volume) must not raise.
    """
    try:
        return str(path.relative_to(config.ROOT))
    except ValueError:
        return str(path)


def _git(*args: str) -> str | None:
    try:
        out = subprocess.run(
            ["git", *args], cwd=config.ROOT, capture_output=True, text=True, timeout=10
        )
        return out.stdout.strip() if out.returncode == 0 else None
    except Exception:
        return None


# ---------------------------------------------------------------------------
# individual checks
# ---------------------------------------------------------------------------


def check_d1() -> tuple[str, str, str]:
    if not config.WAREHOUSE.exists():
        return ("fail", f"No warehouse at {config.WAREHOUSE.name}. Run `cli ingest`.", str(config.WAREHOUSE))
    with connect() as con:
        r = con.query(
            """
            select count(*) lines, count(distinct document_id) docs,
                   count(distinct company_code) entities,
                   count(distinct fiscal_year || '-' || lpad(fiscal_period::varchar, 2, '0')) periods
            from je_raw
            """
        )
        lines, docs, entities, periods = r.rows[0]
    detail = (
        f"{lines:,} lines, {docs:,} documents, {entities} entities, {periods} fiscal periods"
    )
    return ("pass", detail, r.sql)


def check_d2() -> tuple[str, str, str]:
    with connect() as con:
        r = con.query(
            f"""
            select count(*) documents,
                   sum((abs(d - c) < {config.BALANCE_TOLERANCE})::int) balanced
            from (select document_id, sum(debit_amount) d, sum(credit_amount) c
                  from je_raw group by 1)
            """
        )
    documents, balanced = r.rows[0]
    failed = documents - int(balanced)
    rate = failed / documents if documents else 0
    status = "pass" if rate < config.RAG_INTEGRITY_AMBER else "fail"
    detail = (
        f"{int(balanced):,} of {documents:,} documents balance "
        f"({100 * balanced / documents:.3f}%). {failed:,} do not."
    )
    return (status, detail, r.sql)


def check_d3() -> tuple[str, str, str]:
    with connect() as con:
        r = con.query(
            f"""
            select
              avg((abs(local_amount - (debit_amount - credit_amount)) < {config.BALANCE_TOLERANCE})::int) h_net,
              avg((abs(local_amount + (debit_amount - credit_amount)) < {config.BALANCE_TOLERANCE})::int) h_flip,
              avg((abs(local_amount - (debit_amount - credit_amount) * exchange_rate) < {config.BALANCE_TOLERANCE})::int) h_times
            from je_raw
            """
        )
    h_net, h_flip, h_times = (float(x) for x in r.rows[0])
    unexplained = 1 - h_net - h_flip
    status = "pass" if h_net > 0.99 else "info"
    detail = (
        f"local_amount = debit - credit on {100 * h_net:.2f}% of lines, its sign-flipped form on "
        f"{100 * h_flip:.2f}%, x exchange_rate on {100 * h_times:.2f}%. "
        f"{100 * unexplained:.2f}% fit no form — metrics are built on debit/credit (D001)."
    )
    return (status, detail, r.sql)


def check_d4() -> tuple[str, str, str]:
    with connect() as con:
        cols = con.columns_of("je_raw")
        total = con.scalar("select count(*) from je_raw")
        union = " union all ".join(
            f'select \'{c}\' col, count("{c}") nn from je_raw' for c in cols
        )
        r = con.query(f"select col, nn from ({union})")
    unusable = [c for c, nn in r.rows if (total - nn) / total > config.UNUSABLE_NULL_RATE]
    usable = len(cols) - len(unusable)
    detail = (
        f"{usable} of {len(cols)} columns usable. "
        f"{len(unusable)} above {100 * config.UNUSABLE_NULL_RATE:.0f}% null: "
        + ", ".join(sorted(unusable))
    )
    return ("info", detail, r.sql)


def check_s1() -> tuple[str, str, str]:
    if not config.WAREHOUSE.exists():
        return ("fail", "No warehouse to inspect.", str(config.WAREHOUSE))
    with connect() as con:
        r = con.query("describe je_raw")
    cols = [row[0] for row in r.rows]
    found = [c for c in cols if c in config.LABEL_COLUMNS]
    if found:
        return (
            "fail",
            f"SEAL BROKEN — label columns present in je_raw: {', '.join(found)}",
            "DESCRIBE je_raw -> " + ", ".join(cols),
        )
    return (
        "pass",
        f"NONE FOUND. je_raw holds {len(cols)} columns, none of them "
        + ", ".join(config.LABEL_COLUMNS),
        "DESCRIBE je_raw -> " + ", ".join(cols),
    )


def check_s2() -> tuple[str, str, str]:
    if not config.SEALED_LABELS.exists():
        return ("empty", "No sealed file yet — nothing has been quarantined.", str(config.SEALED_LABELS))
    import duckdb

    rows = duckdb.connect().execute(
        f"select count(*) from read_parquet('{config.SEALED_LABELS}')"
    ).fetchone()[0]
    digest = _sha256(config.SEALED_LABELS)
    quarantined = (
        sorted(p.name for p in config.SEALED_LABELS_RAW.iterdir())
        if config.SEALED_LABELS_RAW.exists()
        else []
    )
    detail = f"{rows:,} label rows sealed. SHA-256 {digest[:16]}..."
    if quarantined:
        detail += f" Plus {len(quarantined)} quarantined label files from the extract."
    evidence = f"{config.SEALED_LABELS} sha256={digest}"
    if quarantined:
        evidence += " | " + str(config.SEALED_LABELS_RAW) + " -> " + ", ".join(quarantined)
    return ("pass", detail, evidence)


def check_s3() -> tuple[str, str, str]:
    events = read_ndjson(config.RUN_LOG)
    touches = [
        e
        for e in events
        if e.get("event") in ("seal.access", "seal.violation")
        and not str(e.get("module", e.get("caller", ""))).startswith(
            (config.SEAL_EXEMPT_MODULE, config.SEAL_WRITER_MODULE)
        )
    ]
    if touches:
        who = ", ".join(sorted({str(e.get("module", e.get("caller"))) for e in touches}))
        return ("fail", f"Sealed data was reached for by: {who}", json.dumps(touches[:3]))
    return (
        "pass",
        f"Never opened. {len(events):,} run-log events, none of them a read of data/sealed/ "
        f"by anything but {config.SEAL_EXEMPT_MODULE}.",
        f"grep seal.access {_rel(config.RUN_LOG)}",
    )


def check_b1() -> tuple[str, str, str]:
    """Figures on the page. Read from the cube, which is what the browser actually renders."""
    cube_path = config.ROOT / "app" / "src" / "data" / "cube.json"
    if not cube_path.exists():
        return ("empty", "No cube exported yet.", "make cube")
    cube = json.loads(cube_path.read_text())
    blocks = [k for k, v in cube.items() if isinstance(v, dict) and "rows" in v]
    if not blocks:
        return ("empty", "Cube has no figure blocks yet.", "make cube")
    return ("pass", f"{len(blocks)} figure blocks: " + ", ".join(sorted(blocks)), "make cube")


def check_b2() -> tuple[str, str, str]:
    from fincon.findings import CONTROLS

    if not CONTROLS:
        return ("empty", "No controls defined yet.", "fincon.findings.CONTROLS")
    ids = ", ".join(c["id"] for c in CONTROLS)
    return ("pass", f"{len(CONTROLS)} controls defined: {ids}", "fincon.findings.CONTROLS")


def check_b3() -> tuple[str, str, str]:
    comp_dir = config.ROOT / "app" / "src" / "components"
    if not comp_dir.exists():
        return ("empty", "No components directory yet.", str(comp_dir))
    panels = sorted(p.stem for p in comp_dir.glob("*.tsx"))
    if not panels:
        return ("empty", "No dashboard panels written yet.", f"ls {_rel(comp_dir)}")
    return ("pass", f"{len(panels)} panels: " + ", ".join(panels), f"ls {_rel(comp_dir)}")


def check_b4() -> tuple[str, str, str]:
    files = sorted(config.EXCEPTIONS_DIR.glob("*.json")) if config.EXCEPTIONS_DIR.exists() else []
    if not files:
        return ("empty", "No exceptions found — nothing has been run.", f"ls {_rel(config.EXCEPTIONS_DIR)}")
    total = 0
    insufficient = 0
    for f in files:
        try:
            payload = json.loads(f.read_text())
        except Exception:
            continue
        total += int(payload.get("exception_count", 0))
        if payload.get("insufficient_data"):
            insufficient += 1
    detail = f"{total:,} exceptions across {len(files)} controls."
    if insufficient:
        detail += f" {insufficient} control(s) reported insufficient data rather than zero."
    return ("pass", detail, f"ls {_rel(config.EXCEPTIONS_DIR)}")


def check_b5() -> tuple[str, str, str]:
    # The freeze commit message is fixed by the run sheet: "Exception set frozen prior to
    # label reveal". Matching on "frozen" rather than "freeze" is the difference between the
    # console proving the timestamp and the console shrugging at it.
    log = _git("log", "--oneline", "-1", "--grep", "frozen prior to label reveal")
    if not log:
        head = _git("log", "--oneline", "-1") or "no commits"
        return (
            "empty",
            f"Not yet frozen. HEAD is: {head}",
            'git log --oneline -1 --grep "frozen prior to label reveal"',
        )
    frozen_file = config.OUT_DIR / "exceptions_frozen.json"
    detail = f"Frozen at {log}"
    if frozen_file.exists():
        payload = json.loads(frozen_file.read_text())
        count = sum(c.get("exception_count", 0) for c in payload.get("controls", []))
        detail += f" — {count:,} exceptions, frozen_at {payload.get('frozen_at')}"
    return ("pass", detail, 'git log --oneline -1 --grep "frozen prior to label reveal"')


CHECKS: dict[str, Callable[[], tuple[str, str, str]]] = {
    "D1": check_d1,
    "D2": check_d2,
    "D3": check_d3,
    "D4": check_d4,
    "S1": check_s1,
    "S2": check_s2,
    "S3": check_s3,
    "B1": check_b1,
    "B2": check_b2,
    "B3": check_b3,
    "B4": check_b4,
    "B5": check_b5,
}


def plan() -> list[dict[str, Any]]:
    """The checks in order, unrun. Written to out/verification-plan.json for the UI."""
    return [{"id": cid, "group": group, "label": label} for cid, group, label in PLAN]


def run(stream: bool = True, stagger_ms: int | None = None) -> Iterator[Check]:
    """Run every check, writing each line as it completes."""
    stagger = config.VERIFY_STAGGER_MS if stagger_ms is None else stagger_ms
    config.VERIFICATION_LOG.parent.mkdir(parents=True, exist_ok=True)
    config.VERIFICATION_LOG.write_text("", encoding="utf-8")
    (config.OUT_DIR / "verification-plan.json").write_text(
        json.dumps({"plan": plan(), "stagger_ms": stagger}, indent=2), encoding="utf-8"
    )
    log_event("task.started", task="verify")

    for cid, group, label in PLAN:
        started = time.perf_counter()
        try:
            status, detail, evidence = CHECKS[cid]()
        except Exception as exc:  # a check that explodes is a failed check, not a crash
            status, detail, evidence = ("fail", f"{type(exc).__name__}: {exc}", "")
        ms = (time.perf_counter() - started) * 1000
        check = Check(cid, group, label, status, detail, evidence, round(ms, 1))
        with config.VERIFICATION_LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(check.as_dict(), ensure_ascii=False) + "\n")
            fh.flush()
        yield check
        if stream and stagger:
            time.sleep(stagger / 1000)

    log_event("task.finished", task="verify")
