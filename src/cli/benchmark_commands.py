"""Benchmark CLI — performance baseline management.

Usage:
    finagent benchmark run        # Run backtest, save baseline
    finagent benchmark compare    # Compare new results vs baseline
    finagent benchmark status     # Show current baseline
"""

import json
import os
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

console = Console()
benchmark_app = typer.Typer(help="Performance baseline: run, compare, status")

BASELINE_DIR = Path(__file__).parent.parent.parent / "data" / "benchmarks"
BASELINE_FILE = BASELINE_DIR / "baseline_v0.1.1.json"

# ── Core metrics we track ──
CORE_METRICS = [
    "annual_return_pct",
    "sharpe_ratio",
    "max_drawdown_pct",
    "win_rate_pct",
]

# Rejection threshold: new Sharpe must be >= 95% of baseline Sharpe
SHARPE_REJECTION_RATIO = 0.95
DRAWDOWN_WORSEN_THRESHOLD = 1.20  # 20% worse drawdown = warning


def _run_backtest_1year() -> dict:
    """Run a backtest over the past ~1 year of trading days."""
    from src.simulation.backtester import Backtester
    from src.data.sources.sina_client import SinaClient
    from datetime import date as dt_date, timedelta

    end_date = dt_date.today()
    start_date = end_date - timedelta(days=365)

    console.print("[yellow]Fetching historical data for backtest...[/]")

    sc = SinaClient(cache_enabled=True)
    symbols = [
        "000001","600519","000858","300750","601318","600036","000333","002415",
        "601012","600809","000651","603259","300059","688981","601166","000002",
        "600276","601888","002594","300015","000568","600887","002475","300124",
        "600030","000063","601398","600900","000725","601857","600585",
        "510050","510300","510500","159919","159915","588000",
    ]
    all_data = []
    for sym in symbols:
        try:
            daily = sc.get_stock_daily(sym, start_date.strftime("%Y%m%d"), end_date.strftime("%Y%m%d"))
            if daily is not None and len(daily) >= 30:
                daily["symbol"] = sym
                all_data.append(daily)
        except Exception:
            continue

    if len(all_data) < 5:
        console.print("[red]Insufficient data for backtest[/]")
        return {}

    import pandas as pd
    price_data = pd.concat(all_data, ignore_index=True)

    # Quick strategy: buy momentum, sell weakness
    def momentum_strategy(prev_data, curr_date):
        signals = []
        if prev_data is None or len(prev_data) == 0:
            return signals
        for sym in prev_data["symbol"].unique()[:10]:
            sym_data = prev_data[prev_data["symbol"] == sym]
            if len(sym_data) == 0:
                continue
            chg = float(sym_data.iloc[0].get("change_pct", 0))
            if abs(chg) > 2:
                direction = "BUY" if chg > 0 else "SELL"
                signals.append({"symbol": sym, "direction": direction, "quantity": 100})
        return signals

    console.print("[yellow]Running backtest (this may take a minute)...[/]")
    bt = Backtester(initial_capital=100_000)
    bt.load_data(price_data)
    result = bt.run(momentum_strategy)
    return result.get("metrics", {})


def _extract_core_metrics(metrics: dict) -> dict:
    """Extract the 4 core metrics from a full metrics dict."""
    return {
        "annual_return_pct": metrics.get("annual_return_pct", 0.0),
        "sharpe_ratio": metrics.get("sharpe_ratio", 0.0),
        "max_drawdown_pct": metrics.get("max_drawdown_pct", 0.0),
        "win_rate_pct": metrics.get("win_rate_pct") or metrics.get("win_rate", 0.0),
    }


@benchmark_app.command(name="run")
def benchmark_run(
    label: Optional[str] = typer.Option(None, help="Optional label for this baseline"),
):
    """Run a 1-year backtest and save as the performance baseline.

    Saves 4 core metrics: annual_return, sharpe_ratio, max_drawdown, win_rate.
    """
    console.print(Panel.fit(
        "[bold cyan]FinAgent Performance Baseline — v0.1.1[/]\n"
        "Running 1-year backtest to establish baseline metrics.",
        title="Benchmark"
    ))

    metrics = _run_backtest_1year()
    if not metrics:
        console.print("[red]Backtest failed — no baseline saved.[/]")
        raise typer.Exit(1)

    core = _extract_core_metrics(metrics)

    # Build baseline record
    baseline = {
        "version": "v0.1.1",
        "label": label or f"Baseline {date.today().isoformat()}",
        "date": date.today().isoformat(),
        "metrics": core,
        "full_metrics": {k: v for k, v in metrics.items()
                         if isinstance(v, (int, float, str, bool))},
    }

    BASELINE_DIR.mkdir(parents=True, exist_ok=True)
    with open(BASELINE_FILE, "w", encoding="utf-8") as f:
        json.dump(baseline, f, indent=2, ensure_ascii=False, default=str)

    # Display
    table = Table(title="Baseline Metrics (v0.1.1)")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")
    table.add_row("Annual Return", f"{core['annual_return_pct']:.2f}%")
    table.add_row("Sharpe Ratio", f"{core['sharpe_ratio']:.3f}")
    table.add_row("Max Drawdown", f"{core['max_drawdown_pct']:.2f}%")
    table.add_row("Win Rate", f"{core['win_rate_pct']:.1f}%")
    console.print(table)
    console.print(f"\n[green]Baseline saved to {BASELINE_FILE}[/]")


@benchmark_app.command(name="compare")
def benchmark_compare(
    run_first: bool = typer.Option(False, "--run", help="Run a fresh backtest before comparing"),
):
    """Compare current performance against the baseline.

    Uses the iron rule: if new Sharpe < baseline Sharpe × 0.95, reject.
    """
    if not BASELINE_FILE.exists():
        console.print("[red]No baseline found. Run 'finagent benchmark run' first.[/]")
        raise typer.Exit(1)

    with open(BASELINE_FILE, "r", encoding="utf-8") as f:
        baseline = json.load(f)

    base_metrics = baseline["metrics"]

    if run_first:
        console.print("[yellow]Running fresh backtest for comparison...[/]")
        new_metrics = _run_backtest_1year()
        if not new_metrics:
            console.print("[red]Backtest failed.[/]")
            raise typer.Exit(1)
        new_core = _extract_core_metrics(new_metrics)
    else:
        # Quick comparison: just load baseline and show thresholds
        console.print("[dim]Use --run to execute a fresh backtest for comparison.[/]")
        new_core = None

    # ── Display baseline ──
    table = Table(title=f"Baseline: {baseline.get('label', 'v0.1.1')}")
    table.add_column("Metric", style="cyan")
    table.add_column("Baseline", style="green")
    table.add_column("Threshold", style="yellow")
    table.add_column("Status", style="bold")

    sharpe_base = base_metrics["sharpe_ratio"]
    dd_base = base_metrics["max_drawdown_pct"]

    rows = [
        ("Annual Return", f"{base_metrics['annual_return_pct']:.2f}%", "—", "—"),
        ("Sharpe Ratio", f"{sharpe_base:.3f}",
         f"> {sharpe_base * SHARPE_REJECTION_RATIO:.3f}", "✅ BASELINE"),
        ("Max Drawdown", f"{dd_base:.2f}%",
         f"< {dd_base * DRAWDOWN_WORSEN_THRESHOLD:.2f}%", "✅ BASELINE"),
        ("Win Rate", f"{base_metrics['win_rate_pct']:.1f}%", "—", "—"),
    ]

    for metric, base_val, threshold, status in rows:
        table.add_row(metric, base_val, threshold, status)

    console.print(table)

    # ── Compare if new results available ──
    if new_core:
        console.print("\n[bold]Comparison Results:[/]")

        new_sharpe = new_core["sharpe_ratio"]
        new_dd = new_core["max_drawdown_pct"]

        sharpe_pass = new_sharpe >= sharpe_base * SHARPE_REJECTION_RATIO
        dd_pass = new_dd <= dd_base * DRAWDOWN_WORSEN_THRESHOLD

        comp_table = Table(title="New vs Baseline")
        comp_table.add_column("Metric")
        comp_table.add_column("Baseline")
        comp_table.add_column("New")
        comp_table.add_column("Δ")
        comp_table.add_column("Verdict")

        for key, label in [("annual_return_pct", "Annual Return"),
                           ("sharpe_ratio", "Sharpe"),
                           ("max_drawdown_pct", "Max Drawdown"),
                           ("win_rate_pct", "Win Rate")]:
            b = base_metrics[key]
            n = new_core[key]
            delta = n - b
            if key == "sharpe_ratio":
                verdict = "✅ PASS" if sharpe_pass else "❌ REJECT"
            elif key == "max_drawdown_pct":
                verdict = "✅ PASS" if dd_pass else "⚠ WARN"
            else:
                verdict = "—"
            comp_table.add_row(
                label, f"{b:.2f}" if key != "sharpe_ratio" else f"{b:.3f}",
                f"{n:.2f}" if key != "sharpe_ratio" else f"{n:.3f}",
                f"{delta:+.2f}" if key != "sharpe_ratio" else f"{delta:+.3f}",
                verdict,
            )

        console.print(comp_table)

        # ── Iron Rule ──
        if not sharpe_pass:
            console.print(Panel.fit(
                f"[bold red]IRON RULE VIOLATED[/]\n"
                f"New Sharpe ({new_sharpe:.3f}) < 95% of baseline "
                f"({sharpe_base * SHARPE_REJECTION_RATIO:.3f})\n"
                f"Strategy change REJECTED — performance degraded.",
                title="REJECTED"
            ))
        elif dd_pass:
            console.print(Panel.fit(
                "[bold green]All checks passed — strategy change approved.[/]",
                title="APPROVED"
            ))
        else:
            console.print(Panel.fit(
                "[bold yellow]Drawdown warning — review before proceeding.[/]",
                title="WARNING"
            ))


@benchmark_app.command(name="status")
def benchmark_status():
    """Show the current baseline status."""
    if not BASELINE_FILE.exists():
        console.print("[red]No baseline found. Run 'finagent benchmark run' first.[/]")
        return

    with open(BASELINE_FILE, "r", encoding="utf-8") as f:
        baseline = json.load(f)

    console.print(f"[bold]Baseline:[/] {baseline.get('label', 'unknown')}")
    console.print(f"[bold]Date:[/] {baseline.get('date', 'unknown')}")
    console.print(f"[bold]Version:[/] {baseline.get('version', 'unknown')}")

    table = Table(title="Core Metrics")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")
    for key, label in CORE_METRICS:
        val = baseline["metrics"].get(key, 0)
        table.add_row(label, f"{val}")
    console.print(table)


def register_commands(parent_app):
    """Register benchmark commands on the parent Typer app."""
    parent_app.add_typer(benchmark_app, name="benchmark")
