"""Ingest and seal. Run once, before anything else exists.

Three things happen here and the order matters:

  1. The four label columns are extracted from the raw CSV into
     data/sealed/labels.parquet, keyed on document_id + line_number.
  2. The dataset's own label files (data/raw/labels/) are MOVED — not copied — to
     data/sealed/labels_raw/. The answer key ships twice in this dataset; sealing the
     columns while leaving that directory in place would not be a seal.
  3. Only then is the warehouse built, from a column list that excludes the labels.

The warehouse never contains the label columns in any form, so there is nothing for a
later step to find. That is what makes the Prompt 4 reveal a fact rather than a promise.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from fincon import config
from fincon.db import LoggedConnection, connect_memory
from fincon.logging import log_event

RAW_LABELS_DIR = config.RAW_DIR / "labels"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def raw_columns(con: LoggedConnection) -> list[str]:
    res = con.query(
        "describe select * from read_csv_auto(?, sample_size=-1)",
        [str(config.JOURNAL_CSV)],
    )
    return [row[0] for row in res.rows]


def seal_labels(con: LoggedConnection) -> dict:
    """Step 1 and 2: quarantine both copies of the answer key."""
    config.SEALED_DIR.mkdir(parents=True, exist_ok=True)

    keys = ", ".join(config.LABEL_JOIN_KEYS)
    labels = ", ".join(config.LABEL_COLUMNS)
    res = con.execute(
        f"""
        copy (
            select {keys}, {labels}
            from read_csv_auto('{config.JOURNAL_CSV}', sample_size=-1)
        ) to '{config.SEALED_LABELS}' (format parquet)
        """
    )
    row_count = con.scalar(
        f"select count(*) from read_parquet('{config.SEALED_LABELS}')"
    )
    digest = sha256(config.SEALED_LABELS)
    log_event(
        "seal.created",
        path=str(config.SEALED_LABELS),
        rows=row_count,
        sha256=digest,
        columns=list(config.LABEL_COLUMNS),
        trace_id=res.trace_id,
    )

    moved = None
    if RAW_LABELS_DIR.exists():
        config.SEALED_LABELS_RAW.parent.mkdir(parents=True, exist_ok=True)
        if config.SEALED_LABELS_RAW.exists():
            shutil.rmtree(config.SEALED_LABELS_RAW)
        shutil.move(str(RAW_LABELS_DIR), str(config.SEALED_LABELS_RAW))
        moved = sorted(p.name for p in config.SEALED_LABELS_RAW.iterdir())
        log_event(
            "seal.quarantined_raw_labels",
            source=str(RAW_LABELS_DIR),
            destination=str(config.SEALED_LABELS_RAW),
            files=moved,
        )

    return {
        "sealed_parquet": str(config.SEALED_LABELS),
        "rows": row_count,
        "sha256": digest,
        "quarantined_files": moved or [],
    }


def build_warehouse(con_mem: LoggedConnection) -> dict:
    """Step 3: load the label-free journal into the warehouse. No transformation."""
    all_cols = raw_columns(con_mem)
    keep = [c for c in all_cols if c not in config.LABEL_COLUMNS]
    dropped = [c for c in all_cols if c in config.LABEL_COLUMNS]
    if len(dropped) != len(config.LABEL_COLUMNS):
        raise RuntimeError(
            f"Expected to drop {config.LABEL_COLUMNS}, found {dropped} in the raw CSV. "
            "Stop and look at the file before continuing."
        )

    select_list = ", ".join(f'"{c}"' for c in keep)
    if config.WAREHOUSE.exists():
        config.WAREHOUSE.unlink()

    with LoggedConnection(
        config.WAREHOUSE, read_only=False, why="initial ingest of je_raw"
    ) as con:
        res = con.execute(
            f"""
            create table je_raw as
            select {select_list}
            from read_csv_auto('{config.JOURNAL_CSV}', sample_size=-1)
            """
        )
        rows = con.scalar("select count(*) from je_raw")
        docs = con.scalar("select count(distinct document_id) from je_raw")
        cols = con.columns_of("je_raw")
        leaked = [c for c in cols if c in config.LABEL_COLUMNS]
        if leaked:
            raise RuntimeError(f"SEAL BROKEN at ingest: {leaked} present in je_raw")
        log_event(
            "warehouse.built",
            table="je_raw",
            rows=rows,
            documents=docs,
            columns=len(cols),
            dropped=dropped,
            trace_id=res.trace_id,
        )

    return {
        "rows": rows,
        "documents": docs,
        "columns_kept": len(keep),
        "columns_dropped": dropped,
    }


def run() -> dict:
    """Full ingest. Returns a summary for the CLI to print."""
    if not config.JOURNAL_CSV.exists():
        raise FileNotFoundError(
            f"{config.JOURNAL_CSV} not found. Run:\n"
            "  hf download VynFi/vynfi-sap-showcase --repo-type dataset --local-dir data/raw"
        )
    log_event("task.started", task="ingest")
    con = connect_memory(why="ingest: read raw CSV, split labels")
    seal = seal_labels(con)
    warehouse = build_warehouse(con)
    con.close()
    log_event("task.finished", task="ingest", **{"rows": warehouse["rows"]})
    return {"seal": seal, "warehouse": warehouse}
