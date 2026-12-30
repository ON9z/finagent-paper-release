# -*- coding: utf-8 -*-
"""⚠⚠ 诊断：外盘驱动的"前视"—— ⚠ 时区/日期对齐。 

## 症状（照实）
实测年化 **+563%**、IR **+7.28**（`i` ← 铁矿石）⇒ ⭐ **好到不可能** ✓
## 怀疑
⭐ 外盘在**中国夜盘时段**交易 ⇒ ⚠ `akshare` 的外盘日期是**其本地交易日** ⇒
⛔ **可能与【中国同日】但实际发生在【中国收盘之后】** ⇒ **未来信息** ✓
## 检验（⚠ 逐个滞后）
⭐ 试 `lag = 0, 1, 2, 3`（⚠ 即用外盘 t−lag 的收益预测内盘 t）⇒
⭐ **真信号应随 lag 上升而衰减（⚠ 而不是在 lag=0 最强）** ✓
"""
from __future__ import annotations

import collections
import json
import math
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CACHE = ROOT / "logs" / "futures_cup_foreign.json"
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ANN = math.sqrt(250)
TRAIN_END = "2023-12-31"

import sqlite3  # noqa: E402

from futures_cup_foreign_driver import MAP  # noqa: E402


def main() -> int:
    data = json.loads(CACHE.read_text(encoding="utf-8"))
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, close FROM futures_daily "
        "WHERE trade_date>='2016-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    P: dict[str, dict[str, float]] = collections.defaultdict(dict)
    for sym, d, cl in rows:
        if cl:
            P[sym.lower()][d] = cl

    def rets(ser):
        ds = sorted(ser)
        return {ds[i]: ser[ds[i]] / ser[ds[i - 1]] - 1.0
                for i in range(1, len(ds)) if ser[ds[i - 1]]}

    F = {k: rets(data[k]) for k in data}
    PR = {k: rets(P[k]) for k in P}
    print("⚠⚠ 诊断：外盘驱动的【前视】—— ⚠ 逐个滞后")
    print("═" * 100)
    print("  ⚠ 若 `lag=0` 最强而 lag 上升即衰减 ⇒ ⭐ **那是【同日】信息 ⇒ 前视**")
    print("  ⭐ 若信号**只在 lag≥1 仍强** ⇒ 才是可用的 ✓")
    print()
    print("  %-6s %-6s %5s %8s %11s %9s %11s %9s"
          % ("期货", "外盘", "lag", "重叠日", "训练年化", "训练IR", "留出年化", "留出IR"))
    print("  " + "─" * 84)
    keep = {}
    for cns, fk in sorted(MAP.items()):
        if cns not in PR or fk not in F:
            continue
        fd = sorted(F[fk])
        pd_ = sorted(PR[cns])
        for lag in (0, 1, 2, 3):
            # ⭐ 用外盘 t−lag（⚠ 按外盘自己的日序）预测内盘 t
            fidx = {d: i for i, d in enumerate(fd)}
            pairs = []
            for d in pd_:
                i = fidx.get(d)
                if i is None or i - lag < 1:
                    continue
                sig = F[fk][fd[i - lag]]
                pairs.append((d, sig, PR[cns][d]))
            if len(pairs) < 300:
                continue
            tr = [x for x in pairs if x[0] <= TRAIN_END]
            ho = [x for x in pairs if x[0] > TRAIN_END]
            if len(tr) < 200 or len(ho) < 100:
                continue

            def st(seg):
                v = [(1.0 if x > 0 else -1.0) * y - 2 * 0.70 / 10000.0 for _d, x, y in seg]
                mu = sum(v) / len(v)
                sd = math.sqrt(sum((z - mu) ** 2 for z in v) / (len(v) - 1))
                nav = 1.0
                for z in v:
                    nav *= (1 + z)
                ann = (nav ** (250.0 / len(v)) - 1.0) if nav > 0 else -1.0
                return ann, (mu / sd) * ANN if sd > 0 else 0.0
            at, it_ = st(tr)
            ah, ih = st(ho)
            keep[(cns, fk, lag)] = (at, it_, ah, ih, len(pairs))
            print("  %-6s %-6s %5d %8d %10.2f%% %+8.2f %10.2f%% %+8.2f"
                  % (cns, fk, lag, len(pairs), at * 100, it_, ah * 100, ih))
        print()

    print("  ── ⭐⭐⭐ 判读（⚠ 本器的产出）──")
    for lag in (0, 1, 2, 3):
        ks = [k for k in keep if k[2] == lag]
        if not ks:
            continue
        pos_tr = sum(1 for k in ks if keep[k][0] > 0)
        pos_ho = sum(1 for k in ks if keep[k][2] > 0)
        med_ir = sorted(keep[k][3] for k in ks)[len(ks) // 2]
        print("     lag=%d ⇒ 映射 **%d** 个 · 训练为正 **%d** · 留出为正 **%d** · "
              "留出 IR 中位 **%+.2f**" % (lag, len(ks), pos_tr, pos_ho, med_ir))
    print()
    print("  ⚠ 判据：⭐ **若 lag=0 的留出 IR 中位远高于 lag=1/2/3 ⇒ 强前视嫌疑** ✓")
    print("     ⭐ **若各 lag 相近 ⇒ 信号是【真滞后效应】** ✓")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 外盘与内盘**交易日不重合** ⇒ ⚠ lag 是按外盘日序算的（⚠ 近似）")
    print("     ② ⚠ 只用 **sign**（⚠ 未用幅度）")
    print("     ③ ⛔ 本器**只诊断**，⛔ 不下结论 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
