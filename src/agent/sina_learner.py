"""Learn from Sina Finance — market data, rankings, expert commentary.

Uses Sina's reliable HTTP API. Extracts:
1. Top gainers/losers → what's moving the market
2. Volume leaders → where the money is flowing
3. Sector rotation → industry strength/weakness
4. Financial news insights → expert commentary patterns
5. Northbound stock preferences → smart money tracking
"""

import json
import re
import time as time_module
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

import urllib.request
import urllib.error
import pandas as pd

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

def _get_cache_dir() -> Path:
    try:
        from src.utils.config_loader import get_config, get_data_dir
        return Path(get_config().get("cache.dir", str(get_data_dir() / "cache")))
    except Exception:
        from src.utils.config_loader import get_data_dir
        return Path(str(get_data_dir() / "cache"))

CACHE_DIR = _get_cache_dir()
CACHE_FILE = CACHE_DIR / "sina_learning.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Referer": "https://finance.sina.com.cn",
}


class SinaLearner:
    """Learn market patterns from Sina Finance public data.

    All data sourced from Sina's HTTP API (reliable, no auth needed).
    """

    def __init__(self, cache_enabled: bool = True):
        self._cache_enabled = cache_enabled
        self._last_request = 0.0

    # ================================================================
    # Learning Modules
    # ================================================================

    def learn_market_movers(self) -> dict:
        """Learn from today's biggest gainers and losers.

        What sectors are hot? What's getting dumped?
        """
        cache_key = f"movers_{date.today()}"
        cached = self._cache_get(cache_key)
        if cached:
            return cached

        result = {"gainers": [], "losers": [], "insights": []}

        try:
            from src.data.sources.sina_client import SinaClient
            sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)

            # Fetch a broad set of stocks to find movers
            sample = [
                # Major stocks across sectors
                "000001","600519","000858","300750","601318","600036","000333","002415",
                "601012","600809","000651","603259","300059","688981","601166","000002",
                "600276","601888","002594","300015","000568","600887","300124","600030",
                "000063","002230","601398","600900","000725","300274","600585","000338",
                "002142","601857","600031","000792","600104","002049","300408","600745",
                "000977","601899","600489","000630","002371","300782","002460","600438",
            ]
            quotes = sc.get_stock_quotes(sample)

            if quotes is not None and len(quotes) > 0:
                df = quotes.copy()
                df = df.sort_values("change_pct", ascending=False)

                gainers = df.head(10)
                losers = df.tail(10)

                result["gainers"] = [
                    {"code": r["code"], "name": r["name"],
                     "change": round(r["change_pct"], 2)}
                    for _, r in gainers.iterrows()
                ]
                result["losers"] = [
                    {"code": r["code"], "name": r["name"],
                     "change": round(r["change_pct"], 2)}
                    for _, r in losers.iterrows()
                ]

                # Extract insights (validate data quality)
                avg_gain = df["change_pct"].mean()
                up_ratio = (df["change_pct"] > 0).sum() / len(df)
                # Guard against bogus data
                if len(df) >= 5 and abs(avg_gain) < 50:
                    # 口径修正(08-27): 上面的 up_ratio/avg_gain 只是这 48 只硬编码大盘股的
                    # 统计, 却被写成「市场广度」。实测 08-27 记忆写"54%上涨/+0.27%", 全市场
                    # 真实为 63.4%(4342/6848)/+1.18% —— 48 只代表不了 6848 只。
                    # 优先用全市场当日真实数据; 拿不到(盘中未入库)才退回样本, 并如实标注。
                    breadth = self._full_market_breadth()
                    if breadth:
                        result["insights"] = [
                            f"市场广度: {breadth['up_ratio']:.0%}股票上涨"
                            f"({breadth['up']}/{breadth['total']})",
                            f"平均涨跌: {breadth['avg']:+.2f}%",
                        ]
                    else:
                        result["insights"] = [
                            f"样本股广度({len(df)}只大盘股): {up_ratio:.0%}上涨",
                            f"样本股平均涨跌: {avg_gain:+.2f}%",
                        ]
                    # 领涨/领跌板块: 用全市场申万一级行业排名(KnowledgeGraph.get_sector_leaders),
                    # 而非 48 只样本众数计数。修复: 旧 _detect_sector 用小样本众数 → "汽车"/"电子" 误判
                    # (48只样本里恰有2-3只汽车/电子, 众数即错; 且样本无代表性)。
                    try:
                        from src.agent.knowledge_graph import KnowledgeGraph
                        # 必须传当日 —— 这些洞察会被写成 date=今天 的记忆。08-27 实锤:
                        # 15:05 盘后跑时当日行情尚未入库, 不传日期会拿到昨天的排名贴今日戳
                        # (电子当日全市场第一领涨 +4.05%, 却被记成领跌 -0.3%)。
                        # 拿不到当日数据就不输出板块洞察, 优于输出错板块。
                        leaders = KnowledgeGraph().get_sector_leaders(
                            as_of_date=date.today().isoformat())
                        if leaders:
                            up3 = "、".join(
                                f"{x['industry']}{x['change_pct']:+.1f}%" for x in leaders[:3])
                            down3 = "、".join(
                                f"{x['industry']}{x['change_pct']:+.1f}%" for x in leaders[-3:])
                            result["insights"].append(f"领涨板块: {up3}")
                            result["insights"].append(f"领跌板块: {down3}")
                    except Exception:
                        pass  # 全市场排名失败则不输出板块洞察(优于输出错误板块)
                else:
                    result["insights"] = []
        except Exception as e:
            logger.warning("Market movers fetch failed", error=str(e))

        self._cache_set(cache_key, result)
        return result

    @staticmethod
    def _full_market_breadth() -> dict | None:
        """当日全市场广度(涨家数/总数/平均涨跌)。当日行情未入库则返回 None。

        门槛 >1000 行与 ``KnowledgeGraph.get_sector_leaders`` 一致 —— 盘中/盘后早期
        ``stock_daily`` 只有零星几十行, 用它算广度会得到荒谬值。宁可退回样本口径。
        """
        try:
            import sqlite3
            from src.utils.config_loader import get_data_dir
            today = date.today().isoformat()
            conn = sqlite3.connect(str(get_data_dir() / "database" / "market_data.db"))
            row = conn.execute(
                "SELECT COUNT(*), SUM(CASE WHEN change_pct>0 THEN 1 ELSE 0 END), "
                "AVG(change_pct) FROM stock_daily "
                "WHERE date=? AND close>0 AND change_pct IS NOT NULL",
                (today,)).fetchone()
            conn.close()
            if not row or not row[0] or row[0] <= 1000:
                return None
            total, up, avg = row[0], row[1] or 0, row[2] or 0.0
            return {"total": total, "up": up, "up_ratio": up / total, "avg": avg}
        except Exception:
            return None

    def learn_from_volume(self) -> dict:
        """Learn from volume leaders — where big money is flowing."""
        cache_key = f"volume_{date.today()}"
        cached = self._cache_get(cache_key)
        if cached:
            return cached

        result = {"volume_leaders": [], "insights": []}

        try:
            from src.data.sources.sina_client import SinaClient
            sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)

            etfs = [
                "510050","510300","510500","159919","159915","588000",
                "512880","512100","515050","513100","512010","512760",
            ]
            quotes = sc.get_stock_quotes(etfs)

            if quotes is not None and len(quotes) > 0:
                df = quotes.copy()
                if "volume" in df.columns and "amount" in df.columns:
                    df["amount_yi"] = df["amount"] / 1e8
                    top_vol = df.nlargest(5, "amount_yi")

                    result["volume_leaders"] = [
                        {"code": r["code"], "name": r["name"],
                         "amount_yi": round(r["amount_yi"], 1),
                         "change": round(r["change_pct"], 2)}
                        for _, r in top_vol.iterrows()
                    ]

                    total_amount = df["amount"].sum() / 1e8
                    if total_amount > 0:
                        result["insights"] = [
                            f"ETF总成交: {total_amount:.0f}亿",
                            f"最活跃: {top_vol.iloc[0]['name']} ({top_vol.iloc[0]['amount_yi']:.0f}亿)",
                        ]
                        # 方向判断：基于广度(多数ETF涨/跌)，仅在多数明确时给出结论。
                        # 注意：没有净资金流数据，禁止声称"资金流入/流出"。
                        chg = pd.to_numeric(df["change_pct"], errors="coerce").dropna()
                        chg = chg[chg != 0]  # 平盘/盘前未开盘(change_pct=0)不参与方向判断
                        if len(chg) >= 5:
                            up_ratio = (chg > 0).mean()
                            if up_ratio >= 0.6:
                                result["insights"].append("ETF多数上涨")
                            elif up_ratio <= 0.4:
                                result["insights"].append("ETF多数下跌")
                            # else: 涨跌各半/方向不明 → 不生成方向性结论
                    else:
                        result["insights"] = []  # Skip empty — don't store noise
        except Exception as e:
            logger.warning("Volume analysis failed", error=str(e))

        self._cache_set(cache_key, result)
        return result

    def learn_sector_rotation(self) -> dict:
        """Learn sector rotation patterns from ETF performance."""
        cache_key = f"sector_{date.today()}"
        cached = self._cache_get(cache_key)
        if cached:
            return cached

        result = {"sectors": [], "strongest": "", "weakest": "", "insights": []}

        # Map ETFs to sectors
        sector_etfs = {
            "证券": "512880", "银行": "512800", "白酒": "512690",
            "军工": "512660", "医药": "512010", "芯片": "512760",
            "光伏": "515790", "新能源": "516160", "医疗": "512170",
            "传媒": "512980", "红利": "510880", "科创50": "588000",
            "创业板": "159915", "沪深300": "510300", "中证500": "510500",
        }

        try:
            from src.data.sources.sina_client import SinaClient
            sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)

            codes = list(sector_etfs.values())
            quotes = sc.get_stock_quotes(codes)

            if quotes is not None and len(quotes) > 0:
                sector_data = []
                for _, r in quotes.iterrows():
                    code = r["code"]
                    chg = float(r.get("change_pct", 0) or 0)
                    if chg == 0:
                        continue  # 盘前未开盘(change_pct=0), 跳过避免错误排序
                    for sector, s_code in sector_etfs.items():
                        if code == s_code:
                            sector_data.append({
                                "sector": sector,
                                "code": code,
                                "change": round(chg, 2),
                            })

                sector_data.sort(key=lambda x: -x["change"])

                result["sectors"] = sector_data
                result["strongest"] = sector_data[0]["sector"] if sector_data else ""
                result["weakest"] = sector_data[-1]["sector"] if sector_data else ""

                # Rotation insights — 仅当涨跌有真实差异时生成(否则是数据异常/盘前未开盘, 排序无意义)
                changes = [s["change"] for s in sector_data]
                if changes and (max(changes) - min(changes)) >= 0.01:
                    top3 = [s["sector"] for s in sector_data[:3]]
                    bottom3 = [s["sector"] for s in sector_data[-3:]]
                    result["insights"] = [
                        f"今日最强: {'>'.join(top3)}",
                        f"今日最弱: {'>'.join(bottom3)}",
                        f"建议超配: {top3[0]}板块",
                        f"建议回避: {bottom3[0]}板块",
                    ]
                else:
                    result["insights"] = []
        except Exception as e:
            logger.warning("Sector rotation failed", error=str(e))

        self._cache_set(cache_key, result)
        return result

    def learn_from_news(self, news_texts: list[str] = None) -> dict:
        """Extract market insights from financial news patterns."""
        result = {"key_topics": [], "sentiment_summary": "", "insights": []}

        if not news_texts:
            result["insights"] = ["无新闻数据，使用市场数据学习"]
            return result

        # Extract高频关键词
        from src.data.news.nlp_pipeline import extract_keywords
        from src.data.news.sentiment import analyze_sentiment_rule

        all_keywords = {}
        sentiments = []
        for text in news_texts[:20]:
            kw = extract_keywords(text, top_k=3)
            for k in kw:
                w = k["word"]
                all_keywords[w] = all_keywords.get(w, 0) + 1
            sentiments.append(analyze_sentiment_rule(text)["score"])

        # Top topics
        top_topics = sorted(all_keywords.items(), key=lambda x: -x[1])[:10]
        result["key_topics"] = [{"topic": t, "count": c} for t, c in top_topics]

        # Overall sentiment
        if sentiments:
            avg_sent = sum(sentiments) / len(sentiments)
            result["sentiment_summary"] = (
                f"市场情绪: {'偏多' if avg_sent > 0.1 else '偏空' if avg_sent < -0.1 else '中性'}"
                f" ({avg_sent:.2f})"
            )

        return result

    def daily_learning_report(self) -> dict:
        """Generate comprehensive daily learning report."""
        movers = self.learn_market_movers()
        volume = self.learn_from_volume()
        sectors = self.learn_sector_rotation()

        # Synthesize insights
        all_insights = []
        all_insights.extend(movers.get("insights", []))
        all_insights.extend(volume.get("insights", []))
        all_insights.extend(sectors.get("insights", []))

        return {
            "timestamp": datetime.now().isoformat(),
            "market_movers": movers,
            "volume_analysis": volume,
            "sector_rotation": sectors,
            "synthesized_insights": all_insights,
            "strongest_sector": sectors.get("strongest", ""),
            "weakest_sector": sectors.get("weakest", ""),
        }

    def get_learning_summary(self) -> str:
        """Generate a human-readable learning summary for the AI agent."""
        report = self.daily_learning_report()

        lines = ["## 新浪财经市场学习\n"]

        if report["sector_rotation"].get("sectors"):
            lines.append("### 板块轮动")
            for s in report["sector_rotation"]["sectors"][:5]:
                arrow = "🔺" if s["change"] > 0 else "🔻"
                lines.append(f"- {arrow} {s['sector']}: {s['change']:+.2f}%")

        if report["market_movers"].get("gainers"):
            lines.append("\n### 领涨股")
            for g in report["market_movers"]["gainers"][:5]:
                lines.append(f"- {g['name']}({g['code']}): +{g['change']}%")

        if report["market_movers"].get("losers"):
            lines.append("\n### 领跌股")
            for l in report["market_movers"]["losers"][:5]:
                lines.append(f"- {l['name']}({l['code']}): {l['change']}%")

        if report["synthesized_insights"]:
            lines.append("\n### 学习要点")
            for i in report["synthesized_insights"][:8]:
                lines.append(f"- {i}")

        return "\n".join(lines)

    # ================================================================
    # Helpers
    # ================================================================

    def _rate_limit(self, min_interval: float = 0.3):
        now = time_module.time()
        elapsed = now - self._last_request
        if elapsed < min_interval:
            time_module.sleep(min_interval - elapsed)
        self._last_request = time_module.time()

    def _cache_get(self, key: str):
        if not self._cache_enabled:
            return None
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            if CACHE_FILE.exists():
                with open(CACHE_FILE, encoding="utf-8") as f:
                    return json.load(f).get(key)
        except Exception:
            pass
        return None

    def _cache_set(self, key: str, value):
        if not self._cache_enabled:
            return
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            data = {}
            if CACHE_FILE.exists():
                with open(CACHE_FILE, encoding="utf-8") as f:
                    data = json.load(f)
            data[key] = value
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, default=str)
        except Exception:
            pass
