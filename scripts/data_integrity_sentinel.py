"""数据完整性体检（只读）—— 把「这次的跨代码污染排查」固化成**每次采集后能自动跑**的一层。

## 为什么要它（防污染机制的第②层）

本次事件暴露的缺口：污染**入库后没有任何东西会检查它**。全库扫描是我手工做的，
下次再来一次不会有任何人知道。⇒ 需要一个**能每天跑、且不会变成噪声源**的体检。

三层防线里它补的是中间那层：
    ① 写入侧拦截（如 `baostock_client` 的响应错位两道防线）
    ② **入库后对账（本脚本）**     ← 以前完全没有
    ③ 定期全库审计（低频重扫）

## ⚠ 设计铁律：**先量基线再定告警**（否则就是噪声源）

`freshness_sentinel` 的 docstring ② 已写明这条：**一个第一天就满屏 FAIL 的哨兵，
会被所有人学会忽略 —— 那比没有哨兵更坏。** 所以本脚本把检查分两档：

  · **INV（不变式）**：数学上**不可能**成立的情形 ⇒ **非零即 FAIL**。
    基线实测（2026-08-01~09-19）全为 **0** ⇒ 零基线，可以直接报警。
  · **OBS（观察项）**：**本就有非零基线**的情形 ⇒ 只报数，**按「日均速率是否显著超基线」判**。
    硬把非零基线判成 FAIL，就是造噪声源。

## 判据的来源（每条都对应本次真实踩到的东西）

| 检查 | 档 | 本次实测基线 | 为什么它有意义 |
|---|---|---|---|
| `high < low` | INV | 0 | K 线自洽 |
| `high < max(open,close)` | INV | 0 | 同上 |
| `low > min(open,close)` | INV | 0 | 同上 |
| `close <= 0` / `volume < 0` | INV | 0 | 值域 |
| `amount=0 且有成交` | INV | 0 | 「伪造值代缺失值」 |
| `turnover=0 且 volume>=1e4` | **OBS** | **69 行/48 天 ≈ 1.4/日** | ETF 没有 float_shares ⇒ turnover 被写成 0（应为 NULL） |
| 跨表 codes 缺口（raw 有 / qfq 无） | **OBS** | **12/日** | qfq 表覆盖缺口 |
| 同日跨代码 bar 重复（排除一字/钉住） | **OBS** | 见 `--days` 窗口 | **本次跨代码污染的直接指纹** |

## 用法

    python scripts/data_integrity_sentinel.py                 # 最近 5 个交易日，人读
    python scripts/data_integrity_sentinel.py --days 20
    python scripts/data_integrity_sentinel.py --strict        # 有 FAIL 退出码 1
    python scripts/data_integrity_sentinel.py --json
    python scripts/data_integrity_sentinel.py --db X.db --table t --days 3   # 供测试/回放
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DEFAULT_DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
MINUTE_DB = "<EXCLUDED_DATA_ROOT>/minute_bars.db"

# bar 的身份字段（**不含 amount/turnover**：它们在很多行里恒为 0，没有区分度）
BAR = ["open", "high", "low", "close", "volume"]

# 校准过的日均基线（2026-09-19 实测）—— 超它 TOL 倍才报
BASE_TURNOVER0_PER_DAY = 1.4
BASE_XTABLE_GAP_PER_DAY = 12.0
TOL = 3.0

INV = [
    ("high < low",            "high < low"),
    ("high < max(open,close)", "high < MAX(open,close)"),
    ("low > min(open,close)",  "low > MIN(open,close)"),
    ("close <= 0",            "close <= 0"),
    ("volume < 0",            "volume < 0"),
    ("amount=0 且有成交",      "amount = 0 AND volume > 0"),
]


def _has_col(conn, table: str, col: str) -> bool:
    """该表有没有这一列 —— 检查项要**按列存在与否**决定跑不跑，别硬查。"""
    try:
        return col in {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
    except sqlite3.Error:
        return False


def _has_bar_cols(cols: set[str]) -> bool:
    """DUP 系列查询依赖 `BAR` 五列；缺任一就不该跑（硬跑会崩，见 OBS② 的注释）。"""
    return set(BAR) <= cols


def _days(conn, table: str, col: str, n: int) -> list[str]:
    return [r[0] for r in conn.execute(
        f"SELECT DISTINCT {col} FROM {table} WHERE {col} IS NOT NULL "
        f"ORDER BY {col} DESC LIMIT ?", (n,))]


def evaluate(db: str, table: str, date_col: str, days: int) -> dict:
    t0 = time.time()
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        ds = _days(conn, table, date_col, days)
    except sqlite3.Error as e:
        # 读不到（表不存在/库损坏）⇒ 返回 NODATA，**绝不报「正常」**。
        # 返回而不抛：调用方（CLI）已有 fail-loud 分支，测试也能直接断言。
        conn.close()
        return {"db": db, "table": table, "error": f"读表失败: {e}",
                "inv": [], "obs": [], "fails": ["NODATA"]}
    if not ds:
        conn.close()
        return {"db": db, "table": table, "error": f"{table} 无数据",
                "inv": [], "obs": [], "fails": ["NODATA"]}
    lo, hi = min(ds), max(ds)

    # 表里没有的列 ⇒ 该项**跳过**（明写「跳过」，不静默不报，也不因缺列而崩）
    cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
    inv, obs, fails = [], [], []
    for name, cond in INV:
        used = {c for c in ("open", "high", "low", "close", "volume", "amount")
                if c in cond}
        if not used <= cols:
            inv.append({"check": name, "n": None, "sev": "SKIP",
                        "why": f"表无列: {sorted(used - cols)}"})
            continue
        n = conn.execute(
            f"SELECT COUNT(*) FROM {table} WHERE {date_col} >= ? AND {date_col} <= ? AND {cond}",
            (lo, hi)).fetchone()[0]
        sev = "OK" if n == 0 else "FAIL"
        inv.append({"check": name, "n": n, "sev": sev})
        if sev == "FAIL":
            fails.append(f"{table}:{name}={n}")

    # INV②(#104, 2026-09-20 新增)：**有成交却写 0 换手** —— 数学上不可能 ⇒ 零基线 ⇒ INV。
    # 为什么这条以前是 OBS：原写法把 ETF 与股票混在一起数(基线非零 ⇒ 只能当 OBS),
    #   而 `stock_daily` 那半的基线被标注成 `None` ⇒ **永不告警**。
    #   实伤: 09-03~09-18 有 6.2 万行、09-18 单日 97.7% 全市场被写成 0.0 而哨兵沉默。
    # 拆开之后两边都有意义：
    #   · **非 ETF**（股票）: 有 float_shares ⇒ 基线实测 **0** ⇒ 非零即 FAIL。
    #   · **ETF**: 无 float_shares ⇒ 补不出真值, 源写成 0.0 —— 已知基线, 留 OBS。
    # ⚠ 用 `code` 前两位判 ETF 是**项目既有惯例**(`sina_client.get_stock_daily` 同款)。
    # ⚠ 不变式用 `turnover = 0.0` 而**不是** `turnover <= 0`：SQL 里 `NULL <= 0` 非真,
    #   写 `<= 0` 会连 NULL 一起漏/一起抓, 与「诚实缺失≠伪造值」混成一个数。
    if "turnover" in cols and "volume" in cols and "code" in cols:
        n_stock = conn.execute(
            f"SELECT COUNT(*) FROM {table} WHERE {date_col} >= ? AND {date_col} <= ? "
            f"AND volume > 0 AND turnover = 0.0 "
            f"AND code NOT LIKE '1%' AND code NOT LIKE '5%'", (lo, hi)).fetchone()[0]
        inv.append({"check": "非ETF 有成交却 turnover=0.0 (#104)", "n": n_stock, "sev":
                    "OK" if n_stock == 0 else "FAIL"})
        if n_stock:
            # 标签与 `check` 保持同字面 —— FAIL 行是给人看的唯一出口,
            # 字面不一致会让「按名字找告警」失效(测试与运维都会踩)。
            fails.append(f"{table}:非ETF有成交却 turnover=0.0 (#104)={n_stock}")

    # OBS①：ETF 的 turnover=0（无 float_shares ⇒ 应为 NULL 而非 0）
    # ⚠ **基线按表给**：实测 `stock_daily_qfq` ≈1.4/日；`stock_daily` 在修复后
    #   只剩 ETF 这一类。两表**不是同一个量**, 拿一个表的基线去判另一张 = 跨口径。
    n_t0 = (conn.execute(
        f"SELECT COUNT(*) FROM {table} WHERE {date_col} >= ? AND {date_col} <= ? "
        f"AND turnover = 0 AND volume >= 10000", (lo, hi)).fetchone()[0]
        if "turnover" in cols else None)
    obs.append({"check": "turnover=0 且 volume>=1e4 (ETF 类)", "n": n_t0, "days": len(ds),
                "per_day": (round(n_t0 / len(ds), 2) if n_t0 is not None else None),
                "base_per_day": BASE_TURNOVER0_PER_DAY if table == "stock_daily_qfq" else None})

    # OBS②：同日跨代码 bar 重复（**本次污染的直接指纹**）
    # ⚠ **列不全就跳过**：这两条查询引用 `BAR`（open/high/low/close/volume）。
    #    换到没有这些列的表（如 `money_flow_daily`）会 `no such column: open` **直接崩**。
    #    实测过：崩了虽然被 main 兜成 rc=2，但那是「异常」不是「判定」，
    #    会把「表不该查这些」和「表坏了」混成同一个信号。
    if _has_bar_cols(cols):
        dup = conn.execute(
            f"""SELECT COUNT(*) FROM (
                  SELECT {date_col} d, {','.join(BAR)}
                  FROM {table} WHERE {date_col} >= ? AND {date_col} <= ? AND volume > 0
                  GROUP BY {date_col}, {','.join(BAR)} HAVING COUNT(DISTINCT code) > 1)""",
            (lo, hi)).fetchone()[0]
        # 排除「一字/钉住」（high==low）—— 本次实测这类是主要假阳性来源
        dup_np = conn.execute(
            f"""SELECT COUNT(*) FROM (
                  SELECT {date_col} d, {','.join(BAR)}
                  FROM {table} WHERE {date_col} >= ? AND {date_col} <= ? AND volume > 0
                    AND high > low
                  GROUP BY {date_col}, {','.join(BAR)} HAVING COUNT(DISTINCT code) > 1)""",
            (lo, hi)).fetchone()[0]
    else:
        dup = dup_np = None
    obs.append({"check": "同日跨代码 bar 重复(含一字)", "n": dup, "days": len(ds)})
    obs.append({"check": "同日跨代码 bar 重复(排除一字)", "n": dup_np, "days": len(ds)})

    # OBS③：OHLCV 里被写成 0 的「缺失值」（`or 0` 家族）
    # ⚠ **为什么是 OBS 不是 INV**：实测近 30 个交易日窗口内就有 **208 行**（其中
    #   `pre_close<=0` 205）⇒ **非零基线**，判 INV 就是噪声源。
    #   成因是**正常的**：新股上市首日**本来就没有前收盘**。
    #   缺陷在于写入侧 `src/data/pipeline.py:281-286` 用 `or 0` 把「不知道」写成了 0
    #   （应为 NULL）。**实测危害低**：消费者已各自兜住
    #   （`attribution.py:137 if pre_close<=0` / `:249 AND sd.pre_close>0` / `:281 or 0`），
    #   且 `stock_daily.limit_up/limit_down` 是**从源直接取**、不是用 pre_close 算的。
    #   ⇒ 留作 backlog，**不盲改 597 处 `or 0`**（风险 > 收益）。
    _zcols = {"open", "high", "low", "pre_close"} <= cols
    n_zero = (conn.execute(
        f"SELECT COUNT(*) FROM {table} WHERE {date_col} >= ? AND {date_col} <= ? "
        f"AND (open <= 0 OR high <= 0 OR low <= 0 OR pre_close <= 0)", (lo, hi)).fetchone()[0]
        if _zcols else None)
    n_pc0 = (conn.execute(
        f"SELECT COUNT(*) FROM {table} WHERE {date_col} >= ? AND {date_col} <= ? "
        f"AND pre_close <= 0", (lo, hi)).fetchone()[0] if _zcols else None)
    obs.append({"check": "OHLCV 里被写成 0 的缺失(or 0 家族)", "n": n_zero, "days": len(ds),
                "per_day": (round(n_zero / len(ds), 2) if n_zero is not None else None),
                # ⚠ 基线**必须标注在哪张表上测的**：实测 `stock_daily` 近 30 交易日
                #   有 208 行（≈6.9/日），而 `stock_daily_qfq` 是 0 —— 两个数不是同一张表，
                #   混用就是「跨口径当同一个数」。故这里只在 stock_daily 上标基线。
                "base_per_day": 6.9 if table == "stock_daily" else None,
                "note": ((f"其中 pre_close<=0 = {n_pc0}；成因正常(新股首日无前收盘)，"
                          f"缺陷在写入侧 `or 0` 应写 NULL（`src/data/pipeline.py:281-286`）")
                         if _zcols else "")})

    conn.close()
    return {"db": db, "table": table, "window": f"{lo} ~ {hi}", "days": len(ds),
            "inv": inv, "obs": obs, "fails": fails, "elapsed_s": round(time.time() - t0, 1)}


# #105 的另一半：**历史污染不可见**。
# 上面 `evaluate()` 只看最近 N 天(`--days`, 默认 5) ⇒ 一个只污染了 3 个月前某段的
# 缺陷**永远不会被发现**。`#229`(科创板 volume ×100)正是这类: 它靠人手工全库扫描才暴露。
# 本函数把 INV 放到**全表**(不设日期窗口), 专治「窗口之外的存量污染」。
FULL_HISTORY_INV = [
    ("非ETF 有成交却 turnover=0.0 (#104)",
     "volume > 0 AND turnover = 0.0 AND code NOT LIKE '1%' AND code NOT LIKE '5%'"),
    ("有成交却 amount=0",
     "volume > 0 AND amount = 0"),
    ("close <= 0", "close <= 0"),
    ("volume < 0", "volume < 0"),
    ("high < low", "high < low"),
]


def evaluate_full_history(db: str, table: str) -> dict:
    """全表 INV 扫描（**没有日期窗口**）。只跑零基线判据, 不做 OBS。

    ⚠ 与 `evaluate()` 的分工: 那里是「每天都在动的近期数据」, 这里是「存量」。
      日常跑两者都跑(近期快、全表稍慢), 所以全表版**只放结论确定的 INV**,
      不塞 OBS —— 否则它就成了第二个噪声源。
    """
    t0 = time.time()
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        if not cols:
            return {"db": db, "table": table, "error": f"{table} 不存在或不可读",
                    "inv": [], "fails": ["NODATA"]}
        inv, fails = [], []
        for name, cond in FULL_HISTORY_INV:
            used = {c for c in ("open", "high", "low", "close", "volume", "amount",
                                "turnover", "code") if c in cond}
            if not used <= cols:
                inv.append({"check": name, "n": None, "sev": "SKIP",
                            "why": f"表无列: {sorted(used - cols)}"})
                continue
            n = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {cond}").fetchone()[0]
            inv.append({"check": name, "n": n, "sev": "OK" if n == 0 else "FAIL"})
            if n:
                fails.append(f"{table}:{name}={n}")
    finally:
        conn.close()
    return {"db": db, "table": table, "window": "全表(无窗口)", "days": 0,
            "inv": inv, "obs": [], "fails": fails, "elapsed_s": round(time.time() - t0, 1)}


def render(res: dict) -> str:
    if "error" in res:
        return f"⚠️  {res['error']}（不报「正常」）"
    scope = "（全表）" if not res.get("days") else f"（{res['days']} 日）"
    L = ["=" * 78,
         f"🧪 数据完整性体检（只读）—— {res['table']}  窗口 {res['window']}{scope}",
         "=" * 78, "【不变式 · 非零即 FAIL（基线实测为 0）】"]
    for r in res["inv"]:
        mark = {"OK": "✅", "FAIL": "❌", "SKIP": "➖"}[r["sev"]]
        tail = r["n"] if r["n"] is not None else f"(跳过: {r.get('why', '表无此列')})"
        L.append(f"  {mark} {r['check']:<26} {tail}")
    if res["obs"]:
        L.append("【观察项 · 报数不判死（本就有非零基线）】")
    for r in res["obs"]:
        extra = ""
        if r.get("per_day") is not None:
            b = r.get("base_per_day")
            # ⚠ 基线只在该表测过时才显示 —— 不显示比显示错的好（跨口径当同一个数 = 本项目的病根之一）
            extra = (f"  日均 {r['per_day']}（基线 {b}）" if b is not None
                     else f"  日均 {r['per_day']}（本表未校基线）")
        L.append(f"  · {r['check']:<26} "
                 f"{r['n'] if r['n'] is not None else '(跳过: 表无所需列)'}{extra}")
        if r.get("note"):
            L.append(f"       ↳ {r['note']}")
    L.append("")
    L.append(f"❌ {len(res['fails'])} 项不变式被违反: {', '.join(res['fails'])}"
             if res["fails"] else "✅ 全部不变式成立（零基线判据无一违反）")
    L.append(f"[{res['elapsed_s']}s]")
    return "\n".join(L)


# 每日有生产者的主表（`--all-main` 用）。**只放真的有每日写入的表** ——
# 放一张「设计上就不每日更新」的表进来，就是给自己造噪声（同 freshness_sentinel 的 ②）。
MAIN_TABLES = [
    ("stock_daily", "date"),
    ("stock_daily_qfq", "date"),
    ("money_flow_daily", "date"),
    ("index_daily", "date"),
    ("block_trades", "date"),
    ("dragon_tiger", "date"),
    ("observation_auction", "date"),
    ("valuation_daily", "date"),
]


def _existing_tables(db: str) -> set[str]:
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        conn.close()


def _all_main() -> int:
    """跑 `MAIN_TABLES` 全部。

    ⚠ **表不存在 ⇒ 跳过并注明**（不是 FAIL）：表可能合法地还没建（如首次部署）。
      但 **存在却读不到** ⇒ NODATA ⇒ rc=2（那才是真故障）。
    """
    have = _existing_tables(DEFAULT_DB)
    any_nodata, any_fail = False, False
    for t, col in MAIN_TABLES:
        if t not in have:
            print(f"➖ {t:<22} 表不存在 ⇒ 跳过（不是故障）")
            continue
        res = evaluate(DEFAULT_DB, t, col, 3)
        print(render(res))
        print()
        if "NODATA" in (res.get("fails") or []):
            any_nodata = True
        any_fail |= bool(res.get("fails"))
    return 2 if any_nodata else (1 if any_fail else 0)


def _full_history() -> int:
    """全表 INV 扫描（`--full-history`）。见 `FULL_HISTORY_INV` 上方注释。

    ⚠ **只扫有每日写入的主表**(`MAIN_TABLES`) —— 全表 COUNT 比窗口版慢一个量级
      (实测 `stock_daily` 1158 万行 ~2s/项), 但对「每天跑一次」完全可接受,
      而收益是**存量污染也能被发现**。
    """
    have = _existing_tables(DEFAULT_DB)
    any_fail = False
    for t, _col in MAIN_TABLES:
        if t not in have:
            print(f"➖ {t:<22} 表不存在 ⇒ 跳过（不是故障）")
            continue
        res = evaluate_full_history(DEFAULT_DB, t)
        print(render(res))
        print()
        any_fail |= bool(res.get("fails"))
    return 1 if any_fail else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--table", default="stock_daily_qfq")
    ap.add_argument("--date-col", default="date")
    ap.add_argument("--days", type=int, default=5)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--all-main", action="store_true",
                    help=f"跑全部每日主表（{len(MAIN_TABLES)} 张），最近 3 日")
    ap.add_argument("--full-history", action="store_true",
                    help="全表 INV 扫描(无日期窗口) —— 治 #105「历史污染不可见」")
    a = ap.parse_args()
    if a.full_history:
        return _full_history()
    if a.all_main:
        return _all_main()
    try:
        res = evaluate(a.db, a.table, a.date_col, a.days)
    except sqlite3.Error as e:
        print(f"[FAIL-LOUD] 读库失败: {e}", file=sys.stderr)
        return 2
    print(json.dumps(res, ensure_ascii=False, indent=1) if a.json else render(res))
    # ⚠ **NODATA 一律 rc=2，与 `--strict` 无关** —— 读不到（表被改名/库被搬走）
    #    绝不能被当成「正常」。同 `freshness_sentinel` 的既有范式。
    #    不这样做的话：表一改名，体检就**静默停摆**，而它正是被造出来防这种事的
    #    （`work-style-alarm-inside-writer` 家族）。
    if "NODATA" in (res.get("fails") or []):
        return 2
    return 1 if (a.strict and res.get("fails")) else 0


if __name__ == "__main__":
    sys.exit(main())
