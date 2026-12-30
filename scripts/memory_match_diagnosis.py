# -*- coding: utf-8 -*-
"""**记忆索引的「匹配弱 vs 覆盖缺」诊断**（⚠ 外部顾问 2026-09-29 Q3 给的形状）。

## 为什么（⚠ 顾问逐字）
> 「判断基本对，但要拆开：**不是热冷分层问题；覆盖是天花板，匹配才是主缺口**」
> ⇒ 分类每条查询为 `coverage_miss` / `match_miss` / `hit`，算三个数：
> `coverage_ceiling` · `total_recall@k` · `covered_recall@k`
> ⇒ ⭐ 判据：**`recall@100` 高而 `recall@5` 低 ⇒ 排序/加权弱**；
>   ⭐ **`recall@100` 也低 ⇒ 表示/词面/同义/分词弱**；
>   ⭐ **抽样 20 个 `match_miss` 看 query 与索引行有无词面重叠**（无重叠 ⇒ 缺同义键；有重叠但排后 ⇒ 排序弱）

## 用法
    python -X utf8 scripts/memory_match_diagnosis.py            # ⚠ 只读
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "logs" / "memory_ruler"
K_TOP = 5
K_WIDE = 100


def _load_ruler():
    spec = importlib.util.spec_from_file_location("ruler", ROOT / "scripts" / "memory_index_ruler.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _ptr_set(idx: pathlib.Path):
    """索引里实际指向的 .md 集合（⚠ 这就是 coverage 的【天花板】来源）。"""
    R = _load_ruler()
    return {t for _, _, t in R._lines(idx)}


def _rank_of(idx: pathlib.Path, q: str, expected: str, k: int) -> int:
    """返回 expected 在该索引下的名次（⚠ 0 = top-k 里没有）。"""
    R = _load_ruler()
    rows = []
    for _, l, t in R._lines(idx):
        rows.append((l, t))
    qt = R._tok(q)
    scored = []
    for l, t in rows:
        s = len(qt & R._tok(l)) / (len(qt) or 1)
        scored.append((s, t))
    scored.sort(key=lambda x: (-x[0], x[1]))
    for i, (_, t) in enumerate(scored[:k]):
        if t == expected:
            return i + 1
    return 0


def main() -> int:
    idx = OUT / "INDEX.hot.tsv"
    qf = OUT / "qext.jsonl"
    if not idx.exists() or not qf.exists():
        print("  ⛔ 缺 %s 或 %s ⇒ 先跑 memory_index_split build / memory_qext build" % (idx.name, qf.name))
        return 1
    ptrs = _ptr_set(idx)
    qs = [json.loads(l) for l in qf.read_text(encoding="utf-8").splitlines() if l.strip()]
    cov_miss, match_miss, hit = [], [], []
    wide_hit = 0
    for q in qs:
        exp = q["expected"]
        if exp not in ptrs:
            cov_miss.append(q)
            continue
        r5 = _rank_of(idx, q["q"], exp, K_TOP)
        if r5:
            hit.append(q)
        else:
            match_miss.append(q)
        if _rank_of(idx, q["q"], exp, K_WIDE):
            wide_hit += 1
    N = len(qs)
    n_cov = len(hit) + len(match_miss)          # gold 在指针集里的条数
    print("=" * 70)
    print("  ⭐ 记忆索引匹配诊断（⚠ Q_ext = %d 条；索引 = %s）" % (N, idx.name))
    print("=" * 70)
    print("  gold 在索引指针集里的 = %d / %d" % (n_cov, N))
    print("  ⭐ coverage_ceiling      = %.4f   （= %d/%d ⇒ ⚠ 这是**天花板**）" % (n_cov / N, n_cov, N))
    print("  ⭐ total_recall@%d        = %.4f   （= %d/%d ⇒ 端到端）" % (K_TOP, len(hit) / N, len(hit), N))
    print("  ⭐ covered_recall@%d      = %.4f   （= %d/%d ⇒ ⚠ 只在**已覆盖**里算）"
          % (K_TOP, len(hit) / max(n_cov, 1), len(hit), n_cov))
    print("  ⭐ recall@%d（宽口径）     = %.4f   （= %d/%d）" % (K_WIDE, wide_hit / N, wide_hit, N))
    print()
    print("  ⭐ 判据（顾问给）：")
    print("     · recall@100 高而 recall@5 低 ⇒ **排序/加权弱**（⚠ 现在: @100=%.2f @5=%.2f ⇒ %s）"
          % (wide_hit / N, len(hit) / N,
             "**排序弱**" if (wide_hit / N) - (len(hit) / N) > 0.15 else "排序不是主因"))
    print("     · recall@100 也低 ⇒ **表示/词面/同义/分词弱**（⚠ 现在: @100=%.2f ⇒ %s）"
          % (wide_hit / N, "**表示弱是大头**" if wide_hit / N < 0.5 else "表示还行"))
    print()
    print("  ⚠ 三类计数：coverage_miss=%d · match_miss=%d · hit=%d"
          % (len(cov_miss), len(match_miss), len(hit)))
    print()
    print("  ⭐ 抽样 6 个 match_miss（⚠ 看 query 与索引行的**词面重叠**）：")
    R = _load_ruler()
    for q in match_miss[:6]:
        rows = [(l, t) for _, l, t in R._lines(idx)]
        exp_line = next((l for l, t in rows if t == q["expected"]), "")
        ov = len(set(R._tok(q["q"])) & set(R._tok(exp_line))) / max(len(set(R._tok(q["q"]))), 1)
        print("     q=%-26s → %-38s 词面重叠=%.2f %s"
              % (q["q"][:26], q["expected"][:38], ov,
                 "⚠ 有重叠但仍排后 ⇒ **排序弱**" if ov > 0 else "⭐ 无重叠 ⇒ **缺同义键**"))
    print()
    print("  ⚠ 诚实边界：本诊断只量**检索**，⛔ 不量回答质量；⚠ 且查询集与索引行**都是我写的**（⚠ 部分相关）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
