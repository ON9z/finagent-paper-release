# -*- coding: utf-8 -*-
"""天勤「会员持仓排名」全量抢拉（**到期 2026-09-28，不可逆**）。

⚠ 2026-10-06 订正：天勤 trial 到期后账号落到【免费版】，**行情源没有断**
  （一手实测见 `src/data/market/futures_daily.py` 模块 docstring）
  ⇒ 「到期即断」这个前提已作废。⚠ 但**本脚本用的不是行情接口**，是
    `query_his_cont_quotes`（会员持仓排名）—— ⛔ 免费版是否仍开放这个接口，**本笔未核**
    （10-06 那次实测只覆盖了 klines / A股日线 / 指数 / tick）⇒ 上面「不可逆」的说法
    在免费版下**不再自动成立，但也未被证伪**，别据此认为这条路已恢复。


## 为什么是这个设计 —— 全部由实测校准得出（`scripts/_calib_tqsdk_ranking_cost.py`）

### ① 数据地板与语义（实测）
- **数据最早 = 2020-07-20**（rb2101 `start=2020-01-01, days=250` → 2400 行, 首 20200720）
- `days` = **从 `start_dt` 起数 N 个交易所交易日**；返回其中**有数据**的天 × 20 会员/天
  （算术核对: 2020-01-02 起 250 个交易日 = 2021-01-12，与返回末日**完全吻合**）
- **「0 行」= 该合约当时不活跃**（远月/未上市），**不是**节假日、**不是**已到期
  ⇒ **不需要建「主力合约映射」**，API 自己按活跃期过滤
- ⚠ `query_his_cont_quotes` 只有 `n=200`（无 start_dt）⇒ 天勤**不提供历史主力映射**，只能自建

### ② 代价模型（关键，实测 3 次取中位数）
    days=  5 → 0.37s    days= 20 → 2.16s    days= 50 → 9.65s    days=100 → 41.09s
  拟合 **`t ≈ 0.3 + 0.004·days²`（二次）**。**B 段实测**（覆盖 rb2410 全 184 交易日）:
    单次 days=200 = 158.13s ｜ 分块 days=20×12 = 25.41s ｜ 分块 days=5×48 = 21.34s
    ⇒ **分块省 6~7.5 倍，且覆盖天数完全一致（184 vs 184，无漏）**
  ⇒ **贵的是「窗口」本身（服务端逐日扫），不是「有多少天有数据」**
    （这解释了上轮 `days=400→176s`：184 天数据配了 400 天窗口，白扫一半）

### ③ 交易所/品种覆盖（实测，**曾两次误判**）
- CFFEX 股指(IF/IC/IM/IH) **有**数据 —— 首测报 0 行是**我窗口选错**（拿远月期当活跃期）
- GFEX(si/lc) / DCE / CZCE **有**
- INE：**品种级差异** —— `lu`/`nr` 有(400 行)、`sc`/`bc` **无**(4 个窗口全 0)
  ⇒ 这就是**必须按合约 probe 而不能按交易所拍板**的直接证据

### ④ 郑商所 3 位合约码的陷阱（**差点静默丢掉 28% 的合约**）
`CZCE.SR409` 是 2024-09，但按「4 位=YYMM / 3 位=YMM」的字面解析会得到 **2004-09**。
配 `MIN_EXPIRY` 地板后**整片 CZCE（1,501 个合约，白糖/棉花/苹果/PTA/甲醇…）被静默滤掉**，
而打印出来的「按交易所」计数**和仍然自洽**（3,645）⇒ 不看分解就发现不了。
**⇒ 到期年月一律取 `query_symbol_info` 的权威 `delivery_year`/`delivery_month`**，
`expire_datetime`（= 最后交易日）用作扫描窗口终点；字符串解析只作兜底。

## 用法
    python scripts/tqsdk_ranking_pull.py status
    python scripts/tqsdk_ranking_pull.py probe  [--limit N] [--symbols A,B]
    python scripts/tqsdk_ranking_pull.py pull   [--limit N] [--types LONG,SHORT]
    python scripts/tqsdk_ranking_pull.py all

⚠ **必须脱离会话运行**（`finagent-bg-task-kill-gotcha`：后台重活被 harness 守卫杀）：
    powershell -NoProfile -Command "Start-Process -WindowStyle Hidden -FilePath '<PY>' `
      -ArgumentList 'scripts\\tqsdk_ranking_pull.py','probe' -WorkingDirectory '<repo>'"
"""
from __future__ import annotations

import argparse
import calendar
import os
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
LOG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "logs", "tqsdk_ranking_pull.log")

# 真实交易所（剔除 KQD=快期自建, 66 个）
EXCHANGES = ("SHFE", "DCE", "CZCE", "CFFEX", "INE", "GFEX")
RANK_TYPES = ("VOLUME", "LONG", "SHORT")

# —— 校准得出的参数 ——
PROBE_BACK_MONTHS = (4, 7)      # probe 在「到期前 4 / 7 个月」各问一次
SCAN_BACK_MONTHS = 11           # 拉取窗口起点 = 到期前 11 个月（实测活跃期 6~10 个月）
CHUNK_DAYS = 11                 # 每块 11 个交易日（理论最优块长 8.7）
CHUNK_STEP_CAL = 12             # 步进 12 **日历日** ⇒ 11 交易日 ≈ 15 日历日 > 12 ⇒ 无缝无漏
SCAN_TAIL_DAYS = 5              # 扫到「最后交易日 + 5 天」为止
# 数据地板实测 = 2020-07-20；合约活跃期最长约 9 个月 ⇒ **到期早于 2021-04 的合约必然无数据**
MIN_EXPIRY = (2021, 4)

DDL_RANK = """
CREATE TABLE IF NOT EXISTS futures_member_ranking (
    symbol       TEXT NOT NULL, exchange TEXT NOT NULL, instrument TEXT NOT NULL,
    trade_date   TEXT NOT NULL, ranking_type TEXT NOT NULL, broker TEXT NOT NULL,
    rank INTEGER, qty REAL, qty_change REAL, collected_at TEXT,
    PRIMARY KEY (symbol, trade_date, ranking_type, broker))
"""
DDL_PROG = """
CREATE TABLE IF NOT EXISTS futures_ranking_pull_progress (
    symbol       TEXT NOT NULL,    -- 具体合约
    ranking_type TEXT NOT NULL,    -- VOLUME / LONG / SHORT
    status       TEXT NOT NULL,    -- active / empty / ok / partial
    probe_hits   INTEGER,          -- probe 命中次数（0/1/2）
    cursor_date  TEXT,             -- 已拉到的日期（断点续跑用）
    chunks_done  INTEGER DEFAULT 0,
    rows_written INTEGER DEFAULT 0,
    errors       INTEGER DEFAULT 0,
    updated_at   TEXT,
    PRIMARY KEY (symbol, ranking_type))
"""

_EPOCH = datetime(1970, 1, 1)
_META: dict[str, tuple[int, int, date | None]] = {}


# ---------------------------------------------------------------- 工具
def _log(msg: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def _auth():
    u = p = None
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for ln in open(os.path.join(here, ".env"), encoding="utf-8", errors="replace"):
        if ln.startswith("TQ"):
            k, _, v = ln.partition("=")
            k = k.strip(); v = v.strip().strip('"').strip("'")
            if k.endswith("USER"):
                u = v
            if k.endswith("PASS") or k.endswith("PASSWORD"):
                p = v
    return u, p


def _shift_month(year: int, month: int, back: int) -> tuple[int, int]:
    t = year * 12 + (month - 1) - back
    return t // 12, t % 12 + 1


def _parse_expiry(sym: str):
    """**兜底解析**（权威值来自 query_symbol_info，见 _load_meta）。
    ⚠ 3 位码（郑商所）有十年歧义 —— 这里只在拿不到权威值时用，选「距今年最近」的候选。"""
    tail = ""
    for ch in reversed(sym.split(".")[-1]):
        if ch.isdigit():
            tail = ch + tail
        else:
            break
    if len(tail) == 4:
        return 2000 + int(tail[:2]), int(tail[2:])
    if len(tail) == 3:
        d = int(tail[0]); mo = int(tail[1:])
        cands = [2000 + d, 2010 + d, 2020 + d, 2030 + d]
        now = date.today().year
        y = min(cands, key=lambda c: abs(c - now))
        return y, mo
    return None


def _load_meta(api, symbols) -> None:
    """用 `query_symbol_info` 取**权威**到期年月 + 最后交易日，填充 `_META`。"""
    todo = [s for s in symbols if s not in _META]
    if not todo:
        return
    # ⚠ 一次传 5,450 个合约时 API 会告警「合约信息字段总长度大于 50000，可能触发网络传输限制」
    #   —— 实测侥幸返回完整，但**不能依赖侥幸** ⇒ 分批。
    import pandas as pd
    parts = []
    for k in range(0, len(todo), 1000):
        parts.append(api.query_symbol_info(todo[k:k + 1000]))
    df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    got = 0
    for _, r in df.iterrows():
        s = r.get("instrument_id")
        if not s:
            continue
        y, mo = r.get("delivery_year"), r.get("delivery_month")
        exp = r.get("expire_datetime")
        d = None
        try:
            v = float(exp)
            if v > 0:
                d = (_EPOCH + timedelta(seconds=v)).date()
        except Exception:
            d = None
        if (not y or not mo):
            p = _parse_expiry(s)
            if not p:
                continue
            y, mo = p
        y, mo = int(y), int(mo)
        if d is None:
            d = date(y, mo, min(15, calendar.monthrange(y, mo)[1]))
        _META[s] = (y, mo, d)
        got += 1
    missing = len(todo) - got
    _log(f"[meta] query_symbol_info 取到 {got}/{len(todo)} 个合约的权威到期"
         + (f"（{missing} 个回退到字符串解析）" if missing else ""))


def _expiry(sym: str):
    m = _META.get(sym)
    if m:
        return m[0], m[1]
    return _parse_expiry(sym)


def _expiry_date(sym: str) -> date | None:
    """**最后交易日**（权威 expire_datetime）；拿不到则用到期月 15 号兜底。"""
    m = _META.get(sym)
    if m and m[2]:
        return m[2]
    e = _expiry(sym)
    if not e:
        return None
    y, mo = e
    return date(y, mo, min(15, calendar.monthrange(y, mo)[1]))


def _conn():
    c = sqlite3.connect(DB, timeout=120)
    c.execute("PRAGMA busy_timeout=120000")
    c.executescript(DDL_RANK)
    c.executescript(DDL_PROG)
    return c


# ---------------------------------------------------------------- 阶段
def _universe(api):
    """全部 FUTURE 合约（含已到期），剔除 KQD 与「到期早于数据地板」的合约。"""
    sl = list(api.query_quotes(ins_class="FUTURE"))
    cand = [s for s in sl if s.split(".")[0] in EXCHANGES]
    _load_meta(api, cand)                       # ← 权威到期年月，避免 3 位码歧义
    out = []
    for s in cand:
        e = _expiry(s)
        if not e or e < MIN_EXPIRY:
            continue
        out.append(s)
    out.sort(key=lambda s: (_expiry(s), s))
    return sl, out


def cmd_probe(api, conn, limit=None, symbols=None):
    if symbols:
        uni = list(symbols)
        _load_meta(api, uni)
        _log(f"[probe] --symbols 定向: {len(uni)} 个合约")
    else:
        allc, uni = _universe(api)
        _log(f"[probe] 合约全集 {len(allc)} ⇒ 待探测 {len(uni)}（剔除 {len(allc)-len(uni)}）")
        from collections import Counter
        _log("[probe] 按交易所: " + str(dict(sorted(Counter(s.split('.')[0] for s in uni).items()))))
    if limit:
        uni = uni[:limit]
    t0, hits = time.time(), 0
    for i, sym in enumerate(uni, 1):
        ey, em = _expiry(sym)
        hit = 0
        for back in PROBE_BACK_MONTHS:
            y, m = _shift_month(ey, em, back)
            try:
                df = api.query_symbol_ranking(sym, "VOLUME", 1, date(y, m, 1))
                if len(df) > 0:
                    hit += 1
            except Exception as e:
                _log(f"[probe] ⚠ {sym} back={back}m {type(e).__name__}: {str(e)[:60]}")
                time.sleep(2)
        st = "active" if hit else "empty"
        hits += 1 if hit else 0
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        for rt in RANK_TYPES:
            conn.execute("INSERT OR REPLACE INTO futures_ranking_pull_progress"
                         "(symbol,ranking_type,status,probe_hits,cursor_date,chunks_done,"
                         "rows_written,errors,updated_at) VALUES (?,?,?,?,NULL,0,0,0,?)",
                         (sym, rt, st, hit, now))
        # ★ 2026-09-21：与 pull 循环同一处修复 —— progress 行写完立刻提交，
        #   否则写事务会跨过下一轮的 `PROBE_BACK_MONTHS` 次网络探测。
        conn.commit()
        if i % 25 == 0 or i == len(uni):
            el = time.time() - t0
            _log(f"[probe] {i}/{len(uni)}  命中 {hits} ({hits/i:.1%})  "
                 f"用时 {el/60:.1f}min  ETA {el/i*(len(uni)-i)/60:.1f}min")
    conn.commit()
    n = conn.execute("SELECT COUNT(DISTINCT symbol) FROM futures_ranking_pull_progress "
                     "WHERE status='active'").fetchone()[0]
    _log(f"[probe] ✅ 完成：活跃合约 **{n}** 个 / 探测 {len(uni)} 个  "
         f"总用时 {(time.time()-t0)/60:.1f}min")
    return n


def cmd_pull(api, conn, types=RANK_TYPES, limit=None, symbols=None):
    if symbols:
        _load_meta(api, symbols)
        rows = [(s, rt, None) for s in symbols for rt in types]
    else:
        # ⚠ 排序把 **VOLUME 排在最后**：VOLUME 是三个榜里信息量最低的（成交量≠持仓），
        #   若被外部原因提前中断，优先保住 LONG/SHORT 两条持仓榜。
        rows = conn.execute(
            "SELECT symbol, ranking_type, cursor_date FROM futures_ranking_pull_progress "
            "WHERE status IN ('active','partial') "
            "ORDER BY (ranking_type='VOLUME'), symbol, ranking_type").fetchall()
        rows = [r for r in rows if r[1] in types]
        _load_meta(api, [r[0] for r in rows])
    if limit:
        rows = rows[:limit]
    _log(f"[pull] 待拉 {len(rows)} 个(合约×榜) 组合  types={','.join(types)}")
    t0 = time.time()
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    total_net = 0
    for i, (sym, rt, cursor) in enumerate(rows, 1):
        ed = _expiry_date(sym)
        ey, em = _expiry(sym)
        sy, sm = _shift_month(ey, em, SCAN_BACK_MONTHS)
        win_end = ed + timedelta(days=SCAN_TAIL_DAYS)
        cur = date(*[int(x) for x in cursor.split("-")]) if cursor else date(sy, sm, 1)
        if cur < date(sy, sm, 1):
            cur = date(sy, sm, 1)
        # ⚠ 2026-09-20 修（我把自己修过的 bug 又写了一遍）：早先用「送进 executemany 的行数」当
        #   写入量 ⇒ 分块**重叠**导致同一 (symbol,date,type,broker) 被反复计 ⇒ 幂等复跑也报 5,138。
        #   **净增（表内行数差）才是判断幂等/进度的正确指标**。
        _n0 = conn.execute("SELECT COUNT(*) FROM futures_member_ranking").fetchone()[0]
        chunks = written = errs = consec = 0
        last_ok = cur            # ★ 断点存「已成功覆盖到哪」，**不存已推进的 cur**
        holes: list[str] = []    # 失败过的窗口起点（可观测；重跑会从断点补回）
        while cur <= win_end:
            nxt = cur + timedelta(days=CHUNK_STEP_CAL)
            try:
                df = api.query_symbol_ranking(sym, rt, CHUNK_DAYS, cur)
                if len(df):
                    import pandas as pd
                    d = df.copy()
                    d["td"] = pd.to_datetime(
                        d["datetime"].astype(str).str[:8], format="%Y%m%d").dt.strftime("%Y-%m-%d")
                    rk = {"VOLUME": "volume_ranking", "LONG": "long_ranking",
                          "SHORT": "short_ranking"}[rt]
                    qy = {"VOLUME": "volume", "LONG": "long_oi", "SHORT": "short_oi"}[rt]
                    qc = {"VOLUME": "volume_change", "LONG": "long_change",
                          "SHORT": "short_change"}[rt]
                    ts = time.strftime("%Y-%m-%d %H:%M:%S")
                    batch = [(r.get("symbol"), r.get("exchange_id"), r.get("instrument_id"),
                              r["td"], rt, r.get("broker"), r.get(rk), r.get(qy),
                              r.get(qc), ts) for _, r in d.iterrows()]
                    conn.executemany(
                        "INSERT OR REPLACE INTO futures_member_ranking VALUES (?,?,?,?,?,?,?,?,?,?)",
                        batch)
                    # ★ 2026-09-21 修（根因，实测非推断）：**每次写入后立刻提交**，绝不让写事务
                    #   跨过一次网络 I/O 存活。
                    #   原实现只在 `i % 10 == 0` 提交 ⇒ 写事务横跨 10 个组合的
                    #   `query_symbol_ranking` 网络等待。日志实测每组合 ~20-30s（10 组合的
                    #   提交间隔 2.5-6min）⇒ **单次持锁 ~3-5 分钟**。
                    #   而本进程 `PRAGMA busy_timeout=120000` 使它成为「有耐心的写者」，
                    #   其余短超时写者被饿死。实测后果：2026-09-21 23:48 概念板块采集
                    #   `[1/20] 基因测序: 失败 OperationalError database is locked` 连续失败，
                    #   且 60s 内 30/30 次写锁采样全被占。
                    #   ⚠ WAL 模式下写锁是**全局单写者** ⇒ 持锁时长必须按「网络单次往返」计，
                    #   不能按「组合」计。
                    conn.commit()
                chunks += 1
                consec = 0
                last_ok = nxt        # ★ 只有成功才推进断点
            except Exception as e:
                errs += 1
                consec += 1
                holes.append(str(cur))
                _log(f"[pull] ⚠ {sym} {rt} @{cur} {type(e).__name__}: {str(e)[:70]}")
                # ★ 2026-09-21：退避睡眠前必须**先回滚**。否则失败时那个写事务仍是打开的，
                #   这里睡 up to 60s ⇒ 又把写锁多攥 60s（与原 bug 同族：持锁跨越非写入等待）。
                #   回滚不丢数据：`last_ok` 只在成功时推进（见下），失败窗口下次重跑会重取。
                try:
                    conn.rollback()
                except Exception:
                    pass
                time.sleep(min(2 ** consec, 60))
                if consec > 8:
                    _log(f"[pull] ⛔ {sym} {rt} 连续 {consec} 错 ⇒ 停本组合；断点留在 {last_ok}"
                         f"，下次重跑从断点补回（含这 {len(holes)} 个空洞）")
                    break
            cur = nxt
        status = "ok" if errs == 0 else "partial"
        net = conn.execute("SELECT COUNT(*) FROM futures_member_ranking").fetchone()[0] - _n0
        written = net        # ← 上报**净增**，不是送批行数
        total_net += net
        # ★ 断点 = **最早的失败窗口**（无空洞时 = 已成功覆盖到的位置）。
        # ⚠ 2026-09-20：日志与落库**必须同源**。原日志打的是 `last_ok`，而落库是 `holes[0]` ——
        #   有空洞时两者**语义相反**（last_ok 在空洞之后还会前进），把复核的人直接带偏：
        #   实测那行日志印「断点=2024-10-07」（越过窗口末尾），而真正持久化的游标是 2023-10-25。
        #   ⇒ 现在两者都取 `resume_pt`，并加了测试断言它们必须相等。
        resume_pt = holes[0] if holes else str(last_ok)
        conn.execute("INSERT OR REPLACE INTO futures_ranking_pull_progress"
                     "(symbol,ranking_type,status,probe_hits,cursor_date,chunks_done,"
                     "rows_written,errors,updated_at) VALUES (?,?,?,"
                     "(SELECT probe_hits FROM futures_ranking_pull_progress WHERE symbol=? "
                     "AND ranking_type=?),?,?,?,?,?)",
                     (sym, rt, status, sym, rt, resume_pt, chunks, written, errs, now))
        # ★ 2026-09-21：上面这条 progress INSERT 也会**新开一个写事务**
        #   （`SELECT` 不开事务，`INSERT/REPLACE` 才开）。若不在此提交，它会一直持有到
        #   下一组合的网络调用期间 —— 与上面刚修掉的是同一个 bug 的第二个入口。
        conn.commit()
        if holes:
            _log(f"[pull] ℹ {sym} {rt} 本次 {len(holes)} 个空洞已记（断点={resume_pt}，重跑自动补）: "
                 + ",".join(holes[:5]) + ("..." if len(holes) > 5 else ""))
        if i % 10 == 0 or i == len(rows):
            # ★ 2026-09-21：这里的 `conn.commit()` 已移除 —— 提交改到「每次写入之后」
            #   （见上面两处）。这个分支现在**只负责打进度日志**，不再承担提交职责。
            el = time.time() - t0
            _log(f"[pull] {i}/{len(rows)}  本组合净增 {net:,} 行(幂等复跑应为 0)  "
                 f"累计净增 {total_net:,}  用时 {el/60:.1f}min  ETA {el/i*(len(rows)-i)/60:.1f}min"
                 f"  当前 {sym} {rt}")
    conn.commit()
    _log(f"[pull] ✅ 完成 用时 {(time.time()-t0)/60:.1f}min  本次累计净增 {total_net:,} 行")


def cmd_status(conn):
    print("=" * 74)
    u = conn.execute("SELECT COUNT(*) FROM futures_ranking_pull_progress").fetchone()[0]
    print(f"  progress 行数(合约×榜): {u:,}")
    for st, c in conn.execute("SELECT status, COUNT(*) FROM futures_ranking_pull_progress "
                              "GROUP BY status ORDER BY 2 DESC"):
        print(f"    {st:<9} {c:>6}")
    na = conn.execute("SELECT COUNT(DISTINCT symbol) FROM futures_ranking_pull_progress "
                      "WHERE status='active'").fetchone()[0]
    print(f"  活跃合约: {na}")
    n = conn.execute("SELECT COUNT(*) FROM futures_member_ranking").fetchone()[0]
    nd = conn.execute("SELECT COUNT(DISTINCT trade_date) FROM futures_member_ranking").fetchone()[0]
    ns = conn.execute("SELECT COUNT(DISTINCT symbol) FROM futures_member_ranking").fetchone()[0]
    print(f"  排名表: {n:,} 行 / {ns} 合约 / {nd} 个交易日")
    if n:
        mn, mx = conn.execute("SELECT MIN(trade_date), MAX(trade_date) "
                              "FROM futures_member_ranking").fetchone()
        print(f"          日期范围 {mn} ~ {mx}")
        for ex, c in conn.execute("SELECT exchange, COUNT(*) FROM futures_member_ranking "
                                  "GROUP BY exchange ORDER BY 2 DESC"):
            print(f"            {ex:<7} {c:>9,}")
    print("=" * 74)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["probe", "pull", "all", "status"])
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--types", default=",".join(RANK_TYPES))
    ap.add_argument("--symbols", default=None,
                    help="定向合约（逗号分隔），覆盖全集/进度表 —— 用于补拉与冒烟测试")
    a = ap.parse_args()

    conn = _conn()
    if a.phase == "status":
        cmd_status(conn); conn.close(); return 0

    syms = [x.strip() for x in a.symbols.split(",") if x.strip()] if a.symbols else None
    u, p = _auth()
    if not (u and p):
        _log("[main] ⚠ 无凭据 ⇒ 退出"); return 2
    from tqsdk import TqApi, TqAuth
    api = TqApi(auth=TqAuth(u, p))
    try:
        if a.phase in ("probe", "all"):
            cmd_probe(api, conn, a.limit, syms)
        if a.phase in ("pull", "all"):
            cmd_pull(api, conn, tuple(x.strip() for x in a.types.split(",") if x.strip()),
                     a.limit, syms)
    finally:
        api.close()
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
