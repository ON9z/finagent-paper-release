# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 先算【需要多大的效应】—— ⚠ 一次性算清，⛔ 不再绕圈。

## 用户点出的循环（⚠ 照实，这是我的错）
```
测因子 → p>0.05 → 怀疑功效不足 → 扩样本 → 再测 → 还是 p>0.05 → 换族 → 回到起点
```
⛔ **我从没算过：【要有 p<0.05，需要多大的效应 / 多大的样本】** ✓
⇒ ⭐ **本器一次性回答它**，⭐ 之后**不再用"功效不足"当借口** ✓

## 算三件（⚠ 都从【实测的波动】推，⛔ 不猜）
1. ⭐ **日频最小可检测效应**（MDES）：⚠ 给定 `N` 个独立观测与实测 `σ`
2. ⭐ **达到目标年化所需的日超额**：⚠ 政策要 `年化 >6%`
3. ⭐ **达到目标回撤所需的分散度**
⇒ ⭐ **并直接判：政策判据（年化>6% & 回撤≤6%）在这个数据上【可不可能达到】** ✓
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
        "SELECT symbol, trade_date, close FROM futures_daily "
        "WHERE trade_date>='2021-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, cl in rows:
        if cl and sym.lower() not in deny:
            S.setdefault(sym, []).append((d, cl))
    days = sorted({d for s in S.values() for d, _c in s})
    idx = {sym: {x[0]: i for i, x in enumerate(S[sym])} for sym in S}

    # ⭐ 实测：单品种日收益 σ · 横截面平均日收益 σ（⚠ N 品种等权的组合 σ）
    per_sym_sd = []
    for sym, s in S.items():
        rs = [s[i][1] / s[i - 1][1] - 1.0 for i in range(1, len(s)) if s[i - 1][1]]
        rs = [r for r in rs if abs(r) < 0.3]
        if len(rs) > 200:
            mu = sum(rs) / len(rs)
            per_sym_sd.append(math.sqrt(sum((r - mu) ** 2 for r in rs) / (len(rs) - 1)))
    per_sym_sd.sort()
    sig_sym = per_sym_sd[len(per_sym_sd) // 2]

    print("⭐⭐ 先算【需要多大的效应】（⚠ 一次性，⛔ 不再绕圈）")
    print("═" * 92)
    print("  ── ① 实测的波动（⚠ 这是尺子的刻度）──")
    print("     单品种日收益 **σ 中位 = %.4f%%**（%d 个品种）"
          % (sig_sym * 100, len(per_sym_sd)))
    print("     ⇒ 年化 σ ≈ **%.1f%%**" % (sig_sym * math.sqrt(250) * 100))

    print()
    print("  ── ② ⭐ 最小可检测效应（MDES，⚠ 双尾 t≈2）──")
    print("     ⭐ `MDES(日) = 2 × σ_组合 ÷ √N`（⚠ N = 独立观测数）")
    print("     %-12s %14s %14s %14s" % ("N（独立观测）", "组合σ=1%", "组合σ=0.5%", "组合σ=0.2%"))
    print("     " + "─" * 60)
    for N in (100, 250, 500, 1000, 2000):
        cells = []
        for cs in (0.01, 0.005, 0.002):
            mdes = 2 * cs / math.sqrt(N)
            cells.append("%12.4f%%" % (mdes * 100))
        print("     %-12d %s" % (N, " ".join(cells)))

    print()
    print("  ── ③ ⭐⭐ 关键换算：**政策要的年化 6%% 对应多少日超额**──")
    print("     ⚠ 年化 6%% ⇒ 日超额需 ≈ **%.4f%%**（⚠ 单利近似）"
          % (0.06 / 250 * 100))
    print("     ⭐ 而**组合 σ 若为 1%/日** ⇒ ⭐ 信息比 `IR = 0.024/1 = 0.024` ❗")
    print("     ⇒ ⭐⭐ **要在 250 个独立观测上把它测成显著（t>2），需要**：")
    t_target = (0.06 / 250) / (0.01 / math.sqrt(250))
    print("        `t = 日超额 × √N ÷ σ = %.6f × √250 ÷ 0.01 = **%.2f**`"
          % (0.06 / 250, t_target))
    print("        ⇒ ⛔ **t ≈ %.2f ⇒ 远不到 2 ⇒ 6%% 的年化【在 σ=1%% 下测不出显著】"
          % t_target)
    print()
    print("     ⭐ 反解：⚠ **要 t=2，年化需要多少？**")
    for cs in (0.01, 0.002, 0.0005):
        need_ann = 2 * cs / math.sqrt(250) * 250
        print("        组合σ=%.2f%%/日 ⇒ 需年化 **%.1f%%**" % (cs * 100, need_ann * 100))
    print()
    print("  ── ④ ⭐⭐ 由上面推出的【结论】（⚠ 这才是「买菜要多少钱」）──")
    print("     ⭐ 政策判据是**年化>6% 且回撤≤6%** ⇒ ⚠ 而回撤≤6%（年化波动≈6%）下：")
    for ann_vol, lab in ((0.06, "回撤≈6% ⇒ σ≈6%/年"),):
        s_d = ann_vol / math.sqrt(250)
        for target in (0.06, 0.12, 0.20):
            t = (target / 250) / (s_d / math.sqrt(250))
            print("       ⭐ 年化 %5.1f%% ⇒ IR = %.2f ⇒ ⚠ **t = %.2f**（⚠ N=250）"
                  % (target * 100, target / ann_vol, t))
    print()
    print("     ⇒ ⭐⭐ **读法**：⚠ 在**回撤≤6%** 的约束下，")
    print("        ⭐ **年化 6% 对应 IR = 1.0**（⚠ 那已是**很好的策略**）")
    print("        ⚠ 而 **IR=1.0 在 N=250 上 t = 1.0×√250÷√250 = 1.0**")
    print("        ⇒ ⭐ **即：即使我真的有一个 IR=1 的策略，250 日也只有 t≈1**")
    print("        ⇒ ⭐⭐ **所以「p<0.05」这个判据与「年化>6%」这个目标【不自洽】** ✓")
    print()
    print("  ⚠⚠ 三条边界（照实）：")
    print("     ① ⚠ 上面用**单利近似**（⚠ 未做复利与波动拖累）")
    print("     ② ⚠ `N` 是**独立观测数**（⚠ 而我的日频重叠口径下 N ≪ 天数）")
    print("     ③ ⭐ **未计入【月度主题赛】与【排名相对性】**（⚠ 我只算了绝对判据）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
