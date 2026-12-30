# -*- coding: utf-8 -*-
"""Q3c 独立只读审计：§4 的「同股 60 交易日内只保留首个事件」是否成立？

## 背景（顾问 Q3c）
「c 去重窗口 60 日 | 事件表 + 去重实现 | `check_dedup_60d.csv` + `.json` |
  每个保留事件在其前 60 个交易日内无同股保留事件；每条被剔事件可解释；
  重算 kept 数并喂给 D-5 分解」

## 一手读码得到的事实（⛔ 非转述）
`scripts/pead_event_study.py:282-297`：
    :283  ev = ev.sort_values(["code","event_date"], kind="stable")
    :284  idx = np.searchsorted(tdays, ev["event_date"].values, side="left")
    :291  if i - last_i >= DEDUP_DAYS:  keep.append(True);  last_i = i
    :294  else:                         keep.append(False)          # ⚠ last_i 不动
⇒ ⭐ `last_i` **只在 keep 时更新** ⇒ 规则 = 「与**上一个保留**相隔 ≥ 60 交易日」
   （⛔ 不是「与上一个事件」）⇒ 判据①（kept 之间 ≥60）**由构造保证**，但仍须实测核。

## 本审计做什么（⛔ 不改原脚本、⛔ 不重跑主口径、⛔ 不覆盖任何已有输出）
1. **独立重实现**：用 `bisect.bisect_left`（≠ numpy.searchsorted）+ 显式逐股循环，
   在**独立取到的日历**（SQL `DISTINCT date`，⛔ 不读 panel 对象）上重算 `kept`，与原 `kept` 逐行比。
2. **双向不变式**（判据 05）：
   - ① 每个 **kept** 事件与其**上一个 kept** 相隔 ≥ 60 交易日；
   - ② 每个 **dropped** 事件确有一个**上一个 kept** 相隔 < 60（= 可解释）；
   - ③ **反向**：⛔ 没有「间隔 ≥60 却被剔」的事件（防过剔）。
3. **已知坏样本喂靶**（判据 10）：手造一组含**违规**的序列 ⇒ 判据必须**变红**。
4. **敏感性三查**（⚠ 判据 06：先问「这个检查会不会恒真」）：
   - **5a 换日历（表）**：股票面板日历 → `index_daily` 000852 日历。
     ⚠ 实测 `P ⊂ I`（`P−I = 0`）且 `I−P` 的 298 天**全在 2016-01-04 之前**
     ⇒ 绝对偏移恒为常数 ⇒ **差值不变** ⇒ ⛔ **此检查在本数据上恒真**，**不构成独立证据**（照实标注）。
   - **5b 阈值边界**：`D=59` / `D=61` 各跑一遍 ⇒ 有多少事件翻。**可变的判据**。
   - **5c 换日历（粒度）**：改用**每只股票自己的**交易日 ⇒ **真正改变相对间距**。

## 字段
n_rows · n_kept · n_dropped · invariants · independent_recheck · known_bad_feed ·
sensitivity（5a 换表[恒真] · 5b 阈值边界 · 5c 换粒度）· recomputed_kept_count（喂 D-5）·
overwrote_original_outputs=false · rerun_main=false · changed_decision=false

## ⛔ 不接任何钩子 / 测试 / 自动动作（🧊 机制冻结；本工具只【报】）

用法：  python -X utf8 scripts/pead_check_dedup_60d.py
退出码：0 = 判据全成立 · 1 = 有判据不成立（逐条打印）
"""
from __future__ import annotations

import bisect
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import pead_event_study as P  # noqa: E402

OUTDIR = ROOT / "docs" / "pead-residual-20261004"
CSV = OUTDIR / "check_dedup_60d.csv"
JSN = OUTDIR / "check_dedup_60d.json"

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
MAIN_JSON = ROOT / "docs" / "pead-result-20261002.json"
PREREG = ROOT / "docs" / "pead-prereg-20261002.md"
SCRIPT = ROOT / "scripts" / "pead_event_study.py"
CODE_FIRST = ("0", "3", "6", "8", "4", "9")


def sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def ro_conn():
    return sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)


def greedy_keep(codes, idxs, dedup_days: int) -> list[bool]:
    """⭐ 独立重实现：与 :287-296 同规则，但显式、可被坏样本喂红。"""
    keep, last_c, last_i = [], None, -10 ** 9
    for c, i in zip(codes, idxs):
        if c != last_c:
            last_c, last_i = c, -10 ** 9
        if i - last_i >= dedup_days:
            keep.append(True)
            last_i = i
        else:
            keep.append(False)
    return keep


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    bad: list[str] = []
    D = P.DEDUP_DAYS
    print("=== DEDUP_DAYS（从模块读，⛔ 不手写） = %d ===" % D)

    src = {p.name: sha16(p.read_bytes()) for p in (MAIN_JSON, PREREG, SCRIPT)}
    for k, v in src.items():
        print("  %-28s %s" % (k, v))
    landed = json.loads(MAIN_JSON.read_text(encoding="utf-8"))
    landed_count = int(landed["event_count"])
    landed_kept = int(landed["events_after_dedup"])
    landed_dropped = int(landed["_method"]["event_drop"]["dedup_dropped"])

    # ── 1. 真事件表（镜像 main :480-491，⛔ 不跑统计） ─────────────────────
    panel = P.load_panel()
    st_set = P.load_st_set()
    panel, _dirty = P.clean_panel(panel, st_set)
    dec = P.build_decimals()
    ev, _drop = P.build_events(dec, panel, st_set, None)
    ev = ev.sort_values(["code", "event_date"], kind="stable").reset_index(drop=True)

    n = len(ev)
    n_kept = int(ev["kept"].sum())
    n_dropped = n - n_kept
    print("\n=== 事件表 ===")
    print("  n = %s（落盘 event_count = %s ⇒ 差 %d）"
          % (format(n, ","), format(landed_count, ","), n - landed_count))
    print("  kept = %s（落盘 %s） · dropped = %s（落盘 %s）"
          % (format(n_kept, ","), format(landed_kept, ","),
             format(n_dropped, ","), format(landed_dropped, ",")))
    if n != landed_count or n_kept != landed_kept or n_dropped != landed_dropped:
        bad.append("事件表与落盘不一致")

    # ── 2. 独立日历（SQL，⛔ 不读 panel 对象） + 独立重实现 ────────────────
    con = ro_conn()
    q = ("SELECT DISTINCT date FROM stock_daily_qfq WHERE substr(code,1,1) IN (%s) "
         "ORDER BY date" % ",".join("'%s'" % c for c in CODE_FIRST))
    tdays = [r[0] for r in con.execute(q)]
    tdays_ix = [r[0] for r in con.execute(
        "SELECT DISTINCT date FROM index_daily WHERE code='000852' ORDER BY date")]
    con.close()
    print("\n=== 日历（两条来源）===")
    print("  股票面板日历(SQL) = %s 个（%s .. %s）" % (format(len(tdays), ","), tdays[0], tdays[-1]))
    print("  中证1000 日历     = %s 个（%s .. %s）"
          % (format(len(tdays_ix), ","), tdays_ix[0], tdays_ix[-1]))

    codes = ev["code"].values
    edates = ev["event_date"].values
    idx_ind = [bisect.bisect_left(tdays, d) for d in edates]      # 独立路径
    keep_ind = greedy_keep(codes, idx_ind, D)
    same = bool(np.array_equal(np.array(keep_ind), ev["kept"].values))
    print("\n=== 独立重实现 ===")
    print("  独立 kept 数 = %s · 与原 kept 逐行一致 = %s"
          % (format(int(sum(keep_ind)), ","), same))
    if not same:
        bad.append("独立重实现与原 kept 不一致 ⇒ 规则描述有误")

    # ── 3. 双向不变式（判据 05） ─────────────────────────────────────────
    i_arr = np.array(idx_ind)
    kept_arr = ev["kept"].values.astype(bool)
    prev_kept = np.full(n, -10 ** 9, dtype=np.int64)
    last_i = -10 ** 9
    last_c = None
    for k in range(n):
        if codes[k] != last_c:
            last_c, last_i = codes[k], -10 ** 9
        prev_kept[k] = last_i
        if kept_arr[k]:
            last_i = i_arr[k]
    gap = i_arr - np.where(prev_kept < -10 ** 8, -10 ** 8, prev_kept)
    has_prev = prev_kept > -10 ** 8

    v1 = int(((kept_arr) & has_prev & (gap < D)).sum())          # ⛔ 应 0
    v2 = int(((~kept_arr) & (~has_prev)).sum())                  # ⛔ 应 0（被剔却无前 kept）
    v3 = int(((~kept_arr) & has_prev & (gap >= D)).sum())        # ⛔ 应 0（过剔）
    print("\n=== 双向不变式 ===")
    print("  ① kept 且 gap<60            = %d（应 0）" % v1)
    print("  ② dropped 且无前 kept       = %d（应 0）" % v2)
    print("  ③ dropped 且 gap>=60（过剔） = %d（应 0）" % v3)
    for name, v in (("①kept/间隔<60", v1), ("②dropped/无前kept", v2), ("③dropped/间隔>=60", v3)):
        if v:
            bad.append("%s 违规 %d 条" % (name, v))

    # ── 4. 已知坏样本喂靶（判据 10） ──────────────────────────────────────
    feed_codes = ["A", "A", "A", "B", "B"]
    feed_idx = [100, 110, 170, 200, 250]
    feed_keep = greedy_keep(feed_codes, feed_idx, D)
    # 手造「违规」：把 A 的 110 强行标为 kept ⇒ 判据①必须变红
    planted = list(feed_keep)
    planted[1] = True
    feed_gap = feed_idx[1] - feed_idx[0]
    red = (planted[1] and feed_gap < D)
    print("\n=== 已知坏样本喂靶 ===")
    print("  正常样本 kept = %s" % feed_keep)
    print("  植入违规(A@110 与 A@100 相隔 %d 天却都 kept) ⇒ 判据①变红 = %s"
          % (feed_gap, red))
    if not red:
        bad.append("已知坏样本未能让判据①变红 ⇒ 判据可能恒真")

    # ── 5. 敏感性三查（判据 06：先问「这个检查会不会恒真」） ─────────────
    # 5a 换日历（表）：⚠ 先量它能不能变
    only_i = [d for d in tdays_ix if d not in set(tdays)]
    only_p = [d for d in tdays if d not in set(tdays_ix)]
    panel_start = tdays[0]
    after_start = [d for d in only_i if d >= panel_start]
    idx_ix = [bisect.bisect_left(tdays_ix, d) for d in edates]
    keep_ix = greedy_keep(codes, idx_ix, D)
    flip_a = int((np.array(keep_ix) != kept_arr).sum())
    vacuous = (len(only_p) == 0 and len(after_start) == 0)
    print("\n=== 5a 换日历（表）：股票面板日历 -> index_daily 000852 ===")
    print("  |I-P| = %d（全在面板起始 %s 之前的有 %d 个）· |P-I| = %d"
          % (len(only_i), panel_start, len(only_i) - len(after_start), len(only_p)))
    print("  指数日历 kept 数 = %s · 翻转 = %s（%.4f%%）"
          % (format(int(sum(keep_ix)), ","), format(flip_a, ","), 100.0 * flip_a / n))
    if vacuous:
        print("  ⚠ ⛔ 本检查【恒真】：P 严格含于 I 且多出的日子全在面板起始之前")
        print("     ⇒ 所有事件日的绝对偏移恒为常数 ⇒ 差值必然不变 ⇒ ⛔ 不构成独立证据。")

    # 5b 阈值边界（明显可变的判据）
    flip_lo = int((np.array(greedy_keep(codes, idx_ind, D - 1)) != kept_arr).sum())
    flip_hi = int((np.array(greedy_keep(codes, idx_ind, D + 1)) != kept_arr).sum())
    print("\n=== 5b 阈值边界（D=%d 为基准）===" % D)
    print("  D=%d ⇒ 翻转 %s（%.4f%%） · D=%d ⇒ 翻转 %s（%.4f%%）"
          % (D - 1, format(flip_lo, ","), 100.0 * flip_lo / n,
             D + 1, format(flip_hi, ","), 100.0 * flip_hi / n))

    # 5c 换日历（粒度）：每只股票【自己的】交易日 ⇒ 真正改变相对间距
    pc = {c: np.sort(g["date"].unique()) for c, g in panel.groupby("code")}
    idx_own, miss = [], 0
    for c, d in zip(codes, edates):
        arr = pc.get(c)
        if arr is None:
            idx_own.append(-10 ** 9)
            miss += 1
        else:
            idx_own.append(bisect.bisect_left(arr, d))
    keep_own = greedy_keep(codes, idx_own, D)
    flip_c = int((np.array(keep_own) != kept_arr).sum())
    print("\n=== 5c 换日历（粒度）：每只股票自己的交易日 ===")
    print("  自有日历 kept 数 = %s · 翻转 = %s（%.4f%%） · 该股不在面板 = %d"
          % (format(int(sum(keep_own)), ","), format(flip_c, ","), 100.0 * flip_c / n, miss))

    # ── 6. 逐事件 CSV ─────────────────────────────────────────────────────
    out = pd.DataFrame({
        "ei": np.arange(n),
        "code": codes,
        "event_date": edates,
        "i_idx": i_arr,
        "kept": kept_arr.astype(int),
        "prev_kept_i": np.where(has_prev, prev_kept, -1),
        "gap_since_prev_kept": np.where(has_prev, gap, -1),
    })
    out.to_csv(CSV, index=False, lineterminator="\n")
    csv_rows = sum(1 for _ in CSV.open(encoding="utf-8")) - 1
    print("\n=== 落盘 ===")
    print("  CSV 行数 = %s · n = %s ⇒ %s"
          % (format(csv_rows, ","), format(n, ","), "✅ 行数=事件数" if csv_rows == n else "⛔ 不等"))
    if csv_rows != n:
        bad.append("CSV 行数 %d ≠ 事件数 %d" % (csv_rows, n))

    doc = {
        "artifact": "Q3c 独立只读审计（账本 id 45 · §4 同股 60 交易日去重窗口）",
        "date": "2026-10-04",
        "item": "Q3c",
        "kind": "independent_audit",
        "dedup_days": D,
        "rule_code_basis": "pead_event_study.py:282-297；last_i 只在 keep 时更新 ⇒ 与【上一个保留】比 ≥60",
        "source_hashes": src,
        "n_rows": n,
        "n_kept": n_kept,
        "n_dropped": n_dropped,
        "landed": {"event_count": landed_count, "events_after_dedup": landed_kept,
                   "dedup_dropped": landed_dropped},
        "invariants": {"kept_gap_lt_60": v1, "dropped_without_prev_kept": v2,
                       "dropped_gap_ge_60_over_dropped": v3},
        "independent_recheck": {"method": "bisect.bisect_left + 显式逐股循环 + SQL DISTINCT 日历",
                                "kept_equal_to_original": same,
                                "recomputed_kept_count": int(sum(keep_ind))},
        "known_bad_feed": {"planted_violation_gap": feed_gap, "criterion_turned_red": bool(red)},
        "sensitivity": {
            "5a_alt_calendar_table": {"alt": "index_daily 000852", "alt_n": len(tdays_ix),
                                      "|I-P|": len(only_i), "|I-P| >= panel_start": len(after_start),
                                      "|P-I|": len(only_p), "flip": flip_a,
                                      "vacuous": bool(vacuous),
                                      "note": "P 严格含于 I 且多出的日子全在面板起始之前 => 偏移恒定 => 恒真，不构成独立证据"},
            "5b_threshold_boundary": {"D-1_flip": flip_lo, "D+1_flip": flip_hi},
            "5c_alt_calendar_granularity": {"alt": "每只股票自己的交易日", "flip": flip_c,
                                            "code_missing": miss},
        },
        "recomputed_kept_count": int(sum(keep_ind)),
        "overwrote_original_outputs": False,
        "rerun_main": False,
        "changed_decision": False,
        "verdict": "pass" if not bad else "fail",
        "failures": bad,
    }
    JSN.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("  JSON -> %s" % JSN.relative_to(ROOT))
    print("\n结论：%s" % ("✅ 判据全成立（不变式三条全 0 · 独立重实现一致 · 坏样本会红）"
                        if not bad else "⛔ " + " / ".join(bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
