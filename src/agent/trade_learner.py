"""Learn from actual trading activity of successful market participants.

Sources:
- Dragon Tiger Board (龙虎榜): institutional trading records
- Northbound flow (北向资金): foreign capital movements
- Market breadth: what the smart money is actually doing

Extracts actionable patterns: which stocks are institutions buying?
What sectors are getting capital inflows? This is REAL trading data, not theory.
"""

import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Optional

import urllib.request
import urllib.error

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://data.eastmoney.com/",
}


class TradeLearner:
    """Learn from actual market participant trading data.

    Extracts what institutions, foreign capital, and big players
    are actually DOING (not just saying)."""

    def __init__(self):
        self._today = str(date.today())

    def learn_from_dragon_tiger(self) -> list[dict]:
        """Scrape today's Dragon Tiger Board (龙虎榜) for institutional trades.

        Returns list of {symbol, name, buy_amount, sell_amount, net, reason}."""
        results = []
        try:
            url = "https://push2.eastmoney.com/api/qt/clist/get"
            params = {
                "pn": "1", "pz": "20", "po": "1", "np": "1",
                "fltt": "2", "invt": "2",
                "fid": "f3", "fs": "m:0+t:6+f:!2,m:0+t:13+f:!2",
                "fields": "f12,f14,f2,f3,f62,f184,f66,f69,f72,f75,f78,f81,f84,f87,f204,f205",
            }
            import urllib.parse
            full_url = url + "?" + urllib.parse.urlencode(params)
            req = urllib.request.Request(full_url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode())
                items = data.get("data", {}).get("diff", [])
                for item in items[:15]:
                    results.append({
                        "symbol": item.get("f12", ""),
                        "name": item.get("f14", ""),
                        "price": item.get("f2", 0),
                        "change_pct": item.get("f3", 0),
                        "net_flow": item.get("f62", 0),  # 主力净流入(万)
                        "main_buy": item.get("f66", 0),   # 主力买入(万)
                        "main_sell": item.get("f72", 0),  # 主力卖出(万)
                    })
            logger.info("DragonTiger: %d stocks with institutional activity", len(results))
        except Exception as e:
            logger.debug("DragonTiger: %s", e)
        return results

    def learn_from_northbound(self) -> dict:
        """Get today's northbound capital flow (北向资金).

        Returns {net_flow_rmb, top_buy_stocks, top_sell_stocks}."""
        result = {"net_flow": 0, "top_buy": [], "top_sell": []}
        try:
            # Northbound net flow
            url = "https://push2.eastmoney.com/api/qt/kamt.kline/get"
            params = {
                "fields1": "f1,f2,f3,f4",
                "fields2": "f51,f52,f53,f54",
                "klt": "101", "lmt": "1",
            }
            import urllib.parse
            full_url = url + "?" + urllib.parse.urlencode(params)
            req = urllib.request.Request(full_url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode())
                klines = data.get("data", {}).get("klines", [])
                if klines:
                    parts = klines[-1].split(",")
                    if len(parts) >= 4:
                        result["net_flow"] = float(parts[3]) / 10000  # 转换为亿
            logger.info("Northbound: net flow %.1f亿", result.get("net_flow", 0))
        except Exception as e:
            logger.debug("Northbound: %s", e)
        return result

    def learn_and_store(self) -> dict:
        """Learn from actual trading data and store insights to memory."""
        summary = {"dragon_tiger": 0, "northbound_net": 0, "insights": []}

        try:
            # 1. Dragon Tiger Board
            dt_data = self.learn_from_dragon_tiger()
            if dt_data:
                summary["dragon_tiger"] = len(dt_data)
                # Find top institutional buys
                buys = sorted(dt_data, key=lambda x: -(x.get("main_buy", 0)))[:5]
                if buys:
                    buy_names = [f"{b['name']}({b['symbol']})" for b in buys if b.get("main_buy", 0) > 0]
                    if buy_names:
                        insight = f"主力资金今日买入: {', '.join(buy_names[:5])}"
                        summary["insights"].append(insight)
                        self._store_insight(insight, "主力资金动向", 0.55)

                # Net flow leaders (values in 万元, convert to 亿 for readability)
                flows = sorted(dt_data, key=lambda x: -(x.get("net_flow", 0) or 0))[:3]
                if flows:
                    flow_names = []
                    for f in flows:
                        net = f.get("net_flow", 0) or 0
                        if net > 0:
                            if abs(net) >= 10000:
                                flow_names.append(f"{f['name']}净流入{net/10000:.1f}亿")
                            else:
                                flow_names.append(f"{f['name']}净流入{net:.0f}万")
                    if flow_names:
                        insight = f"资金净流入领先: {', '.join(flow_names[:3])}"
                        summary["insights"].append(insight)
                        self._store_insight(insight, "资金流向", 0.5)

        except Exception as e:
            logger.debug("Dragon Tiger learning: %s", e)

        try:
            # 2. Northbound flow
            nb = self.learn_from_northbound()
            summary["northbound_net"] = nb.get("net_flow", 0)
            if abs(nb.get("net_flow", 0)) > 10:
                direction = "流入" if nb["net_flow"] > 0 else "流出"
                insight = f"北向资金今日{direction}{abs(nb['net_flow']):.0f}亿"
                summary["insights"].append(insight)
                self._store_insight(insight, "北向资金", 0.55)
        except Exception as e:
            logger.debug("Northbound learning: %s", e)

        return summary

    def _store_insight(self, content: str, category: str, importance: float):
        """Store trading insight to memory."""
        try:
            from src.agent.memory import AgentMemory
            mem = AgentMemory()
            mem.smart_remember(
                category="market_observation",
                content=f"[{category}] {content}",
                context=json.dumps({"source": "trade_learner", "category": category},
                                 ensure_ascii=False),
                importance=importance,
                date=self._today,
            )
        except Exception:
            pass
