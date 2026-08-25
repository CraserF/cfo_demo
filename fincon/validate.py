"""The only module permitted to touch data/sealed/.

The seal is physical: the four label columns were dropped at ingest and quarantined with
the dataset's own label files. Everything else in this package is blocked from reading that
directory by fincon.db, which raises SealViolation on any query naming it.

This module scores the frozen exception set against those labels. It does not tune
anything, and nothing else in the codebase may import it. It runs when a human types
`cli validate --attach-labels <path>` and names the file explicitly — there is no default
path, so it cannot run by accident.

Read the scorecard with the base rate in front of you. 1.94% of lines carry is_fraud and
4.01% carry is_anomaly, so a control that flags 5% of the ledger at random will look
roughly 2% "precise". Lift is the number that means something: how much better than
guessing.
"""

from __future__ import annotations

import json
from pathlib import Path

from fincon import config
from fincon.db import LoggedConnection

FROZEN = config.OUT_DIR / "exceptions_frozen.json"
SCORECARD = config.OUT_DIR / "scorecard.json"


def score(labels_path: Path) -> dict:
    """Join the frozen exceptions to the labels and report precision, recall and lift."""
    labels_path = Path(labels_path)
    if not labels_path.exists():
        raise FileNotFoundError(f"{labels_path} not found. Name the sealed labels explicitly.")
    if not FROZEN.exists():
        raise FileNotFoundError(
            f"{FROZEN} not found. Run `cli freeze` BEFORE opening the labels — a score "
            "computed against an exception set that could still change proves nothing."
        )

    frozen = json.loads(FROZEN.read_text())
    results = []

    # read_only=False so the join can materialise; this connection is the one place in the
    # codebase allowed to name the quarantine, and fincon.db checks the caller.
    with LoggedConnection(
        config.WAREHOUSE, read_only=False, why="validate: attach sealed labels"
    ) as con:
        con.execute(
            f"""
            create or replace temp view labels as
            select document_id, line_number,
                   coalesce(is_fraud, false)   as is_fraud,
                   coalesce(is_anomaly, false) as is_anomaly
            from read_parquet('{labels_path}')
            """
        )
        base = con.query(
            """
            select count(*) as lines,
                   round(avg(is_fraud::int), 6)   as fraud_rate,
                   round(avg(is_anomaly::int), 6) as anomaly_rate
            from labels
            """
        ).rows[0]
        population, fraud_rate, anomaly_rate = base

        for control in frozen["controls"]:
            keys = control["exceptions"]
            if not keys:
                results.append(
                    {
                        "id": control["id"],
                        "title": control["title"],
                        "scoreable": False,
                        "why": "Aggregates to entity or account level — no line-level keys "
                        "to join. Not a failure, and not a zero.",
                        "exception_count": control["exception_count"],
                    }
                )
                continue

            # The keys are read back out of the frozen file itself, so what gets scored is
            # provably the committed exception set and not something recomputed just now.
            con.execute(
                f"""
                create or replace temp view flagged as
                select c.exceptions_unnested.document_id as document_id,
                       try_cast(c.exceptions_unnested.line_number as bigint) as line_number
                from (
                    select unnest(controls) as c from read_json_auto('{FROZEN}')
                ) t,
                lateral (select unnest(t.c.exceptions) as exceptions_unnested) c
                where t.c.id = '{control["id"]}'
                """
            )
            row = con.query(
                """
                select count(*)                as flagged,
                       sum(l.is_fraud::int)    as fraud_hits,
                       sum(l.is_anomaly::int)  as anomaly_hits
                from flagged f
                join labels l
                  on l.document_id = f.document_id
                 and (f.line_number is null or l.line_number = f.line_number)
                """
            ).rows[0]
            flagged, fraud_hits, anomaly_hits = row[0], row[1] or 0, row[2] or 0
            precision = fraud_hits / flagged if flagged else 0.0
            results.append(
                {
                    "id": control["id"],
                    "title": control["title"],
                    "scoreable": True,
                    "exception_count": control["exception_count"],
                    "keys_joined": flagged,
                    "fraud_hits": fraud_hits,
                    "anomaly_hits": anomaly_hits,
                    "precision_fraud": round(precision, 4),
                    "lift_vs_base_rate": round(precision / fraud_rate, 2) if fraud_rate else None,
                }
            )

    scorecard = {
        "frozen_at": frozen["frozen_at"],
        "labels": str(labels_path),
        "population": population,
        "base_rate_fraud": fraud_rate,
        "base_rate_anomaly": anomaly_rate,
        "controls": results,
    }
    SCORECARD.write_text(json.dumps(scorecard, indent=2, default=str))
    return scorecard
