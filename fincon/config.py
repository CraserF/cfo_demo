"""Every threshold and constant in the system. Nothing is hardcoded elsewhere.

Each threshold carries a rationale comment. An executive will ask "who set that
number, and on what basis" — the answer must be one file away.
"""

from __future__ import annotations

from pathlib import Path

# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent

RAW_DIR = ROOT / "data" / "raw"
SEALED_DIR = ROOT / "data" / "sealed"
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"

OUT_DIR = ROOT / "out"
LOG_DIR = OUT_DIR / "logs"
EXCEPTIONS_DIR = OUT_DIR / "exceptions"
STATIC_DIR = OUT_DIR / "static"

QUERY_LOG = LOG_DIR / "queries.ndjson"
RUN_LOG = LOG_DIR / "run.ndjson"
VERIFICATION_LOG = OUT_DIR / "verification.ndjson"

JOURNAL_CSV = RAW_DIR / "journal_entries.csv"
SEALED_LABELS = SEALED_DIR / "labels.parquet"
SEALED_LABELS_RAW = SEALED_DIR / "labels_raw"

PANELS_DIR = ROOT / "app" / "src" / "panels"

# --------------------------------------------------------------------------
# The seal
# --------------------------------------------------------------------------

# Physically removed from the warehouse at ingest and quarantined. Named here so
# the verification console can assert their absence rather than trust a promise.
LABEL_COLUMNS = ("is_fraud", "is_anomaly", "fraud_type", "anomaly_type")

# Join keys kept alongside the labels so validate.py can attach them later.
LABEL_JOIN_KEYS = ("document_id", "line_number")

# Only this module may READ anything under data/sealed/ for analysis.
SEAL_EXEMPT_MODULE = "fincon.validate"

# Ingest is allowed to CREATE the quarantine — it is the module doing the sealing — and
# to count the rows it just wrote. It never joins labels back to anything.
SEAL_WRITER_MODULE = "fincon.ingest"

# --------------------------------------------------------------------------
# Fiscal scope
# --------------------------------------------------------------------------

# The dataset carries FY2025 P1-P2 as well as FY2024. The demo consolidates FY2024;
# every view states its scope rather than inheriting it silently.
DEMO_FISCAL_YEAR = 2024
DEMO_PERIODS = tuple(range(1, 13))

# Entity -> functional currency, from the FY2024 postings themselves.
ENTITY_FUNCTIONAL_CURRENCY = {
    "1000": "USD",
    "2000": "EUR",
    "2100": "GBP",
    "3000": "SGD",
}

# Group presentation currency for any cross-entity total.
GROUP_CURRENCY = "USD"

# Entity functional -> group currency. Source:
# data/raw/accounting_standards/fx/currency_translation_results.json, which publishes
# closing/average/historical rates for period 2025-01 only. There is no monthly FY2024
# rate table in this dataset, so we hold the closing rate constant across the year and
# label every consolidated figure accordingly. Revisit if a dated rate table appears.
ENTITY_TO_GROUP_RATE = {
    "1000": 1.00,
    "2000": 1.10,
    "2100": 1.27,
    "3000": 0.75,
}
ENTITY_TO_GROUP_RATE_BASIS = "closing rate, period 2025-01, held constant across FY2024"

# --------------------------------------------------------------------------
# Data quality thresholds
# --------------------------------------------------------------------------

# A column this null cannot support a control or a view. 90% is the line at which a
# finding would rest on fewer rows than a reader would assume from the label.
UNUSABLE_NULL_RATE = 0.90

# Currency amounts are stored to 2dp; 0.01 is the smallest difference that is real
# rather than floating-point noise.
BALANCE_TOLERANCE = 0.01

# --------------------------------------------------------------------------
# RAG thresholds — status only, never decoration
# --------------------------------------------------------------------------

# Share of documents failing an integrity check. Anything above amber is a stop-work
# finding for a controller, not a monitoring item.
RAG_INTEGRITY_AMBER = 0.001   # 0.1% of documents
RAG_INTEGRITY_RED = 0.01      # 1% of documents

# Exception counts per control, as a share of the population tested. Tuned so that a
# green control is genuinely rare — a dashboard that is mostly green is broken.
RAG_EXCEPTION_AMBER = 0.005
RAG_EXCEPTION_RED = 0.02

# --------------------------------------------------------------------------
# Presentation
# --------------------------------------------------------------------------

# Below this, show whole currency units; above it, thousands with no decimals.
DECIMALS_CUTOFF = 10_000

# Minimum stagger between verification rows so a room can read them.
VERIFY_STAGGER_MS = 400
