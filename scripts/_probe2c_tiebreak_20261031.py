# -*- coding: utf-8 -*-
"""2c §4 的【第一层】证伪：top10% 里 f=0 的比重（只读，不写任何文件）。

为什么另写这一支：完整回测要建 5.4GB 面板（R1 训练在跑，可用内存 1.7–4.2GB）⇒ 跑不了。
本脚本**只复刻单日那一段**：宇宙来自同一条 SQL（`stock_daily_qfq WHERE close>0`，剔 5/1 前缀），
因子按 `factor_library` 的原装 compute 口径算，排序**按 code 升序**（复刻面板的 `ORDER BY code,date`），
再用**同一个** `rank(pct=True, method="first")`。

⚠ 口径边界（照实记）：
  · 宇宙 = 「该日 stock_daily_qfq 有行且 close>0、非 5/1 前缀」。真引擎另做 `_drop_rows_after_delist`
    （其注释实测「一行都不剔除」）与列裁剪，不改行集 ⇒ 此处行集应与真引擎一致。
  · 前向收益/成本/中性化**全部不参与** —— 本脚本只回答「选中了谁」，不回答「选中后赚不赚」。
  · `signal_date` 用 `_available_date(mode=PIT_MODE_EVENT)` 的原装函数，⛔ 不自己重写映射。

退出码：0=全部断言成立 · 3=入口缺失 · 4=断言失败
"""
from __future__ import annotations

import sqlite3
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from src.agent.factor_backtester import _available_date, PIT_MODE_EVENT  # noqa: E402

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
DATES = ["2024-01-02", "2024-04-23", "2024-05-30", "2024-10-23", "2024-12-12"]
SEL = 0.10
DAYS = 5  # factor_library:1481 default


def main() -> int:
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=5000")
    dates = [r[0] for r in c.execute(
        "SELECT DISTINCT date FROM stock_daily_qfq WHERE close>0 ORDER BY date")]
    dpos = {d: i for i, d in enumerate(dates)}
    tdates = np.array(dates)

    # 事件表：调高（一次拉全量，只有 9,891 行）
    ev = pd.read_sql_query(
        "SELECT code, report_date FROM analyst_rating WHERE rating_change='调高'", c)
    ev["signal_date"] = _available_date(pd.to_datetime(ev["report_date"]).values,
                                        tdates, mode=PIT_MODE_EVENT)

    # 评级水平表（前向填充用）；报告日 ≤ 最晚样本日即可
    ar = pd.read_sql_query(
        "SELECT code, report_date, rating_score FROM analyst_rating "
        "WHERE report_date <= ? AND rating_score IS NOT NULL", c, params=(DATES[-1],))
    ar["signal_date"] = _available_date(pd.to_datetime(ar["report_date"]).values,
                                        tdates, mode=PIT_MODE_EVENT)
    ar = (ar.groupby(["code", "report_date", "signal_date"], as_index=False)
            .agg(analyst_score=("rating_score", "mean"))
            .sort_values(["code", "signal_date"]))

    print(f"[entry] trading dates={len(dates)} ({dates[0]}..{dates[-1]}) "
          f"events={len(ev)} analyst_rows={len(ar)}")

    checks = []
    for d in DATES:
        i = dpos[d]
        win = set(dates[max(0, i - DAYS + 1): i + 1])           # rolling(5) 的窗口
        uni = pd.read_sql_query(
            "SELECT code FROM stock_daily_qfq WHERE date=? AND close>0", c, params=(d,))["code"]
        uni = np.sort(uni[~uni.str.startswith(("5", "1"))].unique())   # ⭐ 代码升序 = 面板行序

        # --- rating_upgrade: 近 5 个交易日调高次数（无事件=0，与 :821 fillna(0) 同） ---
        cnt = (ev[ev["signal_date"].isin(win)].groupby("code").size()
                 .reindex(uni).fillna(0).to_numpy(dtype=float))
        sel = _top(uni, cnt, "high")

        # --- analyst_rating: 最新一份研报的评级均值，前向填充（无覆盖=NaN） ---
        sub = ar[(ar["signal_date"] <= d) & ar["code"].isin(set(uni))]
        sub = sub.sort_values("signal_date").drop_duplicates("code", keep="last")
        score = sub.set_index("code")["analyst_score"].reindex(uni).to_numpy(dtype=float)
        ok = ~np.isnan(score)
        # ⚠ 真引擎是「先剔 NaN 再 rank」(:1653) ⇒ 这里同样只在覆盖子集内 rank，
        #    再把结果**散射回全宇宙长度**，否则下面的下标会错位（一维掩码长度 ≠ 全宇宙）。
        sel_a = np.zeros(len(uni), dtype=bool)
        sel_a[ok] = _top(uni[ok], score[ok], "low")

        print(f"\n[d={d}] n_uni={len(uni)}  n_sel={int(sel.sum())}")
        print(f"  rating_upgrade : f>0 共 {int((cnt > 0).sum())} 只 · 选中里 f=0 = "
              f"{int((cnt[sel] == 0).sum())}/{int(sel.sum())} "
              f"= {(cnt[sel] == 0).mean():.1%}")
        print(f"    选中代码前三位: {_prefix(uni, sel)}")
        print(f"  analyst_rating : 覆盖 {int(ok.sum())} 只 · 最小值={np.nanmin(score):.3f} "
              f"并列 {int((score[ok] == np.nanmin(score)).sum())} 只")
        print(f"    选中里取到最小值的 = {int((score[sel_a] == np.nanmin(score)).sum())}"
              f"/{int(sel_a.sum())}  · 代码前三位: {_prefix(uni, sel_a)}")

        checks.append((f"{d} rating_upgrade 选中里 f=0 占比 >= 50%",
                       (cnt[sel] == 0).mean() >= 0.50,
                       f"{(cnt[sel] == 0).mean():.1%}"))

    print("\n== 断言（第一层：稀释） ==")
    bad = 0
    for name, good, val in checks:
        print(f"  [{'PASS' if good else 'FAIL'}] {name}  (实测 {val})")
        bad += 0 if good else 1
    if bad:
        print(f"[verdict] rc=4 断言失败 {bad} 项 ⇒ §4.3 的「稀释」**不成立**")
        return 4
    print("[verdict] rc=0 全部成立 ⇒ top10% 绝大多数是 f=0 的并列股（名次由代码序定）")
    return 0


def _top(codes: np.ndarray, f: np.ndarray, direction: str) -> np.ndarray:
    """复刻 :1660-1664：同一个 Series、同一个 method、同一个掩码。"""
    rk = pd.Series(f, index=codes).rank(pct=True, method="first").to_numpy()
    return (rk >= 1.0 - SEL) if direction == "high" else (rk <= SEL)


def _prefix(codes: np.ndarray, mask: np.ndarray) -> str:
    p = pd.Series(codes[mask]).astype(str).str[:3].value_counts()
    return " · ".join(f"{k}:{v}" for k, v in p.items())


def _missing():
    import os
    return [] if os.path.exists(DB) else [DB]


if __name__ == "__main__":
    miss = _missing()
    if miss:
        print(f"[entry] MISSING {miss} ⇒ 判不了（⛔ 这不是通过）")
        sys.exit(3)
    sys.exit(main())
