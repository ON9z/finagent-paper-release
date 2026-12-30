# -*- coding: utf-8 -*-
"""独立复算合并表的三组读数（只读；⛔ 不写任何文件）。

尺子逻辑与 logs/tmp/_gen_two_rulers_20261102.py 逐字一致（我复算，不是转述）。
"""
from __future__ import annotations

import importlib.util
import pathlib
import re

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
spec = importlib.util.spec_from_file_location("bs", ROOT / "scripts" / "backlog_status.py")
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)

PRE = ("前提", "卡点", "阻塞", "卡在", "要等", "依赖", "受制于")
WHO = ("归用户", "归你", "等你", "待裁", "归 team-lead", "归主会话", "谁能解", "用户裁", "主会话")
CRI = ("判据", "可复跑", "完成条件", "停止条件", "做完判据", "验收")
SENT = re.compile(r"[^。；\n]{6,200}[。；]")
BOILER = "两次改判据"


def counts(st):
    sents = [x.strip() for x in SENT.findall(st) if BOILER not in x]
    return (sum(any(k in x for k in PRE) for x in sents),
            sum(any(k in x for k in WHO) for x in sents),
            sum(any(k in x for k in CRI) for x in sents))


def lit(s, colon=False):
    W = ("前提", "谁能解", "判据")
    return all((t + "：" in s or t + ":" in s) if colon else (t in s) for t in W)


items = [it for s in bs.parse()["sections"] for it in s["items"]]
op = [it for it in items if not it["done"] and not bs._is_third_state(it)]
done = [it for it in items if it["done"]]
third = [it for it in items if bs._is_third_state(it)]
assert len(op) == 77 and len(done) + len(third) + len(op) == len(items)

n_c = sum(1 for it in op if all(counts(it["status"])))
n_l2 = sum(1 for it in op if lit(it["status"]))
n_l1 = sum(1 for it in op if lit(it["status"], True))
d = [it["id"] for it in op if all(counts(it["status"])) != lit(it["status"])]
neg_done = sum(1 for it in done if all(counts(it["status"])))
neg_third = sum(1 for it in third if all(counts(it["status"])))

print(f"OP {len(op)} · DONE {len(done)} · THIRD {len(third)} · TOTAL {len(items)}")
print(f"C {n_c}/77 · L2 {n_l2}/77 · L1 {n_l1}/77")
print(f"DISAGREE {len(d)} {d}")
print(f"NEG 已收口 {neg_done}/{len(done)} = {100*neg_done/len(done):.1f}%")
print(f"NEG 第三态 {neg_third}/{len(third)} = {100*neg_third/len(third):.1f}%")
print(f"NEG 未收口 {n_c}/77 = {100*n_c/77:.1f}%")

# 与落盘件交叉核对（准则 32：量到的 = 写下的）
f = ROOT / "logs" / "tmp" / "_bucket_two_rulers_20261102.md"
t = f.read_text(encoding="utf-8")
checks = {
    f"**{n_c} / 77 齐**": "C 行",
    f"**{n_l2} / 77 齐**": "L2 行",
    f"**{n_l1} / 77 齐**": "L1 行",
    f"| {neg_done} / {len(done)} |": "负控已收口",
    f"| {neg_third} / {len(third)} |": "负控第三态",
    f"共 **{len(d)}** 条": "不一致条数",
}
print("\n与落盘件逐项核对：")
for k, v in checks.items():
    print(f"  {'✓' if k in t else '✗'} {v}: {k}")
print("文件字节 =", len(t.encode("utf-8")))
