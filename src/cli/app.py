"""FinAgent CLI — Main entry point with all command groups.

Usage:
    finagent --help
    finagent data fetch --stocks
    finagent sim run
    finagent agent briefing
    finagent schedule run-daily
"""

from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(
    name="finagent",
    help="Chinese Financial Market AI Agent",
    add_completion=True,
)

console = Console()

FALLBACK_VERSION = "0.2.6"


def _package_version() -> str:
    """Installed distribution version, falling back to FALLBACK_VERSION from a source tree."""
    try:
        from importlib.metadata import version as _dist_version
        return _dist_version("finagent")
    except Exception:
        return FALLBACK_VERSION

# --- Subcommand groups ---
data_app = typer.Typer(help="Data pipeline: fetch, clean, view market data")
app.add_typer(data_app, name="data")

news_app = typer.Typer(help="News: scrape, analyze sentiment, policy tracking")
app.add_typer(news_app, name="news")

sim_app = typer.Typer(help="Simulation: paper trading, backtesting, portfolio")
app.add_typer(sim_app, name="sim")

analyze_app = typer.Typer(help="Analysis: technical indicators, regime, screening")
app.add_typer(analyze_app, name="analyze")

agent_app = typer.Typer(help="AI Agent: briefing, strategy, decisions, memory")
app.add_typer(agent_app, name="agent")

db_app = typer.Typer(help="Database: init, backup, status")
app.add_typer(db_app, name="db")

schedule_app = typer.Typer(help="Scheduler: daily pipeline, daemon")
app.add_typer(schedule_app, name="schedule")

# Register real command implementations
from src.cli.data_commands import register_commands as register_data_commands
from src.cli.news_commands import register_commands as register_news_commands
from src.cli.analyze_commands import register_commands as register_analyze_commands
from src.cli.sim_commands import register_commands as register_sim_commands
from src.cli.agent_commands import register_commands as register_agent_commands
from src.cli.db_commands import register_commands as register_db_commands
from src.cli.benchmark_commands import register_commands as register_benchmark_commands
register_data_commands(data_app)
register_news_commands(news_app)
register_analyze_commands(analyze_app)
register_sim_commands(sim_app)
register_agent_commands(agent_app)
register_db_commands(db_app)
register_benchmark_commands(app)


# ============================================================
# Schedule commands (inline — depend directly on pipeline)
# ============================================================

@schedule_app.command(name="run-daily")
def schedule_run_daily(
    target_date: Optional[str] = typer.Option(None, "--date", "-d", help="Target date (default: latest trading day)"),
):
    """Execute full daily pipeline: data -> analyze -> agent -> sim -> brief.

    ⚠⚠ **这是一个【保留的手工入口】，不是自动路径**（账本 `A65`，2026-09-24 登记）：
    2026-09-09 用户拍板把 `FinAgent_PreMarket` / `_PostMarket` / `_NightLearn` 三个计划任务
    **全部 Disable** ⇒ 自动调度已退役，**但本入口仍在代码里**（退役只落到【调度】层，没落到【入口】层）：
    任何人手工跑一次 `python -m src.main schedule run-daily` 都会**复活整条流水线**，
    并与 `web_server` 的**进程内 `TradingScheduler` 重复**（正是 2026-09-09 修掉的双调度）。

    ⭐ **至今没出事的机制是「没有任何调度器指向它」** —— ⚠ 那是**被一个默认值挡着**（准则 20），
    ⛔ 不是「这件事安全」。⇒ 手工跑之前请先确认：当前该不该由 CLI 再跑一遍（而不是进程内调度器）。
    ⚠ 本条只**登记既成事实**（`CLAUDE.md` 也写着「手动跑仍可用」）；三选一的**处置**仍待用户裁（`A65`）。
    """
    from datetime import datetime
    from src.data.pipeline import DailyPipeline
    from src.utils.calendar import get_calendar

    cal = get_calendar()
    if target_date:
        dt = datetime.strptime(target_date, "%Y-%m-%d").date()
    else:
        dt = cal.most_recent_trading_day()

    # Prevent duplicate runs: 按时段(盘前pre/盘后post)分别标记, 盘后能重新生成 evening 简报
    from pathlib import Path
    from src.utils.config_loader import get_data_dir
    marker_dir = get_data_dir()
    marker_dir.mkdir(parents=True, exist_ok=True)
    from datetime import datetime as _dt, time as _t
    _session = "post" if _dt.now().time() >= _t(15, 0) else "pre"
    marker = marker_dir / f".pipeline_done_{dt}_{_session}"
    if marker.exists():
        console.print(f"[yellow]Daily pipeline already completed for {dt} ({_session}). Skipping.[/yellow]")
        console.print(f"[dim]Delete {marker} to force re-run.[/dim]")
        return

    console.print(f"[bold cyan]===== FinAgent Daily Pipeline: {dt} =====[/bold cyan]")

    # Stage 1: Market Snapshot + Store to DB for simulation
    console.print("\n[bold]Stage 1: Market Snapshot + Store[/bold]")
    try:
        from src.data.sources.sina_client import SinaClient
        from src.data.storage.database import get_session
        from src.data.storage.models import StockDaily, IndexDaily
        sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
        # Broad market snapshot for training data
        stocks_etfs = [
            "000001","600519","000858","300750","601318","600036","000333","002415",
            "601012","600809","000651","603259","300059","688981","601166","000002",
            "600276","601888","002594","300015","000568","600887","002475","300124",
            "600030","000063","601398","600900","000725","300274","600585","000338",
            "510050","510300","510500","159919","159915","588000","513100","512880",
        ]
        quotes = sc.get_stock_quotes(stocks_etfs)
        indices = sc.get_index_quotes(["000001","399001","399006"])

        # Store as today's data for simulation training
        session = get_session()
        try:
            stored = 0
            for _, r in quotes.iterrows():
                try:
                    code = str(r["code"])
                    from sqlalchemy import select as sql_select
                    existing = session.execute(
                        sql_select(StockDaily).where(
                            StockDaily.code == code, StockDaily.date == dt
                        )
                    ).scalars().first()
                    if not existing:
                        _close = float(r.get("price", 0) or 0)
                        if _close <= 0:
                            continue  # 盘前未开盘, 跳过 close=0 的脏数据(避免 change_pct=-100 污染训练库)
                        sd = StockDaily(
                            code=code, date=dt,
                            open=float(r.get("open", 0)), high=float(r.get("high", 0)),
                            low=float(r.get("low", 0)), close=_close,
                            pre_close=float(r.get("prev_close", 0)),
                            volume=float(r.get("volume", 0)), amount=float(r.get("amount", 0)),
                            change_pct=float(r.get("change_pct", 0)),
                        )
                        session.add(sd); stored += 1
                except Exception: continue
            session.commit()
        finally:
            session.close()
        console.print(f"  Quotes: {len(quotes)} | Stored: {stored} | Indices: {len(indices)}")
    except Exception as e:
        console.print(f"  [yellow]Snapshot: {e}[/yellow]")

    # Stage 2: Market Data Snapshot (data-only, no LLM cost)
    console.print("\n[bold]Stage 2: Market Summary[/bold]")
    try:
        from src.agent.briefing import BriefingGenerator
        gen = BriefingGenerator()  # No LLM → free
        briefing = gen.generate(target_date=dt,
            regime="数据分析中", sentiment="neutral",
            index_data=f"已获取{len(quotes)}只股票+{len(indices)}个指数实时行情",
        )
        gen.save_briefing(briefing, dt)
        console.print(f"  Market snapshot saved ({len(briefing)} chars)")
    except Exception as e:
        console.print(f"  [yellow]Summary: {e}[/yellow]")

    # Stage 3: Market Learning → STORE into memory
    console.print("\n[bold]Stage 3: Market Learning[/bold]")
    try:
        from src.agent.sina_learner import SinaLearner
        from src.agent.memory import AgentMemory
        sl = SinaLearner(cache_enabled=False)
        report = sl.daily_learning_report()
        insights = report.get('synthesized_insights', [])
        console.print(f"  Insights: {len(insights)} extracted")
        for i in insights[:3]:
            console.print(f"    - {i}")
        # Store top insights into memory for cumulative learning
        if insights:
            mem = AgentMemory()
            for insight in insights[:5]:
                mem.remember(
                    category="market_observation",
                    content=insight,
                    importance=0.5,
                    date=str(dt),
                )
            console.print(f"  Stored {min(5, len(insights))} insights to memory")
    except Exception as e:
        console.print(f"  [yellow]Learning: {e}[/yellow]")

    # Stage 4: AI Think + Decide (simulated trading)
    console.print("\n[bold]Stage 4: AI Decision & Simulation[/bold]")
    try:
        from src.agent.llm_client import LLMClient
        from src.agent.orchestrator import AgentOrchestrator
        agent = AgentOrchestrator()
        cycle = agent.run_daily_cycle(target_date=dt, stages=["observe", "analyze", "think", "decide", "act", "reflect", "brief"])
        decisions = cycle.get("decide", {})
        reflections = cycle.get("reflect", {})
        n_signals = decisions.get("signal_count", 0)
        n_lessons = reflections.get("lessons_learned", 0)
        console.print(f"  Signals: {n_signals} | Lessons: {n_lessons}")
        if n_signals > 0:
            recs = decisions.get("recommendations", {}).get("recommendations", [])[:3]
            for r in recs:
                console.print(f"    - {r.get('symbol','')} {r.get('direction','')} ({r.get('strategy_name','')})")
    except Exception as e:
        console.print(f"  [yellow]Decision: {e}[/yellow]")

    # Stage 5: Memory consolidation (weekly, Friday)
    if dt.weekday() == 4:
        console.print("\n[bold]Stage 5: Weekly Consolidation[/bold]")
        try:
            from src.agent.memory import AgentMemory
            from src.agent.llm_client import LLMClient
            mem = AgentMemory()
            llm = LLMClient(provider="deepseek")
            result = mem.consolidate_weekly(llm_client=llm)
            console.print(f"  Week memories: {result.get('week_memories',0)} | Consolidated wisdom saved")
        except Exception as e:
            console.print(f"  [yellow]Consolidation: {e}[/yellow]")

    # Stage 6: Real trading data — learn from actual market participants
    console.print("\n[bold]Stage 6: Trade Learning (实战数据)[/bold]")
    try:
        from src.agent.trade_learner import TradeLearner
        tl = TradeLearner()
        result = tl.learn_and_store()
        if result["dragon_tiger"] > 0:
            console.print(f"  龙虎榜: {result['dragon_tiger']}只机构活跃股")
        if abs(result.get("northbound_net", 0)) > 0:
            direction = "流入" if result["northbound_net"] > 0 else "流出"
            console.print(f"  北向资金: {direction}{abs(result['northbound_net']):.0f}亿")
        if result["insights"]:
            for ins in result["insights"][:3]:
                console.print(f"  {ins}")
    except Exception as e:
        console.print(f"  [dim]Trade learning: {e}[/dim]")

    # Stage 7: News learning + 落库(新闻/情绪/政策)
    console.print("\n[bold]Stage 7: News Learning[/bold]")
    try:
        from src.data.pipeline import DailyPipeline
        from src.data.news.nlp_pipeline import extract_keywords, is_disclosure_filing
        from src.agent.memory import AgentMemory

        # 落库新闻 + 情绪 + 政策事件（URL 去重，重复运行自动跳过）
        pipeline = DailyPipeline()
        try:
            news_result = pipeline.fetch_and_analyze_news()
        finally:
            pipeline.close()
        n_articles = news_result.get("articles_scraped", 0)
        n_policy = news_result.get("policy_detected", 0)

        # 从落库的最新标题提取关键词做热点记忆
        topics = []
        try:
            from src.data.storage.database import get_session
            from src.data.storage.models import NewsArticle
            from sqlalchemy import select as _sel, desc
            from collections import Counter
            _sess = get_session()
            _titles = _sess.execute(
                _sel(NewsArticle.title).order_by(desc(NewsArticle.id)).limit(30)
            ).scalars().all()
            _sess.close()
            # 过滤港交所权益披露公告(增持/减持公告)：自动披露，非"市场热点"
            _titles = [t for t in _titles if not is_disclosure_filing(t)]
            _kws = []
            for _t in _titles:
                for kw in extract_keywords(_t or '', top_k=10):
                    _kws.append(kw.get('word', '') if isinstance(kw, dict) else str(kw))
            # 热点 = 多篇新闻共同出现的关键词；按出现次数排序，需 ≥2 篇才算热点
            topics = [w for w, c in Counter(w for w in _kws if w).most_common(10) if c >= 2]
        except Exception:
            pass

        if topics:
            mem = AgentMemory()
            mem.remember(
                category="market_observation",
                content=f"今日市场热点: {', '.join(topics)}",
                importance=0.55,
                date=str(dt),
            )
        console.print(f"  News: {n_articles} articles, {n_policy} policies, topics: {len(topics)}")
    except Exception as e:
        console.print(f"  [dim]News learning: {e}[/dim]")

    # Stage 8: Web learning + seed knowledge
    console.print("\n[bold]Stage 8: Financial Learning[/bold]")
    try:
        from src.agent.web_learner import WebLearner
        wl = WebLearner()
        # Scrape working financial sites
        result = wl.learn_from_all_sources()
        if result["articles_total"] > 0:
            console.print(f"  Web: {result['articles_total']} articles from {result['sources_used']}")
            console.print(f"  Concepts: {', '.join(result['concepts'][:8])}")
        else:
            console.print(f"  Web: network limited, using seed knowledge")
        # Always refresh seed knowledge (deduplicated)
        seeded = wl.seed_knowledge_to_memory()
        if seeded > 0:
            console.print(f"  Seed: {seeded} new knowledge entries added")
    except Exception as e:
        console.print(f"  [dim]Learning: {e}[/dim]")

    # Mark pipeline as completed for today
    marker.touch()
    console.print(f"\n[bold cyan]Daily Pipeline Complete[/bold cyan]")


# ============================================================
# Root commands
# ============================================================

@app.command()
def version():
    """Show version info."""
    console.print(f"[bold cyan]FinAgent[/bold cyan] v{_package_version()}")
    console.print("Chinese Financial Market AI Agent")


@app.command()
def config_show(
    section: Optional[str] = typer.Option(None, "--section", "-s", help="Config section (agent/simulation/data)"),
):
    """Show current configuration."""
    from src.utils.config_loader import get_config
    config = get_config()
    cfg = config._config
    if section:
        cfg = cfg.get(section, {})
    import json
    console.print_json(json.dumps(cfg, ensure_ascii=False, default=str))


# ============================================================
# Entry point
# ============================================================

def main():
    """CLI entry point."""
    app()


if __name__ == "__main__":
    main()
