# -*- coding: utf-8 -*-
"""tqsdk 期货主连日线历史采集 → futures_daily 表。

背景: tqsdk(天勤/快期专业版)是 FinAgent 唯一能取到期货历史日线的免费源(主连能回 2016)。
用途: FinAgent 是 A股纸面系统, 期货不直接交易, 只进监控层/观察层——
  - 贵金属 au/ag → 宏观避险传感器(补 09-11 美国 CPI 金价崩盘盲点);
  - 国债 T/TF/TS/TL → 无风险利率 / 红利低波防御的分散器;
  - 股指 IF/IC/IH/IM → 期现基差(升贴水)= 市场情绪领先指标。

数据口径(两个必须知道的坑, 已实测):
  1. 主连未复权: KQ.m@ 是简单拼接历史合约, 换月日有价格跳空(前后合约价差), 跨换月收益率
     会失真; 价格水平/日内涨跌不受影响。做收益率/动量分析前需自行复权。
  2. 自然日切: duration=86400 按自然日(0:00~24:00)切, 夜盘(21:00~次日)归到当天自然日,
     一个「交易日」的完整行情被拆到两个自然日。对宏观价格水平/期现基差无影响。

trial 约束: tqsdk 专业版 trial 到期 **2026-09-28**（**日期本身仍是历史事实**）。
  ⭐⭐ 2026-10-06 一手实测 —— **到期后源【没有】断**：账号落到【免费版】后仍可认证并取数。
     · `TqApi(auth=TqAuth(user, pwd))` 建连**成功**（10-06 02:33）;
     · `KQ.m@SHFE.rb` 日线非 NaN **2610 行 / 2016-01-05 → 2026-09-30**（历史深度**未被截断**）;
     · 1 分钟线 200 根至 2026-09-30 14:59; `get_kline_data_series` 按区间取数亦通;
     · 免费版还给 A 股 `SSE.600000` 日线 2123 行(2018-01-02 起) · 指数 `KQ.i@CFFEX.IF` 2610 行 · tick。
  ⚠ 「最新只到 09-30」**不是**源停了的证据 —— 本仓日历（`is_fallback=False`，权威）
    实测 `10-01 → 10-07` 休市、`most_recent_trading_day() == 2026-09-30`
    ⇒ 09-30 正是**节前最后一个交易日**。这是「**假死：被日历这个默认值挡住**」的教科书样本。
  ⚠ 本行旧文本曾逐字断言「到期后日线与分钟线**再无法免费获取**」——**该断言被上面的实测推翻**
    （原文留在 git 历史里; ⛔ 不删史实，只作订正）。
    ⚠ 那个「09-28 还是 09-29」的日期之争（2026-09-27 那笔订正）**仍然有效**，别混为一谈。
历史已落库后源断不影响存量数据;
⚠ 2026-10-06 订正：末句原写「每日增量更新需在 trial 到期前(或续费)」—— **作废**。
  实测到期后账号落到免费版仍可认证并取数 ⇒ 每日增量**照常可跑**，不需要续费。
  ⚠ 真正的风险换了一个：免费版的**能力面**由平台单方面可调（`_grants['expiry_date']` 已作废）
  ⇒ 本模块在取数失败时应**明确报错**，⛔ 不要静默返回空表（静默空表是这类系统最贵的坏法）。

用法:
    python -m src.data.market.futures_daily            # 全量更新 10 个主连
    python -m src.data.market.futures_daily IF au      # 只更新指定品种

观察层 record-only, 不写账本/不 place_order。
"""

from __future__ import annotations

import os
import sqlite3
import sys
import time
from datetime import datetime

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# (品种码, 交易所, tqsdk 主连代码, 名称)
FUTURES = [
    ("IF", "CFFEX", "KQ.m@CFFEX.IF", "沪深300股指"),
    ("IC", "CFFEX", "KQ.m@CFFEX.IC", "中证500股指"),
    ("IH", "CFFEX", "KQ.m@CFFEX.IH", "上证50股指"),
    ("IM", "CFFEX", "KQ.m@CFFEX.IM", "中证1000股指"),
    ("T",  "CFFEX", "KQ.m@CFFEX.T",  "10年期国债"),
    ("TF", "CFFEX", "KQ.m@CFFEX.TF", "5年期国债"),
    ("TS", "CFFEX", "KQ.m@CFFEX.TS", "2年期国债"),
    ("TL", "CFFEX", "KQ.m@CFFEX.TL", "30年期国债"),
    ("au", "SHFE",  "KQ.m@SHFE.au",  "沪金"),
    ("ag", "SHFE",  "KQ.m@SHFE.ag",  "沪银"),
]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS futures_daily (
    symbol       TEXT NOT NULL,      -- 'IF'/'au' 等品种码
    exchange     TEXT NOT NULL,      -- 'CFFEX'/'SHFE'
    name         TEXT,               -- 中文名
    trade_date   TEXT NOT NULL,      -- 'YYYY-MM-DD' (自然日, 见模块 docstring 口径)
    open         REAL,
    high         REAL,
    low          REAL,
    close        REAL,
    volume       REAL,               -- 成交量(手)
    open_oi      REAL,               -- 开盘持仓量(手)
    close_oi     REAL,               -- 收盘持仓量(手)
    collected_at TEXT,
    src          TEXT,               -- 来源: 'tqsdk'(本文件) / 'akshare'(回退脚本) / NULL=未标注
                                     -- ⚠ 2026-09-21 加。存量 175,116 行已回填 'tqsdk'。
                                     --   起因: 两源 open 口径不同（⭐ 2026-10-06 订正：原写的
                                     --   「tqsdk trial 到期后必须换源」已作废 —— 源未断；
                                     --   真正的起因是下面这条实测，它独立成立）
                                     --   (重叠段实测只有 13~16% 一致) ⇒ 同一列会混两种口径,
                                     --   **必须能看出哪行是哪源**(铁律: 混了要标注)。
                                     --   ⇒ 回退脚本写 'akshare', 且**只插入新日期、不覆盖已有行**
                                     --     (覆盖会让一行里既有 akshare 的 close 又有 tqsdk 的 open,
                                     --      而一列 src 只能写一个值 ⇒ 标注欠描述)。
                                     -- ⚠ **本文件的 INSERT 目前未写 src** ⇒ 由本文件写入的行 src 为 NULL,
                                     --   与"存量已回填 tqsdk"**不一致** ⇒ 见下方 TODO。
    PRIMARY KEY (symbol, trade_date)
)
"""


def _load_env() -> dict[str, str]:
    env: dict[str, str] = {}
    paths = [r"C:/Users/<USER>\finagent\.env", ".env"]
    for p in paths:
        if os.path.exists(p):
            for line in open(p, encoding="utf-8"):
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    env.setdefault(k, v)
            break
    return env


def _f(v):
    """float 或 None(NaN→None)。"""
    try:
        x = float(v)
        return None if x != x else x
    except (TypeError, ValueError):
        return None


def _build_api():
    from tqsdk import TqApi, TqAuth
    env = _load_env()
    user = env.get("TQ_USER", "")
    pwd = env.get("TQ_PASSWORD", "")
    if not user or not pwd:
        raise RuntimeError("缺少 TQ_USER/TQ_PASSWORD(见 .env)。")
    return TqApi(auth=TqAuth(user, pwd))


def _fetch_symbol(api, kq_code: str) -> list[tuple]:
    """拉一个主连全历史(10000 根上限), 归一化为落库行列表。"""
    from tqsdk.tafunc import time_to_datetime
    kl = api.get_kline_serial(kq_code, 86400, data_length=10000)
    klc = kl.dropna(subset=["close"])
    rows = []
    for _, r in klc.iterrows():
        dt = r["datetime"]
        if dt != dt:  # NaN 占位行
            continue
        rows.append((
            time_to_datetime(int(dt)).date().isoformat(),
            _f(r["open"]), _f(r["high"]), _f(r["low"]), _f(r["close"]),
            _f(r["volume"]), _f(r["open_oi"]), _f(r["close_oi"]),
        ))
    return rows


def _write(symbol: str, exchange: str, name: str, rows: list[tuple]) -> int:
    if not rows:
        return 0
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=60000")
    try:
        conn.execute(_SCHEMA)
        conn.executemany(
            # ⚠ 2026-09-21 补 `src='tqsdk'`：本表新增 src 列后，**存量 175,116 行已回填 'tqsdk'**，
            #   若本路径不写 src，则由它新写的行 src 为 NULL ⇒ 与存量**同一列的语义分叉**。
            #   （回退脚本写 'akshare'；该列用来区分来源，本项目铁律: 混了口径必须标注。）
            """INSERT OR REPLACE INTO futures_daily
               (symbol, exchange, name, trade_date, open, high, low, close,
                volume, open_oi, close_oi, collected_at, src)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?, 'tqsdk')""",
            [(symbol, exchange, name, d, o, h, lo, c, v, oi, ci,
              datetime.now().isoformat()) for (d, o, h, lo, c, v, oi, ci) in rows],
        )
        conn.commit()
    finally:
        conn.close()
    return len(rows)


# ⭐ 上一次 update() 的异常登记。⚠ 用**模块级名字**，⛔ 不用「挂在函数对象上的属性」那种写法
#   —— 后者取的时候要走**动态属性访问**，会给本仓写面审计（scripts/audit_write_paths.py 第 ③ 节，
#   扫的就是动态调用）白添一个面，而那个面我根本不需要。
#   ⚠ 本条注释**故意不写出那几个被扫描的关键字** —— 一个只解释某个坑的句子，自己也会踩同一个坑
#     （那节是正则扫描，不是语法树：写出来就会被它命中）。
_LAST_ANOMALIES: dict = {"failed": [], "empty_known": []}


def _existing_counts() -> dict[str, int]:
    """库内每个 symbol 的现有行数。只读；库不存在/表不存在 ⇒ 空 dict(不炸)。"""
    if not os.path.exists(DB):
        return {}
    try:
        conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
        try:
            return {r[0]: r[1] for r in conn.execute(
                "SELECT symbol, COUNT(*) FROM futures_daily GROUP BY symbol")}
        finally:
            conn.close()
    except sqlite3.Error:
        return {}


def update(symbols: list[str] | None = None) -> dict:
    """拉指定品种(默认全部)主连全历史并覆盖落库。返回 {symbol: 落库行数}。

    ⭐ 2026-10-06 落地模块 docstring 里那条要求(「取数失败要**明确报错**，⛔ 不要静默返回空表」)：
      · **异常** 与 **空结果** 从此**分开计**（原代码把 `rows = []` 用在异常路径上，
        两个不同的事实被压成同一个形状 ⇒ 下游无法区分「源坏了」与「源说没有」）。
      · 双向判据（⛔ 不是「看到空就报警」）：**库内本来有行的品种**取回空/异常 ⇒ 异常；
        **库内从来没见过**的品种取回空 ⇒ 正常（新品种未挂牌）。
      · ⚠ 返回值**仍是 `{symbol: int}`**（调用方 `web_server` 用 `sum(res.values())`）
        ⇒ 异常信息只在**日志**里出声 + `main()` 的**退出码**，⛔ 不改这个契约
        （`scheduler.py:106` 明写「观察层数据, 失败不阻断(不 raise)」）。
    """
    # ⚠ 先清空 —— 否则上一次调用的异常会残留，被本次的 `main()` 读成「这次也异常」
    _LAST_ANOMALIES["failed"] = []
    _LAST_ANOMALIES["empty_known"] = []
    targets = [f for f in FUTURES if (not symbols or f[0] in symbols)]
    if not targets:
        print("[错误] 无匹配品种。可用:", [f[0] for f in FUTURES], flush=True)
        return {}

    have = _existing_counts()
    api = _build_api()
    result: dict = {}
    failed: list[tuple[str, str]] = []     # (symbol, 原因) —— 抛异常/重试仍失败
    empty_known: list[str] = []            # 库内有行却取回空 ⇒ 异常
    try:
        for symbol, exchange, kq, name in targets:
            err = ""
            for attempt in range(2):
                try:
                    rows = _fetch_symbol(api, kq)
                    break
                except Exception as e:  # noqa: BLE001
                    err = f"{type(e).__name__}: {str(e)[:80]}"
                    if attempt == 0:
                        print(f"  [重试] {symbol} 失败({str(e)[:80]}), 重试一次…", flush=True)
                        time.sleep(3)
                        continue
                    print(f"  [失败] {symbol} {kq}: {str(e)[:100]}", flush=True)
                    rows = None            # ⚠ 用 None 表示「没取到」, ⛔ 不再用 [] 冒充「取到了空」
            if rows is None:
                # ⚠ 不写库：写 0 行会把「失败」静默烙成「今天没数据」
                result[symbol] = 0
                failed.append((symbol, err))
                continue
            n = _write(symbol, exchange, name, rows)
            result[symbol] = n
            if rows:
                first, last = rows[0][0], rows[-1][0]
                print(f"  [OK] {symbol} {name}: {n} 根, {first} → {last}", flush=True)
            elif have.get(symbol, 0) > 0:
                empty_known.append(symbol)
                print(f"  [❌空] {symbol} {name}: 取回 0 行, 而库内已有 {have[symbol]} 行 "
                      f"⇒ ⚠ 上游异常, 需人看", flush=True)
            else:
                print(f"  [空] {symbol} {name}: 无数据(库内本来也没有)", flush=True)

        # ⭐ 失败必须出声 —— 静默空表是这类系统最贵的坏法（模块 docstring 原话）。
        if failed or empty_known:
            print(f"[❌异常] 失败={len(failed)} {[s for s, _ in failed]} "
                  f"| 库内有行却取回空={empty_known} ⇒ ⚠ 本次结果**不可当作'今日无数据'**",
                  flush=True)
            for s, why in failed:
                print(f"          · {s}: {why}", flush=True)
        _LAST_ANOMALIES["failed"] = failed            # 供调用方/测试读
        _LAST_ANOMALIES["empty_known"] = empty_known
    finally:
        try:
            api.close()
        except Exception:
            pass
    return result


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    symbols = sys.argv[1:] if len(sys.argv) > 1 else None
    t0 = time.time()
    print(f"[开始] tqsdk 期货主连日线更新, 品种: {symbols or '全部 10 个'}", flush=True)
    result = update(symbols)
    total = sum(result.values())
    print(f"[完成] 共落库 {total} 条, 耗时 {time.time()-t0:.0f}s", flush=True)
    # ⭐ CLI 的「明确报错」出口：有异常/既有品种取回空 ⇒ 退出码非 0。
    #   ⛔ 不 raise（`update()` 契约见其 docstring），只让【退出码】承载这个事实。
    if _LAST_ANOMALIES["failed"] or _LAST_ANOMALIES["empty_known"]:
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
