"""Multi-source financial knowledge learner.

Scrapes publicly accessible Chinese financial websites for:
- Sina Finance (stock analysis, market commentary)
- Eastmoney (financial news, data analysis)
- Xueqiu (investor community insights)
- Jisilu (quantitative strategies)

Extracts financial concepts, techniques, and market wisdom.
Stores quality content to AgentMemory for cumulative AI improvement.

All sources are publicly accessible — no API key or login required.
"""

import json
import re
import time as time_module
from datetime import date, datetime
from pathlib import Path
from typing import Optional

import urllib.request
import urllib.error
import html as html_mod

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


def _get_cache_dir() -> Path:
    try:
        from src.utils.config_loader import get_config, get_data_dir
        cfg = get_config()
        return Path(cfg.get("cache.dir", str(get_data_dir() / "cache")))
    except Exception:
        from src.utils.config_loader import get_data_dir
        return Path(str(get_data_dir() / "cache"))

CACHE_DIR = _get_cache_dir()

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

# Financial concept keywords to extract from articles
FINANCE_CONCEPTS = [
    # Technical analysis
    "均线", "MACD", "KDJ", "RSI", "布林带", "成交量", "换手率",
    "支撑位", "压力位", "突破", "回踩", "背离", "金叉", "死叉",
    "K线形态", "分时图", "盘口", "筹码分布",
    # Strategies
    "价值投资", "成长股", "趋势跟踪", "波段操作", "网格交易",
    "定投策略", "轮动策略", "事件驱动", "套利",
    # Risk management
    "仓位管理", "止损", "止盈", "回撤控制", "资金管理",
    "风险收益比", "凯利公式", "分散投资", "对冲",
    # Market analysis
    "市场情绪", "北向资金", "主力资金", "龙虎榜",
    "板块轮动", "行业分析", "基本面", "估值",
    "PE", "PB", "ROE", "股息率",
    # Psychology
    "交易心理", "贪婪", "恐惧", "纪律", "耐心",
    "过度交易", "确认偏误", "锚定效应",
]

# Knowledge patterns — curated financial wisdom snippets
# These serve as seed knowledge when live scraping is limited
SEED_KNOWLEDGE = [
    # === 风险管理 ===
    {
        "category": "风险管理",
        "content": "单票仓位不超过总资金20%，单一行业不超过40%。散户最大风险是重仓单票。",
    },
    {
        "category": "风险管理",
        "content": "最大回撤超过15%时停止交易，冷静复盘。连续3笔亏损暂停1天。",
    },
    # === 交易纪律 ===
    {
        "category": "交易纪律",
        "content": "止损线设在买入价-5%，到达坚决执行。亏损加仓是散户最常见错误。",
    },
    {
        "category": "交易纪律",
        "content": "不做T+0日内交易（A股T+1制度限制）。不追涨停板，不打板。",
    },
    # === 技术分析 ===
    {
        "category": "技术分析",
        "content": "放量突破压力位是有效买入信号，缩量回调至支撑位是加仓时机。",
    },
    {
        "category": "技术分析",
        "content": "MACD金叉+成交量放大=强买入信号；MACD顶背离+缩量=减仓信号。",
    },
    # === 资金管理 ===
    {
        "category": "资金管理",
        "content": "牛市仓位7-8成，震荡市3-5成，熊市1-2成或空仓。永远不满仓。",
    },
    {
        "category": "资金管理",
        "content": "凯利公式：仓位=胜率-(1-胜率)/盈亏比。散户建议半凯利，即再减半。",
    },
    # === 盘口读盘 ===
    {
        "category": "盘口读盘",
        "content": "早盘30分钟定全天基调：放量上攻则强势，缩量震荡则观望，低开低走则谨慎。",
    },
    {
        "category": "盘口读盘",
        "content": "尾盘(14:30-15:00)放量拉升=主力次日看多；尾盘跳水=次日大概率低开。",
    },
    # === 交易心理 ===
    {
        "category": "交易心理",
        "content": "盈利时想'够了'，亏损时想'错了'。截断亏损，让利润奔跑。",
    },
    {
        "category": "交易心理",
        "content": "FOMO(错失恐惧)是亏损之源。宁可错过，不可做错。机会永远有。",
    },
    # === 选股策略 ===
    {
        "category": "选股策略",
        "content": "龙头股特征：行业第一、业绩增长、机构重仓、技术面突破。跟风股次之。",
    },
    # === 复盘方法 ===
    {
        "category": "复盘方法",
        "content": "每日复盘四步：1.大盘走势定性 2.板块轮动分析 3.个股买卖点回顾 4.错误总结。",
    },
    # === 债券市场 ===
    {
        "category": "债券市场",
        "content": "国债逆回购(204001/131810)：节前/季末收益率飙升，是现金管理首选。",
    },
    {
        "category": "债券市场",
        "content": "可转债具有'债底保护+股票弹性'双重属性。面值100以下买入安全性高。",
    },
    {
        "category": "债券市场",
        "content": "利率上升→债券价格下跌。关注央行MLF/LPR操作判断利率方向。",
    },
    {
        "category": "债券市场",
        "content": "可转债打新(申购)中签率低但几乎稳赚。上市首日溢价10-30%常见。",
    },
    # === 基本面分析 ===
    {
        "category": "基本面分析",
        "content": "PE<15+ROE>15%+营收增长>10% = 优质价值股。三者缺一不可。",
    },
    {
        "category": "基本面分析",
        "content": "北向资金数据需从数据源获取，不预设具体数值。",
    },
    # === 市场周期 ===
    {
        "category": "市场周期",
        "content": "A股周期规律：一季度春季躁动，四季度估值切换，五穷六绝七翻身。",
    },
    {
        "category": "市场周期",
        "content": "政策底→市场底→经济底，间隔1-3个月。政策信号出现后逐步建仓。",
    },
    # === 大师交易智慧 (时机) ===
    {
        "category": "交易时机",
        "content": "利弗莫尔：等股价突破关键点位再进场，不要在震荡中浪费子弹。确认趋势再行动。",
    },
    {
        "category": "交易时机",
        "content": "巴菲特：别人贪婪时恐惧，别人恐惧时贪婪。极端情绪是最好时机。北向资金连续流出+人人恐慌=买点。",
    },
    {
        "category": "交易时机",
        "content": "索罗斯：重要的不是对错，而是对的时候赚多少，错的时候亏多少。盈亏比>3才出手。",
    },
    {
        "category": "交易时机",
        "content": "利弗莫尔：不要试图抄底逃顶，让市场自己走出底部再跟进。第一波反弹不追，等回踩确认。",
    },
    {
        "category": "交易时机",
        "content": "彼得林奇：投资你了解的行业。散户优势在于你比基金经理更懂自己的行业。不懂不做。",
    },
    {
        "category": "交易时机",
        "content": "达里奥：理解周期位置比选股更重要。信贷周期、情绪周期、政策周期三者共振时重仓。",
    },
    {
        "category": "交易时机",
        "content": "利弗莫尔：亏损时不要加仓摊平，这是加速亏损。正确做法是止损出局，等下一次机会。",
    },
    {
        "category": "交易时机",
        "content": "索罗斯：市场总是错的，但你要在市场纠正错误之前行动。找到市场的谬误并下注。",
    },
    # === 中国顶级基金经理方法论 ===
    {
        "category": "选股方法论",
        "content": "张坤(易方达)：选股看三要素——商业模式好(护城河深)、管理层优秀(诚信能干)、价格合理(安全边际)。长期持有，不做波段。",
    },
    {
        "category": "选股方法论",
        "content": "朱少醒(富国)：好公司+好价格+长期持有。15年管一只基金，年化20%+。核心是不频繁交易，让复利发挥作用。",
    },
    {
        "category": "选股方法论",
        "content": "谢治宇(兴全)：均衡配置，不赌单一赛道。成长股和价值股都要有，行业分散是免费的午餐。PEG<1是买入信号。",
    },
    {
        "category": "择时方法论",
        "content": "董承非(兴全)：大牛市中后期逐步减仓，不赚最后一个铜板。市场亢奋时(成交量暴增+人人谈股)是减仓信号，不是加仓。",
    },
    {
        "category": "择时方法论",
        "content": "傅鹏博(睿远)：市场暴跌后敢于重仓。好公司跌30%是机会不是风险。但前提是公司基本面没有恶化。",
    },
    {
        "category": "风控方法论",
        "content": "葛兰(中欧)：医药投资要分散细分赛道(CXO/创新药/器械/服务)，单一赛道不超过30%。赛道分散+龙头集中=最佳风控。",
    },
    {
        "category": "风控方法论",
        "content": "丘栋荣(中庚)：低估值策略最安全。PB<1+PE<10+高股息=铁底。不在高位接盘，不在泡沫中游泳。",
    },
    {
        "category": "思维框架",
        "content": "张磊(高瓴)：守正用奇。长期主义不是死扛，是在正确的方向上坚持。投创造价值的企业，不做零和博弈。",
    },
    {
        "category": "思维框架",
        "content": "李录(喜马拉雅)：能力圈原则——只投真懂的，不投看似懂的。对一个行业的理解深度，决定了持仓的信心和耐心。",
    },
]


class WebLearner:
    """Multi-source financial knowledge learner.

    Scrapes working Chinese financial sites for educational content.
    Falls back to curated seed knowledge when scraping is limited.
    All learned content is stored to AgentMemory.
    """

    def __init__(self, cache_enabled: bool = True):
        self._cache_enabled = cache_enabled
        self._last_request_time = 0.0

    # ── Public API ────────────────────────────────────────────────────────

    def learn_from_all_sources(self) -> dict:
        """Learn from all available sources. Returns summary."""
        summary = {
            "sources_used": [], "articles_total": 0,
            "concepts": [], "stored_to_memory": 0,
        }

        # Source 1: Sina Finance headlines
        sina = self._scrape_sina_finance()
        if sina:
            summary["sources_used"].append("sina")
            summary["articles_total"] += len(sina)
            concepts = self._extract_concepts_from_texts(sina)
            summary["concepts"].extend(concepts)

        # Source 2: Eastmoney headlines
        em = self._scrape_eastmoney()
        if em:
            summary["sources_used"].append("eastmoney")
            summary["articles_total"] += len(em)
            concepts = self._extract_concepts_from_texts(em)
            summary["concepts"].extend(concepts)

        # Deduplicate concepts
        summary["concepts"] = list(set(summary["concepts"]))

        # Store to memory
        stored = self._store_learning_to_memory(summary)
        summary["stored_to_memory"] = stored

        return summary

    def seed_knowledge_to_memory(self) -> int:
        """Store seed financial knowledge to AgentMemory (one-time)."""
        try:
            from src.agent.memory import AgentMemory
            mem = AgentMemory()
            stored = 0
            for item in SEED_KNOWLEDGE:
                # Check if already exists
                existing = mem.get_recent(limit=50, category="lesson_learned")
                already = any(item["content"][:40] == e.get("content", "")[:40]
                            for e in existing)
                if not already:
                    mem.remember(
                        category="lesson_learned",
                        content=item["content"],
                        context=json.dumps({"source": "seed_knowledge",
                                          "category": item["category"]},
                                         ensure_ascii=False),
                        importance=0.7,
                        date=str(date.today()),
                    )
                    stored += 1
            return stored
        except Exception as e:
            logger.warning(f"Seed knowledge store failed: {e}")
            return 0

    # ── Source Scrapers ────────────────────────────────────────────────────

    @staticmethod
    def _decode_html(raw_bytes: bytes) -> str:
        """Decode HTML bytes with encoding detection."""
        for enc in ["utf-8", "gbk", "gb2312", "gb18030"]:
            try:
                text = raw_bytes.decode(enc)
                if any("一" <= c <= "鿿" for c in text[:500]):
                    return text
            except Exception:
                continue
        return raw_bytes.decode("utf-8", errors="replace")

    def _scrape_sina_finance(self) -> list[str]:
        """Scrape Sina Finance stock page for article headlines."""
        texts = []
        try:
            self._rate_limit()
            url = "https://finance.sina.com.cn/stock/"
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=10) as resp:
                html = self._decode_html(resp.read())
            # Extract article titles from all links
            titles = re.findall(r'<a[^>]*>([^<]{6,80})</a>', html)
            for t in titles[:50]:
                t = html_mod.unescape(t).strip()
                # Filter to financial content with Chinese characters
                if any("一" <= c <= "鿿" for c in t) and len(t) >= 8:
                    texts.append(t)
            logger.info(f"Sina Finance: {len(texts)} headlines")
        except Exception as e:
            logger.debug(f"Sina scrape: {e}")
        return texts

    def _scrape_eastmoney(self) -> list[str]:
        """Scrape Eastmoney headlines."""
        texts = []
        try:
            self._rate_limit()
            url = "https://www.eastmoney.com/"
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=10) as resp:
                html = self._decode_html(resp.read())
            titles = re.findall(r'<a[^>]*>([^<]{6,80})</a>', html)
            for t in titles[:50]:
                t = html_mod.unescape(t).strip()
                if any("一" <= c <= "鿿" for c in t) and len(t) >= 8:
                    texts.append(t)
            logger.info(f"Eastmoney: {len(texts)} headlines")
        except Exception as e:
            logger.debug(f"Eastmoney scrape: {e}")
        return texts

    # ── Concept Extraction ─────────────────────────────────────────────────

    def _extract_concepts_from_texts(self, texts: list[str]) -> list[str]:
        """Extract financial concepts from article texts."""
        found = set()
        combined = " ".join(texts)
        for concept in FINANCE_CONCEPTS:
            if concept in combined:
                found.add(concept)
        return list(found)

    # ── Memory Storage ─────────────────────────────────────────────────────

    def _store_learning_to_memory(self, summary: dict) -> int:
        """Store learning results to AgentMemory."""
        stored = 0
        try:
            from src.agent.memory import AgentMemory
            mem = AgentMemory()
            today = str(date.today())

            # Store meaningful concepts only (not article counts)
            if summary["concepts"]:
                top = summary["concepts"][:8]
                mem.smart_remember(
                    category="market_observation",
                    content=f"今日金融学习({', '.join(summary['sources_used'])}): "
                           f"关键词 {', '.join(top)}",
                    context=json.dumps({"concepts": top, "sources": summary["sources_used"]},
                                     ensure_ascii=False),
                    importance=0.45,
                    date=today,
                )
                stored += 1

        except Exception as e:
            logger.warning(f"Store to memory failed: {e}")

        return stored

    def _rate_limit(self):
        now = time_module.time()
        elapsed = now - self._last_request_time
        if elapsed < 1.0:
            time_module.sleep(1.0 - elapsed)
        self._last_request_time = time_module.time()
