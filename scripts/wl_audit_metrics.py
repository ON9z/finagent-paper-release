# -*- coding: utf-8 -*-
"""白名单【审计模式】的**三度量消费方**（2026-09-24）。

⚠ **为什么必须有这个脚本**：`factor_generator` 里埋的 `rec["wl_audit"]` 是**产出**；
   没有消费方 ⇒ 它是**死代码**，而注释会持续说谎 —— ⚠ 本项目已有「买菜不做饭」的实伤。
⚠ 且用户 09-24 明说：「**误杀率是第二阶段唯一决策依据**」 ⇒ 那个数**必须是一条命令能跑出来的**，
   ⛔ 不是我某天手算一次。

## 口径（⚠ 一律写死在这里，⛔ 不许口头另说）

| 度量 | 口径 |
|---|---|
| **① 误杀率** | 分母 = `survived`(verdict PASS/NARROW) 且 `allowed is not None`；分子 = 其中 `allowed is False`。**⚠ 这是唯一的「真害」** |
| **② 拒绝率（过 schema 闸门者）** | 分母 = `reject_stage ∉ {schema, sandbox_ast, future_static}`；分母/分子同上。⚠ 这是**嘈杂度**（白名单一旦启用会拦掉多少），⛔ **不是误杀率** —— 里面绝大多数是**真该拒**的（回测 FAIL 的、超时丢的）|
| **判不了(None)** | 单列 —— ⛔ **不计入任何分母**（验证器自己坏了 ≠ 拒绝，⛔ 不许污染误杀率）|
| **拒绝原因分布** | 按 `classes` **逐个计数**（⚠ 一条候选可命中多类 ⇒ **各类之和 > 候选数**，这是**设计**不是 bug）|
| **人工抽样** | 优先列**误杀嫌疑**（survived 却被拒）的完整代码；再补被拒样本 |

⚠⚠ **① 与 ② 是【两个量】，⛔ 不许互相顶替**（2026-09-24 实测：同一份样本上
   `①=40.0%` vs `②=57.1%` —— 差 1.4×）。⚠ **把 ② 当 ① 读 = 把危害高估一倍**；
   反之 = 把嘈杂度当成可接受。⚠ 本脚本曾把 ② 命名为「误杀率_过闸」，**那是错的**，已改。

⚠ **决策闸门**（用户 09-24）：**样本 < 50 ⇒ 打印「不做第二阶段决策」并退出码 1**。
   ⚠ 这条**写在脚本里**、⛔ 不靠我记得 —— 否则「4 周 <50 不决策」是一句没人执行的愿望。

用法：
    python scripts/wl_audit_metrics.py
    python scripts/wl_audit_metrics.py --audit-path generated_factors/generation_audit.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

try:                                    # ⚠ Windows 控制台默认 GBK ⇒ 遇到非 GBK 字符会炸
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_AUDIT = ROOT / "generated_factors" / "generation_audit.jsonl"
REJECTED_DIR = ROOT / "generated_factors" / "rejected"
SURVIVED_DIR = ROOT / "generated_factors" / "survived"
MIN_SAMPLES_FOR_DECISION = 50           # ⚠ 用户 09-24 定
GATE_STAGES = {"schema", "sandbox_ast", "future_static"}   # ⚠ 未过这些 = 没资格当误杀分母


VARIANTS = ("v1", "v2")


def load(audit_path: Path) -> list[dict]:
    if not audit_path.exists():
        return []
    out = []
    for ln in audit_path.read_text(encoding="utf-8", errors="replace").splitlines():
        ln = ln.strip()
        if not ln:
            continue
        try:
            out.append(json.loads(ln))
        except json.JSONDecodeError:
            continue                    # ⚠ 半行/坏行跳过, ⛔ 不让它炸掉整个度量
    return out


def probe_of(rec: dict, variant: str) -> dict | None:
    """取某条记录在某个规则变体下的取证。

    ⚠ 兼容两种形状：新的是 `{"v1": {...}, "v2": {...}}`；**旧的扁平** `{"allowed": ...}`
      ⇒ 当作 `v1`（旧记录只有那一套规则）。
      ⚠ 不兼容 = 新记录被静默读成 0 样本 —— ⚠ 那是最坏的一种错（看起来"没数据"）。
    """
    w = rec.get("wl_audit")
    if not isinstance(w, dict):
        return None
    if "allowed" in w:                  # ⚠ 旧扁平形状
        return w if variant == "v1" else None
    sub = w.get(variant)
    return sub if isinstance(sub, dict) else None


def _probed(recs: list[dict], variant: str) -> list[dict]:
    """⚠ 只算**真的有取证**且**判得了**的 —— ⛔ `allowed is None` 一律剔除。"""
    return [r for r in recs
            if (p := probe_of(r, variant)) is not None and p.get("allowed") is not None]


def false_reject_rate(recs: list[dict], which: str, variant: str = "v2") -> tuple[int, int]:
    """返回 (被拒数, 分母)。⚠ 分母为 0 时返回 (0,0) —— ⚠ 调用方必须按「无样本」渲染,
    ⛔ 不许把 0/0 显示成 0.0%（那是一次**空满足**的假绿）。"""
    p = _probed(recs, variant)
    if which == "strict":
        denom = [r for r in p if r.get("status") == "survived"]
    else:
        denom = [r for r in p if r.get("reject_stage") not in GATE_STAGES]
    num = [r for r in denom if probe_of(r, variant)["allowed"] is False]
    return len(num), len(denom)


def _code_of(rec: dict) -> str:
    """取候选代码 —— survived 在 rec 里；被拒的在 rejected/<sha>.py。"""
    if rec.get("code"):
        return str(rec["code"])
    sha = str(rec.get("code_sha256") or "")
    for d in (REJECTED_DIR, SURVIVED_DIR):
        if not sha:
            break
        p = d / f"{sha}.py"
        if p.exists():
            return p.read_text(encoding="utf-8", errors="replace")
    return ""                            # ⚠ 取不到就明说, ⛔ 不编一个


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit-path", default=str(DEFAULT_AUDIT))
    ap.add_argument("--sample-k", type=int, default=5)
    a = ap.parse_args()
    audit_path = Path(a.audit_path)

    recs = load(audit_path)

    print("=" * 78)
    print("白名单审计模式 —— 三度量（第一阶段）")
    print("=" * 78)
    print(f"审计文件      : {audit_path}")
    print(f"记录总数      : {len(recs)}")

    # ⚠ 两套规则① 并排 —— 见 sandbox_whitelist_audit docstring 的表
    pv1, pv2 = _probed(recs, "v1"), _probed(recs, "v2")
    print(f"  v1 可入分母 : {len(pv1)}   （规则① = 深度>1 一律拒）")
    print(f"  v2 可入分母 : {len(pv2)}   （规则① = 只拒【根是 import 别名】的深链）")
    for v in VARIANTS:
        nn = len([r for r in recs
                  if (p := probe_of(r, v)) is not None and p.get("allowed") is None])
        print(f"  {v} 判不了(None): {nn}   <- ⚠ 验证器自身失败, 已从所有分母剔除")

    print()
    print("── ① 误杀率（唯一的「真害」；第二阶段决策就看它）──")
    for v in VARIANTS:
        num, den = false_reject_rate(recs, "strict", v)
        if den == 0:
            print(f"  [{v}] 分母=survived(PASS/NARROW): 无样本 (0/0)  <- ⚠ 不是 0.0%, 是【测不出来】")
        else:
            print(f"  [{v}] 分母=survived(PASS/NARROW): {num}/{den} = {100.0 * num / den:.1f}%")

    print()
    print("── ② 拒绝率（嘈杂度; ⚠ 不是误杀率 —— 绝大多数是真该拒的）──")
    for v in VARIANTS:
        num2, den2 = false_reject_rate(recs, "gate", v)
        if den2 == 0:
            print(f"  [{v}] 分母=过了 schema 闸门者: 无样本 (0/0)")
        else:
            print(f"  [{v}] 分母=过了 schema 闸门者: {num2}/{den2} = {100.0 * num2 / den2:.1f}%")

    print()
    print("── ③ 拒绝原因分布（按候选; ⚠ 可多命中 ⇒ 各类之和 > 候选数）──")
    for v, pv in (("v1", pv1), ("v2", pv2)):
        cnt: Counter = Counter()
        for r in pv:
            for c in (probe_of(r, v).get("classes") or []):
                cnt[c] += 1
        print(f"  [{v}] " + (str(dict(cnt.most_common())) if cnt else "（无）"))
        # ⚠ 认不出的类必须显式报警(默认拒绝的可见通道)
        if cnt.get("?"):
            print(f"       ‼ {cnt['?']} 条落进 UNKNOWN —— ⚠ 有 reason 没在 _MARK_TO_CLASS 登记")

    print()
    print(f"── ④ 被拒代码人工抽样（v2 视角, ≤{a.sample_k}）──")
    suspects = [r for r in pv2
                if probe_of(r, "v2")["allowed"] is False and r.get("status") == "survived"]
    others = [r for r in pv2 if probe_of(r, "v2")["allowed"] is False
              and not (r.get("status") == "survived")]
    shown = 0
    # ⚠ 用 id() 判身份, ⛔ 不用 `r in suspects` —— 后者是 **dict 相等**,
    #   两条内容相同的记录会互相冒充（⚠ 抽样清单里混进假"误杀嫌疑"）。
    susp_ids = {id(r) for r in suspects}
    for r in suspects + others:
        if shown >= a.sample_k:
            break
        shown += 1
        tag = "*** 误杀嫌疑(survived 却被拒) ***" if id(r) in susp_ids else ""
        print(f"\n  [{shown}] {r.get('name')}  classes={probe_of(r, 'v2').get('classes')} {tag}")
        code = _code_of(r)
        if code:
            for ln in code.splitlines()[:30]:
                print("      " + ln)
        else:
            print("      (代码取不到: 无 rec['code'] 且 rejected/<sha>.py 不存在)")
    if shown == 0:
        print("  （无被拒样本）")

    print()
    print("── 决策闸门（用户 09-24）—— ⚠ 按【每套规则各自】判，⛔ 不合并样本数 ──")
    rc = 0
    for v, pv in (("v1", pv1), ("v2", pv2)):
        n = len(pv)
        if n < MIN_SAMPLES_FOR_DECISION:
            print(f"  [{v}] ⛔ 样本 {n} < {MIN_SAMPLES_FOR_DECISION} ⇒ **不做第二阶段决策**（照实等，不凑数）")
            rc = 1
        else:
            print(f"  [{v}] ✔ 样本 {n} >= {MIN_SAMPLES_FOR_DECISION} ⇒ 可进入第二阶段评估"
                  f"（⚠ 仍须用户点头; 本脚本只给数, 不给裁决）")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
