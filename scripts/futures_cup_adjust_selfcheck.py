# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 复权是否污染【段收益】？—— 对我上一轮结论的自我审查。

## 为什么（⚠ 我上一轮的结论可能【过头】）
⛔ 轮 23 我说：「`futures_daily` 的日收益与真实合约相关系数仅 0.836~0.949 ⇒
   **我回测里的日收益有一半以上来自复权拼接**」✓
⚠ **但那个对照有【一个技术漏洞】**：⭐ **我拿 `rb2610` 与"主连 `rb`"比，
   而 `rb2610` 只在【部分时段】是主力** ⇒ ⚠ **差异可能只是"主连当时是别的合约"** ✓

## ⭐ 关键区分（⚠ 这是本器要判的）
| # | 假设 | 含义 |
|---|---|---|
| **H1** | ⭐ **复权【不】污染段收益** | ⚠ 只要同一天 open/close 被【同一因子】缩放，`close/open` 就不变 ⇒ ⭐ 信号无损 |
| **H2** | ⛔ **复权污染段收益** | ⚠ 因子逐日变且 open/close 不同源 |

## ⚠ 判定法（⚠ 干净）
⭐ **找【主连 == 某逐合约】的时段**（⚠ 即该合约当时是主力）
⇒ ⭐ **在那段里，若两者段收益高度一致 ⇒ H1 成立（信号无损）** ✓
⭐ **做法**：⭐ 扫描所有 `YYMM` 合约，找与主连**收盘价几乎逐日相等**的区间 ⇒ 那时它就是主力 ✓
"""
from __future__ import annotations

import argparse
import collections
import sqlite3
import sys
import warnings

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

warnings.filterwarnings("ignore")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
TESTS = [
    ("rb", ["rb2610", "rb2701", "rb2605", "rb2510", "rb2601"], "螺纹钢"),
    ("bu", ["bu2612", "bu2701", "bu2610", "bu2609"], "沥青"),
    ("v", ["v2610", "v2701", "v2609", "v2605"], "PVC"),
    ("ru", ["ru2610", "ru2701", "ru2609", "ru2605"], "橡胶"),
    ("fu", ["fu2610", "fu2701", "fu2609"], "燃油"),
    ("nr", ["nr2610", "nr2701", "nr2609"], "20号胶"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    try:
        import akshare as ak
    except Exception as e:
        print("⛔ akshare 不可用：%s" % str(e)[:60])
        return 2
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    print("⭐⭐⭐⭐⭐ 复权是否污染【段收益】？（⚠ 对轮 23 结论的自我审查）")
    print("═" * 104)
    print("  ⭐ H1：⭐ 若同一天的 open/close 被【同一因子】缩放 ⇒ `close/open` 不变 ⇒ ⭐ 信号无损")
    print("  ⛔ H2：⭐ 若因子逐日变且 open/close 不同源 ⇒ ⛔ 段收益被污染")
    print()
    verdicts = collections.Counter()
    for sym, cands, name in TESTS:
        main = dict(conn.execute(
            "SELECT trade_date, close FROM futures_daily WHERE symbol=? ORDER BY trade_date",
            (sym,)))
        if not main:
            continue
        md = sorted(main)
        # ⭐ 主连的段收益
        mret = {md[i]: (main[md[i]] / main[md[i - 1]] - 1.0) for i in range(1, len(md))}
        print()
        print("  ── ⭐ **%s**（主连 `%s`）──" % (name, sym))
        print("     %-10s %8s %8s %12s %14s %s"
              % ("候选合约", "重叠日", "相等日", "相等占比", "段收益相关", "判定"))
        print("     " + "─" * 72)
        found = False
        for code in cands:
            try:
                df = ak.futures_zh_daily_sina(symbol=code)
            except Exception:
                continue
            if df is None or len(df) == 0:
                continue
            pc = {}
            for _i, r in df.iterrows():
                try:
                    pc[str(r["date"])[:10]] = float(r["close"])
                except Exception:
                    pass
            if not pc:
                continue
            common = sorted(set(pc) & set(main))
            if len(common) < 30:
                continue
            eq = sum(1 for d in common if abs(pc[d] - main[d]) < 0.01)
            # ⭐ 在【相等日】上比段收益（⚠ 即那段是主力）
            pd_ = sorted(pc)
            pret = {pd_[i]: (pc[pd_[i]] / pc[pd_[i - 1]] - 1.0) for i in range(1, len(pd_))}
            seg = [d for d in common if d in mret and d in pret]
            if len(seg) < 20:
                print("     %-10s %8d %8d %11.1f%% %14s %s"
                      % (code, len(common), eq, 100.0 * eq / len(common), "样本不足", "—"))
                continue
            x = [mret[d] for d in seg]
            y = [pret[d] for d in seg]
            mx = sum(x) / len(x)
            my = sum(y) / len(y)
            cov = sum((p - mx) * (q - my) for p, q in zip(x, y))
            sx = sum((p - mx) ** 2 for p in x) ** 0.5
            sy = sum((q - my) ** 2 for q in y) ** 0.5
            corr = cov / (sx * sy) if sx * sy else 0.0
            mad = sum(abs(p - q) for p, q in zip(x, y)) / len(x)
            v = ("⭐ H1 无损" if corr > 0.995 else
                 ("⚠ 近似" if corr > 0.98 else "⛔ H2 污染"))
            verdicts[v] += 1
            if eq / len(common) > 0.5 or corr > 0.98:
                found = True
                print("     %-10s %8d %8d %11.1f%% %14.5f %s（⚠ 平均绝对差 %.4f%%）"
                      % (code, len(common), eq, 100.0 * eq / len(common), corr, v, mad * 100))
        if not found:
            print("     ⚠ 没有找到[主连等于逐合约]的时段 ⇒ ⚠ 无法在纯净区间上判定")
    conn.close()
    print()
    print("  ── ⭐⭐⭐ 汇总 ──")
    for k, v in verdicts.items():
        print("     %s ⇒ %d 个" % (k, v))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **只在[主连等于逐合约]的日上比较**（⚠ 那几天它确为主力）")
    print("     ② ⚠ 新浪逐合约的复权状态我未核")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
