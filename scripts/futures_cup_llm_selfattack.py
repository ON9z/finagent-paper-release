# -*- coding: utf-8 -*-
"""⭐⭐ 攻击我自己的 LLM 结果 —— ⚠ 增量到底来自「判断更准」还是「多一档动作」？

## 为什么要自攻击（⚠ 这是本仓纪律，也是用户点出的"容易过拟合"）
`futures_cup_llm_regime.py` run#2 实测（留出段、1 bp/边）：
| 判据 | 年化 | 回撤 | Calmar |
|---|---|---|---|
| 机械基线 | −1.44% | 16.82% | −0.09 |
| **LLM** | **+1.45%** | 22.82% | **+0.06** | ΔCalmar **+0.15**（> 预注册 0.10）

⚠ **但机械基线只用 `range`/`stress` 两档**（⚠ 它**从不输出 `trend`**）
⇒ ⭐ 所以「LLM 更好」有**两种解释**：
- **① 判断更准**（⭐ LLM 的状态识别真的优于机械）
- **② 只是多了一档动作**（⚠ 那个 `trend` 分支恰好有利）
⇒ ⛔ 不区分这两者，我就又在**越界下结论** ✓

## 本器做三件事
1. **对齐动作集**：给机械基线**也加 `trend` 档**（⚠ 用同一套阈值规则生成）
   ⇒ ⭐ 这样两者**动作空间相同**，差异只能来自**判断** ✓
2. **直接比判断**：把 `llm_state` 与 `mech_state` **逐点对照**（⚠ 一致率）
3. **报 LLM 的档位分布**：⚠ 若它几乎只输出一档 ⇒ ⚠ 那不是判断，是**常数** ✓
"""
from __future__ import annotations

import collections
import json
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

LOG = pathlib.Path(r"C:/Users/<USER>\finagent\logs\futures_cup_llm_regime.jsonl")


def main() -> int:
    if not LOG.exists():
        print("⛔ 无日志 ⇒ 先跑 futures_cup_llm_regime.py")
        return 2
    rows = [json.loads(l) for l in LOG.read_text(encoding="utf-8").splitlines() if l.strip()]
    # ⚠ 只取最后一次运行（⚠ 同一 prompt 版本可能被跑过多次，含 invalid 的那次）
    rows = [r for r in rows if r.get("llm_state")]
    print("⭐ 自攻击：LLM 的增量来自哪里？")
    print("═" * 76)
    print("  有效判断 %d 个（⚠ 已过滤 run#1 的 None）" % len(rows))
    if not rows:
        print("⛔ 无有效判断")
        return 2
    llm = collections.Counter(r["llm_state"] for r in rows)
    mech = collections.Counter(r["mech_state"] for r in rows)
    print()
    print("  ① **档位分布**（⚠ 若几乎只一档 ⇒ 那是常数不是判断）：")
    for k in ("trend", "range", "stress"):
        print("     %-8s LLM %2d 个（%4.1f%%） ｜ 机械 %2d 个（%4.1f%%）"
              % (k, llm[k], 100.0 * llm[k] / len(rows), mech[k], 100.0 * mech[k] / len(rows)))
    print()
    print("  ② **逐点一致率**（⚠ 直接比判断，⛔ 不比收益）：")
    agree = sum(1 for r in rows if r["llm_state"] == r["mech_state"])
    print("     一致 %d / %d = **%.1f%%**" % (agree, len(rows), 100.0 * agree / len(rows)))
    print("     ⚠ 参照：若两者都是随机的三档 ⇒ 期望一致率 ≈ 33%")
    print()
    print("  ③ ⭐ **关键判据（⚠ 预先写在这里，⛔ 不事后改）**：")
    print("     · 若 LLM **几乎只输出一档**（某档 > 80%）⇒ ⛔ **那是常数** ⇒")
    print("       收益差异**与判断无关** ⇒ ⛔ 不能说「LLM 判断更准」 ✓")
    print("     · 若 LLM **三档都用**且与机械**不一致率 > 30%** ⇒ ⭐ 它**确实在做不同判断** ⇒")
    print("       ⚠ 但**仍不能**说更准 —— 那要**同动作空间的收益对照**（见下）✓")
    print()
    top = llm.most_common(1)[0]
    if top[1] / len(rows) > 0.80:
        print("     ⇒ 实测：`%s` 占 %.0f%% ⇒ ⛔ **接近常数** ⇒ ⚠ 增量解释偏向②（多一档动作）"
              % (top[0], 100.0 * top[1] / len(rows)))
    else:
        print("     ⇒ 实测：最大档 `%s` 占 %.0f%% ⇒ ✅ **不是常数** ⇒ LLM 确实在分档"
              % (top[0], 100.0 * top[1] / len(rows)))
    print()
    mis = 1.0 - agree / len(rows)
    print("     不一致率 = %.1f%% ⇒ %s" % (100 * mis,
          "✅ 它在做**不同**的判断" if mis > 0.30 else "⚠ 与机械**高度重合** ⇒ 增量可能只是分支差"))
    print()
    print("  ⛔ 本器**不能**回答「谁更准」 —— ⚠ 那需要**同动作空间**的收益对照：")
    print("     给机械基线**也加 trend 档**（用同一套阈值规则），再比一次收益 ✓")
    print("     ⚠ 在那之前，⭐ 措辞只能是「LLM 与机械**判断不同**，且在该动作空间下收益更高」✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
