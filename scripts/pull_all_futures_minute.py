# -*- coding: utf-8 -*-
"""tqsdk 期货**全品种 1 分钟线**抢拉（09-17 建，应对 trial 2026-09-28 到期）。

⚠ 2026-10-06 订正：天勤 trial 到期后账号落到【免费版】，**源没有断**
  （一手实测：认证成功 / `KQ.m@SHFE.rb` 日线 2610 行回 2016 / 1min 至 2026-09-30 14:59 /
    `get_kline_data_series` 区间取数亦通 —— 见 `src/data/market/futures_daily.py` 模块 docstring）
  ⇒ 本行「应对到期」与下面「源 11 天后就断」两个前提**已作废**。
    ⚠ 保留原文意思（史实），只作订正：抢拉仍然值得做（历史深度早拉早得），但**不是**赶在断源前。

背景: `src/data/market/futures_minute.py` 只覆盖硬编码 10 品种(已 699 万根 1min)。
tqsdk 实际提供 89 品种 → **78 个从未采过分钟线**，而源 11 天后就断。

⚠ 实测更正: 单元测试口径 —— 现有 futures_minute 是 **1 分钟线**(IF 240 bar/日、au 456 bar/日)，
**不是** 记忆 `finagent-tqsdk-minute-line-feasibility` 里写的「30min」。本脚本沿用 1min。

规模: 10 品种 ≈ 699 万根 → 88 品种 ≈ 6000 万根(视各品种起始年而定)。
      按实测抓取率(IF 2020 全年 5.8 万根/5.4s)估算, 净抓取 ~1.5h, 含落库+限流约 **5~20h**。
      故: **断点续跑**(逐品种跳过已完成) + **按价值排序**(先拉最可能有故事的品种,
      部分完成也有用) + 分离进程(不随会话死)。

口径: 与 futures_minute.py 完全一致(主连未复权 / 夜盘归实际交易时刻 / 北京时间)。
      两个口径坑见其模块 docstring。

用法:
    python scripts/pull_all_futures_minute.py                # 续跑全部(按优先级)
    python scripts/pull_all_futures_minute.py --only rb,cu   # 指定品种
    python scripts/pull_all_futures_minute.py --list         # 只列计划不抓
"""
from __future__ import annotations

import argparse
import datetime as _dt
import os
import re
import sqlite3
import sys
import time

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
DAILY_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
LOG = os.path.join("scripts", "_pull_all_futures_minute.log")
def _default_end() -> _dt.date:
    """最后一个**已收盘**的交易日（修 09-17 #127）。

    ⚠️ 原来硬编码 `date(2026,9,16)` —— **次日跑就会把 09-17 判成"未完成"**，
    或更糟: 隔几天跑会把已有缺口判成"已完成"而**静默跳过**。
    不能用 `date.today()`: 盘中今日只有半截 bar; 周末/节假日又不是交易日。

    规则: 今天是交易日且已过 15:30(收盘+结算余量) → 今天; 否则取**上一个交易日**。
    走真实交易日历(本地缓存优先), 异常时回退「昨天」(宁可多拉一天, 不可漏)。
    """
    today = _dt.date.today()
    after_close = _dt.datetime.now().time() >= _dt.time(15, 30)
    try:
        from src.utils.calendar import TradingCalendar
        cal = TradingCalendar()
        if after_close and cal.is_trading_day(today):
            return today
        return cal.prev_trading_day(today - _dt.timedelta(days=1))
    except Exception:
        return today if after_close else today - _dt.timedelta(days=1)


END = _default_end()
_SKIP_EXCHANGES = {"KQD"}

# 价值优先级: 黑色/有色/能化(中国宏观与产业核心) → 农产品 → 其余。
# 未列入的按日线行数从多到少兜底。
_PRIORITY = [
    "rb", "hc", "i", "j", "jm",          # 黑色
    "cu", "al", "zn", "ni", "pb", "sn",  # 有色
    "sc", "TA", "MA", "pp", "l", "v", "eg", "ru", "bu", "fu",  # 能化
    "m", "y", "p", "a", "b", "c", "cs",  # 农产品
    "au", "ag", "IF", "IC", "IH", "IM",  # 贵金属/股指(已有, 排后)
]


def _log(msg: str) -> None:
    line = f"[{_dt.datetime.now():%H:%M:%S}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def _f(v):
    try:
        x = float(v)
        return None if x != x else x
    except (TypeError, ValueError):
        return None


def _load_env() -> dict:
    env = {}
    for p in (r"C:/Users/<USER>\finagent\.env", ".env"):
        if os.path.exists(p):
            for line in open(p, encoding="utf-8"):
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    env.setdefault(k, v)
            break
    return env


def discover(api) -> list[tuple]:
    """→ [(symbol, exchange, kq_code, name)], 排除 KQD, 同名跨所加前缀。"""
    from src.data.market.futures_daily import FUTURES
    known = {f[0]: f[3] for f in FUTURES}
    by_key = {}
    for s in api.query_quotes(ins_class="FUTURE"):
        if "." not in s:
            continue
        ex, prod = s.split(".", 1)
        if ex in _SKIP_EXCHANGES:
            continue
        m = re.match(r"^([A-Za-z]+)", prod)
        if m:
            by_key.setdefault((ex, m.group(1)),
                              (m.group(1), ex, f"KQ.m@{ex}.{m.group(1)}",
                               known.get(m.group(1), m.group(1))))
    cnt: dict[str, int] = {}
    for p, *_ in by_key.values():
        cnt[p] = cnt.get(p, 0) + 1
    out = []
    for (ex, p), (_p, _e, code, name) in sorted(by_key.items()):
        out.append((p if cnt[p] == 1 else f"{ex}.{p}", ex, code, name))
    return out


def first_year(conn_daily, symbol: str) -> int:
    """该品种日线的最早年份(日线已在 Phase 1 拉全) → 分钟线起始年。"""
    r = conn_daily.execute("SELECT MIN(trade_date) FROM futures_daily WHERE symbol=?",
                           (symbol,)).fetchone()
    if r and r[0]:
        return int(str(r[0])[:4])
    return 2016


def existing_min_days(conn) -> dict:
    try:
        return {r[0]: r[1] for r in conn.execute(
            "SELECT symbol, COUNT(*) FROM futures_minute GROUP BY symbol")}
    except sqlite3.OperationalError:
        return {}


def incomplete_symbols(conn) -> set:
    """**已拉但未拉完**的品种(修 09-17 #127)。

    ⚠️ 原判据是「该品种有没有行」(`p[0] not in have`)。但逐品种是**跨年分块**拉的,
    中途被杀会留下**半截数据** —— 而"有行"就算完成 → 续跑时被**永久跳过**, 缺口无人补。
    正确判据是**末条时间戳 vs END**: 未达 END 的都要续(多拉一遍无害, INSERT OR REPLACE 幂等)。

    这条也是「暂停-恢复」能安全实施的前提: 没有它, 任何中断都会静默留缺口。
    """
    try:
        return {r[0] for r in conn.execute(
            "SELECT symbol FROM futures_minute GROUP BY symbol "
            "HAVING MAX(substr(ts,1,10)) < ?", (str(END),))}
    except sqlite3.OperationalError:
        return set()


def plan_blocks(y0: int, end: _dt.date, have_until: _dt.date | None = None) -> list[tuple]:
    """要拉的**年块**。⭐ `have_until` = 该品种**已有**数据到哪天 ⇒ 只从那里续。

    ⚠ 为什么必须有这个参数（2026-09-27 新立项）：`incomplete_symbols`（`:151`，修 09-17 `#127`）
    已经**判对了**「谁没拉完」，⛔ 但**执行粒度**是 `range(y0, END.year + 1)`
    ⇒ 从品种**最早年份**重拉全部（88 品种 × 11 块）⇒ 每次中断续跑都要**重拉全史**
    （本文件 docstring 自记「含落库+限流约 5~20h」）。⇒ ⭐ **判据修对了、代价没修。**

    ⭐ 实测对照（2026-09-27，同一个 4 天缺口）：按本函数只发 **1 块/品种** ⇒
    88 品种 **2.2 分钟**跑完；全史重拉要 5~20h，**而源当天就到期 ⇒ 根本跑不完**。

    ⚠ `have_until=None`（新品种 / 库里没有）⇒ 退回从 `y0` 全量，
    **行为与改动前逐字相同**（⛔ 不许把新逻辑漏到首次全量上）。
    """
    start = max(_dt.date(y0, 1, 1), have_until) if have_until else _dt.date(y0, 1, 1)
    out = []
    for y in range(y0, end.year + 1):
        s = max(_dt.date(y, 1, 1), start)
        e = min(_dt.date(y, 12, 31), end)
        if s <= e:
            out.append((s, e))
    return out


def fetch_block(api, kq_code: str, s: _dt.date, e: _dt.date) -> list[tuple]:
    """拉一块 1min。⚠ 时间戳量纲自动归一(series API 实测是**秒**, 不是纳秒)。"""
    df = api.get_kline_data_series(kq_code, 60, s, e)
    if df is None or len(df) == 0:
        return []
    out = []
    for _, r in df.iterrows():
        dt = r["datetime"]
        if dt != dt:
            continue
        ts = int(dt)
        if ts > 1e15:
            ts /= 1e9
        elif ts > 1e12:
            ts /= 1e3
        d = _dt.datetime.fromtimestamp(ts, _dt.timezone.utc) + _dt.timedelta(hours=8)
        out.append((d.strftime("%Y-%m-%d %H:%M:%S"),
                    _f(r["open"]), _f(r["high"]), _f(r["low"]), _f(r["close"]),
                    _f(r["volume"]), _f(r["open_oi"]), _f(r["close_oi"])))
    return out


def write_min(conn, symbol, exchange, name, rows) -> int:
    if not rows:
        return 0
    now = _dt.datetime.now().isoformat()
    conn.executemany(
        """INSERT OR REPLACE INTO futures_minute
           (symbol,exchange,name,ts,open,high,low,close,volume,open_oi,close_oi,collected_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        [(symbol, exchange, name, ts, o, h, lo, c, v, oi, ci, now)
         for (ts, o, h, lo, c, v, oi, ci) in rows])
    return len(rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--list", action="store_true")
    # ⚠ 准则 15：改「从 y0 重拉」为「从 MAX(ts) 续」会**移掉一条隐性路径**（原来再跑一次
    #    就是全史重拉）⇒ ⛔ 必须留一个**显式出口**，否则「重拉全史」这个能力就没了。
    ap.add_argument("--full", action="store_true",
                    help="⛔ 忽略已拉进度，从品种最早年份全量重拉（幂等：INSERT OR REPLACE）")
    args = ap.parse_args()

    from tqsdk import TqApi, TqAuth
    env = _load_env()
    if not env.get("TQ_USER"):
        _log("缺少 TQ_USER/TQ_PASSWORD")
        return 2

    dc = sqlite3.connect(f"file:{DAILY_DB}?mode=ro", uri=True)
    conn = sqlite3.connect(DB, timeout=60)
    conn.execute("PRAGMA busy_timeout=300000")
    conn.execute("PRAGMA journal_mode=WAL")

    api = TqApi(auth=TqAuth(env["TQ_USER"], env["TQ_PASSWORD"]))
    try:
        prods = discover(api)
        have = existing_min_days(conn)
        _incomplete = incomplete_symbols(conn)
        # ⭐ 2026-09-27 新立项：续跑要**从上次拉到的那天**接，⛔ 不是从品种最早年份重拉全史。
        # ⚠ 减 1 天作余量（重叠无害：write_min 是 INSERT OR REPLACE）。
        _have_until = {r[0]: _dt.date.fromisoformat(str(r[1])[:10]) - _dt.timedelta(days=1)
                       for r in conn.execute(
                           "SELECT symbol, MAX(substr(ts,1,10)) FROM futures_minute "
                           "GROUP BY symbol").fetchall() if r[1]}
        _done = {s for s in have if s not in _incomplete}   # 只有拉到 END 的才算完成
        _log(f"库内 {len(have)} 个品种有数据, 其中 **{len(_incomplete)} 个未拉完**"
             f"({sorted(_incomplete)[:8]}{'…' if len(_incomplete)>8 else ''}) → 会续拉")
        if not args.only:
            prods = [p for p in prods if p[0] not in _done]
        rank = {s: i for i, s in enumerate(_PRIORITY)}
        prods.sort(key=lambda p: (rank.get(p[0], 999), -first_year(dc, p[0])))
        if args.only:
            want = {s.strip() for s in args.only.split(",") if s.strip()}
            prods = [p for p in prods if p[0] in want]

        _log(f"计划 {len(prods)} 个品种(已有分钟线的 {len(have)} 个已跳过)")
        if args.list:
            for p in prods:
                _log(f"   {p[0]:<6} {p[1]:<6} 起始 {first_year(dc, p[0])}")
            return 0

        t0 = time.time()
        grand = 0
        failed_blocks: list = []      # (sym, s, e, err) —— 重试后仍抛异常
        empty_existing: list = []     # 既有品种**整品种**取回 0 行 ⇒ 异常
        for i, (sym, ex, code, name) in enumerate(prods, 1):
            y0 = first_year(dc, sym)
            # ⭐ 只从「上次拉到哪天」续（见 plan_blocks 的 docstring）—— 判据早已修对，
            #    这里修的是**代价**：全史重拉 5~20h，而源会到期 ⇒ 那条路跑不完。
            blocks = plan_blocks(y0, END,
                                 None if args.full else _have_until.get(sym))
            got = 0
            n_blk = 0          # 真的取到数的块数
            n_nonempty = 0     # 其中非空的
            for (s, e) in blocks:
                rows = None
                err = ""
                for attempt in (1, 2):
                    try:
                        rows = fetch_block(api, code, s, e)
                        break
                    except Exception as ex2:  # noqa: BLE001
                        err = f"{type(ex2).__name__}: {str(ex2)[:60]}"
                        if attempt == 1:
                            time.sleep(3)
                            continue
                        _log(f"   块 {s}~{e} 失败: {err}")
                if rows is None:
                    # ⚠ 异常 ⇒ **不写库**。原来写 `rows=[]` ⇒ 会落成"0 根"，
                    #   与"源说这一段没有数据"**同形** ⇒ 下游无法分辨（本项目最贵的坏法）。
                    failed_blocks.append((sym, str(s), str(e), err))
                    time.sleep(1)
                    continue
                n_blk += 1
                if rows:
                    n_nonempty += 1
                got += write_min(conn, sym, ex, name, rows)
                conn.commit()
                time.sleep(1)          # 块间限流, 防 trial 连续调用触发限频
            grand += got
            el = time.time() - t0
            _log(f"  [{i}/{len(prods)}] {sym:<6} {name:<8} {got:>9} 根 "
                 f"(累计 {grand} | 已耗时 {el/60:.1f}min)")
            # ⭐ 双向判据（粒度=品种，⛔ 不是块）：**库内已有**该品种、而它**所有**块都取回空
            #   ⇒ 异常。⚠ 新/未挂牌品种取回空 ⇒ 正常（这就是"双向"的那一半）。
            if sym in _have_until and n_blk and n_nonempty == 0:
                empty_existing.append(sym)
                _log(f"  ❌ {sym} 全部 {n_blk} 块取回 0 行, 而库内已有该品种 "
                     f"(到 {_have_until[sym]}) ⇒ ⚠ 上游异常, 需人看")
        if failed_blocks or empty_existing:
            # ⭐ 失败必须出声：`✅ 完成: N 根` 在"全失败"时也长这样 —— 那就是静默。
            _log(f"❌ 异常: 取数失败块={len(failed_blocks)} | "
                 f"既有品种整品种取回空={len(empty_existing)} {empty_existing} "
                 f"⇒ ⛔ 本次结果**不可当作'已补齐'**")
            for f in failed_blocks[:20]:
                _log(f"    · {f[0]} {f[1]}~{f[2]}: {f[3]}")
            _log(f"完成(有异常): {grand} 根, 耗时 {(time.time()-t0)/60:.1f}min")
            return 3
        _log(f"完成: {grand} 根, 耗时 {(time.time()-t0)/60:.1f}min")
    finally:
        try:
            api.close()
        except Exception:
            pass
        conn.close()
        dc.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
