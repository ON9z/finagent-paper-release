# -*- coding: utf-8 -*-
r"""exam_v5 / K01_cost 全量金标独立复算（2026-11-02 · 零 GPU · 只读）

目的：v5 的 14 个域里，挑**契约最复杂**的那个（移动加权摊薄成本，含佣金/卖出比例减）
做 36/36 独立复算。⛔ 不写盘、不改冻结件。

题面契约（逐字取自 tasks.jsonl，36 条完全相同）：
  「成本口径 = 移动加权平均：买入时成本增加（成交额 + 佣金）；卖出时成本按卖出前的
    摊薄成本等比例减少（不含税费）；摊薄成本 = 当前持仓成本 ÷ 当前持股数。
    佣金 = max(5 元, 成交额 × 0.03%)；印花税只在卖出时按成交额 × 0.1% 收取；过户费忽略。」

⚠ 注意契约里一个**故意留的歧义**：印花税**算了但没用上**（卖出只减成本、不扣税费）。
本实现严格照抄契约那一句「不含税费」⇒ 卖出不减印花税。若金标减了，这里会红。

⚠ 口径：Decimal + ROUND_HALF_UP（题面「逢五进一」）。

自证：--selftest 把第 1 条 gold +0.01 ⇒ 必须红（rc=0 表示仪器可用）。
返回码：0 = 全对且自证通过 / 1 = 自证没红 或 有不符 / 3 = 有未解析
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
from decimal import Decimal as D, ROUND_HALF_UP

REPO = pathlib.Path(__file__).resolve().parents[2]
TASKS = REPO / "evals" / "frozen" / "mc4_exam_v5" / "tasks.jsonl"
AXIS = "K01_cost"


def r2(x: D) -> str:
    return str(D(x).quantize(D("0.01"), rounding=ROUND_HALF_UP))


def parse_trades(body: str):
    """按题面出现顺序抽 (方向, 价, 股数)。⛔ 不用 set/dict，顺序即时间顺序。"""
    out = []
    for price, side, qty in re.findall(r"以 ([\d.]+) 元(买入|卖出) (\d+) 股", body):
        out.append((side, D(price), D(qty)))
    return out


def recompute(body: str):
    trades = parse_trades(body)
    if len(trades) < 2:
        raise ValueError(f"只解析出 {len(trades)} 笔交易")
    cost = D(0)
    sh = D(0)
    for side, price, qty in trades:
        amt = price * qty
        if side == "买入":
            fee = max(D("5"), amt * D("0.0003"))
            cost += amt + fee
            sh += qty
        else:
            if sh <= 0:
                raise ValueError("卖出时持股为 0")
            cost -= cost / sh * qty      # 「按卖出前的摊薄成本等比例减少」
            sh -= qty
    if sh <= 0:
        raise ValueError("期末持股为 0，摊薄成本无定义")
    return r2(cost / sh)


def run(perturb_first: bool = False):
    rows = [json.loads(l) for l in TASKS.open(encoding="utf-8")]
    items = [r for r in rows if r.get("sub_axis") == AXIS]
    ok = bad = unparsed = 0
    details = []
    for i, r in enumerate(items):
        body = r["input"].split("[契约]")[0]
        gold = r["criteria"]["fields"]["answer"]
        if perturb_first and i == 0:
            gold = r2(D(gold) + D("0.01"))
        try:
            got = recompute(body)
        except Exception as e:
            unparsed += 1
            details.append((r["id"], None, gold, f"未解析：{e}"))
            continue
        if got == gold:
            ok += 1
        else:
            bad += 1
            details.append((r["id"], got, gold, "不符"))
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
    for d in det[:20]:
        print("   ", d)
    if unparsed:
        print("\n⛔ 有未解析 ⇒ 判不了，⛔ 不许写成「全对」")
        return 3
    if bad:
        print("\n⛔ 有金标与独立复算不符")
        return 1
    print(f"\n✅ {ok}/{len(items)} 与独立复算逐位相同")
    return 0


if __name__ == "__main__":
    sys.exit(main())
