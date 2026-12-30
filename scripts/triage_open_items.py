# -*- coding: utf-8 -*-
"""⭐ 把「未收口」逐条分桶 —— 回答「这一条到底能不能动」（⚠ 顾问 §5.1 的形状）。

## 为什么要有它（2026-10-01 用户点名「任务处理太慢」）

⭐ 顾问的诊断逐字：「**未收口总数是坏目标**……它混合了：真待办 · 等用户 · 等外部条件 ·
周期永不可闭的到期核查 · 已完成未关 · 无复核痕」⇒ ⭐ **先分桶，再谈优化** ✓

## ⛔ 本器只【报】，⛔ 不【关】

⭐ 本仓铁律：**关闭是不可逆的记录动作**，且审计对它有 veto ⇒ ⚠ 本器**只出分类与依据**，
⭐ **批量关闭由人读之后再做** ✓（⚠ 顾问建议「批量关」，⚠ 而本器**不代它执行**）

## 口径（⚠ 全部可在输出里回溯）

- `外部否决`：格内含「归用户/待裁/待用户/等用户」→ ⛔ 不能自己动
- `到期核查`：格内含「到期核查/审查条款」→ ⭐ **按构造不闭**（⚠ 本仓已有两条是这种）
- `维持不闭`：格内含「仍开/不闭/保持开着/本条仍开」→ ⚠ **有人已判过「维持」** ⇒ ⚠ **关闭要推翻那个判断**
- `已修未验/已修`：格内含「已修/已实现/已收口（在格尾）」→ ⭐ **可能是「做完了没翻标」**
- `无近期痕`：格内没有 09-2x/10-0x 的日期 → ⚠ **可能从没被复核过**
"""
from __future__ import annotations

import collections
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import backlog_status as BS  # noqa: E402

LEDGER = ROOT / "docs" / "backlog-master-20260917.md"

PATS = [
    ("外部否决", re.compile(r"归用户|待裁|待用户|等用户|须先点名|用户点名|用户点头|请你裁")),
    ("到期核查", re.compile(r"到期核查|审查条款|到期点")),
    ("维持不闭", re.compile(r"仍开|不闭|保持开着|本条仍开|不许 close|不翻标记")),
    ("已修/已实现", re.compile(r"已修已实现|已实现|已修\b|已被取代|已收口")),
    ("无近期痕", re.compile(r"^(?!.*2026-09-2[6-9])(?!.*2026-09-3\d)(?!.*2026-10-0).*$", re.S)),
]


def main() -> int:
    L = LEDGER.read_text(encoding="utf-8").split("\n")
    d = BS.parse()
    items = [it for s in d["sections"] for it in s["items"]]
    open_items = [it for it in items if BS.is_open_item(it)]

    print("台账快照（⚠ 顾问：先把数定住再谈）")
    print("  total=%s  open=%s  （权威 = `scripts/backlog_status.py`）" % (d["total"], d["open"]))
    assert len(open_items) == d["open"], "⚠ 本器与权威口径不一致 ⇒ 停手复算"
    print()

    buckets = collections.OrderedDict()
    for it in open_items:
        st = it.get("status") or ""
        tags = [name for name, p in PATS if p.search(st) or (name == "无近期痕" and p.match(st))]
        # ⭐ 优先级（⚠ 外部否决 > 到期核查 > 维持不闭 > 已修 > 无近期痕 > 其余）
        for name in ("外部否决", "到期核查", "维持不闭", "已修/已实现"):
            if name in tags:
                buckets.setdefault(name, []).append(it)
                break
        else:
            buckets.setdefault("无近期痕" if "无近期痕" in tags else "⚠ 其它（需人读）", []).append(it)

    for k, v in buckets.items():
        print("=== %s：%d 条 ===" % (k, len(v)))
        for it in v[:6]:
            print("   %-9s %s" % (it.get("id"), (it.get("desc") or "")[:72]))
        if len(v) > 6:
            print("   …（余 %d 条）" % (len(v) - 6))
        print()
    print("✅ 覆盖闭合：%d = %s" % (len(open_items), " + ".join(str(len(v)) for v in buckets.values())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
