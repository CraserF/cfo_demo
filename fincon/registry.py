"""The catalogue. Metrics and controls register themselves; nothing keeps a list.

The CLI, the docs and the dashboard all read from here. If you find yourself typing a
list of metric ids anywhere else in this repo, that is the bug.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Literal

Severity = Literal["high", "medium", "low"]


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


def load_all() -> Catalogue:
    """Import the modules that hold registrations, then return the catalogue.

    Empty is a valid state and the verification console renders it as such.
    """
    from fincon import controls, metrics  # noqa: F401  (import triggers registration)

    return CATALOGUE
