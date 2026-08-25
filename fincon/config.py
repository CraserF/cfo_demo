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

# --------------------------------------------------------------------------
# Control thresholds
#
# Every number here was set by querying the distribution FIRST and looking at what
# came back. The observed figures are recorded next to each one, because an executive
# will ask who set it and on what basis. Evidence: docs/FINDINGS.md F3.
# --------------------------------------------------------------------------

# Manual entries above this are worth a controller's attention. Distribution of
# |amount| over the 154,031 manual lines: >=1m returns 4,360, >=5m returns 807,
# >=10m returns 339, >=25m returns 83. 10m is the knee — a list a human can read.
CONTROL_MANUAL_MATERIALITY = 10_000_000

# Duplicate match key. Same entity, account, posting_date and amount, but different
# document_id. Floor at 100k so the population is material: this returns 539 groups
# across 1,078 documents. Matching on `reference` instead gives 12,132 groups, which
# is noise rather than a finding.
CONTROL_DUPLICATE_FLOOR = 100_000

# Round-number postings. Exact multiples of this. 100,000 returns 743 lines;
# 10,000 returns 1,541. Real transactions rarely land on a round number.
CONTROL_ROUND_MULTIPLE = 100_000

# Period-end concentration. Share of an entity's manual value posted in the last
# CONTROL_TAIL_DAYS days of a period. Three days of a ~30-day month is 10% expected;
# observed is 1000 = 25.7%, 3000 = 23.2%, 2100 = 22.0%, 2000 = 15.5%. Flagging at
# twice expected catches three of four entities.
CONTROL_TAIL_DAYS = 3
CONTROL_TAIL_SHARE = 0.20

# How many exception rows travel in the cube. The full set stays in out/exceptions/.
CONTROL_SAMPLE_ROWS = 50

# A GL account should mean one thing. Above this many distinct descriptions on a single
# account, it is being used as a dumping ground rather than an account. The distribution
# is bimodal and the gap is unmissable: three accounts carry exactly 2 descriptions
# (Operating Cash vs Cash and Cash Equivalents — harmless naming variants), and four
# carry 138, 150, 155 and 159. Ten separates them with room to spare.
CONTROL_ACCOUNT_NAMES_MAX = 10
