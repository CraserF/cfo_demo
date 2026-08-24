"""The only module permitted to touch data/sealed/. Empty until Prompt 1 Part F.

The seal is physical: the four label columns were dropped at ingest and quarantined,
along with the dataset's own label files, under data/sealed/. Everything else in this
package is blocked from reading that directory by fincon.db, which raises SealViolation
on any query that mentions it.

Contract for what goes here:

  - Takes the labels path as an EXPLICIT argument. Never a default, never a constant
    read from config. The operator names the file or nothing happens.
  - Is invoked only by `cli validate --attach-labels <path>`, run by a human.
  - Joins on document_id + line_number, scores precision / recall / lift per control,
    and writes a scorecard. It does not tune anything.
  - Unit-tested against a synthetic fixture, never against the real labels.
"""

from __future__ import annotations
