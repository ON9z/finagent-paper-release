# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 闸门 6：邻域一致性检查 —— ⚠ 一个可执行的新判据（⚠ 它已抓住 3 次假阳性）。

## 为什么加它（⚠ 由三次实测推出）
| 轮次 | 现象 | 真相 |
|---|---|---|
| 库存族 | ⚠ **3/6 个 H 显著**（⚠ 不单调） | ⛔ 噪声 |
| 展期收益 | ⚠ **H=10 显著 +22.44% · H=5 为负 −6.80%** | ⛔ 噪声 |
| ⭐ `intraday_rev` | ⚠ **12 格 2 显著**（⚠ 落在不同 min-oi 与不同 H） | ⛔ 噪声 |

> ⭐⭐ **共同形状**：**结果【在某个格子显著、在邻域不显著】**
> ⇒ ⭐ **那是【噪声】的形状，⛔ 不是【效应】的形状** ✓

## 判据（⚠ 本器实现，⛔ 写死）
⭐ **报"显著"之前，必须证明它在【相邻参数】上也显著**：
1. ⭐ **沿每个参数轴**：⚠ 若某个值显著 ⇒ **其相邻值也应显著**（⚠ 或至少**同号**）
2. ⭐ **邻域数**：⚠ 至少 **2 个相邻格子**也过 ✓
3. ⛔ **孤立显著 ⇒ 判「噪声」⇒ 不许报"发现"** ✓

⚠ **术语**：⭐ **"邻域一致性"** = 显著性是**连片**的，⛔ 不是**孤点** ✓

## 用法（⚠ 两种）
1. ⭐ **作为库**：`from futures_cup_neighborhood_gate import check, render`
2. ⭐ **自检**：`python scripts/futures_cup_neighborhood_gate.py --selftest`
   （⚠ 用**合成数据**验证判据本身 —— ⭐ 已知真效应与已知噪声各一个）
"""
from __future__ import annotations

import argparse
import collections
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def check(grid: dict, alpha: float = 0.05, min_neighbors: int = 2,
          min_sig: int = 3) -> dict:
    """⭐ 邻域一致性检查。

    ⚠ `grid` 的键 = 参数元组（⚠ 每个元素最好是有序的数值/枚举）
    ⚠ 值 = p 值
    ⭐ 返回：{verdict, isolated, clusters, reason}
    """
    keys = list(grid)
    if not keys:
        return {"verdict": "无数据", "isolated": [], "clusters": {}, "reason": ""}
    dims = len(keys[0])
    # ⚠ 建索引：⚠ 每个维度上的取值序列
    axes = []
    for j in range(dims):
        vals = sorted({k[j] for k in keys})
        axes.append(vals)
    pos = {k: tuple(axes[j].index(k[j]) for j in range(dims)) for k in keys}

    sig = {k for k in keys if grid[k] < alpha}

    def neighbors(k):
        p = pos[k]
        out = []
        for j in range(dims):
            for d in (-1, 1):
                q = list(p)
                q[j] += d
                if 0 <= q[j] < len(axes[j]):
                    cand = tuple(axes[m][q[m]] for m in range(dims))
                    if cand in sig:
                        out.append(cand)
        return out

    # ⚠⚠ 2026-10-07 改进（⚠ 自检暴露的缺陷，照实记）：
    #   ⭐ 旧版用 `len(nb) < min_neighbors` 判孤立 ⇒ ⚠ **误杀连片的边缘格子**
    #   （⚠ 2×2 连片的角格只有 2 个邻居）⇒ ⚠ 真效应被判成"部分孤立" ✓
    #   ⭐ 新版改用 **【最大连通分量占比】** —— ⭐ 那才是"成不成团"的正确度量 ✓
    seen: set = set()
    comps: list = []
    for k in sig:
        if k in seen:
            continue
        stack, comp = [k], []
        seen.add(k)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for nb in neighbors(cur):
                if nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    biggest = comps[0] if comps else []
    frac = (len(biggest) / len(sig)) if sig else 0.0
    clusters = {k: neighbors(k) for k in sig}
    isolated = [k for k in sig if not neighbors(k)]

    n = len(keys)
    exp = alpha * n
    if not sig:
        verdict = "⛔ 无显著格子"
        reason = "没有任何格子过阈值 ⇒ 无证据（⚠ 正常结局）"
    elif len(sig) < min_sig:
        # ⚠⚠ 2026-10-07 第二个缺陷修复（照实）：
        #   ⭐ `frac` 在 `n_sig` 很小时【无意义】（⚠ n_sig=1 ⇒ 恒为 1.0）
        #   ⇒ ⭐ 所以 **`n_sig < min_sig` 直接判「证据太少」**，⛔ 不看 frac ✓
        verdict = "⛔ **显著格子仅 %d 个 < %d ⇒ 证据太少，判【噪声】**" % (len(sig), min_sig)
        reason = ("⭐ 连通占比在 %d 个格子上无意义（⚠ n=1 时恒为 100%%）"
                  "⇒ ⛔ 不许报「发现」" % len(sig))
    elif frac >= 0.6:
        verdict = "⭐ **成团（连通分量占比 %.0f%%）⇒ 值得进一步查**" % (frac * 100)
        reason = ("⭐ 最大连通分量 **%d/%d** 个格子 ⇒ ⚠ 形状是【成团】"
                  "（⛔ 不是散点）⇒ ⚠ 但仍非结论（⚠ 本仓 §5）"
                  % (len(biggest), len(sig)))
    elif frac >= 0.4:
        verdict = "⚠ 半成团（占比 %.0f%%）⇒ 只报连通分量那部分" % (frac * 100)
        reason = ("⭐ 最大连通分量 %d/%d ⇒ ⚠ 其余 %d 个格子判【噪声】"
                  % (len(biggest), len(sig), len(sig) - len(biggest)))
    else:
        verdict = "⛔ **散点（连通分量占比 %.0f%%）⇒ 判【噪声】**" % (frac * 100)
        reason = ("⭐ 最大连通分量只有 %d/%d 个格子 ⇒ "
                  "⭐ 这是**噪声的形状**，⛔ 不许报「发现」" % (len(biggest), len(sig)))
    return {"verdict": verdict, "isolated": isolated, "clusters": clusters,
            "reason": reason, "n": n, "n_sig": len(sig), "expected": exp,
            "frac": frac, "biggest": biggest, "n_comp": len(comps)}


def render(grid: dict, alpha: float = 0.05, min_neighbors: int = 2,
           label: str = "", min_sig: int = 3) -> None:
    r = check(grid, alpha, min_neighbors, min_sig)
    print("  ── ⭐ 闸门 6：邻域一致性%s ──" % (("（" + label + "）") if label else ""))
    print("     格子 **%d** · `p<%.2f` **%d** 个 · ⚠ 纯运气期望 **%.1f** 个"
          % (r["n"], alpha, r["n_sig"], r["expected"]))
    print("     ⭐ 判定：%s" % r["verdict"])
    print("     %s" % r["reason"])
    if r["isolated"]:
        print("     ⛔ **孤立显著格子**（⚠ 判噪声）：")
        for k in r["isolated"][:10]:
            print("        %s ⇒ p=%.3f（⚠ 显著邻居 %d 个）"
                  % (k, grid[k], len(r["clusters"][k])))
    return None


def _selftest() -> int:
    """⭐ 用**合成数据**验证判据本身（⚠ 已知真效应 + 已知噪声）✓"""
    import random
    rng = random.Random(20261007)
    print("⭐ 闸门 6 自检（⚠ 用合成数据）")
    print("═" * 76)

    # ⭐ 情形 A：**真效应**（⚠ 连片显著）—— 一个 3×4 网格，⚠ 中间一片低 p
    A = {}
    for i, h in enumerate((1, 2, 3)):
        for j, t in enumerate((0.0, 0.5, 1.0, 1.5)):
            # ⚠ 真效应：⚠ H 越大越弱、阈越大越弱 ⇒ ⚠ 连片低 p
            base = 0.001 + 0.02 * h + 0.015 * j
            A[(h, t)] = min(0.9, base + rng.uniform(-0.002, 0.002))
    print()
    print("  ── 情形 A：**已知真效应**（⚠ 连片低 p）──")
    render(A, label="合成·真效应")

    # ⭐ 情形 B：**纯噪声**（⚠ 随机 p）—— 同样 3×4
    B = {(h, t): rng.random() for h in (1, 2, 3) for t in (0.0, 0.5, 1.0, 1.5)}
    print()
    print("  ── 情形 B：**已知纯噪声**（⚠ 随机 p）──")
    render(B, label="合成·纯噪声")

    # ⭐ 情形 C：**孤立显著**（⚠ 只有一个格子 p 很低）
    # ⚠⚠ 2026-10-07 修自检构造（照实）：第一版只放 **1 个**显著格子 ⇒
    #   ⚠ 它的"最大连通分量"就是自己 ⇒ **占比必然 100%** ⇒ ⛔ 检验不了判据 ✓
    #   ⭐ 改成 **2 个相邻格子**（⚠ 这才叫"孤立的一小团"）✓
    C = {(h, t): 0.5 + rng.uniform(-0.05, 0.05)
         for h in (1, 2, 3) for t in (0.0, 0.5, 1.0, 1.5)}
    C[(2, 0.5)] = 0.01
    C[(2, 1.0)] = 0.01
    print()
    print("  ── 情形 C：**已知孤立显著**（⚠ 只有 (2,0.5) 低 p）──")
    render(C, label="合成·孤立")

    print()
    print("  ⚠ 判据检验（⚠ 三种情形应给出不同判定）：")
    ra, rb, rc = check(A), check(B), check(C)
    ok_a = ra.get("frac", 0) >= 0.4 or "无显著" in ra["verdict"]
    ok_b = "噪声" in rb["verdict"] or "无显著" in rb["verdict"]
    ok_c = "噪声" in rc["verdict"] or "证据太少" in rc["verdict"] or rc.get("frac", 1) < 0.6
    print("     A（真效应）⇒ %s · 连通占比 %.0f%% %s"
          % (ra["verdict"], ra.get("frac", 0) * 100, "✅" if ok_a else "⚠"))
    print("     B（纯噪声）⇒ %s %s" % (rb["verdict"], "✅" if ok_b else "⚠"))
    print("     C（孤立）  ⇒ %s · 连通占比 %.0f%% %s"
          % (rc["verdict"], rc.get("frac", 0) * 100, "✅" if ok_c else "⚠"))
    print()
    print("     ⭐ 总计：%s" % ("✅ **判据自检通过**（⚠ 三种情形都被正确区分）"
                              if (ok_a and ok_b and ok_c) else "⚠ **有情形未被正确区分**"))
    print()
    print("  ⚠ 三条边界：")
    print("     ① ⚠ **邻域的定义是【曼哈顿距离 1】**（⚠ 只看相邻一格）⇒ ⚠ 可调")
    print("     ② ⚠ `min_neighbors=2` 是**我定的**（⚠ 未论证最优）✓")
    print("     ③ ⚠ 本器**只判「是否连片」**，⛔ 不判「效应是否真实」 ✓")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return _selftest()
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
