# -*- coding: utf-8 -*-
"""R0a 一致性证明：`src.research.panel.load_panel` vs `FactorBacktester()._data()`。

## 比什么

真实市场库（默认 ``<EXCLUDED_DATA_ROOT>\database\market_data.db``）里取 2019 / 2022 / 2026
三段，每段随机抽 N 个 ``(date, symbol)`` 格子来**选定 code**；随后对这些 code（外加
10 个日历锚）在每段的**全部行**逐列比较（⛔ 不是只比抽样格子）。比较**两组列**：

- **core**（8 列）：``open, high, low, close, pre_close, volume, amount, close_nom``
- **extra**（17 列）：事件 ``inst_net/block_*``、资金流 ``main_net/super_large/large``、
  基本面 ``roe_avg/roe_weighted``、ths ``ths_book_lf/ths_ebit_lyr``、
  finance_pit ``fpit_sq_rev_yoy/fpit_sue``、估值 ``ps_ttm/pb_bs``、
  as-of ``analyst_score``、``holder_change``。

⚠ brief 里的 ``roe_ttm / roe_dt_ttm / ths_revenue / fpit_roe`` 在本仓不存在；按
「以实际列名为准」映射到同家族的实际列（见 ``EXTRA_COLUMNS`` 注释）。

**要求两组差异数都为 0，且事件/大宗列证据量足够**：脚本逐列打印
``nonnull_pairs``；``inst_net`` 与三个 ``block_*`` 列的**累计非空对必须 ≥100**，
否则打印 ``insufficient_nonnull`` 并以非 0 退出 —— ⛔ 全 NaN==NaN 不得算作「0 diffs」。
参考臂用 ``pit_columns="all"``（否则 fpit_* 在参考帧里整列不存在），并额外带上
若干「日历锚」代码，保证 subset 库覆盖全部市场交易日（事件映射需要）。

## 参考臂（两种，`--reference auto|subset|full`）

`_data()` 会把全表 58 列读进内存（实测稳态 ~5.4 GB、峰值更高）。8 GB 机器上直接跑
``FactorBacktester(real_db)._data()`` 有 OOM 风险。因此默认 **subset**：

- 从真实库按**抽样到的股票代码**复制一份临时 SQLite（日频大表只留这些 code 的全历史）；
- 在临时库上跑 ``FactorBacktester(sub_db, pit_columns=())._data()``。

⭐ 对 8 个核心列，这与真实库上的 `_data()` **逐位等价**：这 8 列只依赖
「该股票自己的全历史行」+「stock_daily 的 close」，不含任何全市场横截面状态；
|日收益|>30% 的 close 守卫也只看该 code 自己的前收。``--reference full`` 则直接对
真实库跑完整 `_data()`（仅在内存充裕时用）。

⚠ 若差异非 0，**不要放宽判据** —— 先修加载器。

## F1 的「全行」验收（`--holder-full-check YYYY-MM`）

holder_change 是 as-of 前向填充，旧窗口化只取窗口附近的行 ⇒ 会漏掉「最后一条合法
change 早于 start-90d」的 code。该选项对指定月份的**全市场全部行**与全历史
`_load_qfq` 算法逐行比较，并打印 `panel_only_nan / ref_only_nan / diffs`。

## 用法

    python -X utf8 scripts/verify_panel_parity.py --max-cells 60
    python -X utf8 scripts/verify_panel_parity.py --max-cells 60 --holder-full-check 2024-01
    python -X utf8 scripts/verify_panel_parity.py --reference full --max-cells 9

退出码：0 = 全部一致；1 = 有差异或参考臂缺格子。
"""
from __future__ import annotations

import argparse
import calendar
import os
import random
import sqlite3
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.agent.factor_backtester import (  # noqa: E402
    PIT_MODE_EVENT, FactorBacktester, _asof_join_analyst, _available_date,
)
from src.research.panel import DEFAULT_DB, load_panel  # noqa: E402

CORE_COLUMNS = ["open", "high", "low", "close", "pre_close", "volume", "amount",
                "close_nom"]

# 第二组：事件 / 资金流 / 基本面 / ths / finance_pit / 估值 / as-of / 股东户数。
# ⚠ brief 给的 `roe_ttm / roe_dt_ttm / ths_revenue / fpit_roe` 在本仓**不存在**，
#   按「以实际列名为准」映射到同名家族的实际列。
EXTRA_COLUMNS = [
    "inst_net", "block_wp", "block_amt", "block_inst_net",
    "main_net", "super_large", "large",
    "roe_avg", "roe_weighted",          # ← roe_ttm / roe_dt_ttm 的实际列
    "ths_book_lf", "ths_ebit_lyr",      # ← ths_revenue 不存在；用 ths 年报族的实际列
    "fpit_sq_rev_yoy", "fpit_sue",      # ← fpit_roe 不存在；用 finance_pit 派生族
    "ps_ttm", "pb_bs",
    "analyst_score", "holder_change",
]

# 参考臂的「日历锚」：保证 subset 库的 distinct date 覆盖全部市场交易日
# （事件家族用交易日历做盘后→次日映射；缺一天会让映射整体错位）。
_REF_ANCHOR_CODES = ("000001", "600000", "600519", "601318", "000002",
                     "000333", "600036", "601166", "000651", "600030")

SEGMENTS = [
    ("2019", date(2019, 1, 1), date(2019, 12, 31)),
    ("2022", date(2022, 1, 1), date(2022, 12, 31)),
    ("2026", date(2026, 1, 1), date(2026, 12, 5)),
]

_UNIV = "substr(code,1,1) NOT IN ('5','1')"

# 参考库需要复制的表 → 连接列（finance_pit 的 code 带 .SZ 后缀，故用 substr）
_REF_TABLES = [
    ("stock_daily_qfq", "code"),
    ("stock_daily", "code"),
    ("valuation_baostock_hist", "symbol"),
    ("dragon_tiger_seat", "code"),
    ("block_trades", "code"),
    ("money_flow_daily", "symbol"),
    ("fundamental_indicators", "code"),
    ("analyst_rating", "code"),
    ("holder_number", "code"),

    ("ths_income_statements", "ticker"),
    ("ths_balance_sheets", "ticker"),
]


def _table_exists(con, name: str) -> bool:
    return con.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def _build_subset_db(real_db: str, codes: dict, out_db: str) -> None:
    """把真实库中 `codes` 的**全历史**行复制进临时库（供 `_data()` 参考臂）。"""
    if os.path.exists(out_db):
        os.unlink(out_db)
    code_list = sorted(codes)
    ph = ", ".join("?" * len(code_list))
    con = sqlite3.connect(real_db)
    try:
        con.execute(f"ATTACH DATABASE '{out_db}' AS sub")
        for name, col in _REF_TABLES:
            if not _table_exists(con, name):
                raise RuntimeError(f"参考库缺表 {name}（真实库本身不完整？）")
            # ⚠ 用 IN（不是 JOIN temp._codes）：实测 JOIN 会让计划器扫全表（11.9M 行 × 60 列），
            #   而 IN 走 idx_qfq_code 等索引（3 codes ≈ 0.3 s）。
            con.execute(
                f"CREATE TABLE sub.{name} AS "
                f"SELECT t.* FROM main.{name} t WHERE t.{col} IN ({ph})", code_list)
        if _table_exists(con, "finance_pit"):
            # ⚠ finance_pit 的 code 带 .SZ/.SH 后缀，且索引是 (table_name, code, as_of)：
            #   `substr(code,1,6) IN (...)` 用不上索引 ⇒ 全表扫 760k 行大 JSON（实测数分钟）。
            #   改成按后缀枚举 + table_name 过滤 ⇒ 实测 0.01 s。只复制 load_pit_panel 会读的
            #   四张载荷表；其余 table_name 与 8 个核心列无关。
            fp_codes = [c + s for c in code_list for s in (".SZ", ".SH")]
            fp_ph = ", ".join("?" * len(fp_codes))
            con.execute("CREATE TABLE sub.finance_pit AS "
                        "SELECT t.* FROM main.finance_pit t WHERE 0")
            con.execute(
                "INSERT INTO sub.finance_pit "
                "SELECT t.* FROM main.finance_pit t "
                "WHERE t.table_name IN ('income','balance','cash_flow','indicator') "
                f"AND t.code IN ({fp_ph})", fp_codes)
        # stocks 很小，整表复制（_load_st_codes / industry / delist 需要全量快照）
        con.execute("CREATE TABLE sub.stocks AS SELECT * FROM main.stocks")
        con.commit()
        con.execute("DETACH DATABASE sub")
    finally:
        con.close()


def _reference_df(real_db: str, cells: list, mode: str):
    codes = {c for _, c in cells} | set(_REF_ANCHOR_CODES)
    # ⚠ pit_columns="all"：第二组要比较 fpit_*，参考帧必须真的 join finance_pit。
    #   （这不是可选项：默认 () 会让 fpit_* 在参考帧里整列不存在。）
    if mode == "full":
        return FactorBacktester(real_db, pit_columns="all")._data()["df"], "full"
    tmpdir = tempfile.mkdtemp(prefix="panel_parity_ref_")
    sub_db = os.path.join(tmpdir, "ref_subset.db")
    _build_subset_db(real_db, codes, sub_db)
    df = FactorBacktester(sub_db, pit_columns="all")._data()["df"]
    return df, f"subset({len(codes)} codes, {sub_db})"


def _sample_cells(con, start: date, end: date, n: int, rng: random.Random):
    s, e = start.isoformat(), end.isoformat()
    dates = [r[0] for r in con.execute(
        "SELECT DISTINCT date FROM stock_daily_qfq WHERE close>0 AND date>=? AND date<=? "
        f"AND {_UNIV} ORDER BY date", (s, e))]
    if not dates:
        return []
    n_dates = max(1, min(len(dates), 5))
    per_date = max(1, -(-n // n_dates))  # ceil
    cells: list[tuple[str, str]] = []
    for d in rng.sample(dates, n_dates):
        codes = [r[0] for r in con.execute(
            "SELECT code FROM stock_daily_qfq WHERE date=? AND close>0 AND " + _UNIV, (d,))]
        if not codes:
            continue
        for c in rng.sample(codes, min(len(codes), per_date)):
            cells.append((d, c))
    # 去重并截到 n
    seen, out = set(), []
    for cell in cells:
        if cell not in seen:
            seen.add(cell)
            out.append(cell)
    return out[:n]


def _compare_rows(panel: pd.DataFrame, ref: pd.DataFrame, cols: list[str],
                  pdate: str = "date", pcode: str = "symbol"):
    """对**全部行**逐列比较（不是抽样格子），返回每列的非空对数与差异数。

    - outer merge：参考有而 panel 没有的行计为 missing_rows（其非空列自然算 diff）；
    - 双 NaN = 相等；双侧非空时按 float64 **字节**比较（含 ±0.0 区分）。
    """
    left = panel[[pdate, pcode] + cols].rename(
        columns={pdate: "_d", pcode: "_c", **{c: "new_" + c for c in cols}})
    right = ref[["date", "code"] + cols].rename(
        columns={"date": "_d", "code": "_c", **{c: "old_" + c for c in cols}})
    m = left.merge(right, on=["_d", "_c"], how="outer", indicator=True)
    stats = {}
    for c in cols:
        a = m["new_" + c].to_numpy(dtype=np.float64, na_value=np.nan)
        b = m["old_" + c].to_numpy(dtype=np.float64, na_value=np.nan)
        an, bn = np.isnan(a), np.isnan(b)
        both = ~an & ~bn
        eq = (an & bn) | (both & (a.view(np.uint64) == b.view(np.uint64)))
        stats[c] = {"rows": len(m), "nonnull_pairs": int(both.sum()),
                    "diffs": int((~eq).sum())}
    return stats, int((m["_merge"] == "right_only").sum()), \
        int((m["_merge"] == "left_only").sum())


def _holder_full_check(db: str, month: str) -> dict:
    """F1 验收：某月**全行** holder_change 对比（全历史 `_load_qfq` 算法为参考）。

    ⚠ 参考臂故意用**全市场交易日历**，不是窗口日历 —— 这是 `_load_qfq` 的真实口径，
    也是旧实现漏掉「最后披露早于 start-90d」前向填充值的那 144 行的来源。
    """
    y, m = (int(x) for x in month.split("-"))
    s = date(y, m, 1)
    e = date(y, m, calendar.monthrange(y, m)[1])
    con = sqlite3.connect(db)
    try:
        hold = pd.read_sql_query(
            "SELECT code, ann_date, end_date, holder_num FROM holder_number", con)
        td = np.array([r[0] for r in con.execute(
            "SELECT DISTINCT date FROM stock_daily_qfq WHERE close>0 AND "
            "substr(code,1,1) NOT IN ('5','1') ORDER BY date")], dtype=object)
    finally:
        con.close()
    if not len(hold):
        print("[holder-full] holder_number 为空")
        return {"rows": 0, "nonnull_pairs": 0, "diffs": 1}
    # ── 逐条复刻 `_load_qfq` 的 holder_number 块（参考臂）──
    hold = hold[hold["ann_date"].astype(str).str.len() == 8]
    hold = hold.dropna(subset=["holder_num"])
    hold = hold.sort_values(["code", "ann_date", "end_date"])
    hold = hold.drop_duplicates(["code", "ann_date"], keep="last")
    hold["holder_change"] = hold.groupby("code", sort=False)["holder_num"].pct_change()
    prev = hold.groupby("code", sort=False)["holder_num"].shift(1)
    hold.loc[(prev < 100) | (hold["holder_num"] < 100), "holder_change"] = np.nan
    hold["holder_change"] = hold["holder_change"].clip(-0.5, 0.5)
    hold = hold.dropna(subset=["holder_change"])
    dt = pd.to_datetime(hold["ann_date"], format="%Y%m%d", errors="coerce").to_numpy()
    hold = hold.copy()
    hold["signal_date"] = _available_date(dt, td, mode=PIT_MODE_EVENT)
    ref_hold = hold[["code", "signal_date", "holder_change"]]

    panel = load_panel(s, e, ["holder_change"], db_path=db)
    base = panel.copy()
    base["date"] = base["date"].dt.strftime("%Y-%m-%d")
    base = base.rename(columns={"symbol": "code"}).drop(columns=["holder_change"])
    exp = _asof_join_analyst(base, ref_hold)["holder_change"].to_numpy(
        dtype=np.float64, na_value=np.nan)
    act = panel["holder_change"].to_numpy(dtype=np.float64, na_value=np.nan)
    an, en = np.isnan(act), np.isnan(exp)
    both = ~an & ~en
    eq = (an & en) | (both & (act.view(np.uint64) == exp.view(np.uint64)))
    diffs = int((~eq).sum())
    print(f"[holder-full {month}] rows={len(panel)} nonnull_pairs={int(both.sum())} "
          f"panel_only_nan={int((an & ~en).sum())} ref_only_nan={int((~an & en).sum())} "
          f"diffs={diffs}")
    return {"rows": len(panel), "nonnull_pairs": int(both.sum()), "diffs": diffs}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--max-cells", type=int, default=60,
                    help="用于**选 code** 的抽样格子数（默认 60 ⇒ 每段 20 个 code）；"
                         "比对本身是对这些 code 的全部行")
    ap.add_argument("--seed", type=int, default=20261206)
    ap.add_argument("--reference", choices=("auto", "subset", "full"), default="auto")
    ap.add_argument("--holder-full-check", metavar="YYYY-MM", default=None,
                    help="额外做该月**全行** holder_change 对比（F1 验收）")
    args = ap.parse_args(argv)

    mode = args.reference
    if mode == "auto":
        avail_gb = None
        try:
            import psutil
            avail_gb = psutil.virtual_memory().available / 2 ** 30
        except Exception:
            pass
        # 完整 _data() 实测稳态 ~5.4 GB、峰值更高；低于 11 GB 可用内存走 subset
        mode = "full" if (avail_gb is not None and avail_gb >= 11.0) else "subset"
        print(f"[ref] auto ⇒ {mode}（available={avail_gb:.2f} GB）" if avail_gb is not None
              else "[ref] auto ⇒ subset（psutil 不可用）")

    rng = random.Random(args.seed)
    per_seg = max(1, args.max_cells // len(SEGMENTS))
    con = sqlite3.connect(args.db)
    try:
        per_segment = []
        all_cells = []
        for name, s, e in SEGMENTS:
            cells = _sample_cells(con, s, e, per_seg, rng)
            per_segment.append((name, s, e, cells))
            all_cells.extend(cells)
    finally:
        con.close()

    t0 = time.time()
    ref, ref_desc = _reference_df(args.db, all_cells, mode)
    print(f"[ref] {ref_desc}；参考帧 {len(ref)} 行，{round(time.time() - t0, 1)} s")

    groups = [("core", CORE_COLUMNS), ("extra", EXTRA_COLUMNS)]
    all_cols = CORE_COLUMNS + [c for c in EXTRA_COLUMNS if c not in CORE_COLUMNS]
    ref_codes = sorted(ref["code"].unique())
    cum = {c: {"rows": 0, "nonnull_pairs": 0, "diffs": 0} for c in all_cols}
    miss_rows = extra_rows_total = 0
    for name, s, e, _cells in per_segment:
        panel = load_panel(s, e, all_cols, db_path=args.db)
        # ⚠ 比对的是**这些 code 的全部行**，不是抽样格子（F3 订正）
        panel = panel[panel["symbol"].isin(ref_codes)].copy()
        panel["_d"] = panel["date"].dt.strftime("%Y-%m-%d")
        rseg = ref[(ref["date"] >= s.isoformat()) & (ref["date"] <= e.isoformat())]

        for gname, cols in groups:
            stats, miss, extra = _compare_rows(panel, rseg, cols, "_d", "symbol")
            miss_rows += miss
            extra_rows_total += extra
            for c in cols:
                for k in ("rows", "nonnull_pairs", "diffs"):
                    cum[c][k] += stats[c][k]
                print(f"[{name} {gname}] {c} rows={stats[c]['rows']} "
                      f"nonnull_pairs={stats[c]['nonnull_pairs']} "
                      f"diffs={stats[c]['diffs']}")
            print(f"[{name} {gname}] summary rows={len(panel)} missing_rows={miss} "
                  f"extra_rows={extra} "
                  f"nonnull_pairs={sum(v['nonnull_pairs'] for v in stats.values())} "
                  f"diffs={sum(v['diffs'] for v in stats.values())}")

    # ⭐ 事件/大宗列的证据闸：非空对 <100 时**不得**把「全 NaN==NaN」读成 0 diffs
    GATED = ("inst_net", "block_wp", "block_amt", "block_inst_net")
    insufficient = [c for c in GATED if cum[c]["nonnull_pairs"] < 100]
    print("[gate] " + " ".join(
        f"{c}:nonnull_pairs={cum[c]['nonnull_pairs']}" for c in GATED))
    for c in insufficient:
        print(f"  insufficient_nonnull {c}: "
              f"nonnull_pairs={cum[c]['nonnull_pairs']} < 100")

    total_diffs = sum(v["diffs"] for v in cum.values())
    total_pairs = sum(v["nonnull_pairs"] for v in cum.values())
    per_group = {g: {"nonnull_pairs": sum(cum[c]["nonnull_pairs"] for c in cols),
                     "diffs": sum(cum[c]["diffs"] for c in cols)}
                 for g, cols in groups}
    print(f"[total] ref_codes={len(ref_codes)} groups={per_group} "
          f"nonnull_pairs={total_pairs} missing_rows={miss_rows} "
          f"extra_rows={extra_rows_total} diffs={total_diffs}")
    rc = 0
    if total_diffs == 0 and not insufficient:
        print("PARITY OK：差异数 = 0（且事件/大宗列非空对均 ≥100）")
    else:
        if insufficient:
            print("PARITY INSUFFICIENT：事件/大宗列非空对不足 ⇒ ⛔ 不得读成 0 diffs")
        if total_diffs:
            print("PARITY FAILED：存在差异（⛔ 不得放宽判据，先修加载器）")
        rc = 1

    if args.holder_full_check:
        hc = _holder_full_check(args.db, args.holder_full_check)
        if hc["diffs"]:
            print(f"PARITY FAILED：holder-full-check {args.holder_full_check} "
                  f"diffs={hc['diffs']}")
            rc = 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
