# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 无复权链式序列：⭐ 量出"主连复权"污染的【上界】。

## 为什么（⚠ 由一个干净的推理）
⭐ 主连是**前向复权** ⇒ ⚠ **它【修历史】，⛔ 不修当天** ⇒
⛔ **所以【换月当天】的 `close/open` 可能含【合约价差】** ✓
⇒ ⭐⭐ **而我可以造一条【无复权链】**（⚠ 逐合约按到期顺序拼接）⇒
⭐ **那条链【保留】真实的换月跳空** ⇒ ⭐ **所以它是"污染上界"** ✓
| 序列 | 性质 |
|---|---|
| ⭐ **主连（复权）** | ⚠ 换月跳空**被修掉** |
| ⭐⭐ **链式（无复权）** | ⛔ 换月跳空**保留** ⇒ ⭐ **污染上界** |
⇒ ⭐⭐ **若两者段收益一致 ⇒ ⭐ 污染 ≈ 0** ✓

## ⚠ 链的构造（⚠ 严格）
```
⭐ 合约按【到期月】排序（⚠ 如 rb2501 → rb2505 → rb2509 → …）
⭐ 从最早的开始，逐日取值，直到【下一个合约】开始 ⇒ 换到下一个
⭐ 段收益 = close/open − 1（⚠ 同一合约内）
⭐ 跨月那天的收益 = 用【统一的目标持有收益】口径（⚠ 见下）
```
⚠ **本器只比【段收益】**（⚠ 即 `close/open − 1`）⇒ ⭐ **因为那是信号用的量** ✓
"""
from __future__ import annotations

import argparse
import math
import sys
import warnings

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

warnings.filterwarnings("ignore")

# ⭐ (品种, [合约按到期顺序])
CHAINS = {
    "rb": ["rb2501", "rb2505", "rb2509", "rb2601", "rb2605", "rb2610"],
    "ru": ["ru2501", "ru2505", "ru2509", "ru2601", "ru2605", "ru2610"],
    "v": ["v2501", "v2505", "v2509", "v2601", "v2605", "v2610"],
    "bu": ["bu2501", "bu2505", "bu2509", "bu2601", "bu2605", "bu2612"],
}


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    try:
        import akshare as ak
    except Exception as e:
        print("⛔ akshare 不可用：%s" % str(e)[:60])
        return 2
    import sqlite3
    DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    print("⭐⭐⭐⭐⭐ 无复权链式序列 vs 复权主连（⚠ 量出污染上界）")
    print("═" * 104)
    print("  ⭐ 判据：⭐ 若两者【段收益】一致 ⇒ ⭐ 主连复权污染 ≈ 0")
    print("           ⛔ 若差异大 ⇒ ⛔ 污染真实存在（⚠ 链式为上界）")
    for sym, codes in CHAINS.items():
        # ⭐ 抓逐合约
        per = {}
        for c in codes:
            try:
                df = ak.futures_zh_daily_sina(symbol=c)
            except Exception:
                continue
            if df is None or len(df) == 0:
                continue
            d = {}
            for _i, r in df.iterrows():
                try:
                    d[str(r["date"])[:10]] = (float(r["open"]), float(r["close"]))
                except Exception:
                    pass
            if d:
                per[c] = d
        if not per:
            print()
            print("  ── ⭐ **%s** ⇒ ⚠ 无逐合约数据" % sym)
            continue
        # ⭐ 建链：⭐ 按合约顺序，后一个合约从【前一个的最后一日之后】开始
        chain = {}
        last = None
        used = []
        for c in codes:
            if c not in per:
                continue
            ds = sorted(per[c])
            if last is None:
                start = ds[0]
            else:
                start = last
            seg = [d for d in ds if d >= start]
            if not seg:
                continue
            for d in seg:
                chain[d] = per[c][d]
            last = seg[-1]
            used.append((c, seg[0], seg[-1], len(seg)))
        main = {r[0]: (r[1], r[2]) for r in conn.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=? ORDER BY trade_date",
            (sym,))}
        print()
        print("  ── ⭐ **%s**（链用 %d 个合约）──" % (sym, len(used)))
        for c, s, e, n in used:
            print("     %-8s %s → %s（%d 日）" % (c, s, e, n))
        # ⭐ 段收益对照
        cd = sorted(chain)
        segs = []
        for i in range(1, len(cd)):
            d, dp = cd[i], cd[i - 1]
            o, cl = chain[d]
            if o and o > 0 and cl:
                mv = main.get(d)
                if mv and mv[0] and mv[1] and mv[0] > 0:
                    segs.append((d, cl / o - 1.0, mv[1] / mv[0] - 1.0))
        if len(segs) < 30:
            print("     ⚠ 重叠段收益样本不足（%d）" % len(segs))
            continue
        a_ = [x[1] for x in segs]
        b_ = [x[2] for x in segs]
        ma, mb = sum(a_) / len(a_), sum(b_) / len(b_)
        cov = sum((p - ma) * (q - mb) for p, q in zip(a_, b_))
        sa = sum((p - ma) ** 2 for p in a_) ** 0.5
        sb = sum((q - mb) ** 2 for q in b_) ** 0.5
        corr = cov / (sa * sb) if sa * sb else 0.0
        mad = sum(abs(p - q) for p, q in zip(a_, b_)) / len(a_)
        # ⭐ 极端日（⚠ 疑似换月）
        ex = sorted(segs, key=lambda x: -abs(x[1] - x[2]))[:5]
        print("     ⭐ 重叠段收益 **%d** 日 · 相关 **%.5f** · 平均绝对差 **%.4f%%**"
              % (len(segs), corr, mad * 100))
        print("     ⭐ 链式均值 %.4f%% · 主连均值 %.4f%%（⚠ 差 %+.4f%%）"
              % (ma * 100, mb * 100, (mb - ma) * 100))
        print("     ⚠ 差异最大的 5 日（⚠ 疑似换月）：")
        for d, x, y in ex:
            print("        %s ⇒ 链式 %+.3f%% · 主连 %+.3f%% · 差 **%+.3f%%**"
                  % (d, x * 100, y * 100, (y - x) * 100))
        if corr > 0.999:
            print("     ⇒ ⭐⭐ **污染 ≈ 0**（⚠ 主连复权是干净的）")
        elif corr > 0.99:
            print("     ⇒ ⭐ **污染很小**（⚠ 仅在少数日）")
        else:
            print("     ⇒ ⛔ **污染真实存在**（⚠ 需按换月日处理）")
    conn.close()
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **链式序列的换月点是我按【合约到期顺序】定的**（⚠ 非真实主力换月日）")
    print("     ② ⚠ **只覆盖 ~2.5 年**（⚠ 新浪逐合约只到 2024-01）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
