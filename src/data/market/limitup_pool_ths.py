"""同花顺「涨停/连板股票池」历史采集 — 领先题材识别数据墙缺口1+3 的**历史源**。

背景: 东财 `limitup_pool.py` 只保留 ~1 个月历史(见 [[finagent-limitup-pool-collector]]),
无法回补全历史封板时间。本模块走**同花顺 hithink-finance** `limit_up_pool` 端点
(`/api/a-share/special-data/limit-up-pool`, 与东财 push2ex 完全不同的数据源), 实测支持
**~6 年历史(2020 年中起)** 且 100% 带**涨停原因**(题材催化文本)——一把同时拆掉:
  - 缺口1(盘中龙头时序): `limit_up_time` 首次封板时间(HH:MM) + `continue_day_cnt` 连板数;
  - 缺口3(题材催化文本): `limit_up_reason` 涨停原因(如 'AI数据中心+半年报预增+电接触材料'),
    直接可当题材标签, 无需再等 LLM 研究员。

字段映射(2026-09-13 实测):
    thscode            -> thscode        '603045.SH'
    ticker             -> code           '603045'
    name               -> name           名称
    is_st / is_new     -> is_st / is_new 是否 ST / 次新
    last_price         -> last_price     最新价(元)
    price_change_ratio_pct -> change_pct 涨跌幅 %
    limit_up_time      -> limit_up_time  首次封板时间 'HH:MM'(比东财 HH:MM:SS 粗, 分钟级)
    limit_up_reason    -> limit_up_reason 涨停原因/题材催化文本(核心增量)
    continue_day_cnt   -> continue_day_cnt 连板数
    continue_day_text  -> continue_day_text '首板'/'2连板'
    seal_money         -> seal_money      封板资金(元)
    max_seal_money     -> max_seal_money  最大封板资金(元)

与东财分工: 东财 `limitup_pool_daily`(HH:MM:SS 精确 + 炸板次数 + 行业, 但只 ~1 月) 保留作
近期高精度源; 本表 `limitup_pool_ths`(6 年历史 + 涨停原因) 是领先题材回测的历史底座。

用法:
    python -m src.data.market.limitup_pool_ths                  # 采集最新交易日
    python -m src.data.market.limitup_pool_ths 20260911         # 采集指定日
    python -m src.data.market.limitup_pool_ths --backfill 2020-07-01  # 回补到今(resumable)

★ 已知源端空洞(2026-09-20 定案): 2022/2023/2024 有 **100 个交易日 THS 端点恒返
  `code 5003`**(整日响应失败, 非单股)——`_backtest_seal_time.py` 等全表消费者因此少 100 天。
  实测(2026-09-20 探针): 换 sort_field/sort_dir/size 均无效, 同日重复 3/3 复现 ⇒ **源端数据洞,
  重跑回补拿不回来**(不是采集丢的: 2020-07~2026-09 全史是 2026-09-13 一次回补落的)。
  故本模块**不再对 5003 重试**(重试只会白烧 3× 请求 + 3s 退避), 且把这类日期落
  `_limitup_pool_ths_holes.json` 台账 ⇒ 重跑直接跳过, 缺口从此**可见**(此前只 print 进日志, 已丢)。
  该 100 天的封板时间/封单资金可由 `limitup_pool_mairui` 补(fbt/zj/lbc 填充率 100%), 但
  **涨停原因(limit_up_reason)/is_st/is_new 无等价物** —— 那是 THS 独有的增量。

反封禁: 页间抖动 0.5~1.0s; 失败指数退避; 源端数据洞(5003)不重试; PID 锁。
观察层 record-only, 不写账本/不 place_order。
"""

from __future__ import annotations

import json
import os
import random
import re
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, date, timedelta

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
PAGE_SIZE = 100  # THS 单页上限。⚠ 实测单日最大 716 行(2024-10-08), 119/1410 天 >100 行
                 # (恰好 100 行 5 天, 95-99 行 39 天) ⇒ **翻页是天天在走的路径**, 不是罕见分支。
                 # 旧注释「total 峰值 ~127, 两页内」与现实不符, 会误导以为翻页可忽略(2026-09-20 订正)。
DELAY_MIN, DELAY_MAX = 0.5, 1.0
RETRIES = 3

LOCK_FILE = r"<EXCLUDED_DATA_ROOT>\database\_limitup_pool_ths.lock"
# 源端数据洞台账(见模块 docstring「已知源端空洞」): 落盘的日期不再重试、不再计入「缺」。
HOLE_FILE = r"<EXCLUDED_DATA_ROOT>\database\_limitup_pool_ths_holes.json"
# THApiError 无 .code 属性(消息内嵌 `"code":5003`), 只能按消息匹配。
_PERMANENT_HOLE_RE = re.compile(r'"code"\s*:\s*5003')


class IncompleteFetchError(RuntimeError):
    """分页取数不完整(半采) —— 抛 = 该日**一行都不写**。

    刻意**不含** 5003 字样 ⇒ `backfill()` 的 `_is_permanent_hole()` 判为 False ⇒
    按「瞬态失败」记入 skipped(可重跑), 而**不**落进源端数据洞台账(那个是不可恢复的)。
    """

_SCHEMA = """
CREATE TABLE IF NOT EXISTS limitup_pool_ths (
    trade_date       TEXT NOT NULL,      -- ISO YYYY-MM-DD
    code             TEXT NOT NULL,      -- 6 位代码 (ticker)
    thscode          TEXT,               -- '603045.SH'
    name             TEXT,
    is_st            INTEGER,
    is_new           INTEGER,
    last_price       REAL,               -- 最新价(元)
    change_pct       REAL,               -- 涨跌幅 %
    limit_up_time    TEXT,               -- 首次封板时间 'HH:MM'(词法可排序)
    limit_up_reason  TEXT,               -- 涨停原因/题材催化文本(核心增量)
    continue_day_cnt INTEGER,            -- 连板数
    continue_day_text TEXT,              -- '首板'/'2连板'
    seal_money       REAL,               -- 封板资金(元)
    max_seal_money   REAL,               -- 最大封板资金(元)
    raw_json         TEXT,               -- 全字段审计
    collected_at     TEXT,
    PRIMARY KEY (trade_date, code)
)
"""


def _f(v):
    if v is None or v == "":
        return None
    try:
        x = float(v)
        return None if x != x else x
    except (TypeError, ValueError):
        return None


def _i(v):
    if v is None or v == "":
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _parse_date_arg(s: str) -> date | None:
    for fmt in ("%Y%m%d", "%Y-%m-%d"):
        try:
            return datetime.strptime(s.strip(), fmt).date()
        except ValueError:
            continue
    return None


def _pid_running(pid: int) -> bool:
    try:
        r = subprocess.run(f'tasklist /FI "PID eq {pid}" /NH', shell=True,
                           capture_output=True, text=True, errors="replace")
        return str(pid) in r.stdout
    except Exception:
        return False


def _acquire_lock() -> bool:
    if os.path.exists(LOCK_FILE):
        try:
            pid = int(open(LOCK_FILE, encoding="utf-8").read().strip())
            if _pid_running(pid):
                print(f"[锁] 已有 THS 涨停池采集进程 PID={pid} 在跑, 本次退出。", flush=True)
                return False
        except Exception:
            pass
        try:
            os.remove(LOCK_FILE)
        except OSError:
            pass
    # ⭐ 2026-09-26（账本 `D-5`，用户点头）：`w` -> `x`（**独占创建**）。
    #   ⚠ 缺陷：上面「exists ⇒ 读 PID ⇒ 删陈旧」与这里「创建」之间有一个 **TOCTOU 窗口** ——
    #     另一个进程可以在我们判断之后、写之前把它建出来 ⇒ **两个都以为自己是唯一**。
    #   ⭐ `open(..., "x")` 是**原子独占**（⚠ 本机实测，⛔ 不是照抄文档：
    #     20 轮 × 8 线程并发 ⇒ **每轮恰好 1 个成功**，其余全 FileExistsError）
    #     ⇒ ⭐ **由内核裁决谁赢**：竞态输的一方拿到 `FileExistsError` ⇒ 让给它、本次退出。
    try:
        with open(LOCK_FILE, "x", encoding="utf-8") as f:
            f.write(str(os.getpid()))
    except FileExistsError:
        print("[锁] 竞态: 另一进程刚建了锁 ⇒ 本次退出。", flush=True)
        return False
    return True


def _release_lock():
    try:
        os.remove(LOCK_FILE)
    except OSError:
        pass


def _client():
    """延迟构建 THFinanceClient(读 .env 的 HITHINK_FINANCE_API_KEY, 绝不落码/日志)。"""
    from src.data.sources.th_finance_client import THFinanceClient
    return THFinanceClient()


def _is_permanent_hole(exc: BaseException) -> bool:
    """是否源端数据洞(5003 整日响应失败)。重试无用的确定性错误。"""
    return bool(_PERMANENT_HOLE_RE.search(str(exc)))


def _load_holes() -> dict:
    """已落盘的数据洞 {date: reason}。读不到 = {} (只影响跳过优化, 不影响采集)。"""
    try:
        with open(HOLE_FILE, encoding="utf-8") as f:
            d = json.load(f)
        dates = d.get("dates") if isinstance(d, dict) else None
        return dict(dates) if isinstance(dates, dict) else {}
    except Exception:
        return {}


def _record_hole(iso: str, msg: str) -> None:
    """把一个源端数据洞落盘(幂等)。写失败静默 —— 可观测性不该成为新的故障点。"""
    try:
        holes = _load_holes()
        holes[iso] = msg[:160]
        os.makedirs(os.path.dirname(HOLE_FILE), exist_ok=True)
        with open(HOLE_FILE, "w", encoding="utf-8") as f:
            json.dump({"dates": dict(sorted(holes.items())),
                       "updated_at": datetime.now().isoformat()}, f,
                      ensure_ascii=False, indent=1)
    except Exception:
        pass


def _fetch_day(client, d: date) -> list[dict]:
    """抓一日全部涨停池(分页), 归一化为落库 dict 列表。

    ★ 完整性断言(2026-09-20): 翻页**结束后**校验 `len(out) >= total`, 不足则抛
    `IncompleteFetchError` ⇒ 该日**一行都不写**。

    为什么必须有: `total` 从第一页起就已知, 但旧版只在**页内**比 `len(out) >= total`
    —— 一旦分页中途某页返回 **200 + 空 item**(限频/截断的典型形状), 循环先撞上
    `if not items: break` 就**静默提前收工**。而「100 行」本身是个完全合理的单日行数
    (库里 95-99 行的日子有 39 天) ⇒ 半采数据被原子地写进去、**看起来完全正常**。

    为什么缺口只在取数侧: `_write()` 是一次 `executemany` + 一次 `commit` ⇒ 单日写入
    **是原子的** ⇒ 「写到一半崩掉」只留 0 行(结构性安全)。所以「落一半」只能来自这里。

    两个判据(见 [[work-style-guard-wrong-missing-value]]): 不能把「total 缺失」当 0
    处理 —— 「0 行」与「不知道几行」必须分开。
      ① `total` 为 None 却拿满一整页 ⇒ 无法证明完整(可能还有下一页) ⇒ 抛。
      ② `total > 0` 而 `len(out) < total` ⇒ 确定的半采 ⇒ 抛。
    合法空日(total=0/缺失 + 不足一页)照常返回 `[]`, 交给 `collect()` 报「[空]」。
    """
    ms = int(datetime(d.year, d.month, d.day).timestamp() * 1000)
    out: list[dict] = []
    page = 1
    total_raw = None
    while True:
        r = None
        for attempt in range(RETRIES):
            try:
                r = client.limit_up_pool(date_ms=ms, page=page, size=PAGE_SIZE)
                break
            except Exception as e:
                # 源端数据洞(5003 整日失败): 确定性错误, 重试只会白烧 3× 请求 + 3s 退避
                # ⇒ 立即上抛, 由 backfill 落台账并跳过。
                if _is_permanent_hole(e):
                    raise
                # 其余 THApiError/网络异常: 指数退避; 不区分封禁信号(THS 客户端本身有限频语义,
                # 且单日请求量小)。重试耗尽则上抛。
                if attempt < RETRIES - 1:
                    time.sleep(2 ** attempt)
                    continue
                raise
        r = r or {}
        pag = r.get("pagination") or {}
        items = r.get("item") or []
        total_raw = pag.get("total")
        total = total_raw or 0
        for it in items:
            out.append({
                "code": str(it.get("ticker", "")).strip(),
                "thscode": str(it.get("thscode", "")).strip() or None,
                "name": str(it.get("name", "")).strip() or None,
                "is_st": 1 if it.get("is_st") else 0,
                "is_new": 1 if it.get("is_new") else 0,
                "last_price": _f(it.get("last_price")),
                "change_pct": _f(it.get("price_change_ratio_pct")),
                "limit_up_time": str(it.get("limit_up_time", "")).strip() or None,
                "limit_up_reason": str(it.get("limit_up_reason", "")).strip() or None,
                "continue_day_cnt": _i(it.get("continue_day_cnt")),
                "continue_day_text": str(it.get("continue_day_text", "")).strip() or None,
                "seal_money": _f(it.get("seal_money")),
                "max_seal_money": _f(it.get("max_seal_money")),
                "raw_json": json.dumps(it, ensure_ascii=False, default=str),
            })
        if not items or not total:
            break
        if len(out) >= total:
            break
        page += 1
        time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))

    # ── 完整性断言 (见 docstring): 不完整 ⇒ 抛, 该日一行都不写 ──
    if total_raw is None and len(out) >= PAGE_SIZE:
        raise IncompleteFetchError(
            f"{d.isoformat()}: 拿满一整页({len(out)} 行)但 pagination.total 缺失 ⇒ "
            f"无法证明取全(可能还有下一页), 拒绝落库")
    if total_raw and len(out) < total_raw:
        raise IncompleteFetchError(
            f"{d.isoformat()}: 半采 —— total={total_raw} 但只取到 {len(out)} 行 ⇒ "
            f"分页中途断(典型: 某页 200 + 空 item), 拒绝落库")
    return out


def _write(iso: str, rows: list[dict]) -> int:
    if not rows:
        return 0
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=60000")
    try:
        conn.execute(_SCHEMA)
        conn.executemany(
            """INSERT OR REPLACE INTO limitup_pool_ths
               (trade_date, code, thscode, name, is_st, is_new, last_price,
                change_pct, limit_up_time, limit_up_reason, continue_day_cnt,
                continue_day_text, seal_money, max_seal_money, raw_json, collected_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            [(iso, r["code"], r["thscode"], r["name"], r["is_st"], r["is_new"],
              r["last_price"], r["change_pct"], r["limit_up_time"], r["limit_up_reason"],
              r["continue_day_cnt"], r["continue_day_text"], r["seal_money"],
              r["max_seal_money"], r["raw_json"], datetime.now().isoformat()) for r in rows],
        )
        conn.commit()
    finally:
        conn.close()
    return len(rows)


def collect(trade_date: str | None = None) -> int:
    """采集一日 THS 涨停池并落库 limitup_pool_ths。返回落库记录数。"""
    if not _acquire_lock():
        return 0
    try:
        if trade_date is None:
            trade_date = _latest_trade_date()
            if not trade_date:
                print("[错误] stock_daily 无交易日数据。", flush=True)
                return 0
        d = _parse_date_arg(trade_date)
        if d is None:
            print(f"[错误] 无法解析日期 {trade_date!r}。", flush=True)
            return 0
        iso = d.isoformat()
        rows = _fetch_day(_client(), d)
        n = _write(iso, rows)
        if n == 0:
            print(f"[空] {iso} THS 涨停池为空(超出历史边界或非交易日)。", flush=True)
        else:
            sealed = sorted([r for r in rows if r["limit_up_time"]],
                            key=lambda r: r["limit_up_time"])
            print(f"[完成] {iso} THS 涨停池落库 {n} 只 (连板≥2: "
                  f"{sum(1 for r in rows if r['continue_day_cnt'] and r['continue_day_cnt'] >= 2)} 只)。",
                  flush=True)
            if sealed:
                r = sealed[0]
                print(f"  最早封板 {r['limit_up_time']}  {r['code']} {r['name']} "
                      f"[{r['continue_day_text']}] {r['limit_up_reason']}", flush=True)
        return n
    finally:
        _release_lock()


def _latest_trade_date() -> str | None:
    conn = sqlite3.connect(DB, timeout=30)
    try:
        row = conn.execute("SELECT MAX(date) FROM stock_daily WHERE close>0").fetchone()
        return row[0] if row else None
    finally:
        conn.close()


def _done_dates() -> set[str]:
    conn = sqlite3.connect(DB, timeout=30)
    try:
        return set(r[0] for r in conn.execute(
            "SELECT DISTINCT trade_date FROM limitup_pool_ths").fetchall())
    finally:
        conn.close()


def backfill(start: str, end: str | None = None) -> int:
    """回补 [start, end] 区间交易日 THS 涨停池(resumable: 跳过已落库日期)。

    Args:
        start: 'YYYY-MM-DD' 或 'YYYYMMDD'。
        end: 同格式; None = 最新交易日。
    """
    if not _acquire_lock():
        return 0
    try:
        s = _parse_date_arg(start)
        if s is None:
            print(f"[错误] 无法解析 start {start!r}。", flush=True)
            return 0
        e = _parse_date_arg(end) if end else date.today()
        if e is None:
            e = date.today()
        done = _done_dates()
        conn = sqlite3.connect(DB, timeout=30)
        try:
            rows = conn.execute(
                "SELECT DISTINCT date FROM stock_daily WHERE close>0 "
                "AND date BETWEEN ? AND ? ORDER BY date",
                (s.isoformat(), e.isoformat())).fetchall()
        finally:
            conn.close()
        total = 0
        skipped: list[tuple[str, str]] = []
        holes = _load_holes()
        known_holes: list[str] = []
        client = _client()
        for i, (d,) in enumerate(rows):
            if d in done:
                continue
            if d in holes:
                # 已知源端数据洞: 不发请求(省一次必然失败的调用 + 3s 退避)。
                known_holes.append(d)
                continue
            try:
                n = _write(d, _fetch_day(client, _parse_date_arg(d)))
                total += n
            except Exception as e:  # noqa: BLE001
                # 单日失败不中断全量回补——记下日期继续。网络瞬态已在 _fetch_day 内重试过;
                # 5003 类源端数据洞落台账(下次直接跳过, 缺口可见)。
                if _is_permanent_hole(e):
                    _record_hole(d, f"{type(e).__name__}: {str(e)[:120]}")
                skipped.append((d, f"{type(e).__name__}: {str(e)[:120]}"))
                print(f"  [跳过] {d} 失败(已记录): {skipped[-1][1]}", flush=True)
            if (i + 1) % 20 == 0:
                print(f"  [{i + 1}/{len(rows)}] {d} 累计落库 {total} 条", flush=True)
            time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))
        print(f"[回补完成] 共落库 {total} 条; 跳过 {len(skipped) + len(known_holes)} 日"
              f"(其中台账已知数据洞 {len(known_holes)} 日, 本次新增失败 {len(skipped)} 日)。",
              flush=True)
        for d, msg in skipped:
            print(f"    skip {d}: {msg}", flush=True)
        if known_holes:
            print(f"    台账已知数据洞(未发请求, 源端 5003): {len(known_holes)} 日, "
                  f"见 {HOLE_FILE}", flush=True)
        return total
    finally:
        _release_lock()


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if len(sys.argv) > 1 and sys.argv[1] == "--backfill":
        start = sys.argv[2] if len(sys.argv) > 2 else "2020-07-01"
        end = sys.argv[3] if len(sys.argv) > 3 else None
        backfill(start, end)
        return
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    collect(arg)


if __name__ == "__main__":
    main()
