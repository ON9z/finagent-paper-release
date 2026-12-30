# -*- coding: utf-8 -*-
r"""exam_v4 / S1_arith 全量金标独立复算（2026-11-02 · 零 GPU · 只读）

目的：把「抽 6 条对」升级成「48/48 对」。⛔ 不写盘、不改冻结件。
判据：用**独立实现**（本文件自己的 Decimal 算式）重算 gold，逐条比字符串。

⚠ 口径：题面写「四舍五入（逢五进一）保留 2 位小数」⇒ Decimal + ROUND_HALF_UP。
⛔ 不用 float（float 的 .5 会被银行家舍入，与「逢五进一」不符）。

自证（准则 10）：--selftest 会把第 1 条的 gold 人为 +0.01，判据必须**变红**；
                    预期 rc=1（红）才算仪器可用。
返回码：0 = 全对且自证通过 · 1 = 自证没红（仪器坏）或 有对不上的条目 · 3 = 有模板没被解析（判不了）
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
from decimal import Decimal as D, ROUND_HALF_UP

REPO = pathlib.Path(__file__).resolve().parents[2]
TASKS = REPO / "evals" / "frozen" / "mc4_exam_v4" / "tasks.jsonl"
AXIS = "S1_arith"


def r2(x: D) -> str:
    return str(D(x).quantize(D("0.01"), rounding=ROUND_HALF_UP))


# ── 六个模板，各自一个独立算式。键 = 归一化后模板的指纹 ────────────────────
def t1(body: str) -> str:
    """基期 × (1+a) × (1+b)：先主业变化，再并表（乘法）"""
    m = re.search(r"营业收入 ([\d.]+) 亿元。.*?变动 (-?[\d.]+)%；随后.*?再变动 (-?[\d.]+)%", body)
    base, a, b = D(m.group(1)), D(m.group(2)), D(m.group(3))
    return r2(base * (1 + a / 100) * (1 + b / 100))


def t2(body: str) -> str:
    """(基期 × (1+g)) × 新净利率"""
    m = re.search(r"营业收入 ([\d.]+) 亿元，净利率 ([\d.]+)%。.*?增长 (-?[\d.]+)%，净利率变为 ([\d.]+)%", body)
    base, m0, g, m1 = (D(m.group(i)) for i in (1, 2, 3, 4))
    return r2(base * (1 + g / 100) * (m1 / 100))


def t3(body: str) -> str:
    """基期 × (1+CAGR)^年数"""
    m = re.search(r"基期营业收入 ([\d.]+) 亿元，此后 \*\*(\d+) 年\*\*.*?按 (-?[\d.]+)%", body)
    base, n, g = D(m.group(1)), int(m.group(2)), D(m.group(3))
    return r2(base * ((1 + g / 100) ** n))


def t4(body: str) -> str:
    """加权增速 = Σ(w_i·g_i)/Σw_i（权重 = 上年收入）"""
    pairs = re.findall(r"收入 ([\d.]+) 亿元、增速 (-?[\d.]+)%", body)
    assert len(pairs) >= 2, "t4 解析出的业务数 < 2"
    num = sum(D(w) * D(g) for w, g in pairs)
    den = sum(D(w) for w, _ in pairs)
    return r2(num / den)


def t5(body: str) -> str:
    """收入 × (毛利率 − 销售费用率 − 管理费用率) × (1 − 所得税率)"""
    m = re.search(r"营业收入 ([\d.]+) 亿元，毛利率 ([\d.]+)%，销售费用率 ([\d.]+)%，"
                  r"管理费用率 ([\d.]+)%，所得税率 ([\d.]+)%", body)
    rev, gm, sell, adm, tax = (D(m.group(i)) for i in (1, 2, 3, 4, 5))
    return r2(rev * (gm - sell - adm) / 100 * (1 - tax / 100))


def t6(body: str) -> str:
    """倒推：末年收入 ÷ (1+g_末) ÷ (1+g_前)"""
    m = re.search(r"营业收入 ([\d.]+) 亿元，比上年增长 (-?[\d.]+)%。.*?比上年\*\*增长 (-?[\d.]+)%", body)
    rev, g_cur, g_prev = D(m.group(1)), D(m.group(2)), D(m.group(3))
    return r2(rev / (1 + g_cur / 100) / (1 + g_prev / 100))


PARSERS = [("T1 乘法叠加", t1), ("T2 增长×净利率", t2), ("T3 CAGR", t3),
           ("T4 加权增速", t4), ("T5 费率瀑布", t5), ("T6 倒推基期", t6)]


def pick(body: str):
    for name, fn in PARSERS:
        try:
            return name, fn(body)
        except Exception:
            continue
    return None, None


def run(perturb_first: bool = False):
    rows = [json.loads(l) for l in TASKS.open(encoding="utf-8")]
    items = [r for r in rows if r.get("sub_axis") == AXIS]
    ok = bad = unparsed = 0
    details = []
    for i, r in enumerate(items):
        body = r["input"].split("[输出契约]")[0]
        name, got = pick(body)
        gold = r["criteria"]["fields"]["answer"]
        if perturb_first and i == 0:
            gold = r2(D(gold) + D("0.01"))
        if got is None:
            unparsed += 1
            details.append((r["id"], name, got, gold, "未解析"))
            continue
        if got == gold:
            ok += 1
        else:
            bad += 1
            details.append((r["id"], name, got, gold, "不符"))
    return items, ok, bad, unparsed, details


def main() -> int:
    print(f"解释器 {sys.version.split()[0]} · {sys.executable}")
    print(f"题集 {TASKS.relative_to(REPO)} · 轴 {AXIS}")

    if "--selftest" in sys.argv:
        _, ok, bad, unparsed, det = run(perturb_first=True)
        print(f"\n[自证] 人为把第 1 条 gold +0.01 ⇒ 应出现 1 条不符：ok={ok} bad={bad} unparsed={unparsed}")
        for d in det[:3]:
            print("   ", d)
        if bad >= 1:
            print("  ✅ 判据会红（仪器可用）")
            return 0
        print("  ⛔ 判据恒绿（仪器坏）")
        return 1

    items, ok, bad, unparsed, det = run()
    print(f"\n全量 {len(items)} 条：一致 {ok} · 不符 {bad} · 未解析 {unparsed}")
    for d in det:
        print("   ", d)

    print("\n按模板分组的条数：")
    import collections
    c = collections.Counter(pick(r["input"].split("[输出契约]")[0])[0] for r in items)
    for k, v in c.most_common():
        print(f"   {str(k):<14} {v}")

    if unparsed:
        print("\n⛔ 有未解析 ⇒ 判不了，⛔ 不许写成「全对」")
        return 3
    if bad:
        print("\n⛔ 有金标与独立复算不符")
        return 1
    print("\n✅ 48/48 与独立复算逐位相同")
    return 0


if __name__ == "__main__":
    sys.exit(main())
