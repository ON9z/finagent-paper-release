# -*- coding: utf-8 -*-
"""F2/F5 的**量** —— 被拒候选的「alpha 可观测性」普查（⚠ 只读 · ⛔ 不新增闸 / 守卫 / 持久状态）。

## 它回答什么（⚠ 以及它**不**回答什么）

| 问 | 本脚本给 | 本脚本 ⛔ **不**给 |
|---|---|---|
| 有多少候选**从没被 alpha 检验过**就被终止了？ | ✅ 一个数（分母齐） | ⛔ **不是**「误拦数 / 假杀数」 |
| 闸是不是太紧？ | ⛔ 判不了（见下） | —— |

⭐⭐ **命名纪律（外部顾问 2026-10-05 逐字）**：
> 「它语义是：**alpha 可观测性缺口**，不是假杀率。」
> 「这些候选在**进入 alpha 检验之前**就被终止了；它们的 alpha 状态是 **UNTESTED**，不是 **FALSE_KILL**。」

⇒ ⛔ 本脚本的输出**一律**写 `UNTESTED` / `alpha_status`，⛔ **绝不**写「误拦 / 误杀 / 假杀」。
⚠ 违反这条 = 把「没测过」读成「本应通过」（`work-style-field-may-exist-in-another-form` 同族的措辞病）。

## 判据来源（⛔ 不自编尺子）

- 源文件 = `generated_factors/generation_audit.jsonl`（**同一个**文件，`scripts/wl_audit_metrics.py` 也读它）。
- 「测没测过 alpha」的界线 = `reject_stage == "backtest"`（统计回测）vs 其余阶段。
  ⚠ 界线**逐字**取自 `src/agent/factor_generator.py` 自己写的 stage 名，⛔ 不是我另起一套。
- **不做**任何「同族基线」比较 —— 外部顾问 2026-10-05 判它**伪精度**（见
  `docs/audit-20261005/deepseek-f2f5-baseline-20261005.md` §1/§6）。

用法：
    python -X utf8 scripts/f2f5_reject_audit.py
"""
from __future__ import annotations

import json
import math
import pathlib
import sys
from collections import Counter

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
AUDIT = ROOT / "generated_factors" / "generation_audit.jsonl"

# ⚠ 唯一「真的测过 alpha」的阶段名 —— 逐字取自 factor_generator.py 的 reject_stage
ALPHA_TESTED_STAGE = "backtest"


def ub95(n: int) -> float:
    """0/n 的 95% 单侧上界（Clopper–Pearson 的 0 命中闭式）。⚠ n=0 ⇒ 恒 1.0，不是 0。"""
    return 1.0 - 0.05 ** (1.0 / n) if n > 0 else 1.0


def main() -> int:
    if not AUDIT.exists():
        print("⛔ 源不存在: %s" % AUDIT)
        return 2
    rows = [json.loads(l) for l in AUDIT.read_text(encoding="utf-8").splitlines() if l.strip()]
    n = len(rows)

    tested = [r for r in rows if r.get("reject_stage") == ALPHA_TESTED_STAGE]
    untested = [r for r in rows if r.get("reject_stage") != ALPHA_TESTED_STAGE]

    print("=" * 74)
    print("F2/F5 量 —— 被拒候选的 alpha 可观测性（源: %s）" % AUDIT.name)
    print("=" * 74)
    print("候选总数（= 被拒数，⚠ 存活 0，故分母齐）: %d" % n)
    print()
    print("── ① alpha 可观测性（⭐ 本表是 F5 的「数」）──")
    print("  alpha_status=TESTED   （routed through 统计回测）  : %d" % len(tested))
    print("  alpha_status=UNTESTED （在统计回测【之前】被终止）    : %d" % len(untested))
    if n:
        print("  ⇒ UNTESTED 占比 = %.1f%%" % (100.0 * len(untested) / n))
    print("  ⚠ 语义：这是【alpha 可观测性缺口】，⛔ **不是**误拦率/假杀率。")
    print("     UNTESTED 的成因可能是代码真错（该拒），也可能是闸过严（不该拒）——")
    print("     ⛔ **不加人工标注就分不开**（顾问 2026-10-05 §2 逐字）。")
    print()
    print("── ② UNTESTED 逐条（阶段名 + 为什么它没到统计闸）──")
    for r in untested:
        print("  %-32s stage=%-16s reason=%s" % (
            r.get("name"), r.get("reject_stage"), (r.get("reject_reason") or "")[:50]))
    print()
    print("── ③ 拒绝阶段分布（全人口）──")
    for k, v in Counter(r.get("reject_stage") or "?" for r in rows).most_common():
        tag = "TESTED" if k == ALPHA_TESTED_STAGE else "UNTESTED"
        print("  %-18s %-9s %d" % (k, tag, v))
    print()
    print("── ④ 统计读数：0/%d 能说什么（⚠ 二项上界，我复算）──" % len(tested))
    print("  0/%d ⇒ p(通过) 的 95%% 上界 = %.1f%%" % (n, 100 * ub95(n)))
    if tested:
        print("  0/%d ⇒ p(通过统计闸) 的 95%% 上界 = %.1f%%"
              % (len(tested), 100 * ub95(len(tested))))
    print("  ⚠ 0/11 **不能**区分「真实通过率 0%」与「真实通过率 24%」")
    for tgt in (0.10, 0.05, 0.01):
        print("    要把上界压到 <%.0f%% ⇒ n ≈ %d"
              % (100 * tgt, math.ceil(math.log(0.05) / math.log(1 - tgt))))
    print()
    print("── ⑤ 同族基线（⚠ 本节**只是记录**，⛔ 不产差值 —— 顾问判它伪精度）──")
    fam = Counter((r.get("novelty_most_similar") or "（无）") for r in rows)
    print("  最相似既有因子的名字分布:", dict(fam))
    print("  ⛔ 本脚本**不**算 `candidate - baseline`：同族大多是本系统已判 dead 的因子，")
    print("     那是 dead-vs-dead 比较，差值的符号**没有因果解释**（顾问 2026-10-05 §1/§6）。")
    print()

    # ⚠ 下界断言：人口塌了要看得见（「数出来的闸」必须断言下界）
    if n < 5:
        print("⛔ 源只剩 %d 条 ⇒ 上面任何比例都不可信（rc=3）" % n)
        return 3
    print("✅ rc=0（人口 %d ≥ 5）" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
