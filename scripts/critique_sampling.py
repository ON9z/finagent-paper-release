# -*- coding: utf-8 -*-
"""批评条目抽样的**统计口径**分析器 —— 回答「N=20 和 N=100 到底能不能比」。

存在理由（用户 2026-09-18 批评 #1）:
  我报过两个数：
    · N=20  关键词法  零命中 30% / 单命中 25% / 多命中 45%
    · N=100 客观正则  52%
  并写了「**扩到 100 收窄 9pp ✓**」，暗示「改善」。
  用户问：**你做过两样本差异检验吗？** —— 没有。而更根本的问题是：
  **这两个数根本不是同一个量** ⇒ 我拿两个不可比的数做了「改善」的叙事。

本脚本要给出的是**统计上正确的答案**，而不是再换一个数字：

  ① **精度效应**（真实的）：同样的估计量，n 越大 CI 越窄。
     断言「19pp → 10pp」不该靠公式口算 —— **用自助重采样实测**。
  ② **工具效应**（被我混进来的）：关键词法 vs 客观正则，**在同一批条目上**。
     这是**配对**设计（同一对象两种测量）⇒ 正确检验是 **McNemar**，
     **不是**两样本比例检验。用错检验 = 把「工具差」读成「总体差」。
  ③ **抽样波动**：N=20 与 N=100 都是从**同一总体**抽的 ⇒
     两者之差的期望是 0，**做「差异检验」本身就是错的提问方式**。

用法:
    python scripts/critique_sampling.py                    # 全部分析
    python scripts/critique_sampling.py --n 100 --seed 11
    python scripts/critique_sampling.py --json

设计约束: **纯读、零网络、零 DB**（只读会话 jsonl）。
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import math
import random
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PROJ = Path(__file__).resolve().parent.parent
Z = 1.959963984540054          # 95% 双侧

# ── 客观判据（N=100 用的那套）：任何**人类标注**都不参与 ───────────────────
# 含具体数字 / 文件:行号 / 撤回类动词。全部是正则可判的。
_RE_NUM = re.compile(r"\d+\s*(?:个|条|行|倍|%|pp|次|处|项|天|分钟|秒|小时)")
_RE_LOC = re.compile(r"[\w./-]+\.(?:py|md|json|db|sh|txt):\d+")
_RE_VERB = re.compile(r"撤回|推翻|不一致|矛盾|错误|对不上|存疑|不成立|假的")


def objective_hit(s: str) -> bool:
    """客观判据：命中任一 ⇒ 该条含「可核查特征」。"""
    return bool(_RE_NUM.search(s) or _RE_LOC.search(s) or _RE_VERB.search(s))


def _load_harvest():
    spec = importlib.util.spec_from_file_location("lh", PROJ / "scripts" / "lessons_harvest.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["lh"] = m
    spec.loader.exec_module(m)
    return m


def keyword_hit(s: str, kws: dict) -> bool:
    """关键词法：命中任一类的任一关键词 ⇒ 命中（就是 N=20 用的那套，主观词表）。"""
    return any(k in s for name, ks in kws.items() for k in ks)


# ── 统计工具 ────────────────────────────────────────────────────────────────
def wilson(k: int, n: int, z: float = Z) -> tuple[float, float, float]:
    """Wilson 区间 → (中心, 下界, 上界)。小样本比正态近似稳。"""
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (p, max(0.0, c - h), min(1.0, c + h))


def mcnemar(b: int, c: int) -> tuple[float, float, str]:
    """配对二值检验（连续校正卡方）→ (统计量, p, 方法)。

    b = 甲命中且乙未命中；c = 乙命中且甲未命中。
    这里甲=关键词法，乙=客观正则。
    """
    if b + c == 0:
        return (0.0, 1.0, "无差异格")
    if b + c < 25:                      # 小样本用精确二项
        n = b + c
        k = min(b, c)
        p = 2 * sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
        return (float("nan"), min(1.0, p), "精确二项(双侧)")
    stat = (abs(b - c) - 1) ** 2 / (b + c)
    # df=1 卡方 → p = erfc(sqrt(stat/2))
    p = math.erfc(math.sqrt(stat / 2))
    return (stat, p, "连续校正卡方(df=1)")


def boot_halfwidth(items: list[str], n: int, trials: int, seed: int) -> dict:
    """自助重采样：反复抽 n 条，量 **p̂ 的实测波动**（不靠公式）。"""
    rng = random.Random(seed)
    ps = []
    for _ in range(trials):
        s = rng.sample(items, min(n, len(items)))
        k = sum(1 for x in s if objective_hit(x))
        ps.append(k / len(s))
    ps.sort()
    lo = ps[int(0.025 * trials)]
    hi = ps[int(0.975 * trials)]
    mean = sum(ps) / len(ps)
    return {"mean": mean, "lo": lo, "hi": hi, "half": (hi - lo) / 2,
            "sd": math.sqrt(sum((x - mean) ** 2 for x in ps) / (len(ps) - 1)),
            "trials": trials}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--trials", type=int, default=2000)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    lh = _load_harvest()
    sess = lh._latest_session()
    if sess is None:
        print("❌ 找不到会话 jsonl")
        return 1
    h = lh.harvest(sess)
    items: list[str] = h["items"]
    if not items:
        print("❌ 未抽到条目")
        return 1

    out: dict = {
        "session": sess.name,
        "session_msg": f"{h['first'][:19]} → {h['last'][:19]}",
        "user_msgs": h["msgs"],
        "items_total": len(items),
    }

    # ── 口子1: 总体率（全量，不是抽样）────────────────────────────────────
    N = len(items)
    k_obj = sum(1 for x in items if objective_hit(x))
    k_kw = sum(1 for x in items if keyword_hit(x, lh.TYPE_KEYWORDS))
    p_obj, lo_obj, hi_obj = wilson(k_obj, N)
    p_kw, lo_kw, hi_kw = wilson(k_kw, N)
    out["population"] = {
        "n": N, "objective_k": k_obj, "objective_p": p_obj,
        "objective_ci": [lo_obj, hi_obj],
        "keyword_k": k_kw, "keyword_p": p_kw, "keyword_ci": [lo_kw, hi_kw],
    }

    # ── 口子2: 抽样到 n 的 Wilson 区间（复现我报过的数）───────────────────
    rng = random.Random(a.seed)
    samp = rng.sample(items, min(a.n, N))
    k_s = sum(1 for x in samp if objective_hit(x))
    p_s, lo_s, hi_s = wilson(k_s, len(samp))
    out["sample"] = {"n": len(samp), "k": k_s, "p": p_s, "ci": [lo_s, hi_s],
                     "half": (hi_s - lo_s) / 2, "seed": a.seed}

    # ── 口子3: **工具效应** —— 同一批条目上的配对比较（McNemar）────────────
    # 这是本脚本的核心更正：两个方法不是两个样本，是**同一对象的两种测量**。
    both = sum(1 for x in items if objective_hit(x) and keyword_hit(x, lh.TYPE_KEYWORDS))
    only_obj = sum(1 for x in items if objective_hit(x) and not keyword_hit(x, lh.TYPE_KEYWORDS))
    only_kw = sum(1 for x in items if not objective_hit(x) and keyword_hit(x, lh.TYPE_KEYWORDS))
    neither = N - both - only_obj - only_kw
    stat, p_mc, method = mcnemar(only_kw, only_obj)      # b=只在关键词命中, c=只在客观命中
    out["mcnemar"] = {"both": both, "only_keyword": only_kw, "only_objective": only_obj,
                      "neither": neither, "stat": stat, "p": p_mc, "method": method}

    # ── 口子4: 自助实测半宽（不靠公式）────────────────────────────────────
    out["bootstrap"] = {
        "n20": boot_halfwidth(items, 20, a.trials, a.seed),
        "n100": boot_halfwidth(items, 100, a.trials, a.seed),
    }

    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    # ── 打印 ──────────────────────────────────────────────────────────────
    print("=" * 78)
    print(f"批评条目抽样 —— 统计口径分析")
    print("=" * 78)
    print(f"会话: {out['session']}  ({out['session_msg']})")
    print(f"条目总数: {N}（全量，非抽样）  user 消息 {h['msgs']} 条")
    print()
    print("── ① 全量真值（把「抽样估计」换成「数出来的」）" + "─" * 32)
    print(f"  客观正则(可核查特征) : {k_obj}/{N} = {p_obj:.1%}   95%CI [{lo_obj:.1%}, {hi_obj:.1%}]")
    print(f"  关键词法(主观词表)   : {k_kw}/{N} = {p_kw:.1%}   95%CI [{lo_kw:.1%}, {hi_kw:.1%}]")
    print(f"  ⇒ 两个方法的差距 = {(p_kw - p_obj) * 100:+.1f} pp（**这才是被我误读成「改善」的东西**）")
    print()
    print(f"── ② 抽样到 n={len(samp)}（复现 seed={a.seed}）" + "─" * 30)
    print(f"  {k_s}/{len(samp)} = {p_s:.1%}   95%CI [{lo_s:.1%}, {hi_s:.1%}]  半宽 {(hi_s - lo_s) / 2 * 100:.1f}pp")
    print()
    print("── ③ 工具效应：配对 McNemar（**不是两样本检验**）" + "─" * 26)
    print(f"  列联表: 都命中 {both} | 只关键词 {only_kw} | 只客观 {only_obj} | 都不 {neither}")
    print(f"  检验 {method}: stat={stat:.3f}  p={p_mc:.3g}")
    if p_mc < 0.05:
        print("  ⇒ **两方法有统计学差异** —— 它们的口径确实不同，不能当同一个量")
    else:
        print("  ⇒ 两方法无统计学差异")
    print()
    print(f"── ④ 自助实测半宽（{a.trials} 次重采样，不靠公式）" + "─" * 24)
    for tag, key in (("n=20", "n20"), ("n=100", "n100")):
        b = out["bootstrap"][key]
        print(f"  {tag:<6} p̂ 均值 {b['mean']:.1%}  实测 2.5~97.5 分位 [{b['lo']:.1%}, {b['hi']:.1%}]"
              f"  半宽 {b['half'] * 100:.1f}pp  sd {b['sd']:.3f}")
    h20 = out["bootstrap"]["n20"]["half"]
    h100 = out["bootstrap"]["n100"]["half"]
    print(f"  ⇒ 实测半宽 {h20 * 100:.1f}pp → {h100 * 100:.1f}pp（收窄 {h20 * 100 - h100 * 100:.1f}pp）")
    print(f"     理论预期 √(100/20)=2.236 ⇒ {h20 / 2.236 * 100:.1f}pp —— "
          f"{'吻合' if abs(h100 - h20 / 2.236) < 0.02 else '不吻合，需查'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
