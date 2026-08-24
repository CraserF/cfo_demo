"""The CLI. This is the surface the agent drives and the operator demonstrates.

Every command prints something a room can read from the back — rich tables, no dumps.
Nothing here computes: it calls into the modules that do, and shows what came back.
"""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table
from rich.text import Text

from fincon import config
from fincon.logging import read_ndjson

app = typer.Typer(add_completion=False, help="fincon — financial consolidation tooling")
logs_app = typer.Typer(help="Read the query and run logs")
app.add_typer(logs_app, name="logs")

console = Console()

STATUS_STYLE = {
    "pass": ("PASS", "green"),
    "fail": ("FAIL", "red"),
    "empty": ("EMPTY", "yellow"),
    "info": ("INFO", "cyan"),
}


@app.command()
def ingest() -> None:
    """Split the labels out, quarantine them, and build the warehouse."""
    from fincon import ingest as ingest_mod

    summary = ingest_mod.run()
    seal, wh = summary["seal"], summary["warehouse"]

    t = Table(title="Ingest", show_header=False, box=None, pad_edge=False)
    t.add_row("Sealed labels", f"{seal['rows']:,} rows -> {seal['sealed_parquet']}")
    t.add_row("SHA-256", seal["sha256"])
    if seal["quarantined_files"]:
        t.add_row("Quarantined", ", ".join(seal["quarantined_files"]))
    t.add_row("Warehouse", f"{wh['rows']:,} lines / {wh['documents']:,} documents")
    t.add_row("Columns kept", str(wh["columns_kept"]))
    t.add_row("Columns dropped", ", ".join(wh["columns_dropped"]))
    console.print(t)
    console.print(
        Text("Seal in place: the warehouse has never contained a label column.", style="green")
    )


@app.command()
def profile() -> None:
    """Profile the warehouse and write PROFILE.md, CAPABILITY.md, DATA_DICTIONARY.md."""
    from fincon import profile as profile_mod

    findings = profile_mod.run()
    sh = findings["shape"]
    console.print(
        f"[green]Wrote[/green] PROFILE.md, data/CAPABILITY.md, docs/DATA_DICTIONARY.md "
        f"from {sh['lines']:,} lines / {sh['docs']:,} documents."
    )
    console.print(
        f"Unusable columns: {len(findings['unusable'])}. "
        f"Unbalanced documents: {len(findings['balance']['exceptions'])}."
    )


@app.command()
def verify(
    stream: bool = typer.Option(True, help="Stagger output so a room can read it"),
    stagger_ms: int = typer.Option(None, help="Override the stagger, e.g. 0 for CI"),
) -> None:
    """Run the verification console checks, writing out/verification.ndjson."""
    from fincon import verify as verify_mod

    current_group = None
    failures = 0
    for check in verify_mod.run(stream=stream, stagger_ms=stagger_ms):
        if check.group != current_group:
            current_group = check.group
            console.print()
            console.rule(f"[bold]{check.group}", align="left")
        label, colour = STATUS_STYLE[check.status]
        if check.status == "fail":
            failures += 1
        console.print(
            f"  [{colour}]{label:<5}[/{colour}] [bold]{check.id}[/bold]  {check.label}"
        )
        console.print(f"         {check.detail}", style="dim")
    console.print()
    if failures:
        console.print(f"[red]{failures} check(s) failed.[/red]")
        raise typer.Exit(code=1)
    console.print("[green]All checks completed.[/green] out/verification.ndjson")


@app.command()
def catalogue(format: str = typer.Option("table", help="table|json")) -> None:
    """List every registered metric and control. Empty is a valid answer."""
    from fincon.registry import load_all

    cat = load_all().as_dict()
    if format == "json":
        console.print_json(json.dumps(cat))
        return
    if not cat["metrics"] and not cat["controls"]:
        console.print("[yellow]Catalogue is empty.[/yellow] Nothing has been registered yet.")
        return
    t = Table("Kind", "ID", "Title", "Detail")
    for m in cat["metrics"]:
        t.add_row("metric", m["id"], m["title"], m["description"])
    for c in cat["controls"]:
        t.add_row("control", c["id"], c["title"], f"{c['severity']} — {c['cfo_explanation']}")
    console.print(t)


@app.command("validate")
def validate_cmd(
    attach_labels: Path = typer.Option(
        ..., "--attach-labels", help="Path to the sealed labels. Explicit, always."
    )
) -> None:
    """Score the controls against the sealed labels. Operator-run, never agent-run."""
    from fincon import validate as validate_mod

    if not hasattr(validate_mod, "score"):
        console.print(
            "[yellow]Not built yet.[/yellow] fincon/validate.py is a stub until Prompt 1 Part F."
        )
        raise typer.Exit(code=1)
    validate_mod.score(attach_labels)  # type: ignore[attr-defined]


@app.command("export-static")
def export_static() -> None:
    """Break-glass: one self-contained HTML with the data cube inlined."""
    console.print(
        "[yellow]Not built yet.[/yellow] The dashboard arrives in Prompt 2; this target "
        "exports it. Failing loudly rather than writing an empty file."
    )
    raise typer.Exit(code=1)


@logs_app.command("tail")
def logs_tail(n: int = 20, run: bool = typer.Option(False, help="Tail the run log instead")) -> None:
    """Last n log lines, formatted."""
    path = config.RUN_LOG if run else config.QUERY_LOG
    records = read_ndjson(path)[-n:]
    if not records:
        console.print(f"[yellow]{path.name} is empty.[/yellow]")
        return
    if run:
        t = Table("time", "event", "detail")
        for r in records:
            detail = {k: v for k, v in r.items() if k not in ("timestamp", "event", "trace_id")}
            t.add_row(r["timestamp"][11:23], r["event"], json.dumps(detail)[:100])
    else:
        t = Table("trace", "caller", "ms", "rows", "sql")
        for r in records:
            t.add_row(
                r["trace_id"][:8],
                r["caller"],
                f"{r['duration_ms']:.1f}",
                str(r["row_count"]),
                (r["sql"][:70] + "...") if len(r["sql"]) > 70 else r["sql"],
            )
    console.print(t)


@logs_app.command("by-trace")
def logs_by_trace(trace_id: str) -> None:
    """Everything recorded under one trace_id — the answer to 'show me the workings'."""
    hits = [
        r
        for r in read_ndjson(config.QUERY_LOG) + read_ndjson(config.RUN_LOG)
        if r.get("trace_id", "").startswith(trace_id)
    ]
    if not hits:
        console.print(f"[yellow]No records for trace {trace_id}.[/yellow]")
        raise typer.Exit(code=1)
    for r in hits:
        console.print_json(json.dumps(r))


@logs_app.command("slowest")
def logs_slowest(n: int = 10) -> None:
    """The n slowest queries. Useful before a live demo, useless during one."""
    records = sorted(read_ndjson(config.QUERY_LOG), key=lambda r: -r.get("duration_ms", 0))[:n]
    if not records:
        console.print("[yellow]No queries logged yet.[/yellow]")
        return
    t = Table("ms", "rows", "caller", "sql")
    for r in records:
        t.add_row(
            f"{r['duration_ms']:.1f}",
            str(r["row_count"]),
            r["caller"],
            (r["sql"][:80] + "...") if len(r["sql"]) > 80 else r["sql"],
        )
    console.print(t)


if __name__ == "__main__":
    app()
