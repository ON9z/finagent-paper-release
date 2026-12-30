"""Analysis CLI commands."""

from datetime import date, datetime
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

console = Console()


# ═══ 技术指标快照（供 `analyze screen` 的 above_ma20/above_ma60/rsi_min/rsi_max）═══
# 为什么需要它：那四个闸、以及打分层里的 `rsi_sweet` 项，此前**从未生效过** ——
# `screen_stocks` 把它们都写成 `if ... in df.columns:`，而本命令拼出的 df 从来没有
# sma_20 / sma_60 / rsi_14 这三列 ⇒ 四个闸**静默跳过**。实测影响：
#   · momentum 的「站上 MA20」「RSI≥50」= 等于没写 ⇒ 它根本不是动量筛选
#   · oversold_bounce 的「RSI≤35」= 等于没写 ⇒ 它根本不超卖
#   · high_quality 的「站上 MA60」= 等于没写
# （2026-09-19 用「按 analyze_commands.py 一列不加地重拼 df」的办法实测得到。）
SMA_MIN_BARS = 20      # 至少要能算出 sma_20 才值得产出指标
# ⚠ 没有单独的 `RSI_MIN_BARS`：`compute_rsi` 的 Wilder 热身约需 15 根，而能进循环的
#   code 必然已有 ≥ `SMA_MIN_BARS`(20) 根 ⇒ 那个判断**不可达**（我第一版写了它，
#   属死代码 —— 「缺消费者=死代码, 注释会持续说谎」）。
#   不变量由 tests/...::test_sma_min_bars_covers_rsi_warmup 守着：
#   若日后把 SMA_MIN_BARS 降到 15 以下，那条测试会红，提醒把 RSI 判补回来。
_RSI_WARMUP_BARS = 15


def _technical_snapshot(asof: date, trading_days: int = 120):
    """算全市场 `sma_20` / `sma_60` / `rsi_14`（**复用 canonical 指标实现**）。

    ⚠ 三条不可省的细节 —— 每一条漏掉都会造出「看起来对的错数字」：
      ① **必须按 code 分组**再算。`compute_rsi` 用 `ewm(adjust=False)`，
         在整个拼接帧上算会让**上一只股票的尾部污染下一只的头部**；
      ② **历史不够 ⇒ NaN，绝不保留短窗口凑出来的假指标**。`compute_sma` 内部写的是
         `min_periods=1` ⇒ 只有 3 天历史的股票也会得到一个「sma_60」（=3 天均值），
         那会让 `close > sma_60` 被假值骗过。这里「根数 < 周期」一律置 NaN，
         而 NaN 在比较里恒 False ⇒ 保守剔除（与本命令「事实层不伪造」的原则一致）。
      ③ **只给「最后一根就是 asof」的股票**。停牌股在窗口里的最后一行是它**更早**的
         交易日 ⇒ 拿那天的均线去比 asof 的 close 是**跨日期错配**。
    """
    import numpy as np
    import pandas as pd

    from src.analysis.technical import compute_rsi, compute_sma
    from src.data.storage.repositories import StockRepo

    with StockRepo() as repo:
        win = repo.get_qfq_ohlcv_window(asof, trading_days=trading_days)
    if not win:
        return None

    w = pd.DataFrame(win)
    w["close"] = pd.to_numeric(w["close"], errors="coerce")
    w = w.dropna(subset=["close"]).sort_values(["code", "date"], kind="mergesort")
    asof_s = asof.isoformat()

    parts = []
    for code, g in w.groupby("code", sort=False):
        if len(g) < SMA_MIN_BARS:
            continue                       # 连 sma_20 都算不出 ⇒ 整只不给指标
        if str(g["date"].iloc[-1])[:10] != asof_s:
            continue                       # ③ 最后一根不是 asof ⇒ 跨日期错配，拒发
        gg = compute_rsi(compute_sma(g, [20, 60]), [14])
        for p in (20, 60):
            if len(g) < p:
                gg[f"sma_{p}"] = np.nan     # ② 不给短窗口凑出来的假均线
        parts.append(gg.iloc[[-1]][["code", "sma_20", "sma_60", "rsi_14"]])
    if not parts:
        return None
    return pd.concat(parts, ignore_index=True)


def register_commands(analyze_app: typer.Typer):
    """Register all analysis commands."""

    @analyze_app.command(name="technical")
    def analyze_technical(
        symbol: str = typer.Argument(..., help="Stock code (e.g. 000001)"),
        indicators: Optional[str] = typer.Option(
            None, "--indicators", "-i",
            help="Indicators: macd,rsi,kdj,boll,all"
        ),
    ):
        """Compute technical indicators for a stock."""
        from src.data.storage.repositories import StockRepo
        from src.analysis.technical import compute_all_indicators

        with StockRepo() as repo:
            stock = repo.get_by_code(symbol)
            if not stock:
                console.print(f"[red]Stock {symbol} not found. Fetch data first.[/red]")
                return

            end = date.today()
            # Safe year subtraction — avoids Feb 29 crash on leap years
            try:
                start = end.replace(year=end.year - 1)
            except ValueError:
                start = end.replace(year=end.year - 1, day=28)
            daily = repo.get_daily(symbol, start, end)

        if not daily:
            console.print(f"[red]No daily data for {symbol}. Run 'finagent data fetch --stocks' first.[/red]")
            return

        import pandas as pd
        df = pd.DataFrame([{
            "date": d.date,
            "open": d.open,
            "high": d.high,
            "low": d.low,
            "close": d.close,
            "volume": d.volume or 0,
            "change_pct": d.change_pct or 0,
        } for d in daily])

        result = compute_all_indicators(df)
        latest = result.iloc[-1]

        # Display
        console.print(f"\n[bold cyan]{symbol} {stock.name}[/bold cyan] Technical Indicators")
        console.print(f"Date: {latest.get('date', 'N/A')}  Close: {latest.get('close', 'N/A')}")

        table = Table(title="Latest Indicators")
        table.add_column("Indicator", style="cyan")
        table.add_column("Value", style="green")

        indicator_list = []
        if not indicators or "all" in (indicators or ""):
            indicator_list = ["sma_5", "sma_20", "sma_60", "ema_12", "ema_26",
                            "macd_histogram", "rsi_14", "k", "d", "j",
                            "boll_upper", "boll_mid", "boll_lower", "atr_14"]
        elif indicators:
            indicator_list = [i.strip() for i in indicators.split(",")]

        for ind in indicator_list:
            if ind in latest.index:
                val = latest[ind]
                if isinstance(val, float):
                    val = f"{val:.4f}"
                table.add_row(ind, str(val))

        console.print(table)

    @analyze_app.command(name="regime")
    def analyze_regime(
        index_code: str = typer.Option("000300", "--index", help="Index code (default: CSI 300)"),
        days: int = typer.Option(60, "--days", "-d", help="Lookback days"),
    ):
        """Detect current market regime (bull/bear/ranging)."""
        from src.data.storage.repositories import IndexRepo
        from src.analysis.regime import detect_regime, get_regime_advice, compute_market_breadth

        with IndexRepo() as repo:
            end = date.today()
            start = end - __import__('datetime').timedelta(days=days + 10)
            daily = repo.get_daily(index_code, start, end)

        if not daily:
            console.print(f"[red]No index data. Run 'finagent data fetch --indices' first.[/red]")
            return

        import pandas as pd
        df = pd.DataFrame([{
            "date": d.date,
            "close": d.close,
            "volume": d.volume or 0,
            "change_pct": d.change_pct or 0,
        } for d in daily])

        result = detect_regime(df, market_breadth=compute_market_breadth())
        advice = get_regime_advice(result["regime"])

        # Display
        regime_color = {
            "STRONG_BULL": "green",
            "WEAK_BULL": "green",
            "RANGING": "yellow",
            "WEAK_BEAR": "red",
            "STRONG_BEAR": "red",
        }

        color = regime_color.get(result["regime"], "white")
        console.print(Panel.fit(
            f"[bold {color}]{result['regime']}[/bold {color}] (score: {result['score']}, confidence: {result['confidence']})",
            title="Market Regime"
        ))

        console.print(f"[bold]Advice:[/bold] {advice['position_advice']}")
        console.print(f"[bold]Strategy:[/bold] {advice['strategy_focus']}")
        console.print(f"[bold]Risk Level:[/bold] {advice['risk_level']}")

    @analyze_app.command(name="screen")
    def analyze_screen(
        preset: str = typer.Option("momentum", "--preset", "-p",
                                   help="Screener preset: momentum, value, oversold_bounce, high_quality, small_cap"),
        top: int = typer.Option(20, "--top", "-n", help="Top N results"),
    ):
        """Multi-factor stock screening."""
        from src.data.storage.repositories import StockRepo
        from src.analysis.screening import screen_stocks, SCREENER_PRESETS

        filters = SCREENER_PRESETS.get(preset, SCREENER_PRESETS["momentum"])

        console.print(f"[bold cyan]Stock Screener[/bold cyan] — {preset}")

        # ── 数据源（#96 修复）──────────────────────────────────────────────────
        # 定位 = **全市场筛选**（不是精选池分析）：本命令 docstring「Multi-factor stock
        # screening」· `cli/app.py:35` 的 group help「Analysis: technical indicators,
        # regime, screening」· 预设含 `small_cap`(20~200 亿) 与 `momentum`，
        # 二者都只在**全市场**上有意义；宇宙取自 `repo.get_all()`（全母表）。
        # ⇒ 读 `stock_daily_qfq`（全市场有值），**不** JOIN `valuation_daily`
        #   （那是 50 只/日的精选池，最新只到 09-17 ⇒ 会把宇宙压到 0.96% 且换日期基准）。
        with StockRepo() as repo:
            stocks = repo.get_all(exclude_st=filters.get("exclude_st", True))
            # 原写死 `date.today()`：周末/节假日/盘前当天无行 ⇒ 打印「No daily data」
            # 并**静默返回空**（与「真筛出 0 只」不可区分）。回退到最近交易日并**打印出来**。
            asof = repo.latest_qfq_date(date.today())
            latest_date_data = repo.get_daily_qfq_by_date(asof) if asof else []

        if not latest_date_data:
            console.print("[red]No daily data in stock_daily_qfq. "
                          "Run 'finagent data fetch --stocks' first.[/red]")
            return
        if asof != date.today():
            console.print(f"[dim]（{date.today()} 非交易日或无数据 ⇒ 用最近交易日 {asof}）[/dim]")

        import pandas as pd
        # ⚠ **不写 `or 0`**：源为 NULL ⇒ 保留 None ⇒ pandas 映射成 NaN。
        #   判据（分两层，见 screening.py）：**事实层不伪造，打分层取中性**。
        #   `or 0` 的具体危害: `pe_ttm=0` 会通过 `min_pe=0`/`max_pe=100`，并在
        #   `rank(ascending=True)` 里排最低 ⇒ 亏损股被当成「PE 最低的便宜货」排第 1。
        df = pd.DataFrame([{
            "code": d["code"],
            "close": d["close"],
            "change_pct": d["change_pct"],
            "volume": d["volume"],
            "amount": d["amount"],
            "turnover": d["turnover"],
            "pe_ttm": d["pe_ttm"],
            "pb": d["pb"],
            "total_mv": d["total_mv"],
            "circ_mv": d["circ_mv"],
        } for d in latest_date_data])

        # Add stock info
        stock_map = {s.code: s for s in stocks}
        df["name"] = df["code"].map(lambda c: stock_map.get(c, None))
        df["name"] = df["name"].apply(lambda s: s.name if s else "")
        df["market"] = df["code"].map(lambda c: stock_map.get(c, None))
        df["market"] = df["market"].apply(lambda s: s.market if s else "")
        df["industry_sw_l1"] = df["code"].map(lambda c: stock_map.get(c, None))
        df["industry_sw_l1"] = df["industry_sw_l1"].apply(lambda s: s.industry_sw_l1 if s else "")

        n_in = len(df)
        # 「可筛宇宙」= 有 total_mv 的行（ETF 本来就没有市值 ⇒ 它们的 NULL 是**正确语义**，
        # 不是数据缺失）。把它打印出来，好让「筛出 0 只」与「源里本来就没有」可区分。
        n_val = int(df["total_mv"].notna().sum()) if "total_mv" in df.columns else 0
        n_pe = int(df["pe_ttm"].notna().sum()) if "pe_ttm" in df.columns else 0
        console.print(f"[dim]输入 {n_in} 行（{asof}）· 有市值 {n_val} · 有 PE {n_pe} "
                      f"· 缺值按 NaN 处理（不伪造成 0）[/dim]")

        # ── 技术指标：把 sma_20/sma_60/rsi_14 真的补上（#96 的第二半，(b)）──────
        # 不补的话，四个技术闸与 rsi 打分项全是静默空操作（见 _technical_snapshot 注释）。
        tech = _technical_snapshot(asof)
        if tech is not None and len(tech):
            df = df.merge(tech, on="code", how="left")
            console.print(
                f"[dim]技术指标：sma_20 有值 {int(df['sma_20'].notna().sum())} · "
                f"sma_60 有值 {int(df['sma_60'].notna().sum())} · "
                f"rsi_14 有值 {int(df['rsi_14'].notna().sum())}"
                f"（历史不足 / 停牌 / 最后一天不是交易日的置 NaN ⇒ 被闸门保守剔除）[/dim]")
        else:
            # 响亮失败，不静默降级：少了指标，技术闸会退回「不生效」的老样子。
            console.print("[yellow]⚠ 取不到技术指标窗口 ⇒ above_ma20/above_ma60/"
                          "rsi_min/rsi_max 本次**不生效**（会多筛出不符合技术条件的股票）[/yellow]")

        result = screen_stocks(df, filters=filters, top_n=top)

        if result.empty:
            console.print(f"[yellow]No stocks match the criteria.[/yellow] "
                          f"[dim]（已检查 {n_in} 行；不是「没数据」而是「没有满足条件的」）[/dim]")
            return

        table = Table(title=f"Screener Results ({preset})  @{asof}")
        table.add_column("#", style="dim")
        table.add_column("Code", style="cyan")
        table.add_column("Name", style="white")
        table.add_column("Close", justify="right")
        table.add_column("Chg%", justify="right")
        table.add_column("PE", justify="right")
        table.add_column("Score", justify="right", style="green")

        def _f(v, fmt: str) -> str:
            """缺值打印 `—` 而不是 `nan`/`0` —— 让「未知」在屏幕上也是未知。"""
            try:
                if v is None or v != v:      # None 或 NaN
                    return "—"
                return format(v, fmt)
            except (TypeError, ValueError):
                return "—"

        for i, (_, row) in enumerate(result.iterrows(), 1):
            chg = row.get("change_pct")
            chg_color = "green" if (chg is not None and chg == chg and chg > 0) else "red"
            table.add_row(
                str(i),
                row.get("code", ""),
                str(row.get("name", ""))[:8],
                _f(row.get("close"), ".2f"),
                f"[{chg_color}]{_f(chg, '.2f')}%[/{chg_color}]",
                _f(row.get("pe_ttm"), ".1f"),
                _f(row.get("composite_score"), ".2f"),
            )

        console.print(table)

    @analyze_app.command(name="sector")
    def analyze_sector(
        days: int = typer.Option(20, "--days", "-d", help="Analysis lookback days"),
    ):
        """Sector rotation analysis."""
        console.print("[yellow]Sector rotation analysis — requires sector data from DB.[/yellow]")
        console.print("Run [bold]finagent data fetch --all[/bold] to populate sector data first.")
