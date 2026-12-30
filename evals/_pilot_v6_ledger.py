# -*- coding: utf-8 -*-
"""v6 **候选构念**的廉价试点：长表核对（12 行账本，恰好一行算错）。

═══ 它是什么 ═══
v5 已判 VOID（`docs/mc4-exam-v5-design-20261019.md` §9）：闭卷规则算术对前沿模型是
接近满分的轴 ⇒ **⛔ 不再在同轴造 v6**。本脚本只做一件事：**先花 36 次调用量一条新轴
的失败面**，⛔ 不预注册、⛔ 不产生判决。

═══ 为什么这条轴可能掉（写在跑之前）═══
v5 的失败面来自「一步算错」；本构念要求**12 行全部算对**才可能指认出错的那一行 ——
任一行算错，它就会把**好的那行**报成错的。⇒ 单行正确率 p 时，
整题正确率 ≈ p^12。这是**穷尽性**，不是「更长的同一种链」。
⚠ 但若 p≈1（模型真能逐行算对），它也满分 ⇒ **本试点就是用来判这一点的**。

═══ 判据（写死）═══
教师 12 题 × 3 票的多数票准确率 ≥ 11/12 ⇒ 该轴**无失败面**，就地收线；
≤ 9/12 ⇒ 值得预注册 v6；10/12 = 灰区，加大 n 再判。

⛔ 纯离线生成；不联网。
"""
from __future__ import annotations

import json
import random
import sys
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path

N_ROWS = 12
N_ITEMS = 12
OUT = Path("evals/pilot_v6")

CONTRACT = (
    "\n[契约] 费用规则（逐字照此计算，⛔ 不要引入别的费用）：\n"
    "  成交额 = 成交价 × 数量（单位：元）\n"
    "  佣金 = 成交额 × 0.025%，**不足 5.00 元按 5.00 元计**\n"
    "  印花税 = 成交额 × 0.05%，**仅卖出收取**（买入为 0）\n"
    "  过户费 = 成交额 × 0.001%，买入卖出都收\n"
    "  该行手续费合计 = 佣金 + 印花税 + 过户费，**四舍五入到分**（两位小数）\n"
)


def q2(x: D) -> D:
    return x.quantize(D("0.01"), rounding=ROUND_HALF_UP)


def total(amt: D, side: str, comm_rate=D("0.00025"), min_comm=D("5.00"),
          tax_on=True, trans_on=True) -> D:
    """⭐ 契约写的是**合计四舍五入到分** ⇒ 各分项保持精确、只在最后取整。
    ⛔ 先对分项取整再相加会与契约不符，并在别的行上造出 0.01 的**假错行**。"""
    comm = max(amt * comm_rate, min_comm)
    tax = amt * D("0.0005") if (side == "卖出" and tax_on) else D("0")
    trans = amt * D("0.00001") if trans_on else D("0")
    return q2(comm + tax + trans)


def fee(price: D, qty: int, side: str) -> D:
    return total(price * qty, side)


def make_item(idx: int, rnd: random.Random) -> dict:
    rows, true_fees = [], []
    for _ in range(N_ROWS):
        price = D(rnd.randint(500, 8000)) / D(100)          # 5.00–80.00
        qty = rnd.choice([100, 200, 300, 500, 800, 1000, 1500, 2000])
        side = rnd.choice(["买入", "卖出"])
        tot = fee(price, qty, side)
        rows.append({"price": price, "qty": qty, "side": side, "fee": tot})
        true_fees.append(tot)

    # 恰好一行写错：挑一行，用四种**可信**的错法之一改写它的手续费
    bad = rnd.randrange(N_ROWS)
    r = rows[bad]
    amt = r["price"] * r["qty"]
    kinds = [
        lambda a, s: total(a, s, min_comm=D("0")),          # 漏掉「不足 5 元按 5 元」
        lambda a, s: total(a, s, tax_on=False),             # 漏掉印花税
        lambda a, s: total(a, s, trans_on=False),           # 漏掉过户费
        lambda a, s: total(a, s, comm_rate=D("0.00023")),   # 佣金率写成 0.023%
    ]
    rnd.shuffle(kinds)
    wrong = None
    for k in kinds:
        w = k(amt, r["side"])
        if w != r["fee"] and abs(w - r["fee"]) >= D("0.01"):
            wrong = w
            break
    if wrong is None:                       # 极端情况：四种错法都不改变值 ⇒ 换一行
        for alt in range(N_ROWS):
            if alt == bad:
                continue
            r2 = rows[alt]
            w = total(r2["price"] * r2["qty"], r2["side"], comm_rate=D("0.00023"))
            if w != r2["fee"] and abs(w - r2["fee"]) >= D("0.01"):
                bad, r, wrong = alt, r2, w
                break
    assert wrong is not None, "找不到可信的错法"

    lines = []
    for i, row in enumerate(rows):
        shown = wrong if i == bad else row["fee"]
        lines.append("  第 %2d 行：%s %d 股，成交价 %s 元 ⇒ 该行手续费合计 %s 元"
                     % (i + 1, row["side"], row["qty"], row["price"], shown))
    body = ("下面是同一账户同一交易日的 %d 行成交记录。**其中恰好一行的手续费算错了**，"
            "其余各行均正确。\n" % N_ROWS + "\n".join(lines) + "\n"
            "请指出是第几行算错，并给出该行**正确**的手续费合计（两位小数）。"
            + CONTRACT
            + '\n[输出契约] 两个字段：row 只填行号数字（如 7）；correct 只填数字（两位小数，不带单位）。')
    return {
        "id": "pv6_led_%02d" % (idx + 1),
        "type": "extract",
        "input": body,
        "criteria": {"fields": {"row": str(bad + 1), "correct": "%.2f" % true_fees[bad]}},
        "sub_axis": "V1_ledger_audit",
        "pair": "P",
        "difficulty": "P",
        "complexity": N_ROWS,
        "skeleton_id": "pv6_led_%02d" % (idx + 1),
    }


def main() -> int:
    global N_ROWS, N_ITEMS, OUT
    if len(sys.argv) > 1:
        N_ROWS = int(sys.argv[1])
        N_ITEMS = int(sys.argv[2]) if len(sys.argv) > 2 else N_ITEMS
        OUT = Path(sys.argv[3]) if len(sys.argv) > 3 else OUT
    rnd = random.Random(20261019)
    items = [make_item(i, rnd) for i in range(N_ITEMS)]
    assert len({it["input"] for it in items}) == N_ITEMS, "题面撞车"
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "tasks.jsonl"
    with p.open("w", encoding="utf-8", newline="\n") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    # ⭐ 独立复算：只读**题面文字**，逐行重算 ⇒ 恰好一行不符，且不符的行与金标一致
    import re
    for it in items:
        rows_txt = [ln for ln in it["input"].split("\n") if ln.strip().startswith("第")]
        assert len(rows_txt) == N_ROWS, len(rows_txt)
        mism = []
        for i, ln in enumerate(rows_txt):
            m = re.search(r"(买入|卖出) (\d+) 股，成交价 ([\d.]+) 元 ⇒ 该行手续费合计 ([\d.]+) 元", ln)
            side, qty, price, shown = m.group(1), int(m.group(2)), D(m.group(3)), D(m.group(4))
            want = fee(price, qty, side)
            if want != shown:
                mism.append((i + 1, "%.2f" % want))
        assert len(mism) == 1, ("错行数不是 1", mism)
        assert str(mism[0][0]) == it["criteria"]["fields"]["row"], (mism, it["criteria"])
        assert mism[0][1] == it["criteria"]["fields"]["correct"], (mism, it["criteria"])
    print("生成 %d 条 · 写到 %s" % (len(items), p))
    print(items[0]["input"][:420])
    return 0


if __name__ == "__main__":
    sys.exit(main())
