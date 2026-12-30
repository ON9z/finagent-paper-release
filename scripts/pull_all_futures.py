# -*- coding: utf-8 -*-
"""tqsdk 期货**全品种**历史抢拉（09-17 建，应对 trial 2026-09-28 到期）。

背景: `src/data/market/futures_daily.py` 的 `FUTURES` 是**硬编码 10 个**品种
(股指 IF/IC/IH/IM + 国债 T/TF/TS/TL + 贵金属 au/ag)，而 tqsdk 实际提供 **89 个** 期货品种
(沪/深/郑/中金/广期/能源)。建这个脚本时的前提是「trial 只剩 11 天 → 到期后这些日线**再无法免费获取**」。

⚠⚠ 2026-10-06 一手实测订正：**那个前提【不成立】** —— trial 到期后账号落到【免费版】，
  仍可认证并取数（日线 2610 行回 2016-01-05 / 分钟线到 2026-09-30 / A股+指数+tick 都在）。
  ⭐ 所以本脚本的价值**不是**「到期前的抢救」，而是「**补齐硬编码 10 品种之外的 79 个**」。
  ⚠ 旧文里「再无法免费获取」这句**已被实测推翻**（⛔ 不删史实，只作订正）。

本脚本 = 把「未采的 78 个」一次性拉全（日线全历史），并支持断点续跑。

与 futures_daily.py 的关系:
  - 复用**同一张表 futures_daily**与**同一 schema**，故两者可共存/交替跑。
  - 区别: 本脚本用 `get_kline_data_series(start_dt,end_dt)` 按日期区间取数
    (无 `get_kline_serial` 的 data_length=10000 上限)，更适合批量全历史。
  - 已知品种沿用 futures_daily 的中文名；新发现的品种名先用品种码占位。

用法:
    python scripts/pull_all_futures.py                 # 续跑: 只拉缺失/过期的
    python scripts/pull_all_futures.py --force         # 全量重拉(⇒ ⭐ 也是【补中部空洞】的唯一手段)
    python scripts/pull_all_futures.py --only cu,al    # 只拉指定品种
    python scripts/pull_all_futures.py --daily-only    # (默认即只日线)

⭐ 2026-10-06 补的两条契约:
  1. **增量按区间**: 已有品种从 `MAX(trade_date) - 1 天` 拉起（⛔ 不再每次重拉 2016 起全史）。
     ⚠ 见 `main()` 里 `_start_for` 的注释：增量**填不了中部空洞** ⇒ 那要用 `--force`。
  2. **失败出声**: 退出码 `0`=干净 / `2`=缺凭据 / `3`=**有异常**（取数失败，或
     **库内本来有行的品种却返回 0 行**）。⭐ 判据是**双向**的 —— 库内本来就空的品种
     取回空**不算**异常（新品种未挂牌），⛔ 不是"看见空就报"。

口径: 主连未复权(KQ.m@ 简单拼接, 换月有跳空) + 自然日切 —— 与 futures_daily.py 一致。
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

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
LOG = os.path.join("scripts", "_pull_all_futures.log")

START = _dt.date(2016, 1, 1)
# 快期自有数据源(KQD)与交易所品种重复, 排除
_SKIP_EXCHANGES = {"KQD"}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS futures_daily (
    symbol TEXT NOT NULL, exchange TEXT NOT NULL, name TEXT,
    trade_date TEXT NOT NULL, open REAL, high REAL, low REAL, close REAL,
    volume REAL, open_oi REAL, close_oi REAL, collected_at TEXT,
    src TEXT,                       -- ⚠ 2026-10-06 补：原 _SCHEMA 漏了这一列, 而下方 INSERT
                                    --   显式写 src ⇒ 在【全新库】上会 "no such column: src"。
                                    --   生产库因为 futures_daily.py 建过表(含 src) 才没暴露 ——
                                    --   ⭐ 那是「被一个默认值挡着」的隐患, 不是「不存在」。
    PRIMARY KEY (symbol, trade_date)
)
"""

# futures_daily.py 里已知品种的中文名(仅用于命名, 不影响取数)
_KNOWN_NAMES = {
    "IF": "沪深300股指", "IC": "中证500股指", "IH": "上证50股指", "IM": "中证1000股指",
    "T": "10年期国债", "TF": "5年期国债", "TS": "2年期国债", "TL": "30年期国债",
    "au": "沪金", "ag": "沪银",
}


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


def discover_products(api) -> list[tuple]:
    """枚举 tqsdk 全部期货品种 → [(symbol, exchange, kq_code, name)]。

    KQD(快期自有源)排除 —— 与交易所品种重复, 若纳入会与同名 symbol 的主键冲突。
    同名冲突兜底: 若同一品种码出现在两个交易所, 后者 symbol 加交易所前缀。
    """
    quotes = api.query_quotes(ins_class="FUTURE")
    by_key: dict[tuple, tuple] = {}
    for s in quotes:
        if "." not in s:
            continue
        ex, prod = s.split(".", 1)
        if ex in _SKIP_EXCHANGES:
            continue
        m = re.match(r"^([A-Za-z]+)", prod)
        if not m:
            continue
        p = m.group(1)
        by_key.setdefault((ex, p), (p, ex, f"KQ.m@{ex}.{p}", _KNOWN_NAMES.get(p, p)))

    # 同名品种码跨交易所冲突 → 加前缀(保 PK 唯一)
    code_count: dict[str, int] = {}
    for p, _ex, _c, _n in by_key.values():
        code_count[p] = code_count.get(p, 0) + 1
    out = []
    for (ex, p), (_p, _ex2, c, n) in sorted(by_key.items()):
        sym = p if code_count[p] == 1 else f"{ex}.{p}"
        out.append((sym, ex, c, n))
    return out


def _existing_days(conn) -> dict:
    return {r[0]: (r[1], r[2]) for r in conn.execute(
        "SELECT symbol, COUNT(*), MAX(trade_date) FROM futures_daily GROUP BY symbol")}


def fetch_one(api, kq_code: str, start: _dt.date, end: _dt.date) -> list[tuple]:
    df = api.get_kline_data_series(symbol=kq_code, duration_seconds=86400,
                                   start_dt=start, end_dt=end)
    if df is None or len(df) == 0:
        return []
    rows = []
    for _, r in df.iterrows():
        dt = r["datetime"]
        if dt != dt:                       # NaN
            continue
        # datetime 列是**整数时间戳**, 不是字符串。tqsdk 不同接口量纲不一致 ⇒ 按量级自动归一, 别写死 1e9。
        # ⚠ 2026-10-06 订正：原文写「`get_kline_data_series` 实测是**秒**」—— **该断言是错的**。
        #   实测（`KQ.m@SHFE.rb`, 2026-10-06）：`df["datetime"].dtype == int64`，取值为
        #   `1789660800000000000`（1.79e18）⇒ 是**纳秒**，⛔ 不是秒。
        #   ⚠ 而下面的分支**本来就覆盖了它**（>1e15 ⇒ /1e9）⇒ 该错注释**没有造成故障**，
        #   只会误导下一个相信它的人（准则：机制必须量过才算机制 —— 写"因为/实测"前先跑一遍）。
        ts = int(dt)
        if ts > 1e15:        # 纳秒
            ts /= 1e9
        elif ts > 1e12:      # 毫秒
            ts /= 1e3
        # UTC → Asia/Shanghai 自然日(与 futures_daily.py 的「自然日切」口径一致)
        d = _dt.datetime.fromtimestamp(ts, _dt.timezone.utc) + _dt.timedelta(hours=8)
        rows.append((
            d.date().isoformat(),
            _f(r.get("open")), _f(r.get("high")), _f(r.get("low")), _f(r.get("close")),
            _f(r.get("volume")), _f(r.get("open_oi")), _f(r.get("close_oi")),
        ))
    return rows


def write_rows(conn, symbol: str, exchange: str, name: str, rows: list[tuple]) -> int:
    if not rows:
        return 0
    now = _dt.datetime.now().isoformat()
    conn.executemany(
        # ⚠ 2026-09-21 补 `src='tqsdk'` —— 与 src/data/market/futures_daily.py 同一理由:
        #   本表新增 src 列后存量已回填 'tqsdk'; 本路径不写 src 会让新行 src 为 NULL,
        #   与存量在同一列上语义分叉。(回退脚本写 'akshare'。)
        """INSERT OR REPLACE INTO futures_daily
           (symbol,exchange,name,trade_date,open,high,low,close,volume,open_oi,close_oi,collected_at,src)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?, 'tqsdk')""",
        [(symbol, exchange, name, d, o, h, lo, c, v, oi, ci, now)
         for (d, o, h, lo, c, v, oi, ci) in rows])
    return len(rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="全量重拉(默认只补缺失)")
    ap.add_argument("--only", default="", help="只拉指定品种码, 逗号分隔")
    ap.add_argument("--end", default=str(_dt.date.today()))
    args = ap.parse_args()

    from tqsdk import TqApi, TqAuth
    env = _load_env()
    if not env.get("TQ_USER"):
        _log("缺少 TQ_USER/TQ_PASSWORD")
        return 2

    end = _dt.date.fromisoformat(args.end)
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=120000")
    conn.execute(_SCHEMA)
    have = _existing_days(conn)

    api = TqApi(auth=TqAuth(env["TQ_USER"], env["TQ_PASSWORD"]))
    try:
        prods = discover_products(api)
        if args.only:
            want = {s.strip() for s in args.only.split(",") if s.strip()}
            prods = [p for p in prods if p[0] in want or p[2].split(".")[-1] in want]
        _log(f"发现品种 {len(prods)} 个 | 库内已有 {len(have)} 个")
        todo = [p for p in prods
                if args.force or p[0] not in have or have[p[0]][1] < str(end - _dt.timedelta(days=7))]
        _log(f"待拉 {len(todo)} 个 (跳过 {len(prods)-len(todo)} 个已最新)")

        # ⭐ 2026-10-06 增量: 只从【库内 MAX(trade_date) - 1 天】拉，⛔ 不再每次重拉 2016 起全史。
        #   ⚠ 边界（准则 15，如实写）：**增量填不了中部空洞** —— 若某品种 2018 缺一段、
        #     而 2026 有行，则 MAX 新鲜 ⇒ 根本不在 todo 里。要补历史空洞 ⇒ `--force`。
        #   ⚠ 重叠 1 天是**有意**余量（同日重写幂等，见 write_rows 的 INSERT OR REPLACE）。
        def _start_for(sym: str) -> _dt.date:
            if args.force or sym not in have:
                return START
            try:
                return _dt.date.fromisoformat(have[sym][1]) - _dt.timedelta(days=1)
            except Exception:            # noqa: BLE001  坏值 ⇒ 退回全史（⛔ 不静默当成已最新）
                return START

        ok = fail = 0
        empty_known: list = []        # ⚠ 库内【本来有行】却返回 0 ⇒ 异常
        empty_new: list = []          # ⚠ 库内本来没有 ⇒ 新/不活跃品种，正常
        for i, (sym, ex, code, name) in enumerate(todo, 1):
            s0 = _start_for(sym)
            for attempt in (1, 2):
                try:
                    rows = fetch_one(api, code, s0, end)
                    break
                except Exception as e:  # noqa: BLE001
                    if attempt == 1:
                        time.sleep(2)
                        continue
                    _log(f"  [{i}/{len(todo)}] 失败 {sym}({code}): {type(e).__name__} {str(e)[:70]}")
                    rows = None
            if rows is None:
                fail += 1
                continue
            n = write_rows(conn, sym, ex, name, rows)
            conn.commit()
            ok += 1
            if rows:
                _log(f"  [{i}/{len(todo)}] OK {sym:<6} {name:<8} {n:>5} 根  "
                     f"{rows[0][0]} → {rows[-1][0]}  (起 {s0})")
            elif sym in have:
                # ⭐ 双向判据: 【库内已有行】的品种现在取回 0 ⇒ 这是异常, ⛔ 不是"新品种没数据"
                empty_known.append(sym)
                _log(f"  [{i}/{len(todo)}] ❌ 空(库内已有 {have[sym][0]} 行/到 {have[sym][1]}) "
                     f"{sym:<6} {name}  ⇒ ⚠ 上游对该品种返回 0 ⇒ 需人看")
            else:
                empty_new.append(sym)
                _log(f"  [{i}/{len(todo)}] ⚪ 空(库内本来没有) {sym:<6} {name}")
        _log(f"完成: 成功 {ok} / 失败 {fail} / 空(既有品种) {len(empty_known)} / 空(新) {len(empty_new)}")
        # ⭐ 失败必须【出声】：静默返回空表是这类系统最贵的坏法
        #   （src/data/market/futures_daily.py 模块 docstring 已逐字写明该要求 ⇒ 此处才把它落地）。
        if fail or empty_known:
            _log(f"❌ 有异常需要人看: 失败={fail} 既有品种取回空={empty_known}")
            return 3
    finally:
        try:
            api.close()
        except Exception:
            pass
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
