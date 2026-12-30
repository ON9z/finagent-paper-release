"""News CLI commands."""

from datetime import date, datetime
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

console = Console()


def register_commands(news_app: typer.Typer):
    """Register all news commands on the news Typer app."""

    @news_app.command(name="scrape")
    def news_scrape(
        sources: Optional[str] = typer.Option(
            None, "--sources",
            help="News sources: eastmoney,sina,cls (default: all)"
        ),
        max_articles: int = typer.Option(200, "--max", "-m", help="Max articles per source"),
        analyze: bool = typer.Option(True, "--analyze/--no-analyze", help="Run NLP analysis after scraping"),
    ):
        """Scrape financial news from configured sources."""
        from src.data.news.scraper import scrape_all_sources
        from src.data.news.nlp_pipeline import deduplicate_articles

        source_list = sources.split(",") if sources else None
        console.print(f"[bold cyan]News Scraping[/bold cyan] sources={source_list or 'all'}")

        with console.status("Scraping news..."):
            articles = scrape_all_sources(sources=source_list, max_per_source=max_articles)

        console.print(f"[green]Scraped {len(articles)} articles[/green]")

        if articles:
            table = Table(title="Recent Articles")
            table.add_column("#", style="dim")
            table.add_column("Source", style="cyan")
            table.add_column("Title", style="white")
            table.add_column("Time", style="dim")

            for i, a in enumerate(articles[:15], 1):
                pub_time = a.get("publish_time", "")
                if isinstance(pub_time, datetime):
                    pub_time = pub_time.strftime("%m-%d %H:%M")
                table.add_row(
                    str(i),
                    a.get("source", ""),
                    a.get("title", "")[:60],
                    str(pub_time),
                )

            console.print(table)

    @news_app.command(name="analyze")
    def news_analyze(
        target_date: Optional[str] = typer.Option(None, "--date", "-d", help="Date to analyze"),
        limit: int = typer.Option(100, "--limit", "-n", help="Max articles to analyze"),
    ):
        """Run NLP analysis on scraped news."""
        from src.data.news.nlp_pipeline import (
            segment_text, extract_keywords, extract_entities, detect_category,
        )
        from src.data.news.sentiment import analyze_sentiment_rule

        console.print(f"[bold cyan]News Analysis[/bold cyan]")
        console.print("[yellow]Analyzing recent articles (scrape first with 'finagent news scrape')[/yellow]")

        # This would normally query the DB for unanalyzed articles
        console.print("Use [bold]finagent news scrape[/bold] to get fresh articles with analysis")

    @news_app.command(name="policy")
    def news_policy(
        days: int = typer.Option(7, "--days", "-d", help="Look back N days"),
        department: Optional[str] = typer.Option(None, "--dept", help="Filter by department"),
    ):
        """Show recent policy events."""
        from src.data.storage.repositories import PolicyRepo

        console.print(f"[bold cyan]Policy Events[/bold cyan] (last {days} days)")

        with PolicyRepo() as repo:
            if department:
                events = repo.get_by_department(department, limit=50)
            else:
                events = repo.get_recent(days=days)

        if not events:
            console.print("[dim]No policy events found. Run 'finagent news scrape' first.[/dim]")
            return

        table = Table(title="Recent Policy Events")
        table.add_column("Date", style="cyan")
        table.add_column("Department", style="yellow")
        table.add_column("Title", style="white")
        table.add_column("Impact", style="magenta")

        for e in events[:20]:
            impact_str = f"{e.impact_score:+.1f}" if e.impact_score else "0.0"
            color = "green" if (e.impact_score or 0) > 0 else "red"
            table.add_row(
                str(e.publish_date) if e.publish_date else "",
                e.department or "",
                (e.title or "")[:50],
                f"[{color}]{impact_str}[/{color}]",
            )

        console.print(table)
