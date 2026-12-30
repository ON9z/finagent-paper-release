# -*- coding: utf-8 -*-
"""只读标定: 观察层「宇宙完整性」闸门的阈值从哪来 (`_UNIVERSE_MIN_RATIO`)。

配套 `src/analysis/short_term_sentiment.py::_require_universe_complete` 与
`tests/test_observation_universe_guard.py`。**只读**(`mode=ro`), 不写库。

判据形状: `ratio(d) = n(d) / median(n(d-20..d-1))`,  n(d) = `stock_daily` 当日
`close>0` 行数。选它是因为**宇宙型表的行数天然稳定**(每天全市场就那么几千只),
而涨停家数那种事件型指标日间能从 20 波动到 780, 比值判据毫无区分力。

产出三张表:
  1. ratio 分布 → 正常日的波动区间
  2. 候选阈值的假阳性数 → 阈值从哪切
  3. 已知未覆盖项(THS 部分落库)

用法: python -X utf8 scripts/_calib_universe_ratio.py
"""
from __future__ import annotations

import sqlite3
import statistics as st
import sys
from pathlib import Path

# 让 `from src...` 可导入: `sys.path[0]` 是**本脚本所在目录**(scripts/), 不是仓库根。
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
WINDOW = 20          # 与 _UNIVERSE_LOOKBACK 对齐
CANDIDATES = (0.99, 0.98, 0.97, 0.96, 0.95, 0.93, 0.90, 0.85)


def _ro():
    return sqlite3.connect(f"file:{DB.replace(chr(92), '/')}?mode=ro", uri=True)


def main(threshold_override: float | None = None) -> int:
    c = _ro()
    rows = c.execute("SELECT date, COUNT(*) FROM stock_daily WHERE close>0 "
                     "GROUP BY date ORDER BY date").fetchall()
    ths = c.execute("SELECT COUNT(*), MIN(n), MAX(n) FROM ("
                    "SELECT trade_date, COUNT(*) n FROM limitup_pool_ths GROUP BY trade_date)").fetchone()
    maxd = c.execute("SELECT MAX(date) FROM stock_daily WHERE close>0").fetchone()[0]
    c.close()
    if not rows:
        print("stock_daily 无数据 —— 无法标定")
        return 1

    ratios = []
    for i in range(WINDOW, len(rows)):
        med = st.median([x[1] for x in rows[i - WINDOW:i]])
        if med > 0:
            ratios.append((rows[i][1] / med, rows[i][0]))

    # ── 1. 分布 ────────────────────────────────────────────────────────────
    vals = sorted(r for r, _ in ratios)
    q = lambda p: vals[int(p * (len(vals) - 1))]
    print(f"样本: {rows[0][0]} .. {maxd}  共 {len(rows)} 个交易日, 可算 ratio 的 {len(ratios)} 天")
    print(f"窗口: {WINDOW}   口径: n(d) / median(n(d-{WINDOW}..d-1)), n = close>0 行数\n")
    print("=== 1. ratio 分布 ===")
    print(f"  min={vals[0]:.4f}  p01={q(.01):.4f}  p05={q(.05):.4f}  "
          f"p50={q(.50):.4f}  p95={q(.95):.4f}  p99={q(.99):.4f}  max={vals[-1]:.4f}")
    thr = [t for t in (0.99, 0.95, 0.90) if t <= 1]
    for t in thr:
        print(f"  低于 {t:.2f} 的天数: {sum(1 for v in vals if v < t)}")
    print("\n  最差的 8 天(最像「半采」的真实日子 —— 但它们都是**采全**的):")
    for r, d in sorted(ratios)[:8]:
        print(f"    {d}  ratio={r:.4f}")

    # ── 2. 阈值扫描 ────────────────────────────────────────────────────────
    print("\n=== 2. 候选阈值 → 假阳性(= 误杀真实采全日) ===")
    print(f"  {'阈值':>6} {'误杀':>5} {'占比':>7}   最早被误杀的日子")
    for T in CANDIDATES:
        bad = sorted((d, r) for r, d in ratios if r < T)
        ex = ", ".join(f"{d}({r:.3f})" for d, r in bad[:4])
        print(f"  {T:>6.2f} {len(bad):>5} {len(bad)/len(ratios)*100:>6.2f}%   {ex}")
    print(f"\n  ⇒ 0.96 及以下在 {len(ratios)} 天内**零假阳性**; 0.97 起开始误杀 2018-02 崩盘簇。")

    # ── 2b. 断言: **代码里那个常量**仍被本分布支持 ─────────────────────────
    # 只打印不断言 ⇒ 有人把 `_UNIVERSE_MIN_RATIO` 悄悄从 0.95 降到 0.50 时, 本脚本
    # 会**照样打印同一张表**、看不出任何异常。这一段把「已批准/已标定」变成**可验证**:
    # 直接引用模块常量(单一事实源), 用实测分布证明它零假阳性。
    from src.analysis.short_term_sentiment import _UNIVERSE_MIN_RATIO as _CODE_T
    # ⚠ 覆盖只用于**自证**(证明下面那条断言真的会 FAIL)。
    #   为什么做成参数而不是 `sed` 改仓库文件: 2026-09-20 我正是用 `sed` 自证,
    #   命令超时被杀, 文件**留在被篡改的状态**(0.95→0.50)整整一段时间,
    #   靠 `git hash-object` 才确认还原干净。**自证绝不该动生产文件。**
    T_CODE = threshold_override if threshold_override is not None else _CODE_T
    if threshold_override is not None:
        print(f"\n⚠ 自证模式: 假装代码常量 = {T_CODE}(实际 {_CODE_T})")
    fp_code = sum(1 for v in vals if v < T_CODE)
    # 「最紧」= 候选里**最高**的零假阳性阈值(阈值越高越紧), 不是最低的。
    TIGHTEST_ZERO_FP = max((t for t in CANDIDATES if not any(v < t for v in vals)),
                           default=None)
    # ⚠ 单向断言不够: **放松**阈值永远不会制造假阳性 ⇒ 只看 `fp == 0` 对
    #   「有人把 0.95 改成 0.50」完全失明(0.50 同样 fp=0, 但闸门已形同虚设)。
    #   危险的方向恰恰是**放松**。故必须**双向**夹: 上界 = 实测最紧零假阳性(0.96);
    #   下界 = 0.50, 它不是拍出来的 —— 「落一半」的指纹就是 ≈0.50, 阈值必须**严格高于**
    #   它, 否则「半采」会被当成正常放过去(本文件上半段量到的正是这件事)。
    LO_BOUND = 0.50
    print(f"\n=== 2b. 校验代码里的常量 `_UNIVERSE_MIN_RATIO = {T_CODE}` ===")
    print(f"  该阈值下的假阳性 = {fp_code} 天(注: **放松**阈值只会让这个数变小, 故它只挡单向)")
    print(f"  本分布仍支持的**最紧**阈值 = {TIGHTEST_ZERO_FP}(越高越紧)"
          + (f"  ⇒ 代码取 {T_CODE}, 比它松 {TIGHTEST_ZERO_FP - T_CODE:.4f}"
             if TIGHTEST_ZERO_FP is not None else ""))
    ok = (fp_code == 0) and (LO_BOUND < T_CODE <= TIGHTEST_ZERO_FP)
    print(f"  合法区间 = ({LO_BOUND}, {TIGHTEST_ZERO_FP}]"
          f"   —— 下界来自「落一半的指纹是 0.50」, 上界来自「10 年零假阳性」")
    if not ok:
        print(f"  ✗ **不在合法区间** ⇒ 常量已被改动且未重新标定。拒绝打印『已标定』。退出码 2")
        return 2
    print(f"  ✓ 在区间内; 比 10 年最差({vals[0]:.4f})**还低 {vals[0] - T_CODE:.4f}**"
          f"(即留 {(vals[0] - T_CODE) * 100:.2f}pp 余量), 仍抓住任何 ≥5% 的采集缺口。")

    # ── 3. 未覆盖项(2026-09-20 更正) ────────────────────────────────────────
    print("\n=== 3. THS 部分落库: 本闸门不适用, 但真正的洞在别处 ===")
    n_days, mn, mx = ths
    print(f"  THS 逐日行数: {n_days} 天, min={mn}, max={mx}  ⇒ 日间波动 {mx/max(mn,1):.0f}x")
    print("  ⇒ 涨停家数是**事件型**指标, 比值判据无区分力 ⇒ 本闸门对它不适用。")
    print("  ⚠ **更正(同日实测)**: 我先前写「THS 落一半没有守卫」**不够准** ——")
    print("     `limitup_pool_ths.py::_write` 是**一次 executemany + 一次 commit** ⇒ 单日原子,")
    print("     「写一半时崩掉」只留 **0 行**, 已被 `_require_asof_day` 的存在性检查挡住。")
    print("     真正的残余洞在**取数侧**: `_fetch_day` 翻完页后**从不校验** `len(out) >= total`")
    print("     (而 `total` 在 :223 已解析出来) ⇒ 分页中途某页返回 200+空 item 会静默截断,")
    print("     半天数据被原子写进去、看起来完全正常。修法约 3 行(循环后断言完整性)。")
    print("     ⚠ 该文件属 `limitup-gap-fill` 域, 本轮**未改**, 已上报 team-lead 路由。")
    return 0


if __name__ == "__main__":
    import argparse
    _ap = argparse.ArgumentParser(
        description="只读标定观察层宇宙完整性闸门的阈值(不写库/不改任何文件)")
    _ap.add_argument("--threshold", type=float, default=None,
                     help="**仅供自证**: 假装代码里的常量是这个值, 用于证明 2b 的断言会 FAIL。"
                          "默认取模块常量(单一事实源)。")
    sys.exit(main(_ap.parse_args().threshold))
