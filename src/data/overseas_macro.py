"""海外宏观观察层传感器 — 贵金属/利率/通胀 → A股情绪前置上下文 (record-only)。

背景 (2026-09-12): 监控层以 A股指数为代理, 缺海外利率/通胀/贵金属维度
([[finagent-macro-gold-blindspot]]); 09-11 美国 CPI + 金价崩盘 FinAgent 察觉但无动作。
本模块补三个传感器, 全 record-only 观察层, 不进任何执行账本/信号:

  ① 贵金属: 518880 黄金ETF 日线(stock_daily 10年已采) + 上海金T+D gds_AUTD / 纽约金 hf_GC 实时(sina)
  ② 美债收益率: akshare bond_zh_us_rate (美2Y/10Y + 中10Y, 日频 → 中美利差)
  ③ 美国CPI年率: akshare macro_usa_cpi_yoy (现值/前值, 捕获昨晚发布的真实值)

黄金作为「信号」已证伪(牛市regime顺风非结构, [[finagent-multiasset-riskparity]]),
这里只做「海外宏观→A股情绪」的前置观察层, 喂简报 + regime 上下文, 不生成交易信号。

数据源可用性(2026-09-12 实测): bond_zh_us_rate 日频到 2026-09-11(美10Y 4.96%);
macro_usa_cpi_yoy 最新发布 2026-08(发布 09-11, 同比 3.4%); macro_usa_cpi_monthly 已停更
(2025-09), 故不用它。akshare 惰性导入, 任一源失败该项为 None, 不阻断整条链路。

Usage:
    from src.data.overseas_macro import fetch_overseas_macro, record_overseas_macro, format_briefing_line
    d = fetch_overseas_macro()          # 内存缓存 10 分钟
    record_overseas_macro()             # 写 observation_overseas_macro (幂等)
    line = format_briefing_line(d)      # 简报一行文本
"""

from __future__ import annotations

import sqlite3
import time
import urllib.request
from datetime import datetime
from typing import Optional

from src.simulation.execution_ledger import DB as MARKET_DB
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DB = MARKET_DB
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"}
CACHE_TTL = 600  # 10 分钟: 盘前/盘后各一次, 不频繁

SCHEMA = """
CREATE TABLE IF NOT EXISTS observation_overseas_macro (
    date TEXT NOT NULL PRIMARY KEY,      -- 交易日 YYYY-MM-DD (幂等键)
    gold_518880_close REAL,              -- 黄金ETF 昨收
    gold_518880_chg REAL,                -- 黄金ETF 涨跌%
    gold_autd REAL,                      -- 上海金T+D 实时(元/克)
    gold_autd_chg REAL,
    gold_comex REAL,                     -- 纽约金 COMEX(美元/盎司)
    gold_comex_chg REAL,
    au_futures_close REAL,               -- 沪金期货主连 收盘(元/克, futures_daily)
    ag_futures_close REAL,               -- 沪银期货主连 收盘(元/千克, futures_daily)
    us2y REAL,                           -- 美债2年(%)
    us10y REAL,                          -- 美债10年(%)
    us10y_chg REAL,                      -- 美债10年 日变动(bp)
    cn10y REAL,                          -- 中债10年(%)
    cpi_date TEXT,                       -- 美国CPI参考月(YYYY-MM)
    cpi_release_date TEXT,               -- 发布日期
    cpi_yoy REAL,                        -- 现值(同比%)
    cpi_prev REAL,                       -- 前值
    collected_at TEXT NOT NULL
);
"""


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=5000")
    return c


def _migrate(c: sqlite3.Connection) -> None:
    """把 `SCHEMA` 后来**新增**的列补到已存在的表上（幂等）。

    ⚠ 2026-09-20 修 —— **本表自建立起每个交易日的写入都在失败，被静默吞了 5 个交易日**：
    `c.execute(SCHEMA)` 是 `CREATE TABLE IF NOT EXISTS`，对**已存在**的表是**空操作**
    ⇒ `au_futures_close` / `ag_futures_close` 这两列（09-12 之后加进 SCHEMA 的）
    **从未被迁移**；而下面那条 `INSERT` 是**显式列名**（18 列）⇒ 必然抛
    `OperationalError: table observation_overseas_macro has no column named au_futures_close`。
    活表实测 **16 列**（缺那两列），表内只有 **1 行**（09-12 上线当天手工测试的 16 值）。
    调用点 `web_server.py` 的 `except Exception: pass` 把它全吞 ⇒ **零告警**。
    **不可自愈**：贵金属/美债是**实时快照**，那天过了造不回来 ⇒ 丢了就是丢了。
    照既有先例 `src/agent/environment_encoder.py:215-221`：`PRAGMA` 查缺 → `ALTER TABLE` 补列。
    """
    want = {"au_futures_close": "REAL", "ag_futures_close": "REAL"}
    have = {r[1] for r in c.execute("PRAGMA table_info(observation_overseas_macro)")}
    for col, typ in want.items():
        if col not in have:
            c.execute(f"ALTER TABLE observation_overseas_macro ADD COLUMN {col} {typ}")


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _fetch_raw(code: str) -> Optional[str]:
    """拉取新浪行情原始字符串 (同 overnight.py 的 Referer + GBK)。"""
    try:
        url = f"https://hq.sinajs.cn/list={code}"
        req = urllib.request.Request(url, headers=HEADERS)
        raw = urllib.request.urlopen(req, timeout=8).read().decode("gbk")
        if '=""' in raw:
            return None
        return raw.split('="')[1].rstrip('";\n')
    except Exception as e:
        logger.debug("overseas_macro %s: %s", code, e)
        return None


def _parse_price_chg(raw: str):
    """解析 hf_/gds_ 通用: parts[0]=当前价, parts[7]=昨收 → (price, chg%)。"""
    try:
        parts = raw.split(",")
        if len(parts) < 8:
            return None, None
        price = float(parts[0])
        prev = float(parts[7])
        if prev <= 0:
            return price, None
        return price, round((price - prev) / prev * 100, 2)
    except (ValueError, IndexError):
        return None, None


def _gold_etf_518880():
    """518880 黄金ETF 最新日线 (stock_daily, 10年已采)。返回 (date, close, change_pct)。"""
    try:
        c = _conn()
        try:
            row = c.execute(
                "SELECT date, close, change_pct FROM stock_daily "
                "WHERE code='518880' AND close IS NOT NULL "
                "ORDER BY date DESC LIMIT 1").fetchone()
        finally:
            c.close()
        return row  # (date, close, chg) or None
    except Exception as e:
        logger.debug("518880 stock_daily: %s", e)
        return None


def _gold_futures():
    """沪金/沪银期货主连最新收盘 (futures_daily, tqsdk 2016 起)。
    补白银维度(现有传感器只有黄金)+ 期货价格。返回 (au_date, au_close, ag_close)。"""
    try:
        c = _conn()
        try:
            au = c.execute(
                "SELECT trade_date, close FROM futures_daily "
                "WHERE symbol='au' AND close IS NOT NULL ORDER BY trade_date DESC LIMIT 1"
            ).fetchone()
            ag = c.execute(
                "SELECT close FROM futures_daily "
                "WHERE symbol='ag' AND close IS NOT NULL ORDER BY trade_date DESC LIMIT 1"
            ).fetchone()
        finally:
            c.close()
        return (au[0], au[1], ag[0] if ag else None) if au else (None, None, None)
    except Exception as e:
        logger.debug("futures_daily au/ag: %s", e)
        return None, None, None


def _treasury():
    """美债收益率 (akshare bond_zh_us_rate)。返回 (us2y, us10y, us10y_chg_bp, cn10y)。"""
    try:
        import akshare as ak
        df = ak.bond_zh_us_rate(start_date="20260601")
        if df is None or len(df) < 2:
            return None, None, None, None
        last = df.iloc[-1]
        prev = df.iloc[-2]
        us2y = last.get("美国国债收益率2年")
        us10y = last.get("美国国债收益率10年")
        cn10y = last.get("中国国债收益率10年")
        us10y_chg = None
        if us10y is not None and prev.get("美国国债收益率10年") is not None:
            us10y_chg = round((us10y - prev["美国国债收益率10年"]) * 100, 1)  # bp
        return (float(us2y) if us2y is not None else None,
                float(us10y) if us10y is not None else None,
                us10y_chg,
                float(cn10y) if cn10y is not None else None)
    except Exception as e:
        logger.debug("bond_zh_us_rate: %s", e)
        return None, None, None, None


def _us_cpi_yoy():
    """美国CPI年率 (akshare macro_usa_cpi_yoy, 停更的 monthly 不用)。
    返回 (参考月, 发布日期, 现值同比%, 前值)。"""
    try:
        import akshare as ak
        df = ak.macro_usa_cpi_yoy()
        if df is None or len(df) == 0:
            return None, None, None, None
        rel = df[df["现值"].notna()]
        if len(rel) == 0:
            return None, None, None, None
        last = rel.iloc[-1]
        return (str(last["时间"]), str(last["发布日期"]),
                float(last["现值"]) if last["现值"] is not None else None,
                float(last["前值"]) if last["前值"] is not None else None)
    except Exception as e:
        logger.debug("macro_usa_cpi_yoy: %s", e)
        return None, None, None, None


def fetch_overseas_macro(force: bool = False) -> dict:
    """拉取海外宏观观察数据 (黄金/美债/CPI)。全降级, 任一失败该项为 None。"""
    now = time.time()
    _cache = getattr(fetch_overseas_macro, "_cache", None)
    _cache_time = getattr(fetch_overseas_macro, "_cache_time", 0)
    if not force and _cache and (now - _cache_time) < CACHE_TTL:
        return _cache

    result = {
        "gold_518880_date": None, "gold_518880_close": None, "gold_518880_chg": None,
        "gold_autd": None, "gold_autd_chg": None,
        "gold_comex": None, "gold_comex_chg": None,
        "au_futures_close": None, "ag_futures_close": None,
        "us2y": None, "us10y": None, "us10y_chg": None, "cn10y": None,
        "cpi_date": None, "cpi_release_date": None, "cpi_yoy": None, "cpi_prev": None,
        "fetched_at": _now_iso(),
    }

    # ① 黄金ETF 日线
    row = _gold_etf_518880()
    if row:
        result["gold_518880_date"], result["gold_518880_close"], result["gold_518880_chg"] = row

    # ② 实时金价 (上海金T+D 元/克 + 纽约金 COMEX 美元/盎司)
    raw_autd = _fetch_raw("gds_AUTD")
    if raw_autd:
        result["gold_autd"], result["gold_autd_chg"] = _parse_price_chg(raw_autd)
    raw_gc = _fetch_raw("hf_GC")
    if raw_gc:
        result["gold_comex"], result["gold_comex_chg"] = _parse_price_chg(raw_gc)

    # ③ 美债收益率
    result["us2y"], result["us10y"], result["us10y_chg"], result["cn10y"] = _treasury()

    # ④ 美国CPI年率
    result["cpi_date"], result["cpi_release_date"], result["cpi_yoy"], result["cpi_prev"] = _us_cpi_yoy()

    # ⑤ 沪金/沪银期货主连(补白银维度 + 期货价格, futures_daily)
    _, result["au_futures_close"], result["ag_futures_close"] = _gold_futures()

    fetch_overseas_macro._cache = result
    fetch_overseas_macro._cache_time = now
    return result


def record_overseas_macro(target_date: Optional[str] = None) -> bool:
    """把当前海外宏观快照写 observation_overseas_macro (record-only, 幂等)。"""
    try:
        data = fetch_overseas_macro()
        d = target_date or datetime.now().strftime("%Y-%m-%d")
        c = _conn()
        try:
            c.execute(SCHEMA)
            _migrate(c)          # ⚠ 必须紧随 SCHEMA —— 见 _migrate docstring
            c.execute(
                """INSERT OR REPLACE INTO observation_overseas_macro
                   (date, gold_518880_close, gold_518880_chg, gold_autd, gold_autd_chg,
                    gold_comex, gold_comex_chg, au_futures_close, ag_futures_close,
                    us2y, us10y, us10y_chg, cn10y,
                    cpi_date, cpi_release_date, cpi_yoy, cpi_prev, collected_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (d, data["gold_518880_close"], data["gold_518880_chg"],
                 data["gold_autd"], data["gold_autd_chg"],
                 data["gold_comex"], data["gold_comex_chg"],
                 data["au_futures_close"], data["ag_futures_close"],
                 data["us2y"], data["us10y"], data["us10y_chg"], data["cn10y"],
                 data["cpi_date"], data["cpi_release_date"], data["cpi_yoy"], data["cpi_prev"],
                 data["fetched_at"]))
            c.commit()
            return True
        finally:
            c.close()
    except Exception as e:
        # ⚠ 2026-09-20: 原为 `logger.warning` + `return False` —— 而**调用点忽略返回值**
        #   ⇒ 效果等同 `except Exception: pass`。观察层这一行**不可自愈**（实时快照，
        #   那天过了造不回来），必须让调用方看得见 ⇒ 记 ERROR 后**上抛**，
        #   由调用方决定「响亮但不阻断 pre_market」（对齐 mairui_ztgc 的 record-only 策略）。
        logger.error("record_overseas_macro 写入失败（该日观察数据将永久缺失）: %s", e)
        raise


def format_briefing_line(data: Optional[dict] = None) -> str:
    """格式化成简报一行文本 (供 orchestrator 盘前上下文 / 晨报)。"""
    d = data or fetch_overseas_macro()
    parts = []
    if d.get("gold_518880_close") is not None:
        s = f"黄金ETF 518880 {d['gold_518880_close']:.3f}"
        if d.get("gold_518880_chg") is not None:
            s += f"({d['gold_518880_chg']:+.2f}%)"
        parts.append(s)
    elif d.get("gold_comex") is not None:
        s = f"纽约金 {d['gold_comex']:.1f}"
        if d.get("gold_comex_chg") is not None:
            s += f"({d['gold_comex_chg']:+.2f}%)"
        parts.append(s)
    if d.get("au_futures_close") is not None:
        s = f"沪金 {d['au_futures_close']:.1f}"
        if d.get("ag_futures_close") is not None:
            s += f" 沪银 {d['ag_futures_close']:.0f}"
        parts.append(s)
    if d.get("us10y") is not None:
        s = f"美债10Y {d['us10y']:.2f}%"
        if d.get("us10y_chg") is not None:
            s += f"({d['us10y_chg']:+.1f}bp)"
        if d.get("cn10y") is not None:
            s += f" 中债10Y {d['cn10y']:.2f}%"
        parts.append(s)
    if d.get("cpi_yoy") is not None:
        s = f"美CPI同比 {d['cpi_yoy']:.1f}%"
        if d.get("cpi_prev") is not None:
            s += f"(前值{d['cpi_prev']:.1f})"
        parts.append(s)
    if not parts:
        return ""
    return "海外宏观: " + " | ".join(parts)
