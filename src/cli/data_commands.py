"""Data pipeline CLI commands."""

from datetime import date, datetime
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn

console = Console()


def register_commands(data_app: typer.Typer):
    """Register all data commands on the data Typer app."""

    @data_app.command(name="fetch")
    def data_fetch(
        target_date: Optional[str] = typer.Option(
            None, "--date", "-d",
            help="Target date YYYY-MM-DD (default: latest trading day)"
        ),
        stocks: bool = typer.Option(False, "--stocks", help="Fetch stock data"),
        indices: bool = typer.Option(False, "--indices", help="Fetch index data"),
        funds: bool = typer.Option(False, "--funds", help="Fetch fund data"),
        northbound: bool = typer.Option(False, "--northbound", help="Fetch northbound flow"),
        margin: bool = typer.Option(False, "--margin", help="Fetch margin trading"),
        dragon_tiger: bool = typer.Option(False, "--dragon-tiger", help="Fetch dragon tiger list"),
        all_data: bool = typer.Option(False, "--all", "-a", help="Fetch all data"),
    ):
        """Fetch market data into the local database."""
        from src.data.pipeline import DailyPipeline
        from src.utils.calendar import get_calendar

        cal = get_calendar()

        if target_date:
            dt = datetime.strptime(target_date, "%Y-%m-%d").date()
        else:
            dt = cal.most_recent_trading_day()

        console.print(f"[bold cyan]Data Fetch[/bold cyan] for {dt}")

        pipeline = DailyPipeline()

        # Determine which stages to run
        stages = []
        if all_data or stocks or indices or funds:
            stages.append("market_data")
        if all_data or northbound or margin or dragon_tiger:
            stages.append("money_flow")
        if all_data:
            stages.append("news")
            stages.append("policy")

        if not stages:
            stages = ["market_data", "money_flow"]

        with Progress(
            SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Fetching data...", total=None)
            try:
                result = pipeline.run(target_date=dt, stages=stages)
            except (ValueError, ConnectionError, TimeoutError, OSError) as e:
                console.print(f"[red]Error: {e}[/red]")
                return

        # Display results
        table = Table(title="Fetch Results")
        table.add_column("Stage", style="cyan")
        table.add_column("Result", style="green")

        for stage_key, stage_result in result.items():
            if stage_key in ("elapsed_seconds", "date"):
                continue
            if isinstance(stage_result, dict):
                for k, v in stage_result.items():
                    table.add_row(f"{stage_key}.{k}", str(v))
            else:
                table.add_row(stage_key, str(stage_result))

        table.add_row("Total time", f"{result.get('elapsed_seconds', 'N/A')}s")
        console.print(table)

    @data_app.command(name="status")
    def data_status():
        """Show data freshness across all tables."""
        from src.data.storage.database import get_db_stats
        stats = get_db_stats()

        console.print(f"[bold]Database:[/bold] {stats.get('database_path', 'N/A')}")
        console.print(f"[bold]Size:[/bold] {stats.get('file_size_mb', 'N/A')} MB")

        table = Table(title="Table Row Counts")
        table.add_column("Table", style="cyan")
        table.add_column("Rows", style="green", justify="right")

        for tbl, count in sorted(stats.get("tables", {}).items()):
            color = "green" if count > 0 else "dim"
            table.add_row(tbl, f"[{color}]{count}[/{color}]")

        console.print(table)

    @data_app.command(name="clean")
    def data_clean(
        days: int = typer.Option(30, "--days", "-d", help="Keep data from last N days"),
        confirm: bool = typer.Option(False, "--confirm", "-y", help="Skip confirmation"),
    ):
        """Clean old data from the database."""
        if not confirm:
            console.print("[yellow]Use --confirm to actually clean data[/yellow]")
            console.print(f"Would keep data from last {days} days")
            return

        console.print(f"[yellow]Data cleaning not yet implemented. Would keep last {days} days.[/yellow]")
