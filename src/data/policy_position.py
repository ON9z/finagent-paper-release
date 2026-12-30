"""政策→仓位乘数 (岔口2) — 盘前/盘中实时 extract_policy_event + 滚动5日净额。

背景 (#242): 政策新闻此前只落 PolicyEvent 表(噪声大), 从不到达仓位。本模块把「强政策
事件」直接映射成仓位乘数 policy_mult, 与 macro_mult(岔口1) 叠乘作用于买入量。

高精度门(对抗噪声 — 关键词匹配松, 外资可转债曾误判为「央行 monetary -5.0」):
  ① department ∈ {央行, 国务院, 证监会, 财政部}
  ② category  ∈ {monetary, fiscal}
  ③ |impact_score| ≥ 3.5
  ④ 显式动作词(降准/降息/印花税/减税…), 排除「分析/评论/预期」类软文
再滚动 5 交易日净额 net = Σ impact_score(有符号), 平滑残余误报。映射:
  net ≤ -5 → 0.70 | -5<net<0 → 0.85 | net=0 → 1.00 | 0<net<5 → 1.05 | net ≥ 5 → 1.10
升侧封顶 +10%(升仓保守), 降侧可到 -30%。

record-only: 只写 observation_policy_events(幂等), 不碰任何执行账本/信号。

Usage:
    from src.data.policy_position import get_policy_multiplier
    m = get_policy_multiplier()   # 0.70~1.10, 30min 缓存
"""
from __future__ import annotations

import sqlite3
import time
from datetime import date, datetime, timedelta

from src.simulation.execution_ledger import DB as MARKET_DB
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DB = MARKET_DB
POLICY_CACHE_TTL = 1800  # 30min: 盘前/盘中各几次, 不频繁刮新闻
SCRAPE_HOURS = 18        # 只取近 18h 新闻(与盘前简报一致)
ROLLING_DAYS = 7         # 滚动 7 自然日 ≈ 5 交易日

SCHEMA = """
CREATE TABLE IF NOT EXISTS observation_policy_events (
    date TEXT NOT NULL,            -- 交易日 YYYY-MM-DD
    title TEXT NOT NULL,
    department TEXT,
    category TEXT,
    impact_score REAL,
    source TEXT,
    collected_at TEXT NOT NULL,
    PRIMARY KEY (date, title)      -- 幂等
);
"""

# 高精度门参数
HIGH_DEPT = {"央行", "国务院", "证监会", "财政部"}
HIGH_CAT = {"monetary", "fiscal"}
IMPACT_MIN = 3.5
# 中国特有 + 重大罕见政策动作(主门, 无歧义): 只有中国会降准/印花税/专项债/特别国债。
# 刻意排除「逆回购/MLF/LPR/公开市场」等日常例行操作——它们天天出现在分析/评论里,
# 且 _estimate_impact 对无方向词文章默认给正分, 会把「逆回购如何疏堵?」当 +5 利好。
CHINA_ACTION = [
    "降准", "存款准备金", "印花税", "减税", "降费",
    "特别国债", "专项债", "赤字率", "财政赤字",
]
# 外国央行黑名单(用于「央行+降息/加息」分支排除外资央行误判)
FOREIGN_CB = [
    "美联储", "欧洲央行", "欧央行", "日本央行", "日央行", "英国央行", "英央行",
    "澳洲联储", "加拿大央行", "瑞士央行", "韩国央行", "印度央行", "俄罗斯央行",
    "巴西央行", "泰国央行", "印尼央行", "菲律宾央行", "联储",
]
# 分析/评论/预期软文标记(政策未落地): 排除「如何…?」「是否…」「或将…」类提问/展望
ANALYSIS_MARKERS = ["如何", "是否", "或将", "？", "?"]
# ⭐ 2026-09-30（账本 `#212`）：**中国央行【正例】** —— 给下面那条兜底用。
#   ⚠ 这条修法的依据是【那一行自己的注释】：`:126` 逐字写「或 **明确中国央行名** + 利率动作」，
#     ⚠ 而代码原来查的是**裸 `"央行" in text`** ⇒ ⭐ **文档说的是「明确中国央行名」，
#     代码却问「文本里有没有『央行』两个字」** ⇒ ⚠ 几乎任何写「央行」的文章都会过。
#   ⭐ 实测两例被放行（用权威源直接调 `_qualify` 扫全量 591 条输入，只 3 条通过）：
#     「澳新银行预计**澳大利亚央行**将于11月加息…」（⚠ 黑名单里写的是「澳洲联储」）
#     「**高市政府**支持央行近期加息」（⚠ 高市＝日本首相，黑名单里根本没有这个写法）
#   ⇒ ⭐ **改成正例门**：只有出现【明确的中国央行主体】才走这一支 ✓
#   ⚠ **为什么不是「补黑名单」**：⭐ 黑名单是**枚举**，而写法无限（「澳大利亚央行」vs「澳洲联储」
#     就是同一国的两种写法）⇒ ⚠ **补词是止血、⛔ 不是治**（外部复核逐字：「黑名单是给坏形状打补丁，
#     永远追不上新写法」）⇒ ⭐ **形状改成正例 = 默认拒绝**（本仓明训：白名单守卫对外永远沉默）✓
#   ⚠ **不动的**：`FOREIGN_CB`（上面那道）**位置问题本轮不改** —— 它在 `CHINA_ACTION` 之前
#     **全局丢弃**，⚠ 会误杀「美联储加息 ＋ 中国央行降准」这类**混合稿**；⚠ 那是**另一个决定**
#     （外部复核也建议「最好删除或降级为日志」）⇒ ⭐ **已记进 `#212`，⛔ 未动** ✓
CN_CB = ["中国人民银行", "中国央行"]


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=5000")
    return c


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _scrape_recent_news(hours: int = SCRAPE_HOURS) -> list[dict]:
    """抓取新浪 + 东财快讯, 过滤到近 N 小时。任一源失败降级为空, 不阻断。"""
    from src.data.news.scraper import scrape_sina, scrape_eastmoney_fast

    arts: list[dict] = []
    for fn in (scrape_sina, scrape_eastmoney_fast):
        try:
            arts += fn(limit=60)
        except Exception as e:
            logger.debug("policy_position scrape %s: %s", fn.__name__, e)

    cutoff = datetime.now() - timedelta(hours=hours)
    recent = []
    for a in arts:
        pt = a.get("publish_time")
        if pt and pt > cutoff:
            recent.append(a)
    return recent


def _qualify(ev: dict, text: str) -> bool:
    """高精度门: dept × category × |impact| ≥ 3.5 × 中国特有动作词。

    对抗外资央行噪声: 美联储加息 会被 extract_policy_event 经「货币政策/流动性」关键词
    误判成 dept=央行, 故再要求「中国特有动作词」(降准/逆回购/MLF/LPR…美联储不做)或
    「中国央行名+降息/加息」, 且外资央行名直接拒绝。
    """
    if ev.get("department") not in HIGH_DEPT:
        return False
    if ev.get("category") not in HIGH_CAT:
        return False
    try:
        if abs(float(ev.get("impact_score") or 0)) < IMPACT_MIN:
            return False
    except (TypeError, ValueError):
        return False
    # 外国央行文章 → 非中国政策(降准/逆回购/MLF/LPR 中国特有)
    if any(fcb in text for fcb in FOREIGN_CB):
        return False
    # 分析/评论/预期软文 → 非政策落地(「如何…?」「是否…」「或将…」)
    if any(mk in text for mk in ANALYSIS_MARKERS):
        return False
    # 中国特有重大动作词(主门, 无歧义)
    if any(kw in text for kw in CHINA_ACTION):
        return True
    # 或 明确中国央行名 + 利率动作(降息/加息)
    # ⚠ 2026-09-30（账本 `#212`）：本行**原来查的是裸 `"央行"`** ⇒ ⚠ 与上面这句注释
    #   （「**明确中国央行名**」）**不符** ⇒ 实测放行了两条外国央行（见 `CN_CB` 上方那段）。
    #   ⭐ 现改为**正例门**（`CN_CB`）⇒ ⛔ 裸「央行」不再放行（⚠ 歧义 ⇒ 按默认拒绝丢弃）✓
    #   ⚠ 若将来要「分国别加权」，那是**另一条链**（外生宏观 `macro_mult`），⛔ 不在这道门里 ✓
    if any(cn in text for cn in CN_CB) and any(kw in text for kw in ("降息", "加息")):
        return True
    return False


def _persist_event(ev: dict, impact: float) -> None:
    try:
        c = _conn()
        try:
            c.execute(SCHEMA)
            c.execute(
                "INSERT OR IGNORE INTO observation_policy_events "
                "(date, title, department, category, impact_score, source, collected_at) "
                "VALUES (?,?,?,?,?,?,?)",
                (date.today().isoformat(), ev.get("title", ""), ev.get("department", ""),
                 ev.get("category", ""), impact, ev.get("source", ""), _now_iso()))
            c.commit()
        finally:
            c.close()
    except Exception as e:
        logger.warning("persist policy event: %s", e)


def _rolling_net(days: int = ROLLING_DAYS) -> float:
    """滚动 N 日强政策事件净额(有符号 impact_score 求和), clamp [-10, +10]。"""
    try:
        c = _conn()
        try:
            c.execute(SCHEMA)
            cutoff = (date.today() - timedelta(days=days)).isoformat()
            rows = c.execute(
                "SELECT impact_score FROM observation_policy_events WHERE date >= ?",
                (cutoff,)).fetchall()
        finally:
            c.close()
        net = sum(r[0] for r in rows if r[0] is not None)
        return max(-10.0, min(10.0, net))
    except Exception as e:
        logger.warning("policy rolling net: %s", e)
        return 0.0


def _net_to_mult(net: float) -> float:
    if net <= -5:
        return 0.70
    if net < 0:
        return 0.85
    if net == 0:
        return 1.00
    if net < 5:
        return 1.05
    return 1.10


def get_policy_multiplier(force: bool = False) -> float:
    """政策→仓位乘数 (0.70~1.10), 30min 缓存, 失败/无事件返回 1.0(中性不偏置)。"""
    now = time.time()
    _c = getattr(get_policy_multiplier, "_cache", None)
    _t = getattr(get_policy_multiplier, "_cache_time", 0)
    if not force and _c is not None and (now - _t) < POLICY_CACHE_TTL:
        return _c

    mult = 1.0
    try:
        recent = _scrape_recent_news()
        for a in recent:
            title = a.get("title", "") or ""
            content = a.get("content") or ""
            try:
                from src.data.news.policy_extractor import extract_policy_event
                ev = extract_policy_event(title, content, a.get("source"))
            except Exception:
                ev = None
            if ev and _qualify(ev, title + " " + content):
                _persist_event(ev, float(ev.get("impact_score") or 0))
        mult = _net_to_mult(_rolling_net())
    except Exception as e:
        logger.warning("get_policy_multiplier: %s", e)
        mult = 1.0

    get_policy_multiplier._cache = mult
    get_policy_multiplier._cache_time = now
    return mult
