"""Simulation CLI commands."""

from datetime import date, datetime
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

console = Console()


def register_commands(sim_app: typer.Typer):
    """Register all simulation commands."""

    @sim_app.command(name="run")
    def sim_run(
        target_date: Optional[str] = typer.Option(None, "--date", "-d", help="Trading date"),
        portfolio_name: str = typer.Option("main_paper", "--portfolio", "-p", help="Portfolio name"),
    ):
        """Execute one day of paper trading."""
        console.print(f"[bold cyan]Paper Trading[/bold cyan] — {portfolio_name}")
        console.print("[yellow]Simulation run — processes pending orders and updates portfolio.[/yellow]")
        console.print("Full integration with agent decisions coming in M4.")

    @sim_app.command(name="backtest")
    def sim_backtest(
        strategy: str = typer.Option("momentum", "--strategy", "-s", help="Strategy name"),
        start: Optional[str] = typer.Option(None, "--start", help="Start date YYYY-MM-DD"),
        end: Optional[str] = typer.Option(None, "--end", help="End date YYYY-MM-DD"),
        capital: float = typer.Option(1_000_000, "--capital", "-c", help="Initial capital"),
    ):
        """Run strategy backtest."""
        from src.simulation.backtester import Backtester

        console.print(f"[bold cyan]Backtest[/bold cyan] — {strategy}")

        if start:
            start_date = datetime.strptime(start, "%Y-%m-%d").date()
        else:
            start_date = date.today().replace(year=date.today().year - 1)

        if end:
            end_date = datetime.strptime(end, "%Y-%m-%d").date()
        else:
            end_date = date.today()

        console.print(f"Period: {start_date} to {end_date}")
        console.print(f"Capital: {capital:,.0f} CNY")

        console.print("[yellow]Backtesting requires historical data. Run 'finagent data fetch --stocks' first.[/yellow]")
        console.print("[yellow]Strategy signal generation coming in M4 (AI Agent).[/yellow]")

    @sim_app.command(name="portfolio")
    def sim_portfolio(
        name: str = typer.Option("main_paper", "--name", "-n", help="Portfolio name"),
        detailed: bool = typer.Option(False, "--detailed", "-d", help="Detailed view"),
    ):
        """View paper trading portfolio."""
        from src.data.storage.repositories import PortfolioRepo

        console.print(f"[bold cyan]Paper Portfolio[/bold cyan] — {name}")

        with PortfolioRepo() as repo:
            portfolio = repo.get_active()
            if not portfolio:
                console.print("[yellow]No active portfolio. Creating one...[/yellow]")
                portfolio = repo.create_portfolio(name, 1_000_000)

            positions = repo.get_positions(portfolio.id)

        # Summary
        total_market_value = sum(
            (p.market_value or 0) for p in positions
        )
        total_value = portfolio.cash + total_market_value

        console.print(Panel.fit(
            f"Cash: [green]{portfolio.cash:,.2f}[/green] CNY\n"
            f"Positions Value: [cyan]{total_market_value:,.2f}[/cyan] CNY\n"
            f"Total Value: [bold yellow]{total_value:,.2f}[/bold yellow] CNY\n"
            f"Return: {(total_value / portfolio.initial_capital - 1) * 100:.2f}%",
            title="Portfolio Summary"
        ))

        if positions:
            # Look up stock names
            from src.data.storage.database import get_session
            from src.data.storage.models import Stock
            s = get_session()
            name_map = {}
            for p in positions:
                st = s.get(Stock, p.symbol)
                name_map[p.symbol] = st.name if st else p.symbol
            s.close()

            table = Table(title="Positions")
            table.add_column("名称", style="cyan")
            table.add_column("代码", style="dim")
            table.add_column("持仓", justify="right")
            table.add_column("成本", justify="right")
            table.add_column("现价", justify="right")
            table.add_column("市值", justify="right")
            table.add_column("盈亏", justify="right")
            table.add_column("盈亏%", justify="right")

            for p in positions:
                pnl = (p.unrealized_pnl or 0)
                pnl_pct = (pnl / (p.avg_cost * p.total_qty) * 100) if p.avg_cost and p.total_qty else 0
                pnl_color = "green" if pnl > 0 else "red" if pnl < 0 else "dim"

                table.add_row(
                    name_map.get(p.symbol, p.symbol),
                    p.symbol,
                    f"{p.total_qty:,.0f}股",
                    f"{p.avg_cost:.2f}" if p.avg_cost else "N/A",
                    f"{p.current_price:.2f}" if p.current_price else "N/A",
                    f"{p.market_value:,.0f}" if p.market_value else "N/A",
                    f"[{pnl_color}]{pnl:,.0f}[/{pnl_color}]",
                    f"[{pnl_color}]{pnl_pct:.1f}%[/{pnl_color}]",
                )

            console.print(table)
        else:
            console.print("[dim]No positions. Portfolio is empty.[/dim]")

    @sim_app.command(name="metrics")
    def sim_metrics(
        portfolio_name: str = typer.Option("main_paper", "--portfolio", "-p", help="Portfolio name"),
        days: int = typer.Option(90, "--days", "-d", help="Lookback days"),
    ):
        """Show portfolio performance metrics."""
        from src.data.storage.repositories import PortfolioRepo

        console.print(f"[bold cyan]Performance Metrics[/bold cyan] — last {days} days")

        with PortfolioRepo() as repo:
            portfolio = repo.get_active()
            if not portfolio:
                console.print("[red]No portfolio found. Create one first.[/red]")
                return

            end = date.today()
            from datetime import timedelta as td
            start = end - td(days=days)
            snapshots = repo.get_snapshots(portfolio.id, start, end)

        if not snapshots:
            console.print("[yellow]No snapshot data. Run paper trading first.[/yellow]")
            return

        import pandas as pd
        df = pd.DataFrame([{
            "date": s.date,
            "total_value": s.total_value,
            "daily_pnl": s.daily_pnl or 0,
            "daily_return": s.daily_return or 0,
        } for s in snapshots])

        from src.simulation.metrics import compute_all_metrics
        df["daily_return"] = df["total_value"].pct_change().fillna(0)
        metrics = compute_all_metrics(df, pd.DataFrame(), portfolio.initial_capital)

        # Display key metrics
        table = Table(title="Key Metrics")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")

        key_metrics = [
            ("Total Return", f"{metrics.get('total_return_pct', 0):.2f}%"),
            ("Annual Return", f"{metrics.get('annual_return_pct', 0):.2f}%"),
            ("Annual Volatility", f"{metrics.get('annual_volatility_pct', 0):.2f}%"),
            ("Sharpe Ratio", f"{metrics.get('sharpe_ratio', 0):.3f}"),
            ("Sortino Ratio", f"{metrics.get('sortino_ratio', 0):.3f}"),
            ("Max Drawdown", f"{metrics.get('max_drawdown_pct', 0):.2f}%"),
            ("Calmar Ratio", f"{metrics.get('calmar_ratio', 0):.3f}"),
            ("Win Days", f"{metrics.get('win_days_pct', 0):.1f}%"),
            ("Best Day", f"{metrics.get('best_day_pct', 0):.2f}%"),
            ("Worst Day", f"{metrics.get('worst_day_pct', 0):.2f}%"),
        ]

        for name, value in key_metrics:
            table.add_row(name, value)

        console.print(table)
