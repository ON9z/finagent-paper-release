"""AI Agent CLI commands."""

from datetime import date, datetime
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

console = Console()


def register_commands(agent_app: typer.Typer):
    """Register all agent commands."""

    @agent_app.command(name="briefing")
    def agent_briefing(
        target_date: Optional[str] = typer.Option(None, "--date", "-d", help="Briefing date"),
        output: Optional[str] = typer.Option(None, "--output", "-o", help="Output file path"),
    ):
        """Generate daily market briefing via LLM."""
        from src.agent.briefing import BriefingGenerator
        from src.agent.llm_client import LLMClient

        if target_date:
            dt = datetime.strptime(target_date, "%Y-%m-%d").date()
        else:
            dt = date.today()

        console.print(f"[bold cyan]Daily Briefing[/bold cyan] — {dt}")

        try:
            llm = LLMClient()
            gen = BriefingGenerator(llm)
        except Exception:
            gen = BriefingGenerator()  # Data-only mode

        briefing = gen.generate(target_date=dt)

        if output:
            with open(output, "w", encoding="utf-8") as f:
                f.write(briefing)
            console.print(f"[green]Briefing saved to {output}[/green]")
        else:
            console.print(Panel(briefing[:2000], title="Market Briefing"))
            if len(briefing) > 2000:
                console.print(f"[dim]... ({len(briefing)} chars total)[/dim]")

    @agent_app.command(name="recommend")
    def agent_recommend(
        regime_aware: bool = typer.Option(True, "--regime-aware/--no-regime", help="Consider market regime"),
        top: int = typer.Option(5, "--top", "-n", help="Number of recommendations"),
    ):
        """Get AI trading recommendations."""
        from src.agent.strategist import Strategist

        console.print("[bold cyan]Strategy Recommendations[/bold cyan]")

        strategist = Strategist()
        result = strategist.recommend(
            market_context={},
            regime="RANGING",
            top_n=top,
        )

        console.print(f"[bold]Risk Level:[/bold] {result['risk_level']}")
        console.print(f"[bold]Confidence:[/bold] {result['confidence']:.2f}")

        if result["reasoning"]:
            console.print(Panel(result["reasoning"][:500], title="Analysis"))

        if result["recommendations"]:
            table = Table(title="Recommendations")
            table.add_column("#", style="dim")
            table.add_column("Symbol", style="cyan")
            table.add_column("Direction")
            table.add_column("Strategy")
            table.add_column("Score", justify="right")

            for i, rec in enumerate(result["recommendations"], 1):
                dir_color = "green" if rec.get("direction") == "BUY" else "red"
                table.add_row(
                    str(i),
                    rec.get("symbol", ""),
                    f"[{dir_color}]{rec.get('direction', '')}[/{dir_color}]",
                    rec.get("strategy_name", ""),
                    f"{rec.get('combined_score', 0):.3f}",
                )

            console.print(table)
        else:
            console.print("[dim]No recommendations meeting confidence threshold.[/dim]")

    @agent_app.command(name="decide")
    def agent_decide(
        target_date: Optional[str] = typer.Option(None, "--date", "-d", help="Decision date"),
        dry_run: bool = typer.Option(False, "--dry-run", help="Analyze only, no execution"),
    ):
        """Run full AI decision cycle."""
        from src.agent.orchestrator import AgentOrchestrator

        console.print("[bold cyan]Agent Decision Cycle[/bold cyan]")

        agent = AgentOrchestrator()
        stages = ["observe", "analyze", "think", "decide"]
        if not dry_run:
            stages += ["act", "reflect", "brief"]

        result = agent.run_daily_cycle(stages=stages)

        for stage, data in result.items():
            if stage == "date":
                continue
            if isinstance(data, dict):
                status = data.get("status", data.get("signal_count", ""))
                console.print(f"  [{stage}] {status}")

        console.print(f"\n[green]Decision cycle complete for {result.get('date', 'N/A')}[/green]")

    @agent_app.command(name="reflect")
    def agent_reflect(
        period: str = typer.Option("weekly", "--period", "-p", help="Reflection period (daily/weekly/monthly)"),
    ):
        """Review past decisions and extract lessons."""
        from src.agent.memory import AgentMemory

        console.print(f"[bold cyan]Agent Reflection[/bold cyan] — {period}")

        memory = AgentMemory()
        memories = memory.get_recent(limit=50)

        # Categorize
        by_category = {}
        for m in memories:
            cat = m.get("category", "unknown")
            if cat not in by_category:
                by_category[cat] = 0
            by_category[cat] += 1

        table = Table(title="Memory Overview")
        table.add_column("Category", style="cyan")
        table.add_column("Count", justify="right", style="green")

        for cat, count in sorted(by_category.items()):
            table.add_row(cat, str(count))

        console.print(table)
        console.print(f"\n[bold]Total memories:[/bold] {len(memories)}")

        # Show recent important lessons
        important = [m for m in memories if m.get("importance", 0) > 0.6][:5]
        if important:
            console.print("\n[bold]Key Lessons:[/bold]")
            for m in important:
                console.print(f"  • {m.get('content', '')[:100]}")

    @agent_app.command(name="memory")
    def agent_memory_list(
        category: Optional[str] = typer.Option(None, "--category", "-c", help="Memory category"),
        limit: int = typer.Option(20, "--limit", "-n", help="Number of memories"),
        search: Optional[str] = typer.Option(None, "--search", "-s", help="Semantic search query"),
    ):
        """View and search agent memories."""
        from src.agent.memory import AgentMemory

        memory = AgentMemory()

        if search:
            console.print(f"[bold cyan]Memory Search:[/bold cyan] {search}")
            results = memory.recall(search, top_k=limit, category=category)

            for r in results:
                sim_color = "green" if r.get("similarity", 0) > 0.5 else "yellow"
                console.print(
                    f"  [{sim_color}]{r.get('similarity', 0):.3f}[/{sim_color}] "
                    f"[{r.get('category', '')}] {r.get('content', '')[:80]}"
                )
        else:
            memories = memory.get_recent(limit=limit, category=category)

            for m in memories:
                console.print(
                    f"  [{m.get('category', '')}] {m.get('content', '')[:100]}"
                )
