"""Metric layer. Empty until Prompt 1.

Contract for anything added here:

  - Decorated with @metric(id, title, description) from fincon.registry.
  - Takes a LoggedConnection as its first argument. It never opens its own.
  - Returns BOTH the number and the exact SQL that produced it, so the dashboard can
    show the workings without reconstructing them.
  - Computes nothing in Python. If a value needs arithmetic, the arithmetic is in SQL.
  - States its fiscal scope explicitly in the query. A number that silently spans
    FY2024 and FY2025 is a defect.
  - Never touches data/sealed/.
"""

from __future__ import annotations
