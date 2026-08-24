"""Structured logging. Two streams, both newline-delimited JSON.

    out/logs/queries.ndjson   one line per SQL statement executed
    out/logs/run.ndjson       one line per event: task, file write, doc update, seal access

The trace_id is the spine of the system. Every number rendered in the UI carries the
trace_id of the query that produced it, so "show me the workings" is a lookup rather
than a reconstruction.

Nothing here formats for humans. `cli logs tail` does that.
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fincon import config

_LOCK = threading.Lock()


def new_trace_id() -> str:
    return uuid.uuid4().hex


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _append(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, default=str, ensure_ascii=False)
    with _LOCK:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
            fh.flush()
            os.fsync(fh.fileno())


def log_query(
    *,
    trace_id: str,
    caller: str,
    sql: str,
    params: Any,
    duration_ms: float,
    row_count: int | None,
    error: str | None = None,
) -> None:
    """One line per query. Called by fincon.db only."""
    _append(
        config.QUERY_LOG,
        {
            "trace_id": trace_id,
            "timestamp": _now(),
            "caller": caller,
            "sql": " ".join(sql.split()),
            "params": params,
            "duration_ms": round(duration_ms, 2),
            "row_count": row_count,
            "error": error,
        },
    )


def log_event(event: str, **fields: Any) -> str:
    """One line per notable thing that happened. Returns the trace_id used."""
    trace_id = fields.pop("trace_id", None) or new_trace_id()
    _append(
        config.RUN_LOG,
        {"trace_id": trace_id, "timestamp": _now(), "event": event, **fields},
    )
    return trace_id


def log_seal_access(module: str, path: str, permitted: bool) -> None:
    """Every touch of data/sealed/ is recorded, permitted or not.

    Check S3 of the verification console reads this back: if any module other than
    fincon.validate has ever opened the sealed file, the console says so in public.
    """
    log_event(
        "seal.access",
        module=module,
        path=path,
        permitted=permitted,
        severity="info" if permitted else "violation",
    )


def read_ndjson(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    out: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            # A truncated final line is possible if a run was killed mid-write.
            continue
    return out
