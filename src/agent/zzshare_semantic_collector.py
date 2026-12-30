"""zzshare 语义数据每日采集 → 观察层累积 (record-only), 供 LLM 研究员「新家族」参考。

背景 (2026-09-12): 现有 32 原子因子里 27 死, factor_researcher 只能重排已死因子的排列组合
(空转, [[finagent-factor-evolution-unidle]])。zzshare 免费源提供本地拿不到的**语义维度**:
涨停原因文本(review_uplimit_reason_open)/板块爆点(market_plate_popular_reason)/AI 每日报告
(ai_report_list+detail)/同花顺热搜(ths_hot_top)/板块热度排行(plates_rank)。这些不是硬信号
(板块/涨停派生因子已证伪 [[finagent-sector-regime-conditioning]] [[finagent-moneyflow-factor-dead]]),
唯一用途=给 LLM 研究员喂「今天市场在炒什么题材、为什么」, 引导它提出**新经济逻辑**的候选因子,
而非动量/反转的微调变体。

安全: 只写 observation_*(观察层), 不碰任何执行账本 (execution_track/portfolio_2/main_paper)。
幂等: 各表主键 + INSERT OR IGNORE, 当日重跑/半途崩了重跑都不重复。
限频: 涨停原因/热搜/AI报告/排行 共 ~10 次请求; 板块爆点 per-plate, 只取每类 top-N 热板块
(默认 5×3 类=15 次), 单次返回大列表但数量可控。失败单接口跳过不阻断, 其余继续。

采集时机: 盘后 18:30(plates_rank 数据 ~18:01 才定稿, 见其 time 字段), 排在 qfq_daily 之后。
"""

from __future__ import annotations

import json
import sqlite3
import time
from datetime import datetime

from src.simulation.execution_ledger import DB as MARKET_DB
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DB = MARKET_DB
# 板块爆点 per-plate 调用: 每类(14行业/15概念/17题材)取 top-N 热板块
TOP_PLATES_PER_TYPE = 5
PLATE_TYPES = (14, 15, 17)     # 14=行业 15=概念 17=题材
THS_HOT_TOP_N = 100            # 同花顺热搜 top-N
MAX_REPORT_DETAIL = 6          # 每日 AI 报告最多抓 detail 篇数(限频)
SLEEP = 0.4                    # 板块爆点循环间隔(限频)

# ── 表结构 ──────────────────────────────────────────────────────────────────
SCHEMA = """
CREATE TABLE IF NOT EXISTS observation_uplimit_reason (
    date TEXT NOT NULL,          -- 交易日 YYYY-MM-DD
    stock_code TEXT NOT NULL,
    stock_name TEXT,
    reason TEXT,                 -- 涨停原因文本(语义)
    collected_at TEXT NOT NULL,
    PRIMARY KEY (date, stock_code)
);
CREATE TABLE IF NOT EXISTS observation_ths_hot (
    date TEXT NOT NULL,
    symbol_code TEXT NOT NULL,
    rank INTEGER,
    rank_diff INTEGER,
    symbol_name TEXT,
    last_price REAL,
    last_pct REAL,
    circulation_value REAL,
    update_time TEXT,
    collected_at TEXT NOT NULL,
    PRIMARY KEY (date, symbol_code)
);
CREATE TABLE IF NOT EXISTS observation_ai_report (
    post_id INTEGER PRIMARY KEY,
    title TEXT,
    username TEXT,
    post_type INTEGER,
    concepts TEXT,               -- JSON 数组(题材方向)
    created_time TEXT,
    content TEXT,                -- AI 报告正文(概念/核心逻辑/催化事件)
    collected_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS observation_plate_rank (
    date TEXT NOT NULL,
    plate_type INTEGER NOT NULL,
    plate_code TEXT NOT NULL,
    plate_name TEXT,
    score REAL,
    rate REAL,
    money_leader_buy REAL,
    money_leader_sell REAL,
    trade_money REAL,
    market_cap_cir REAL,
    volume_ration REAL,
    time TEXT,
    collected_at TEXT NOT NULL,
    PRIMARY KEY (date, plate_type, plate_code)
);
CREATE TABLE IF NOT EXISTS observation_plate_boom (
    date TEXT NOT NULL,          -- API 的 date 字段(新闻所属交易日)
    msg_id TEXT NOT NULL,
    plate_code TEXT NOT NULL,
    plate_name TEXT,
    title TEXT,
    boom_reason TEXT,            -- 爆点理由文本(语义)
    is_boom INTEGER,
    zt_num INTEGER,              -- 涨停家数
    lz_info TEXT,                -- 连板股信息(如 "000823,超声电子,4天2板;...")
    created_at TEXT,
    collected_at TEXT NOT NULL,
    PRIMARY KEY (date, msg_id, plate_code)
);
"""


def _conn() -> sqlite3.Connection:
    # ⚠ 2026-09-21：5s → **120s**。**实测赔付**：09-21 18:30 本采集推飞书
    #   `zzshare语义采集失败 database is locked`，且只挂了一半 ——
    #   `observation_ths_hot`(700 行) 与 `observation_uplimit_reason`(449 行) 当天入库成功，
    #   而写在更后面的 `observation_plate_rank` **停在 09-18**（写锁在序列中途才撞上）。
    #
    #   根因不是"5s 太小"这么笼统：本报的调度是 **18:30**（`scheduler.py:64`），
    #   而 `qfq_daily` 是 **16:30 起跑、约 2h**（`scheduler.py:57-60`）⇒ **18:30 正卡在它的尾巴上**，
    #   两者并发写同一个库。`web_server.py:1397` 早已记过同一形状：
    #   「qfq_daily 写 stock_daily_qfq, factor_pnl 读同一张表, 两者并发会 database is locked」。
    #
    #   ⚠ 同一天同类第二次：`auction_collector.py:66` 今早 09:30 也是 5s → 30s，
    #     而它自己的连接最终用 **120s**（见该文件 :73 的注释）。
    #     ⇒ **同一个 bug 修了一处、漏了另一处** —— 全仓 `busy_timeout=5000` 共 **57 处**，
    #       但**只有"有调度的写者"才需要调**；只读探针/一次性脚本 5s 无妨，**故不盲改 57 处**。
    #   ⚠ 本连接是**观察层写者**（写 `observation_*`），不碰交易/执行账本。
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=120000")
    return c


def _to_iso(d: str) -> str:
    """'20260911' / '2026-09-11' → '2026-09-11'。"""
    d = str(d).strip().replace("-", "")
    if len(d) != 8:
        return d
    return f"{d[:4]}-{d[4:6]}-{d[6:]}"


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ── 各接口采集 ──────────────────────────────────────────────────────────────

def _collect_uplimit_reason(api, c: sqlite3.Connection, d: str) -> int:
    """涨停原因 (review_uplimit_reason_open, 全市场 ~470 条/日)。"""
    rows = api.review_uplimit_reason_open(date1=d)
    if not isinstance(rows, list) or not rows:
        return 0
    n = 0
    now = _now_iso()
    for r in rows:
        sc = r.get("stock_code")
        if not sc:
            continue
        c.execute(
            "INSERT OR IGNORE INTO observation_uplimit_reason "
            "(date,stock_code,stock_name,reason,collected_at) VALUES (?,?,?,?,?)",
            (d, str(sc), r.get("stock_name"), r.get("reason"), now))
        n += 1
    return n


def _collect_ths_hot(api, c: sqlite3.Connection, d: str) -> int:
    """同花顺热搜 top-N。"""
    rows = api.ths_hot_top(date1=d, top_n=THS_HOT_TOP_N)
    if not isinstance(rows, list) or not rows:
        return 0
    n = 0
    now = _now_iso()
    for r in rows:
        sc = r.get("symbol_code")
        if not sc:
            continue
        c.execute(
            "INSERT OR IGNORE INTO observation_ths_hot "
            "(date,symbol_code,rank,rank_diff,symbol_name,last_price,last_pct,"
            "circulation_value,update_time,collected_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (d, str(sc), r.get("rank"), r.get("rank_diff"), r.get("symbol_name"),
             r.get("last_price"), r.get("last_pct"), r.get("circulation_value"),
             r.get("update_time"), now))
        n += 1
    return n


def _collect_ai_report(api, c: sqlite3.Connection, d: str) -> int:
    """AI 每日报告列表 + 正文(最近 MAX_REPORT_DETAIL 篇)。"""
    res = api.ai_report_list(page=1, page_size=20)
    items = res.get("items", []) if isinstance(res, dict) else []
    if not items:
        return 0
    now = _now_iso()
    n = 0
    for it in items[:MAX_REPORT_DETAIL]:
        pid = it.get("id")
        if pid is None:
            continue
        content = ""
        try:
            det = api.ai_report_detail(post_id=int(pid))
            if isinstance(det, dict):
                content = det.get("content") or ""
        except Exception as e:  # noqa: BLE001
            logger.debug("AI 报告正文获取失败 %s: %s", pid, e)
        concepts = it.get("concepts")
        concepts_json = json.dumps(concepts, ensure_ascii=False) if concepts else None
        c.execute(
            "INSERT OR IGNORE INTO observation_ai_report "
            "(post_id,title,username,post_type,concepts,created_time,content,collected_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (int(pid), it.get("title"), it.get("username"), it.get("post_type"),
             concepts_json, it.get("created_time"), content, now))
        n += 1
        time.sleep(SLEEP)
    return n


def _collect_plate_rank(api, c: sqlite3.Connection, d: str) -> tuple[int, list[tuple[int, str, str]]]:
    """板块热度排行(3 类 top-N), 返回 (落库数, [(plate_type, plate_code, plate_name)...])。"""
    now = _now_iso()
    n = 0
    hot_plates: list[tuple[int, str, str]] = []
    for pt in PLATE_TYPES:
        try:
            rows = api.plates_rank(plate_type=pt, date1=d, limit=TOP_PLATES_PER_TYPE)
        except Exception as e:  # noqa: BLE001
            logger.debug("板块排行获取失败 type=%s: %s", pt, e)
            continue
        if not isinstance(rows, list):
            continue
        for r in rows:
            pc = r.get("plate_code")
            if not pc:
                continue
            c.execute(
                "INSERT OR IGNORE INTO observation_plate_rank "
                "(date,plate_type,plate_code,plate_name,score,rate,money_leader_buy,"
                "money_leader_sell,trade_money,market_cap_cir,volume_ration,time,collected_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (d, pt, str(pc), r.get("plate_name"), r.get("score"), r.get("rate"),
                 r.get("money_leader_buy"), r.get("money_leader_sell"), r.get("trade_money"),
                 r.get("market_cap_cir"), r.get("volume_ration"), r.get("time"), now))
            n += 1
            hot_plates.append((pt, str(pc), r.get("plate_name") or ""))
        time.sleep(SLEEP)
    return n, hot_plates


def _collect_plate_boom(api, c: sqlite3.Connection, hot_plates: list) -> int:
    """板块爆点 (market_plate_popular_reason, 对 top-N 热板块逐个拉, 只存 is_boom=1 的爆点)。"""
    now = _now_iso()
    n = 0
    for pt, pc, pname in hot_plates:
        try:
            rows = api.market_plate_popular_reason(plate_code=pc, date2=None)
        except Exception as e:  # noqa: BLE001
            logger.debug("板块爆点获取失败 plate=%s: %s", pc, e)
            time.sleep(SLEEP)
            continue
        if not isinstance(rows, list):
            time.sleep(SLEEP)
            continue
        for r in rows:
            if r.get("is_boom") != 1:
                continue
            mid = r.get("msg_id")
            d_news = r.get("date") or ""
            if not mid:
                continue
            c.execute(
                "INSERT OR IGNORE INTO observation_plate_boom "
                "(date,msg_id,plate_code,plate_name,title,boom_reason,is_boom,zt_num,"
                "lz_info,created_at,collected_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (str(d_news), str(mid), pc, pname, r.get("title"), r.get("boom_reason"),
                 r.get("is_boom"), r.get("zt_num"), r.get("lz_info"), r.get("created_at"), now))
            n += 1
        time.sleep(SLEEP)
    return n


# ── 主入口 ──────────────────────────────────────────────────────────────────

def _collect_date(api, c: sqlite3.Connection, d: str,
                  *, with_ai_report: bool = True) -> dict:
    """采集**指定日期** d 的全部语义维度。`collect` 与 `catchup` **共用**（⛔ 不各写一份）。

    ⚠ `with_ai_report`：`_collect_ai_report` **没有日期参数**（端点 `ai_report_list` 只回
      「最近 N 篇」）⇒ ① 它写的是**响应自带**的 `created_time`、⛔ 不会把今天冒充成历史日
      （2026-10-09 已核，见该函数）；② 但它与 `d` **无关** ⇒ 在逐日回补里调 N 次 = 白烧
      6N 次请求（每次拉 MAX_REPORT_DETAIL 篇正文）⇒ **回补时跳过**。
    """
    counts: dict[str, int] = {}
    counts["uplimit_reason"] = _collect_uplimit_reason(api, c, d)
    c.commit()
    counts["ths_hot"] = _collect_ths_hot(api, c, d)
    c.commit()
    if with_ai_report:
        counts["ai_report"] = _collect_ai_report(api, c, d)
        c.commit()
    counts["plate_rank"], hot = _collect_plate_rank(api, c, d)
    c.commit()
    counts["plate_boom"] = _collect_plate_boom(api, c, hot)
    c.commit()
    return counts


def collect(asof_date: str | None = None) -> dict:
    """采集当日 zzshare 语义数据落观察层。返回各表落库计数。

    Args:
        asof_date: "YYYY-MM-DD" 或 "YYYYMMDD", 默认今日。
    """
    from src.data.sources.zzshare_client import get_api

    if asof_date is None:
        asof_date = datetime.now().strftime("%Y-%m-%d")
    d = _to_iso(asof_date)

    api = get_api()
    if api is None:
        raise RuntimeError("zzshare 不可用(初始化失败), 无法采集语义数据")

    c = _conn()
    try:
        c.executescript(SCHEMA)
        c.commit()
        counts = _collect_date(api, c, d, with_ai_report=True)
    finally:
        c.close()

    logger.info("zzshare 语义采集 %s: %s", d, counts)
    counts["date"] = d
    return counts


# ── 缺口扫描 / 自愈（2026-10-09 加；形态抄 src/data/market/limit_board_ladder.py）──
CATCHUP_TABLES = ("observation_uplimit_reason", "observation_ths_hot",
                  "observation_plate_rank")
LOOKBACK_DAYS = 30      # 默认回看 30 个交易日 ≈ 60 自然日
BATCH_DAYS = 5          # 单次最多补几天（⚠ 每天 ~20 次请求: 3 类板块 × top5 + 榜单,
                        #    ⇒ 批小一点, 靠每日跑收敛）


def _ro_conn() -> sqlite3.Connection:
    """**只读**连接（缺口扫描是「计划」阶段 ⇒ ⛔ 不建表 / ⛔ 不写）。"""
    con = sqlite3.connect("file:%s?mode=ro" % str(DB).replace("\\", "/"), uri=True)
    con.execute("PRAGMA busy_timeout=120000")
    return con


def _table_exists(con: sqlite3.Connection, name: str) -> bool:
    return con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                       (name,)).fetchone() is not None


def done_dates() -> set:
    """**三张可回补表都齐**的日期才算「已采」（交集）。⚠ 表不存在 ⇒ 不计入。"""
    con = _ro_conn()
    try:
        sets = []
        for t in CATCHUP_TABLES:
            if _table_exists(con, t):
                sets.append({r[0] for r in con.execute(
                    "SELECT DISTINCT date FROM %s WHERE date IS NOT NULL" % t)})
        return set.intersection(*sets) if sets else set()
    finally:
        con.close()


def _trading_days(start: str, end: str) -> list:
    """从 `index_daily` 取真实交易日序列（⛔ 避免对节假日发无效请求）。"""
    con = _ro_conn()
    try:
        return [r[0] for r in con.execute(
            "SELECT DISTINCT date FROM index_daily WHERE date BETWEEN ? AND ? ORDER BY date",
            (start, end))]
    finally:
        con.close()


def missing_days(days: int = LOOKBACK_DAYS, start: str | None = None,
                 end: str | None = None) -> dict:
    """**只读**算出「本次该补哪些交易日」。⛔ 不发请求 / ⛔ 不写库(含 DDL)。

    ⭐ 口径同 `limit_board_ladder.missing_days`：缺省**向前补**（起点 = 表尾+1），
      ⛔ 不回头重挖建表之前的历史（那是源未接入的日子，且窗口每轮重算会天天重发）。
    """
    from datetime import date, timedelta
    end = end or date.today().isoformat()
    done = done_dates()
    window_start = (datetime.now() - timedelta(days=int(days) * 2)).strftime("%Y-%m-%d")
    if start:
        start_d = start
    elif done:
        tmax = max(done)
        nxt = (datetime.strptime(tmax, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
        start_d = max(nxt, window_start)
    else:
        start_d = window_start
    tdays = _trading_days(start_d, end)
    cand = [d for d in tdays if d not in done]
    return {"start": start_d, "end": end, "n_trading_days": len(tdays),
            "n_done": len(done), "candidates": cand, "todo": cand}


def catchup(days: int = LOOKBACK_DAYS, start: str | None = None, end: str | None = None,
            limit: int = BATCH_DAYS, dry_run: bool = False) -> int:
    """自愈 = **①原路径(采今天) + ②缺口扫描(补历史断层)**。返回本批新写入行数。

    ⚠ ① 用 `collect(None)`（≡ 采今天）—— 与改前 handler 的那次调用**同义**；它带回
      `ai_report`（响应自带 `created_time`，与日期无关）。
    ⚠ ② 逐日回补时 `with_ai_report=False`（见 `_collect_date` 的理由）。
    ⚠ 失败即停、幂等可续：已采日期不进候选。
    """
    pl = missing_days(days=days, start=start, end=end)
    print("=== zzshare 语义采集%s ===" % ("［干跑］" if dry_run else ""))
    print("  缺口扫描窗口 %s → %s | 交易日 %d | 已采(三表齐) %d | 候选缺 %d"
          % (pl["start"], pl["end"], pl["n_trading_days"], pl["n_done"],
             len(pl["candidates"])))
    if dry_run:
        todo = pl["todo"][:max(0, int(limit))]
        print("  [干跑] ⛔ 不发请求 ⛔ 不写库 ⛔ 不建表")
        print("  [干跑] ① 原路径: 1 天（今天, 约 20 次请求）")
        print("  [干跑] ② 缺口: 本批(≤%d)将补 %d 天: %s"
              % (limit, len(todo), todo if todo else "（无）"))
        return 0

    total = 0
    # ── ① 原路径（= 改前 handler 的那次 collect(today)）──
    try:
        counts = collect(None)
        total += sum(v for v in counts.values() if isinstance(v, int) and not isinstance(v, bool))
        print("  [今天] 落库 %s" % (counts,))
    except Exception as e:                       # ⚠ ① 失败不放弃 ②
        print("  ⚠ [今天] 失败: %s: %s ⇒ 仍尝试缺口扫描" % (type(e).__name__, str(e)[:120]))

    # ── ② 缺口扫描（逐日, ⛔ 不带 ai_report）──
    todo = pl["todo"][:max(0, int(limit))]
    if not todo:
        print("  [完成] 无待补历史断层")
        return total
    from src.data.sources.zzshare_client import get_api
    api = get_api()
    if api is None:
        print("  ⚠ zzshare 不可用 ⇒ 跳过缺口补拉")
        return total
    print("  缺口本批补 %d 天（≤%d）: %s .. %s" % (len(todo), limit, todo[0], todo[-1]))
    c = _conn()
    try:
        c.executescript(SCHEMA)
        c.commit()
        for d in todo:
            try:
                cnt = _collect_date(api, c, d, with_ai_report=False)
            except Exception as e:
                print("  ❌ %s 失败: %s: %s ⇒ **停止本批**（下轮幂等续）"
                      % (d, type(e).__name__, str(e)[:120]))
                break
            n = sum(v for v in cnt.values() if isinstance(v, int) and not isinstance(v, bool))
            total += n
            print("      %s ⇒ %d 行 %s" % (d, n, cnt))
    finally:
        c.close()
    print("  完成，本批写入 %d 行" % total)
    return total


# ── 读侧: 喂 LLM 研究员 ─────────────────────────────────────────────────────

def recent_semantic_context(n_days: int = 5, max_items: int = 200) -> str:
    """聚合近 n_days 的语义数据(涨停原因/爆点/AI报告概念)成一段文本, 供 factor_researcher
    build_prompt 注入「近期市场在炒什么题材、为什么」, 引导探索新经济逻辑家族。

    Returns:
        文本块; 无数据返回空串。
    """
    from datetime import date, timedelta
    cutoff = (date.today() - timedelta(days=n_days)).isoformat()  # YYYY-MM-DD, 字典序可比较
    c = _conn()
    try:
        up = c.execute(
            "SELECT date, stock_name, reason FROM observation_uplimit_reason "
            "WHERE date >= ? ORDER BY date DESC, stock_code LIMIT ?", (cutoff, max_items)).fetchall()
        boom = c.execute(
            "SELECT date, plate_name, title, boom_reason FROM observation_plate_boom "
            "WHERE is_boom=1 AND date >= ? ORDER BY date DESC LIMIT ?", (cutoff, max_items)).fetchall()
        reports = c.execute(
            "SELECT created_time, title, concepts FROM observation_ai_report "
            "WHERE substr(created_time,1,10) >= ? ORDER BY post_id DESC LIMIT ?", (cutoff, max_items)).fetchall()
    finally:
        c.close()

    if not up and not boom and not reports:
        return ""

    lines = ["近期市场语义(来自 zzshare 观察层, 仅供探索新经济逻辑参考, 非信号):"]
    if reports:
        lines.append("· AI 报告题材方向:")
        for ct, title, concepts in reports[:6]:
            try:
                cl = json.loads(concepts) if concepts else []
                cl_s = " / ".join(str(x) for x in cl) if cl else "(无)"
            except Exception:  # noqa: BLE001
                cl_s = "(无)"
            lines.append(f"  - [{ct}] {title}: {cl_s}")
    if boom:
        lines.append("· 板块爆点:")
        for d_, pn, title, br in boom[:8]:
            lines.append(f"  - [{d_}] {pn}: {br or title or ''}")
    if up:
        lines.append("· 涨停原因样本:")
        for d_, name, reason in up[:12]:
            lines.append(f"  - [{d_}] {name}: {(reason or '')[:120]}")
    return "\n".join(lines)


def main() -> None:
    import sys
    args = sys.argv[1:]
    if args and args[0] == "context":
        print(recent_semantic_context())
        return
    if args and args[0] in ("--catchup", "catchup"):
        import argparse
        ap = argparse.ArgumentParser(prog="zzshare_semantic_collector catchup",
                                     description="缺口扫描自愈(①采今天 + ②补历史断层)")
        ap.add_argument("--days", type=int, default=LOOKBACK_DAYS)
        ap.add_argument("--start", default=None, help="YYYY-MM-DD")
        ap.add_argument("--end", default=None, help="YYYY-MM-DD")
        ap.add_argument("--limit", type=int, default=BATCH_DAYS)
        ap.add_argument("--dry-run", action="store_true")
        a = ap.parse_args(args[1:])
        catchup(days=a.days, start=a.start, end=a.end, limit=a.limit, dry_run=a.dry_run)
        return
    asof = args[0] if args else None
    print(collect(asof), flush=True)


if __name__ == "__main__":
    main()
