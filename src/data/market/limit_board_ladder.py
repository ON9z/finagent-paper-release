# -*- coding: utf-8 -*-
"""连板天梯采集 —— 天启至数 ApocData `/limit-step`。

## 为什么接它（2026-09-22 实测调研，见 `docs/apocdata-wiring-plan-20260922.md`）
它是 ApocData 61 个端点里**我们完全没有对应表**、**免费档可调**、且**只花 1 次配额/日**的一条：
某交易日的连板个股，按连板数降序（`trade_date / ts_code / name / nums(连板数) / updated_at`）。
现有库里只有 `limitup_pool_*`（当日涨停池，**没有「连了几板」这个维度**）。

## ⚠⚠ 消费者状态（2026-09-22 自查，**没有消费者** —— 别以为它接上了）
全仓 grep：本表**只有** 调度（`scheduler.py`）· 写者（本文件）· handler（`web_server.py`）·
哨兵分类（`freshness_sentinel.py`）—— **没有任何业务消费者** ⇒ 属「**买菜不做饭**」。

**实测：它与项目自算的那个维度一致（3/3）**，所以不是错数据，而是**互证**：
| 日期 | 本表 最高连板 | `observation_sentiment.max_board`（项目自 `stock_daily` 自算） |
|---|---|---|
| 09-18 | 4 | 4 ✔ |
| 09-21 | 5 | 5 ✔ |
| 09-22 | 6 | 6 ✔ |

⇒ **本表的增量在「完整梯队（哪些股在第几板）」那一维**，而 `max_board` 那一维与自算重复。
而**增量那一维没有任何东西在读**。
**待裁决**：(a) 接消费者（如晨报加一行连板高度 / 或做**跨源一致性告警**：两者不一致时报警）；
(b) 明确标为「原料层，暂未消费」；(c) 退役（省 1 次配额/日）。

## ⚠ 实测得到的三条口径（不写下来就会踩）
1. **`date` 参数有效 ⇒ 可回补历史**（实测 `date=20260918` 返回 09-18 的天梯）。
2. **`limit` 上限 50，且超限「静默截断，不报错」**（官方原文）⇒ 涨停多的一天**拿不全且看不出来**。
   本模块**把「拿满 50 条」显式记进日志**（那意味着很可能被截断），**不冒充完整**。
3. **免费档上限未核**：官方只说「免费体验额度」给了数字的是用户控制台（200/日）。
   每次调用都走 `source_quota.bump("tianqi_zhishu")` **记账**（保守：宁可多记）。

## 用量
    python -m src.data.market.limit_board_ladder              # **默认=缺口扫描自愈**(见下)
    python -m src.data.market.limit_board_ladder --days 5     # 回看 10 自然日
    python -m src.data.market.limit_board_ladder --dry-run    # 只出计划, 不发请求
    python -m src.data.market.limit_board_ladder --date 20260918    # 单日(回补)
    python -m src.data.market.limit_board_ladder --start 2026-09-01 --end 2026-09-17

## ⭐ 自愈(2026-10-09 加) —— 为什么必须有
改前**只有**「拉最新一天」这一条路(`web_server.py` 的 handler 逐字记着代价:
「采集器 `--date` 能补, 但**没有任何机制会自动补** ⇒ 不可自愈 ⇒ 必须 fail-loud」)。
⇒ 那天一过就**永远造不回来**。本次给它 mairui 同款的**缺口扫描**:
默认(无参数) = 扫 `index_daily` 真实交易日的回看窗口, 减去本表已采日期, **逐日补齐**;
配额上限内失败可幂等续跑 ⇒ 满足本仓自己的判据「**失败能不能自己回来**」。
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import urllib.request
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))))))

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
BASE = "https://www.apocdata.com/api/blade-dataplatform/open/data"
ENDPOINT = "/limit-step"
# ⚠ 官方上限；**不是我们想要的条数，是该接口的硬顶**（超了静默截断）
API_MAX_LIMIT = 50

# ── 缺口扫描自愈的参数（2026-10-09 加）───────────────────────────────────────
# ⚠ `tianqi_zhishu` 是 **ApocData 全站共享** 的日配额（公告采集器也记这个账）
#   ⇒ ⛔ 补拉**必须**有批次上限，否则一次断层能把它整天烧光、饿死别的采集器。
LOOKBACK_DAYS = 30        # 默认回看: 30 个交易日 ≈ 60 自然日（口径同 mairui 的 --days）
BATCH_LIMIT = 60          # 单次最多补几个交易日
EMPTY_TTL_DAYS = 3        # 只对 ≥3 天前的日期记「源端无数据」（近期可能只是还没发布）

DDL = """
CREATE TABLE IF NOT EXISTS limit_board_ladder (
    trade_date TEXT NOT NULL,
    ts_code    TEXT NOT NULL,
    name       TEXT,
    nums       INTEGER,          -- 连板数
    updated_at TEXT,
    collected_at TEXT,
    PRIMARY KEY (trade_date, ts_code)
)
"""


def _norm_date(v) -> str:
    """把 ApocData 的紧凑日期串 `20260918` 归一成 **`2026-09-18`**（与全库一致）。

    ⚠ 为什么必须有：差一格格式 ⇒ `WHERE trade_date='2026-09-18'` **返回 0 行**，
      而 0 行看起来像「这表没有数据」，**不是**「我格式写错了」
      （`work-style-guard-wrong-missing-value` 同族：守卫/查询猜错了上游给的是哪种值）。
    """
    s = "".join(ch for ch in str(v or "") if ch.isdigit())
    if len(s) >= 8:
        return "%s-%s-%s" % (s[:4], s[4:6], s[6:8])
    return str(v or "")


def _get(params: dict) -> list[dict]:
    """调一次接口并返回 data 列表。**同时记配额**（见模块 docstring 口径 3）。"""
    q = "&".join("%s=%s" % (k, v) for k, v in params.items() if v not in (None, ""))
    url = "%s%s?%s" % (BASE, ENDPOINT, q)
    req = urllib.request.Request(url, headers={"User-Agent": "FinAgent/1.0"})
    # ★ 记账：无论成败都 +1（失败也消耗了对端的配额预算）
    try:
        from src.utils.source_quota import bump
        bump("tianqi_zhishu")
    except Exception:
        pass
    with urllib.request.urlopen(req, timeout=15) as r:
        j = json.loads(r.read().decode("utf-8"))
    if not isinstance(j, dict) or not j.get("success"):
        raise RuntimeError("ApocData 返回失败: %s" % str(j)[:200])
    d = j.get("data")
    return d if isinstance(d, list) else []


def collect(date: str | None = None, limit: int = API_MAX_LIMIT,
            conn: sqlite3.Connection | None = None) -> int:
    """拉一个交易日的连板天梯并落库。返回写入行数（**幂等**：同键 REPLACE）。

    ⚠ **空结果不写任何行**（今晚在别处踩过：伪造值比缺行更坏）。
    """
    date = date or ""
    rows = _get({"date": date, "limit": limit})
    if not rows:
        print("  [limit-step] date=%r 返回 0 行 ⇒ **不写任何行**（空结果不伪造）" % date)
        return 0
    own = conn is None
    c = conn or sqlite3.connect(DB, timeout=120)
    try:
        c.execute("PRAGMA busy_timeout=120000")
        c.executescript(DDL)
        import time
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        # ⚠ 2026-09-22 修：ApocData 返回的 `trade_date` 是**紧凑串 `20260918`**，
        #   而全库其它表（`stock_daily.date` / `limitup_pool_daily.trade_date` /
        #   `apocdata_announcements.ann_date`）都是 **`2026-09-18`**。
        #   直接 `str()` 存进来 ⇒ **本表是独一份的格式**，任何 join/对照都会静默失配。
        #   实测代价：我自己的对照查询用 `trade_date='2026-09-18'` 查它 ⇒ 返回 0 行，
        #   差点据此得出「这表没数据」的错误结论（`work-style-guard-wrong-missing-value` 同族）。
        batch = [(_norm_date(r.get("trade_date")), str(r.get("ts_code")), r.get("name"),
                  int(r["nums"]) if str(r.get("nums", "")).lstrip("-").isdigit() else None,
                  r.get("updated_at"), ts) for r in rows]
        c.executemany("INSERT OR REPLACE INTO limit_board_ladder VALUES (?,?,?,?,?,?)", batch)
        c.commit()
        got = len(batch)
        d0 = batch[0][0]
        print("  [limit-step] date=%s 写入 %d 行（连板数 %s..%s）"
              % (d0, got,
                 min(b[3] for b in batch if b[3] is not None) if any(b[3] is not None for b in batch) else "?",
                 max(b[3] for b in batch if b[3] is not None) if any(b[3] is not None for b in batch) else "?"))
        # ★ 口径 2：拿满了上限 ⇒ **很可能被静默截断**，必须喊出来，不许冒充完整
        if got >= limit:
            print("      ⚠ **取到 %d 条 = 接口上限 %d ⇒ 很可能被【静默截断】**（官方：超限不报错）。"
                  "本日天梯**不完整**，别当全量用。" % (got, limit))
        return got
    finally:
        if own:
            c.close()


# ── 缺口扫描 / 自愈（2026-10-09 加；形态抄 src/data/market/mairui_pool_common.py）──
def _ro_conn() -> sqlite3.Connection:
    """**只读**连接。⚠ 缺口扫描是「计划」阶段 ⇒ ⛔ 不建表 / ⛔ 不写任何东西。"""
    con = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
    con.execute("PRAGMA busy_timeout=120000")
    return con


def _table_exists(con: sqlite3.Connection, name: str) -> bool:
    return con.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone() is not None


def fetched_dates(conn: sqlite3.Connection | None = None) -> set:
    """已采交易日集合（幂等跳过用）。⚠ **绝不建表**（干跑依赖这一点）。"""
    own = conn is None
    con = conn or _ro_conn()
    try:
        if not _table_exists(con, "limit_board_ladder"):
            return set()
        return {r[0] for r in con.execute(
            "SELECT DISTINCT trade_date FROM limit_board_ladder "
            "WHERE trade_date IS NOT NULL")}
    finally:
        if own:
            con.close()


def trading_days(start: str, end: str) -> list:
    """从 `index_daily` 取真实交易日序列（⛔ 避免对节假日发无效请求）。

    ⚠ 实测（2026-10-09）`index_daily` 已到**当天** ⇒ 本表(当日快照源)**今天也扫得到**，
      与 mairui（T+1 源, `end=now-1d`）有意不同。
    """
    con = _ro_conn()
    try:
        return [r[0] for r in con.execute(
            "SELECT DISTINCT date FROM index_daily WHERE date BETWEEN ? AND ? ORDER BY date",
            (start, end))]
    finally:
        con.close()


def _empty_path() -> str:
    _repo = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))))
    return os.path.join(_repo, "logs", ".limit_board_ladder_empty.json")


def known_empty() -> set:
    """已确认「源端无数据」的日期集合。读不到 = 空集（只影响省不省配额）。"""
    try:
        with open(_empty_path(), encoding="utf-8") as f:
            v = json.load(f)
        return set(v) if isinstance(v, list) else set()
    except Exception:
        return set()


def mark_empty(d: str) -> bool:
    """记一个「源端无数据」的日期。**只对 ≥`EMPTY_TTL_DAYS` 天前的日期生效**。

    ⚠ 为什么需要它: 源端某天合法地返回 0 行 ⇒ 该日**永远进不了 `done`**（表里没有行）
      ⇒ 默认缺口扫描会**每天重抓同一个老日期**、白耗共享配额。近期日期不记
      ⇒ 只是「还没发布」，不该被永久跳过。
    """
    if d > (datetime.now() - timedelta(days=EMPTY_TTL_DAYS)).strftime("%Y-%m-%d"):
        return False
    try:
        cur = known_empty()
        if d in cur:
            return False
        cur.add(d)
        p = _empty_path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(sorted(cur), f)
        print("      （记入已知空日 %s ⇒ 后续跳过；要重试见 --retry-known-empty）" % d)
        return True
    except Exception:
        return False


def missing_days(days: int = LOOKBACK_DAYS, start: str | None = None,
                 end: str | None = None, retry_known_empty: bool = False) -> dict:
    """**只读**算出「本次该补哪些交易日」。⛔ 不发请求 / ⛔ 不写库(含 DDL) / ⛔ 不记配额。

    ⭐ 缺省 = **向前补**（2026-10-09 定法）：起点 = `max(本表最后已采日 + 1 天, 今天 − 2N 自然日)`。
      ⇒ 只补「**本表停在哪、就往后续到哪**」的断层 —— 这正是「每日补拉」的语义。

    ⚠ **为什么⛔ 不能锚在「今天 − 2N」**（实测踩到）：本表实测 min=2026-09-18（源那天才接），
      而 08-10..09-17 有 **29 个交易日天然没有行** ⇒ 锚在「今天−N」的话，那 29 天
      **每一轮都重新进候选、天天重发同一批请求**（白烧 ApocData 共享配额），
      而它们**既无消费者、也不是「漏采」**（源那时还没接）。
      ⇒ ⭐ 建表之前的历史是一次性回补，**显式**用 `--start` 做，⛔ 不进每日通路。
      ⚠ `--days N` 仍有用：它是**下界**，把「断了一整年」那种极端回补**切成可续的批次**。

    ⚠ `end` 缺省 = **今天**（本表是当日快照源；mairui 是 T+1 源故缺省 now−1d）。
    """
    end = end or date.today().isoformat()
    done = fetched_dates()
    window_start = ((datetime.now() - timedelta(days=int(days) * 2)).strftime("%Y-%m-%d")
                    if days and int(days) > 0 else "2020-01-01")
    if start:
        start_d = start
    elif done:
        tmax = max(done)
        nxt = (datetime.strptime(tmax, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
        start_d = max(nxt, window_start)      # 前向（从表尾续）+ 有界（--days 兜底）
    else:
        start_d = window_start                # 空表：从窗口起点起
    tdays = trading_days(start_d, end)
    cand = [d for d in tdays if d not in done]
    skip = set() if retry_known_empty else known_empty()
    return {
        "start": start_d, "end": end, "n_trading_days": len(tdays),
        "n_done": len(done), "candidates": cand,
        "skipped_known_empty": [d for d in cand if d in skip],
        "todo": [d for d in cand if d not in skip],
    }


def catchup(days: int = LOOKBACK_DAYS, start: str | None = None, end: str | None = None,
            limit: int = BATCH_LIMIT, dry_run: bool = False,
            retry_known_empty: bool = False) -> int:
    """自愈 = **①原路径(拿最新) + ②缺口扫描(补历史断层)**。返回本批新写入行数。

    ⭐ 为什么是**两步**而不是「纯扫描」（2026-10-09 定法, 这是本函数的关键设计）：
      改前的 `collect(None)` 走**接口默认**（不带 `date`）⇒ 无论 `index_daily` 有没有
      更新到今天, 它都**必然**拿到「最新可得的一天」。若改成纯扫描、而扫描又以
      `index_daily` 为交易日锚, 就把这条**不依赖 index_daily** 的保证**换成**了一个
      `index_daily` **必须先更新**的隐含前提 —— ⚠ 那是**用一条未实测的时序假设**去换一条
      构造上的保证（准则 18「守卫要守【定义的那一类】而非【见过的那一次】」）。
      ⇒ ① **一字未改地保留**（今天照旧拿得到）; ② **只做加法**（补 ① 够不到的历史断层）。

    · **幂等可续**：② 的候选只含「表尾之后」的交易日 ⇒ 稳态 1 请求/交易日（与改前同量）。
    · **失败即停**（⛔ 不假装完整），已落的日期下一轮被 `done` 跳过 ⇒ 天然可续。
    · **配额下限保护**：② 还受 `source_quota.remaining("tianqi_zhishu")` 约束
      —— ⚠ 那是 **ApocData 全站共享** 的日配额，⛔ 不许把它烧光。
    """
    # ⚠ 计划用【调用前】的表尾做锚 ⇒ 下面 ① 写进去的今天不会把 ② 的窗口挤空
    pl = missing_days(days=days, start=start, end=end,
                      retry_known_empty=retry_known_empty)
    print("=== 天启至数 连板天梯%s ===" % ("［干跑］" if dry_run else ""))
    print("  缺口扫描窗口 %s → %s | 交易日 %d | 已采 %d | 候选缺 %d | 已知空跳过 %d"
          % (pl["start"], pl["end"], pl["n_trading_days"], pl["n_done"],
             len(pl["candidates"]), len(pl["skipped_known_empty"])))
    if dry_run:
        print("  [干跑] ⛔ 不发请求 ⛔ 不写库 ⛔ 不记配额 ⛔ 不建表")
        todo = pl["todo"][:max(0, int(limit))]
        print("  [干跑] ① 原路径: 1 次请求（接口默认 ⇒ 最新可得的一天）")
        print("  [干跑] ② 缺口: 本批(≤%d)将请求 %d 个日期: %s"
              % (limit, len(todo), todo if todo else "（无）"))
        return 0

    total = 0
    # ── ① 原路径（改前的那一次调用, 一字未改）: 保证拿到「最新可得的一天」──
    try:
        n_latest = collect(None)
        total += n_latest
        print("  [最新] 写入 %d 行（接口默认 ⇒ 不依赖 index_daily 是否已含今天）" % n_latest)
    except Exception as e:                       # ⚠ ① 失败不放弃 ②（② 可能仍能补历史）
        print("  ⚠ [最新] 失败: %s: %s ⇒ 仍尝试缺口扫描"
              % (type(e).__name__, str(e)[:120]))

    # ── ② 缺口扫描 ──
    if not pl["todo"]:
        print("  [完成] 无待补历史断层（表尾之后的交易日已采齐）")
        print("  完成，本批写入 %d 行" % total)
        return total
    budget = max(0, int(limit))
    try:                                   # ⚠ 共享配额 ⇒ 取剩余做上限，⛔ 不烧光
        from src.utils.source_quota import remaining
        rem = remaining("tianqi_zhishu")
        if rem is not None:
            budget = min(budget, max(0, rem))
    except Exception:
        pass
    done_now = fetched_dates()                   # ① 之后重取 ⇒ 今天等已落的自然剔除
    todo = [d for d in pl["todo"] if d not in done_now][:budget]
    if not todo:
        print("  ⏸ 无待补（配额余量 %d）⇒ **等次日重置（幂等可续）**" % budget)
        print("  完成，本批写入 %d 行" % total)
        return total
    print("  缺口本批补 %d 个交易日（--limit %d ∩ 配额余量 ⇒ %d）: %s .. %s"
          % (len(todo), limit, budget, todo[0], todo[-1]))

    for d in todo:
        try:
            n = collect(d.replace("-", ""))          # 接口收紧凑串 YYYYMMDD
        except Exception as e:
            print("  ❌ %s 失败: %s: %s ⇒ **停止本批**（下轮幂等续）"
                  % (d, type(e).__name__, str(e)[:120]))
            break
        total += n
        if n == 0:
            mark_empty(d)
    print("  完成，本批写入 %d 行（缺口补了 %d 个交易日）" % (total, len(todo)))
    return total


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description="连板天梯采集（缺省=缺口扫描自愈）")
    ap.add_argument("--date", default=None, help="YYYYMMDD；**单日模式**(回补指定一天)")
    ap.add_argument("--start", default=None, help="YYYY-MM-DD；扫描起点(配 --end 用)")
    ap.add_argument("--end", default=None, help="YYYY-MM-DD；扫描终点(缺省=今天)")
    ap.add_argument("--days", type=int, default=LOOKBACK_DAYS,
                    help="回看 N 个交易日（≈2N 自然日）")
    ap.add_argument("--limit", type=int, default=BATCH_LIMIT, help="单次最多补几个交易日")
    ap.add_argument("--dry-run", action="store_true", help="只出计划, 不发请求/不写库")
    ap.add_argument("--retry-known-empty", action="store_true",
                    help="忽略「已知空日」跳过表, 重试那些日期")
    a = ap.parse_args()
    try:
        if a.date:
            print("=== 天启至数 连板天梯（单日）===")
            n = collect(a.date, API_MAX_LIMIT)
            print("  完成，写入 %d 行" % n)
            return 0
        catchup(days=a.days, start=a.start, end=a.end, limit=a.limit,
                dry_run=a.dry_run, retry_known_empty=a.retry_known_empty)
        return 0
    except Exception as e:
        print("  ❌ 失败: %s: %s" % (type(e).__name__, str(e)[:150]))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
