# -*- coding: utf-8 -*-
"""⚠⚠ 体检：`open` 数据可不可信 —— ⚠ 它可能推翻整个 `intraday_rev` 结果。

## 为什么（⚠ 由上一轮推出）
⭐ `intraday_rev` 处处"方向一致但 p 过不去"（⚠ 12 检验 0 过，p 在 0.056~0.17）✓
⚠ 而这**也可能是数据瑕疵的形状** ⇒ ⭐ **必须先排除** ✓

## 四查（⚠ 逐条，⛔ 不猜）
| # | 查什么 | 若失败意味着 |
|---|---|---|
| **1** | ⭐ `open` 是否落在 `[low, high]` 内 | ⚠ **`open` 不可信 ⇒ 拆分全是噪声** |
| **2** | ⭐ `open == close` 的比例 | ⚠ 若高 ⇒ **日内段恒为 0 ⇒ 拆分无意义** |
| **3** | ⭐ `open == 前收` 的比例 | ⚠ 若高 ⇒ **隔夜段恒为 0** |
| **4** | ⭐ 换月日附近的 `open` 跳空 | ⚠ 主连拼接跳空**正好落在隔夜段** ⇒ 污染 |
"""
from __future__ import annotations

import collections
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"


def main() -> int:
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2021-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl is not None and sym.lower() not in deny:
            S.setdefault(sym, []).append((d, op, hi, lo, cl))
    print("⭐ 体检：`open` 数据可不可信（⚠ 它可能推翻 intraday_rev）")
    print("═" * 88)
    n_tot = sum(len(v) for v in S.values())
    print("  品种 **%d** · 总行数 **%d**" % (len(S), n_tot))

    # ── 查 1：open ∈ [low, high] ──
    bad_range, miss_open = 0, 0
    worst = collections.Counter()
    for sym, s in S.items():
        for d, op, hi, lo, cl in s:
            if op is None:
                miss_open += 1
                continue
            if hi is None or lo is None:
                continue
            if not (lo <= op <= hi):
                bad_range += 1
                worst[sym] += 1
    print()
    print("  ── 查 1：`open ∈ [low, high]` ──")
    print("     ⛔ **越界 %d 行**（占 %.3f%%）· ⚠ 缺 open **%d** 行"
          % (bad_range, 100.0 * bad_range / max(n_tot, 1), miss_open))
    if worst:
        print("     ⚠ 最脏品种：%s" % " · ".join("%s(%d)" % (k, v)
                                                 for k, v in worst.most_common(6)))
    print("     ⇒ %s" % ("✅ **`open` 落在区间内 ⇒ 可信**" if bad_range == 0
                        else "⛔ **有越界 ⇒ `open` 不可信，拆分需重做**"))

    # ── 查 2/3：open == close / open == 前收 ──
    eq_close, eq_prev, n_cmp = 0, 0, 0
    intra_zero, over_zero = 0, 0
    for sym, s in S.items():
        for i in range(1, len(s)):
            d, op, _h, _l, cl = s[i]
            pc = s[i - 1][4]
            if op is None or not cl or not pc:
                continue
            n_cmp += 1
            if abs(op - cl) < 1e-9:
                eq_close += 1
                intra_zero += 1
            if abs(op - pc) < 1e-9:
                eq_prev += 1
                over_zero += 1
    print()
    print("  ── 查 2/3：恒零段的比例（⚠ 可比行 %d）──" % n_cmp)
    print("     `open == close`（⇒ **日内段=0**）：**%d** 行（%.2f%%）"
          % (eq_close, 100.0 * eq_close / max(n_cmp, 1)))
    print("     `open == 前收`（⇒ **隔夜段=0**）：**%d** 行（%.2f%%）"
          % (eq_prev, 100.0 * eq_prev / max(n_cmp, 1)))
    print("     ⇒ %s" % ("✅ 两段都非常数 ⇒ 拆分有意义" if (eq_close / max(n_cmp, 1) < 0.05
                                                          and eq_prev / max(n_cmp, 1) < 0.05)
                        else "⛔ **某段近似恒零 ⇒ 拆分无意义**"))

    # ── 查 4：两段的**波动量级**对比 ──
    iv, ov = [], []
    for sym, s in S.items():
        for i in range(1, len(s)):
            d, op, _h, _l, cl = s[i]
            pc = s[i - 1][4]
            if op is None or not cl or not pc:
                continue
            a = cl / op - 1.0
            b = op / pc - 1.0
            if abs(a) < 0.12:
                iv.append(a)
            if abs(b) < 0.12:
                ov.append(b)
    def st(x):
        m = sum(x) / len(x)
        sd = math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1))
        return m, sd
    mi, si = st(iv)
    mo, so = st(ov)
    print()
    print("  ── 查 4：两段的量级（⚠ 关键：日内段应远大于隔夜段）──")
    print("     日内（open→close）：均值 %+.4f%% · **标准差 %.4f%%**（%d 行）"
          % (mi * 100, si * 100, len(iv)))
    print("     隔夜（昨收→今开）：均值 %+.4f%% · **标准差 %.4f%%**（%d 行）"
          % (mo * 100, so * 100, len(ov)))
    print("     ⭐ 比值（日内σ ÷ 隔夜σ）= **%.2f**" % (si / so if so else 0))
    print("     ⚠ 参考：**正常商品日内σ 应显著大于隔夜σ**（⚠ 若接近 1 ⇒ `open` 可疑）")

    # ── 查 5：两段的相关（⚠ 应接近 0，⚠ 若高则 open 有偏）──
    pairs = [(cl / op - 1.0, op / pc - 1.0)
             for sym, s in S.items() for i in range(1, len(s))
             for d, op, _h, _l, cl in [s[i]] for pc in [s[i - 1][4]]
             if op and cl and pc and abs(cl / op - 1.0) < 0.12
             and abs(op / pc - 1.0) < 0.12]
    if len(pairs) > 100:
        mx = sum(p[0] for p in pairs) / len(pairs)
        my = sum(p[1] for p in pairs) / len(pairs)
        sx = math.sqrt(sum((p[0] - mx) ** 2 for p in pairs) / (len(pairs) - 1))
        sy = math.sqrt(sum((p[1] - my) ** 2 for p in pairs) / (len(pairs) - 1))
        rho = (sum((p[0] - mx) * (p[1] - my) for p in pairs) / (len(pairs) - 1)
               / (sx * sy)) if sx * sy > 0 else 0.0
        print()
        print("  ── 查 5：两段的相关 ρ ──")
        print("     ρ(日内, 隔夜) = **%+.4f**（%d 对）" % (rho, len(pairs)))
        print("     ⚠ 参考：**应接近 0**（⚠ 两段独立）⇒ %s"
              % ("✅ 接近 0" if abs(rho) < 0.15 else "⛔ **偏高 ⇒ `open` 可能有偏**"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 本器**只查主连**（`futures_daily`）⇒ ⚠ 不查逐合约")
    print("     ② ⚠ 未查**换月日前后**的具体行为（⚠ 边界 ③ 的下一步）")
    print("     ③ ⛔ 本器**只诊断**，⛔ 不下「有效/无效」结论 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
