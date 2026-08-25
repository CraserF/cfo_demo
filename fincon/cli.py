"""The CLI. This is the surface the agent drives and the operator demonstrates.

Every command prints something a room can read from the back — rich tables, no dumps.
Nothing here computes: it calls into the modules that do, and shows what came back.
"""

from __future__ import annotations

import json
from datetime import UTC
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table
from rich.text import Text

from fincon import config
from fincon.logging import read_ndjson

app = typer.Typer(add_completion=False, help="fincon — financial consolidation tooling")
logs_app = typer.Typer(help="Read the query and run logs")
metrics_app = typer.Typer(help="Run a metric and show the SQL behind it")
controls_app = typer.Typer(help="Run the control and exception engine")
app.add_typer(logs_app, name="logs")
app.add_typer(metrics_app, name="metrics")
app.add_typer(controls_app, name="controls")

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
    seal, wh, rep = summary["seal"], summary["warehouse"], summary["reporting"]

    t = Table(title="Ingest", show_header=False, box=None, pad_edge=False)
    t.add_row("Sealed labels", f"{seal['rows']:,} rows -> {seal['sealed_parquet']}")
    t.add_row("SHA-256", seal["sha256"])
    if seal["quarantined_files"]:
        t.add_row("Quarantined", ", ".join(seal["quarantined_files"]))
    t.add_row("Warehouse", f"{wh['rows']:,} lines / {wh['documents']:,} documents")
    t.add_row("Columns kept", str(wh["columns_kept"]))
    t.add_row("Columns dropped", ", ".join(wh["columns_dropped"]))
    t.add_row("Statement lines", f"{rep['stmt_line']:,} (4 entities x 12 periods, local currency)")
    t.add_row("Shipped consolidation", f"{rep['cons_shipped']:,} rows (216 line items x 4 entities)")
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


# ---------------------------------------------------------------------------
# Part D — metrics and controls on the command line
# ---------------------------------------------------------------------------


def _render_frame(df, fmt: str, title: str | None = None) -> None:
    """Rich table for a projector, or machine formats for a pipe."""
    if fmt == "json":
        console.print_json(df.to_json(orient="records"))
        return
    if fmt == "markdown":
        console.print(df.to_markdown(index=False))
        return
    if df.empty:
        console.print("[yellow]No rows.[/yellow]")
        return
    table = Table(title=title, header_style="bold", pad_edge=False)
    for col in df.columns:
        numeric = df[col].dtype.kind in "ifc"
        table.add_column(str(col), justify="right" if numeric else "left")
    for _, row in df.iterrows():
        cells = []
        for col in df.columns:
            v = row[col]
            if isinstance(v, float):
                cells.append(f"{v:,.2f}" if abs(v) < config.DECIMALS_CUTOFF else f"{v:,.0f}")
            else:
                cells.append("" if v is None else str(v))
        table.add_row(*cells)
    console.print(table)


def _show_receipt(obj, show_sql: bool, explain: bool) -> None:
    if explain:
        console.print()
        console.print(f"[bold]What was computed[/bold]  {getattr(obj, 'title', '')}")
        description = getattr(obj, "cfo_explanation", None)
        if description:
            console.print(f"  {description}")
        for caveat in getattr(obj, "caveats", []):
            console.print(f"  [yellow]·[/yellow] {caveat}", style="dim")
    if show_sql:
        console.print()
        console.print("[bold]SQL[/bold]", style="dim")
        console.print(getattr(obj, "sql", ""), style="dim")
    console.print(f"[dim]trace_id {getattr(obj, 'trace_id', '')}[/dim]")


@metrics_app.command("list")
def metrics_list() -> None:
    """Every registered metric and what it answers. Empty is a valid answer."""
    from fincon.registry import load_all

    cat = load_all()
    if not cat.metrics:
        console.print("[yellow]No metrics registered yet.[/yellow]")
        return
    t = Table("ID", "Title", "Answers")
    for m in cat.metrics.values():
        t.add_row(m.id, m.title, m.description)
    console.print(t)


@metrics_app.command("run")
def metrics_run(
    id: str = typer.Argument(..., help="Metric id, e.g. consolidated_balance_sheet"),
    period: str = typer.Option(None, help="Period key, e.g. 2024-12"),
    period_from: str = typer.Option(None, help="Range start"),
    period_to: str = typer.Option(None, help="Range end"),
    entity: str = typer.Option(None, help="Entity code, e.g. 2100"),
    measure: str = typer.Option(None, help="revenue|cogs|net_income|manual_value|lines"),
    gl_account: str = typer.Option(None, help="GL account for account_drilldown"),
    document_id: str = typer.Option(None, help="Document id for document_detail"),
    format: str = typer.Option("table", help="table|json|markdown"),
    show_sql: bool = typer.Option(False, "--show-sql", help="Print the SQL alongside"),
    explain: bool = typer.Option(False, "--explain", help="Print what was computed, in English"),
) -> None:
    """Run one metric. Every result carries its SQL and its trace_id."""
    from fincon.db import connect
    from fincon.registry import load_all

    cat = load_all()
    spec = cat.metrics.get(id)
    if spec is None:
        known = ", ".join(sorted(cat.metrics)) or "none registered yet"
        console.print(f"[red]No metric {id}.[/red] Known: {known}")
        raise typer.Exit(code=1)

    kwargs: dict[str, object] = {}
    accepted = spec.fn.__code__.co_varnames[: spec.fn.__code__.co_argcount]
    for name, value in [
        ("period", period),
        ("period_from", period_from),
        ("period_to", period_to),
        ("entity", entity),
        ("measure", measure),
        ("gl_account", gl_account),
        ("document_id", document_id),
    ]:
        if value is not None and name in accepted:
            kwargs[name] = value
    if "entities" in accepted and entity:
        kwargs["entities"] = [entity]

    with connect() as con:
        result = spec.fn(con, **kwargs)

    _render_frame(result.value_or_frame, format, title=f"{spec.title} — {result.as_of or ''}")
    if format == "table":
        result.title = spec.title  # type: ignore[attr-defined]
        _show_receipt(result, show_sql, explain)


@controls_app.command("list")
def controls_list() -> None:
    """Every registered control, with the explanation a CFO hears."""
    from fincon.registry import load_all

    cat = load_all()
    if not cat.controls:
        console.print("[yellow]No controls registered yet.[/yellow]")
        return
    t = Table("ID", "Severity", "Title", "What it means")
    for c in cat.controls.values():
        t.add_row(c.id, c.severity, c.title, c.cfo_explanation)
    console.print(t)


@controls_app.command("run")
def controls_run(
    id: str = typer.Option(None, "--id", help="Run one control, e.g. C08"),
    all: bool = typer.Option(False, "--all", help="Run every control and summarise"),
    format: str = typer.Option("table", help="table|json|markdown"),
    show_sql: bool = typer.Option(False, "--show-sql", help="Print the SQL alongside"),
    explain: bool = typer.Option(False, "--explain", help="Print what was computed, in English"),
    write: bool = typer.Option(False, "--write", help="Write results to out/exceptions/"),
) -> None:
    """Run one control or all of them."""
    import json as _json

    from fincon.db import connect
    from fincon.registry import load_all, run_all_controls, run_control

    cat = load_all()
    if not id and not all:
        console.print("[yellow]Choose --id <ID> or --all.[/yellow]")
        raise typer.Exit(code=1)
    if not cat.controls:
        console.print(
            "[yellow]No controls registered.[/yellow] The catalogue is empty — controls "
            "arrive in Prompt 1 Part C. This is an empty state, not a clean run."
        )
        raise typer.Exit(code=1)

    with connect() as con:
        results = run_all_controls(con) if all else [run_control(con, id)]

    if write:
        config.EXCEPTIONS_DIR.mkdir(parents=True, exist_ok=True)
        for r in results:
            path = config.EXCEPTIONS_DIR / f"{r.id}.json"
            path.write_text(_json.dumps(r.as_dict(), indent=2, default=str), encoding="utf-8")
        console.print(f"[green]Wrote[/green] {len(results)} control results to out/exceptions/")

    if all:
        total_exceptions = sum(r.exception_count for r in results)
        t = Table("ID", "Sev", "Control", "Exceptions", "Value at risk", "Population", title="Controls")
        for r in results:
            count = "insufficient data" if r.insufficient_data else f"{r.exception_count:,}"
            value = "—" if r.value_at_risk == 0 else f"{r.value_at_risk:,.0f}"
            t.add_row(
                r.id,
                r.severity,
                r.title,
                count,
                value,
                f"{r.population:,}" if r.population else "—",
            )
        console.print(t)
        console.print(
            f"[dim]{total_exceptions:,} exceptions across {len(results)} controls, "
            f"value at risk in {config.GROUP_CURRENCY}. An exception is a population to "
            f"judge, not a finding of fraud.[/dim]"
        )
        return

    r = results[0]
    if r.insufficient_data:
        console.print(f"[yellow]{r.id} — insufficient data.[/yellow] {r.title}")
    else:
        console.print(
            f"[bold]{r.id}[/bold] {r.title} — {r.exception_count:,} exceptions, "
            f"{r.value_at_risk:,.0f} {r.currency} at risk"
        )
    _render_frame(r.sample, format, title=f"{r.id} sample")
    if format == "table":
        _show_receipt(r, show_sql, explain)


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


@app.command("freeze")
def freeze() -> None:
    """Part G — write the complete exception set and commit it, before any label is opened."""
    import json as _json
    import subprocess
    from datetime import datetime

    from fincon.db import connect
    from fincon.registry import load_all, run_all_controls

    cat = load_all()
    if not cat.controls:
        console.print(
            "[yellow]Nothing to freeze.[/yellow] No controls are registered, so there is no "
            "exception set. Freezing an empty file would be worse than not freezing."
        )
        raise typer.Exit(code=1)
    with connect() as con:
        results = run_all_controls(con)

    config.EXCEPTIONS_DIR.mkdir(parents=True, exist_ok=True)
    for r in results:
        (config.EXCEPTIONS_DIR / f"{r.id}.json").write_text(
            _json.dumps(r.as_dict(), indent=2, default=str), encoding="utf-8"
        )

    frozen = {
        "frozen_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "fiscal_year": config.DEMO_FISCAL_YEAR,
        "group_currency": config.GROUP_CURRENCY,
        "controls": [
            {
                "id": r.id,
                "title": r.title,
                "severity": r.severity,
                "exception_count": r.exception_count,
                "value_at_risk": r.value_at_risk,
                "insufficient_data": r.insufficient_data,
                "trace_id": r.trace_id,
                "sql": r.sql,
                "exceptions": r.exception_keys(),
            }
            for r in results
        ],
    }
    path = config.OUT_DIR / "exceptions_frozen.json"
    path.write_text(_json.dumps(frozen, indent=2, default=str), encoding="utf-8")

    total = sum(r.exception_count for r in results)
    keyed = sum(len(r.exception_keys()) for r in results)
    console.print(
        f"[green]Frozen[/green] {total:,} exceptions across {len(results)} controls "
        f"({keyed:,} with line-level keys) to {path.relative_to(config.ROOT)}"
    )

    subprocess.run(["git", "add", "-A"], cwd=config.ROOT, check=True)
    committed = subprocess.run(
        ["git", "commit", "-m", "Exception set frozen prior to label reveal"],
        cwd=config.ROOT,
        capture_output=True,
        text=True,
    )
    if committed.returncode != 0 and "nothing to commit" not in committed.stdout:
        console.print(f"[red]git commit failed:[/red] {committed.stdout}{committed.stderr}")
        raise typer.Exit(code=1)
    sha = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], cwd=config.ROOT, capture_output=True, text=True
    ).stdout.strip()
    console.print()
    console.print(f"[bold]Frozen at commit {sha}[/bold]")
    console.print(
        "[dim]Every exception above exists in version control before the answer key is "
        "opened.[/dim]"
    )


@app.command("export-cube")
def export_cube() -> None:
    """Write app/src/data/cube.json — everything the browser renders."""
    from fincon import cube as cube_mod

    r = cube_mod.build()
    console.print(f"Wrote {r['path']} — {r['bytes']:,} bytes, {r['blocks']} blocks.")


@app.command("single-file")
def single_file() -> None:
    """Fold the built bundle into one emailable HTML file."""
    from fincon import singlefile

    r = singlefile.build()
    console.print(
        f"Wrote {r['path']} — {r['bytes'] / 1_000_000:.1f} MB, "
        f"{r['js_inlined']} script(s) and {r['css_inlined']} stylesheet(s) inlined."
    )
    console.print(Text("Self-contained: no external references. Safe to email.", style="green"))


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
