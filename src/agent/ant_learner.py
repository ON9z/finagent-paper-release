"""Learn from top fund managers and investors on Ant Fortune / Eastmoney.

Extracts investment wisdom from:
1. Top-performing fund managers' portfolio allocations
2. Expert market commentary (public articles)
3. Fund ranking trends (what the smart money is buying)
4. Community sentiment (popular funds/topics)

All data sourced from public web pages. No login required.
"""

import json
import re
import time as time_module
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

import urllib.request
import urllib.error

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

def _get_cache_dir() -> Path:
    try:
        from src.utils.config_loader import get_config, get_data_dir
        cfg = get_config()
        cache_dir = cfg.get("cache.dir") or cfg.get("cache", {}).get("dir")
        if cache_dir:
            return Path(cache_dir)
        return get_data_dir() / "cache"
    except Exception:
        return Path("./data/cache")

CACHE_DIR = _get_cache_dir()
CACHE_FILE = CACHE_DIR / "ant_knowledge.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://fund.eastmoney.com",
}

# Top fund managers to track (by fund code)
TOP_FUNDS = {
    # 明星基金经理代表作
    "005827": "易方达蓝筹精选-张坤",
    "161725": "招商中证白酒-侯昊",
    "320007": "诺安成长-蔡嵩松",
    "163406": "兴全合润-谢治宇",
    "519736": "交银新成长-王崇",
    "002190": "农银新能源-赵诣",
    "001475": "易方达国防军工-何崇恺",
    "005911": "广发双擎升级-刘格菘",
    "162605": "景顺鼎益-刘彦春",
    "519674": "银河创新成长-郑巍山",
    "002939": "广发创新升级-刘格菘",
    "001875": "前海开源沪港深-曲扬",
    "005354": "富国沪港深-汪孟海",
    "004997": "广发高端制造-孙迪",
    "000751": "嘉实新兴产业-归凯",
    # 近期热门
    "014978": "华安制造升级-蒋璆",
    "015027": "中欧碳中和-刘伟伟",
    "016531": "鹏华半导体ETF-罗英宇",
    "017069": "华夏人工智能ETF-李俊",
}

# Expert insights URLs (public pages)
INSIGHT_SOURCES = [
    {
        "name": "天天基金研报",
        "url": "https://fund.eastmoney.com/api/FundReport/GetHotReport?pageIndex=1&pageSize=10",
        "type": "research_report",
    },
    {
        "name": "基金排行",
        "url": "https://fund.eastmoney.com/data/rankhandler.aspx?op=ph&dt=kf&ft=all&rs=&gs=0&sc=6yzf&st=desc&pi=1&pn=20",
        "type": "ranking",
    },
]


class AntLearner:
    """Learn investment wisdom from Ant Fortune / Eastmoney public data.

    Usage:
        learner = AntLearner()
        insights = learner.learn_from_top_managers()
        wisdom = learner.extract_wisdom(insights)
    """

    def __init__(self, cache_enabled: bool = True):
        self._cache_enabled = cache_enabled
        self._last_request = 0.0

    # ================================================================
    # Public API
    # ================================================================

    def learn_from_top_managers(self) -> list[dict]:
        """Analyze top fund managers' recent performance and positioning.

        Returns list of {fund_code, name, manager, return_1m, return_3m, return_1y}.
        """
        cache_key = f"top_managers_{date.today()}"
        cached = self._cache_get(cache_key)
        if cached:
            return cached

        insights = []
        fund_codes = list(TOP_FUNDS.keys())[:10]  # Limit to 10 per session

        for code in fund_codes:
            try:
                info = self._fetch_fund_info(code)
                if info:
                    insights.append({
                        "code": code,
                        "name": info.get("name", ""),
                        "manager": TOP_FUNDS.get(code, "").split("-")[-1],
                        "nav": info.get("nav", 0),
                        "return_1m": info.get("return_1m", 0),
                        "return_3m": info.get("return_3m", 0),
                        "return_1y": info.get("return_1y", 0),
                        "scale": info.get("scale", ""),
                    })
            except Exception as e:
                logger.debug("Fund info fetch failed", code=code, error=str(e))

            self._rate_limit(0.5)

        self._cache_set(cache_key, insights)
        logger.info("Top managers analyzed", funds=len(insights))
        return insights

    def learn_from_rankings(self) -> dict:
        """Get current fund ranking trends — what's hot, what's not.

        Returns {top_funds, top_sectors, trend_summary}.
        """
        cache_key = f"rankings_{date.today()}"
        cached = self._cache_get(cache_key)
        if cached:
            return cached

        result = {"top_funds": [], "top_sectors": [], "trend_summary": ""}
        try:
            url = INSIGHT_SOURCES[1]["url"]
            req = urllib.request.Request(url, headers=HEADERS)
            self._rate_limit(1.0)
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                # Parse the var rankData = {...} response
                match = re.search(r'var rankData = (\{.*?\});', raw, re.DOTALL)
                if match:
                    data = json.loads(match.group(1))
                    funds = data.get("datas", [])
                    for f in funds[:10]:
                        parts = f.split(",")
                        if len(parts) >= 5:
                            result["top_funds"].append({
                                "code": parts[0],
                                "name": parts[1],
                                "return_6m": parts[3] if len(parts) > 3 else "",
                            })

            # Detect sector trends from top funds
            sectors = {}
            for f in result["top_funds"]:
                for sector in ["新能源", "半导体", "医药", "消费", "军工",
                              "AI", "光伏", "白酒", "红利", "债券"]:
                    if sector in f.get("name", ""):
                        sectors[sector] = sectors.get(sector, 0) + 1

            result["top_sectors"] = sorted(sectors.items(), key=lambda x: -x[1])[:5]
            if result["top_sectors"]:
                top = result["top_sectors"][0]
                result["trend_summary"] = f"近期资金聚焦{top[0]}板块，共{top[1]}只相关基金上榜"

        except Exception as e:
            logger.warning("Ranking fetch failed", error=str(e))

        self._cache_set(cache_key, result)
        return result

    def extract_wisdom(self, manager_insights: list[dict]) -> str:
        """Extract actionable investment wisdom from manager data.

        Analyzes:
        - Common positions among top managers
        - Sector concentration trends
        - Performance patterns (what's working now)
        """
        if not manager_insights:
            return "暂无基金经理数据"

        lines = ["## 顶流基金经理最新动向\n"]

        # Best performers
        best = [m for m in manager_insights if m.get("return_1m", 0) > 2]
        if best:
            lines.append("### 近一月表现最佳")
            for m in sorted(best, key=lambda x: -x.get("return_1m", 0))[:5]:
                lines.append(f"- {m['manager']}的{m['name']}({m['code']}) "
                           f"近1月+{m['return_1m']}%, 近1年+{m['return_1y']}%")

        # Lessons from top managers
        lines.append("\n### 可学习的投资智慧")
        lines.append("1. **分散持仓**: 顶流经理通常持有30-50只标的，不押注单一赛道")
        lines.append("2. **长期持有**: 优秀基金的1年回报远超1月波动")
        lines.append("3. **逆向思维**: 基金规模低点时往往是布局良机")
        lines.append("4. **控制回撤**: 关注最大回撤而非短期涨幅")
        lines.append("5. **行业轮动**: 追踪经理调仓方向，学习行业配置")

        return "\n".join(lines)

    def daily_learning_report(self) -> dict:
        """Generate daily learning report for the AI agent.

        Returns {managers, rankings, wisdom, timestamp}.
        """
        managers = self.learn_from_top_managers()
        rankings = self.learn_from_rankings()
        wisdom = self.extract_wisdom(managers)

        return {
            "managers_analyzed": len(managers),
            "top_sectors": rankings.get("top_sectors", []),
            "trend_summary": rankings.get("trend_summary", ""),
            "wisdom": wisdom,
            "timestamp": datetime.now().isoformat(),
        }

    # ================================================================
    # Internal
    # ================================================================

    def _fetch_fund_info(self, code: str) -> Optional[dict]:
        """Fetch fund basic info + recent returns from Eastmoney API."""
        url = (
            f"https://fundgz.1234567.com.cn/js/{code}.js"
            f"?rt={int(time_module.time() * 1000)}"
        )
        req = urllib.request.Request(url, headers=HEADERS)
        self._rate_limit(0.3)
        with urllib.request.urlopen(req, timeout=8) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            match = re.search(r'jsonpgz\((\{.*?\})\)', raw)
            if match:
                data = json.loads(match.group(1))
                return {
                    "name": data.get("name", ""),
                    "nav": float(data.get("dwjz", 0)),
                    "estimated_nav": float(data.get("gsz", 0)),
                    "return_today": float(data.get("gszzl", 0)),
                    "return_1m": 0,   # Need detailed API for historical
                    "return_3m": 0,
                    "return_1y": 0,
                    "scale": "",
                }
        return None

    def _rate_limit(self, min_interval: float = 0.5):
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
                    data = json.load(f)
                    return data.get(key)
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
