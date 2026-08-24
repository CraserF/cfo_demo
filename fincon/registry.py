"""The catalogue. Metrics and controls register themselves; nothing keeps a list.

The CLI, the docs and the dashboard all read from here. If you find yourself typing a
list of metric ids anywhere else in this repo, that is the bug.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

Severity = Literal["high", "medium", "low"]


@dataclass
class MetricResult:
    """What every metric returns: the answer and the receipt for it.

    `trace_id` resolves against out/logs/queries.ndjson, which is what makes "show me the
    workings" a lookup rather than a reconstruction. `caveats` is not decoration — a figure
    translated at a constant rate, or scoped to one fiscal year, says so here and the UI
    prints it next to the number.
    """

    value_or_frame: Any
    sql: str
    trace_id: str
    row_count: int
    currency: str | None = None
    as_of: str | None = None
    caveats: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        value = self.value_or_frame
        if hasattr(value, "to_dict"):
            value = value.to_dict(orient="records")
        return {
            "value": value,
            "sql": self.sql,
            "trace_id": self.trace_id,
            "row_count": self.row_count,
            "currency": self.currency,
            "as_of": self.as_of,
            "caveats": self.caveats,
        }


@dataclass(frozen=True)
class MetricSpec:
    id: str
    title: str
    description: str
    fn: Callable[..., Any]
    tags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "tags": list(self.tags),
            "module": self.fn.__module__,
            "function": self.fn.__name__,
        }


@dataclass
class ControlResult:
    """What every control returns.

    `value_at_risk` is the money the exception population touches — not a loss estimate,
    and never described as one in the UI. `sample` is a handful of offending records so the
    finding is concrete on a projector; the full set lands in out/exceptions/.
    """

    id: str
    title: str
    severity: str
    cfo_explanation: str
    sql: str
    trace_id: str
    exception_count: int
    value_at_risk: float
    currency: str
    sample: Any
    # The full exception set. Kept in memory for the freeze step and for scoring; the CLI
    # only ever prints `sample`.
    exceptions: Any = None
    population: int | None = None
    caveats: list[str] = field(default_factory=list)
    # True when the control could not meaningfully run — the data to test it is not there.
    # Rendered as an explicit "insufficient data" state, never as a zero.
    insufficient_data: bool = False

    def as_dict(self, include_sample: bool = True) -> dict[str, Any]:
        sample = self.sample
        if include_sample and hasattr(sample, "to_dict"):
            sample = sample.to_dict(orient="records")
        elif not include_sample:
            sample = None
        return {
            "id": self.id,
            "title": self.title,
            "severity": self.severity,
            "cfo_explanation": self.cfo_explanation,
            "sql": self.sql,
            "trace_id": self.trace_id,
            "exception_count": self.exception_count,
            "value_at_risk": self.value_at_risk,
            "currency": self.currency,
            "population": self.population,
            "caveats": self.caveats,
            "insufficient_data": self.insufficient_data,
            "sample": sample,
            "exception_keys": self.exception_keys(),
        }

    def exception_keys(self) -> list[dict[str, Any]]:
        """document_id + line_number for every exception, where the control produces them.

        This is what gets frozen before the reveal and what validate.py scores against.
        Controls that aggregate (C02, C08, C12, C13, C14) have no line-level keys and
        return an empty list — which is itself worth knowing when reading a scorecard.
        """
        df = self.exceptions
        if df is None or not hasattr(df, "columns") or "document_id" not in df.columns:
            return []
        cols = ["document_id"] + (["line_number"] if "line_number" in df.columns else [])
        return df[cols].to_dict(orient="records")


@dataclass(frozen=True)
class ControlSpec:
    id: str
    title: str
    severity: Severity
    cfo_explanation: str
    fn: Callable[..., Any]
    rationale: str = ""
    tags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "severity": self.severity,
            "cfo_explanation": self.cfo_explanation,
            "rationale": self.rationale,
            "tags": list(self.tags),
            "module": self.fn.__module__,
            "function": self.fn.__name__,
        }


@dataclass
class Catalogue:
    metrics: dict[str, MetricSpec] = field(default_factory=dict)
    controls: dict[str, ControlSpec] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "metrics": [m.as_dict() for m in self.metrics.values()],
            "controls": [c.as_dict() for c in self.controls.values()],
            "counts": {"metrics": len(self.metrics), "controls": len(self.controls)},
        }


CATALOGUE = Catalogue()


def metric(id: str, title: str, description: str, tags: tuple[str, ...] = ()):
    """Register a metric function. It must return (value, sql) or a Result."""

    def wrap(fn: Callable[..., Any]) -> Callable[..., Any]:
        if id in CATALOGUE.metrics:
            raise ValueError(f"Duplicate metric id: {id}")
        CATALOGUE.metrics[id] = MetricSpec(id, title, description, fn, tags)
        return fn

    return wrap


def control(
    id: str,
    title: str,
    severity: Severity,
    cfo_explanation: str,
    rationale: str = "",
    tags: tuple[str, ...] = (),
):
    """Register a control. cfo_explanation is what gets read aloud in the room."""

    def wrap(fn: Callable[..., Any]) -> Callable[..., Any]:
        if id in CATALOGUE.controls:
            raise ValueError(f"Duplicate control id: {id}")
        CATALOGUE.controls[id] = ControlSpec(
            id, title, severity, cfo_explanation, fn, rationale, tags
        )
        return fn

    return wrap


def run_control(con: Any, control_id: str) -> "ControlResult":
    """Run one registered control. Generic — it does not know what any control does."""
    spec = CATALOGUE.controls.get(control_id)
    if spec is None:
        known = ", ".join(sorted(CATALOGUE.controls)) or "none registered"
        raise KeyError(f"No control {control_id}. Known: {known}")
    return spec.fn(con)


def run_all_controls(con: Any) -> list["ControlResult"]:
    """Run every registered control, in id order. Empty catalogue returns an empty list."""
    return [run_control(con, cid) for cid in sorted(CATALOGUE.controls)]


def run_metric(con: Any, metric_id: str, **kwargs: Any) -> "MetricResult":
    """Run one registered metric with keyword arguments it accepts."""
    spec = CATALOGUE.metrics.get(metric_id)
    if spec is None:
        known = ", ".join(sorted(CATALOGUE.metrics)) or "none registered"
        raise KeyError(f"No metric {metric_id}. Known: {known}")
    accepted = spec.fn.__code__.co_varnames[: spec.fn.__code__.co_argcount]
    return spec.fn(con, **{k: v for k, v in kwargs.items() if k in accepted})


def load_all() -> Catalogue:
    """Import the modules that hold registrations, then return the catalogue.

    Empty is a valid state and the verification console renders it as such.
    """
    from fincon import controls, metrics  # noqa: F401  (import triggers registration)

    return CATALOGUE
