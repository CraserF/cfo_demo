"""fincon — financial consolidation and control tooling for the CFO demo.

Layer rules (see docs/ARCHITECTURE.md):

    raw CSV/JSON  ->  DuckDB  ->  metric functions (pure SQL)  ->  CLI  ->  dashboard

The model orchestrates; this package computes. Every number that reaches a human is
produced by SQL executed through fincon.db, logged with a trace_id, and reproducible
from that trace_id alone.
"""

__version__ = "0.1.0"
