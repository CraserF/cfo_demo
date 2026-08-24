"""The only way this system talks to DuckDB.

Every query goes through `query()` / `sql()` on a LoggedConnection, which times it,
records it to out/logs/queries.ndjson with a trace_id, and hands the trace_id back
alongside the result. A query that bypasses this wrapper is invisible to "show
workings" and is therefore a defect, not a shortcut.

Connections are read-only by default. Writing requires an explicit, named exception
(ingest is the only one today).
"""

from __future__ import annotations

import inspect
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb

from fincon import config
from fincon.logging import log_event, log_query, new_trace_id


class SealViolation(RuntimeError):
    """Raised when anything but fincon.validate reaches for data/sealed/."""


@dataclass(frozen=True)
class Result:
    """A query result and the receipt that proves where it came from."""

    trace_id: str
    sql: str
    rows: list[tuple]
    columns: list[str]
    duration_ms: float

    @property
    def scalar(self) -> Any:
        if not self.rows or not self.rows[0]:
            return None
        return self.rows[0][0]

    def dicts(self) -> list[dict[str, Any]]:
        return [dict(zip(self.columns, row, strict=True)) for row in self.rows]

    def df(self):
        import pandas as pd

        return pd.DataFrame(self.rows, columns=self.columns)


def _caller() -> str:
    """module.function of the first frame outside this module."""
    for frame in inspect.stack()[1:]:
        module = frame.frame.f_globals.get("__name__", "?")
        if module != __name__:
            return f"{module}.{frame.function}"
    return "unknown"


def _assert_not_sealed(sql: str, caller: str) -> None:
    """Refuse to run a query that reaches into the quarantine.

    This is belt and braces on top of the AGENTS.md rule. The rule is what stops an
    agent writing the query; this is what stops the query running if it does.
    """
    lowered = sql.lower()
    needles = ("data/sealed", "sealed/labels", "labels.parquet", "labels_raw")
    if not any(n in lowered for n in needles):
        return
    if caller.startswith((config.SEAL_EXEMPT_MODULE, config.SEAL_WRITER_MODULE)):
        return
    log_event(
        "seal.violation",
        caller=caller,
        sql=" ".join(sql.split())[:400],
        severity="violation",
    )
    raise SealViolation(
        f"{caller} tried to query the sealed labels. Only {config.SEAL_EXEMPT_MODULE} "
        "may do that, and only via `cli validate --attach-labels`."
    )


class LoggedConnection:
    """Thin wrapper. Deliberately does not expose the raw connection."""

    def __init__(self, path: Path, *, read_only: bool, why: str | None = None):
        self.path = path
        self.read_only = read_only
        if read_only and not path.exists():
            raise FileNotFoundError(
                f"No warehouse at {path}. Run `python -m fincon.cli ingest` first."
            )
        path.parent.mkdir(parents=True, exist_ok=True)
        self._con = duckdb.connect(str(path), read_only=read_only)
        if not read_only:
            log_event("db.write_connection_opened", path=str(path), why=why or "unstated")

    # -- the one entry point -------------------------------------------------

    def query(self, sql: str, params: Sequence[Any] | None = None) -> Result:
        caller = _caller()
        _assert_not_sealed(sql, caller)
        trace_id = new_trace_id()
        started = time.perf_counter()
        try:
            cur = self._con.execute(sql, list(params) if params else None)
            rows = cur.fetchall()
            columns = [d[0] for d in (cur.description or [])]
        except Exception as exc:  # logged, then re-raised: fail loudly
            duration_ms = (time.perf_counter() - started) * 1000
            log_query(
                trace_id=trace_id,
                caller=caller,
                sql=sql,
                params=params,
                duration_ms=duration_ms,
                row_count=None,
                error=f"{type(exc).__name__}: {exc}",
            )
            raise
        duration_ms = (time.perf_counter() - started) * 1000
        log_query(
            trace_id=trace_id,
            caller=caller,
            sql=sql,
            params=params,
            duration_ms=duration_ms,
            row_count=len(rows),
            error=None,
        )
        return Result(
            trace_id=trace_id,
            sql=" ".join(sql.split()),
            rows=rows,
            columns=columns,
            duration_ms=duration_ms,
        )

    def scalar(self, sql: str, params: Sequence[Any] | None = None) -> Any:
        return self.query(sql, params).scalar

    def execute(self, sql: str, params: Sequence[Any] | None = None) -> Result:
        """DDL/DML. Same logging, same receipt. Refused on a read-only connection."""
        if self.read_only:
            raise PermissionError(
                "This connection is read-only. Open with read_only=False and state why."
            )
        return self.query(sql, params)

    def columns_of(self, table: str) -> list[str]:
        return [r[0] for r in self.query(f"describe {table}").rows]

    def close(self) -> None:
        self._con.close()

    def __enter__(self) -> "LoggedConnection":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def connect(*, read_only: bool = True, why: str | None = None) -> LoggedConnection:
    """Open the warehouse. Read-only unless you say why not."""
    return LoggedConnection(config.WAREHOUSE, read_only=read_only, why=why)


def connect_memory(why: str = "ad-hoc read of raw files") -> LoggedConnection:
    """In-memory connection for reading raw CSV/JSON before the warehouse exists.

    Still logged, still carries trace_ids — profiling the raw extract is part of the
    audit trail, not a preliminary to it.
    """
    con = LoggedConnection.__new__(LoggedConnection)
    con.path = Path(":memory:")
    con.read_only = False
    con._con = duckdb.connect()
    log_event("db.memory_connection_opened", why=why)
    return con
