"""腾讯(腾讯证券)日线兜底源 — 与 Sina 完全独立的第二数据源。

Sina 的 K 线接口 (money.finance.sina.com.cn) 对单 IP 有反爬限流, 连续请求约 4000 次后
会返回 HTTP 456 (请求过于频繁), 导致批量采集时剩余约 2000 只股票采不到。腾讯证券
(web.ifzq.gtimg.cn) 是独立的 HTTP 接口、免费免 token、无此限流, 作为 Sina 失败时的
第二兜底源, 可恢复 Sina 456 封禁期间的缺失日线。

字段顺序 (腾讯 qfqday/day 数组):
  [日期 "YYYY-MM-DD", 开盘, 收盘, 最高, 最低, 成交量]
注意: 腾讯的字段顺序是 open/close/high/low (收盘在开盘后), 与常规 OHLC 不同。
"""

from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime

import pandas as pd

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# 与 SinaClient 的 daily_cols 保持一致
_DAILY_COLS = [
    "date", "open", "high", "low", "close",
    "volume", "amount", "change_pct", "turnover",
]

_KLINE_URL = (
    "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
    "?param={sym},day,,,{datalen},qfq"
)
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Referer": "https://gu.qq.com/",
}

# 实时行情+估值接口 (qt.gtimg.cn, HTTP GBK, 无 IP 限流)。
_QUOTE_URL = "https://qt.gtimg.cn/q={syms}"


def _market_symbol(code: str) -> str:
    """股票代码 → 腾讯市场前缀 (sh/sz/bj)。5/6/9 沪市, 其余深市, **北交所 bj**。

    ⚠⚠ 2026-09-27 修（账本 `106` 子项④ + 交易所前缀普查闸）：原为
    `"sh" if code[0] in ("5","6","9") else "sz"` ⇒ ⛔ **北交所（4/8/92 开头）被发成 `sz.`**。

    ⭐ **而腾讯【支持 `bj`】（本机实测，⛔ 不是照抄文档）**：
      · `bj430047` ⇒ `v_bj430047="62~诺思兰德~…"` ✓
      · `bj920001` ⇒ `v_bj920001="62~纬达光电~…"` ✓   （⭐ `92` 段也支持）
      · `bj830799` ⇒ `v_bj830799="62~艾融软件~…"` ✓
      ⛔ 而 `sh920001` / `sz430047` ⇒ **`v_pv_none_match="1"`（查不到）**
    ⇒ ⛔ **原实现是【静默查不到】，⛔ 不是报错** —— 最坏的那种失败形态。

    ⚠ 判据（按**类别**，⛔ 不是形状）：北交所 = `code[0] in ("4","8") or code[:2] == "92"`
    （⭐ 与 `src/agent/attribution.py:131-132` 的权威判据逐字一致）。
    ⚠ 被 `tests/test_exchange_prefix_census.py` 钉住（⚠ 该闸会强制本处不再是未处理点）。
    """
    c = str(code).strip()
    if c[:1] in ("4", "8") or c[:2] == "92":
        return "bj" + c
    prefix = "sh" if c[:1] in ("5", "6", "9") else "sz"
    return prefix + c


def _parse_date(s: str) -> "datetime.date":
    s = str(s).replace("-", "")
    return datetime.strptime(s, "%Y%m%d").date()


def get_stock_daily(code: str, start_date: str, end_date: str) -> pd.DataFrame:
    """获取日线数据 (腾讯兜底), 返回 Sina 兼容 daily_cols 格式。

    Args:
        code: 股票/ETF 代码, 如 "000962"、"600519"、"159003"。
        start_date / end_date: "YYYYMMDD" 或 "YYYY-MM-DD"。

    Returns:
        DataFrame, 列: date/open/high/low/close/volume/amount/change_pct/turnover。
        失败返回空 DataFrame。
    """
    code = str(code).strip()
    sym = _market_symbol(code)
    try:
        start_d = _parse_date(start_date)
        end_d = _parse_date(end_date)
        days = (end_d - start_d).days + 1
        # 交易日约 = 自然日 * 0.7, 加缓冲覆盖周末/节假日 + 前一日(算 pre_close)
        datalen = max(10, int(days * 0.7) + 10)
    except (ValueError, TypeError):
        return pd.DataFrame(columns=_DAILY_COLS)

    url = _KLINE_URL.format(sym=sym, datalen=datalen)
    req = urllib.request.Request(url, headers=_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        data = json.loads(raw)
    except Exception as e:
        logger.debug("tencent 日线获取失败 %s: %s", code, e)
        return pd.DataFrame(columns=_DAILY_COLS)

    node = (data.get("data") or {}).get(sym) or {}
    bars = node.get("qfqday") or node.get("day") or []
    if not bars:
        return pd.DataFrame(columns=_DAILY_COLS)

    # 解析: [日期, 开, 收, 高, 低, 量]
    parsed = []
    for b in bars:
        try:
            d = str(b[0]).replace("-", "")
            if len(d) != 8:
                continue
            # 腾讯 volume 单位为「手」(1 手=100 股), Sina K 线为「股」。
            # 统一换算成股, 否则与 Sina 采到的数据量级差 100 倍 (amount 同样错 100 倍)。
            # 例外: 科创板(688/689)腾讯返回的 b[5] 已是「股」而非「手」, 再 ×100 会放大
            # 100 倍 —— 09-10 起科创板日线 volume 全量 ×100 膨胀的根因(#229)。
            star_lot = 1 if code.startswith(("688", "689")) else 100
            parsed.append({
                "date": d,
                "open": float(b[1]),
                "close": float(b[2]),
                "high": float(b[3]),
                "low": float(b[4]),
                "volume": float(b[5]) * star_lot,
            })
        except (ValueError, TypeError, IndexError):
            continue

    if not parsed:
        return pd.DataFrame(columns=_DAILY_COLS)
    parsed.sort(key=lambda x: x["date"])

    start_s = start_date.replace("-", "")
    end_s = end_date.replace("-", "")

    rows = []
    prev_close = 0.0
    for r in parsed:
        if r["date"] < start_s or r["date"] > end_s:
            prev_close = r["close"]  # 追踪区间外前一日收盘价 (算 change_pct/pre_close)
            continue
        o, h, l, c, v = r["open"], r["high"], r["low"], r["close"], r["volume"]
        change_pct = round((c - prev_close) / prev_close * 100, 2) if prev_close > 0 else 0.0
        avg_price = (o + h + l + c) / 4 if (o + h + l + c) > 0 else c
        rows.append({
            "date": r["date"],
            "open": o, "high": h, "low": l, "close": c,
            "volume": v,
            "amount": round(v * avg_price, 2),  # K线接口无真实成交额, 用 volume×均价估算
            "change_pct": change_pct,
            "turnover": 0.0,
            "pre_close": prev_close,
        })
        prev_close = c

    if not rows:
        return pd.DataFrame(columns=_DAILY_COLS)
    return pd.DataFrame(rows)


def get_quotes(codes: list) -> dict:
    """批量实时行情+估值 — 腾讯财经 qt.gtimg.cn (HTTP GBK, 不封 IP)。

    返回 {code: {...}}。字段索引 (按 '~' 切分, 0-based):
      [3]现价  [38]换手率%  [39]PE(TTM)  [44]流通市值(亿)
      [45]总市值(亿)  [46]PB  [47]涨停价  [48]跌停价

    失败(网络异常)返回空 dict, 单只字段缺失则该字段取 0.0。
    """
    if not codes:
        return {}

    syms = [_market_symbol(str(c).strip()) for c in codes]
    url = _QUOTE_URL.format(syms=",".join(syms))
    req = urllib.request.Request(url, headers=_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("gbk", errors="replace")
    except Exception as e:
        logger.debug("tencent 行情获取失败: %s", e)
        return {}

    def _f(parts, i):
        try:
            v = parts[i]
            return float(v) if v not in ("", "-", None) else 0.0
        except (ValueError, TypeError, IndexError):
            return 0.0

    out = {}
    for m in re.finditer(r'v_(\w+)="([^"]*)"', raw):
        sym = m.group(1)
        code = sym[-6:]
        f = m.group(2).split("~")
        if len(f) < 49:
            continue
        out[code] = {
            "price": _f(f, 3),
            "pe_ttm": _f(f, 39),
            "pb": _f(f, 46),
            "mcap_yi": _f(f, 45),
            "float_mcap_yi": _f(f, 44),
            "turnover_pct": _f(f, 38),
            "limit_up": _f(f, 47),
            "limit_down": _f(f, 48),
        }
    return out


def get_stock_quotes(symbols: list) -> pd.DataFrame:
    """批量实时行情(腾讯兜底) — 返回 SinaClient.get_stock_quotes 同构 DataFrame。

    分钟采集的兜底源。mootdx 0.11.x fresh-install 默认服务器连不上(quotes() 返回空),
    腾讯 qt.gtimg.cn 是纯 HTTP、免 token、不封 IP, 作为 Sina 失败时的第二兜底。

    字段索引(按 '~' 切分, 0-based):
      [1]名称 [2]代码 [3]现价 [4]昨收 [5]今开 [6]成交量(手)
      [32]涨跌% [33]最高 [34]最低 [35]"价/量(手)/额(元)" [38]换手率%

    Returns:
        DataFrame 列: code/name/open/prev_close/price/high/low/volume/amount/
        change_pct/turnover。失败返回空 DataFrame。
    """
    _QUOTE_COLS = ["code", "name", "open", "prev_close", "price", "high", "low",
                   "volume", "amount", "change_pct", "turnover"]
    if not symbols:
        return pd.DataFrame(columns=_QUOTE_COLS)

    def _f(parts, i):
        try:
            v = parts[i]
            return float(v) if v not in ("", "-", None) else 0.0
        except (ValueError, TypeError, IndexError):
            return 0.0

    all_records: list = []
    syms = list(dict.fromkeys(_market_symbol(str(s).strip()) for s in symbols))
    for i in range(0, len(syms), 50):  # 与 Sina 一致每批 50 只, 避免 URL 过长
        batch = syms[i:i + 50]
        url = _QUOTE_URL.format(syms=",".join(batch))
        req = urllib.request.Request(url, headers=_HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("gbk", errors="replace")
        except Exception as e:
            logger.debug("tencent 行情获取失败: %s", e)
            continue
        for m in re.finditer(r'v_(\w+)="([^"]*)"', raw):
            code = m.group(1)[-6:]
            f = m.group(2).split("~")
            if len(f) < 49:
                continue
            vol_hand = _f(f, 6)
            try:
                amount = float(f[35].split("/")[2])
            except (ValueError, IndexError):
                amount = _f(f, 37) * 10000  # 万元 → 元 兜底
            price = _f(f, 3)
            prev_close = _f(f, 4)
            change_pct = round((price - prev_close) / prev_close * 100, 2) if prev_close > 0 else 0.0
            all_records.append({
                "code": code,
                "name": f[1].strip() if len(f) > 1 else "",
                "open": _f(f, 5),
                "prev_close": prev_close,
                "price": price,
                "high": _f(f, 33),
                "low": _f(f, 34),
                "volume": vol_hand * 100,  # 手 → 股, 与 Sina 对齐
                "amount": amount,
                "change_pct": change_pct,
                "turnover": _f(f, 38),
            })

    return pd.DataFrame(all_records, columns=_QUOTE_COLS) if all_records else pd.DataFrame(columns=_QUOTE_COLS)
