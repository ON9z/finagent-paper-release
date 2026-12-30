# -*- coding: utf-8 -*-
"""**这个面是不是又变成了一条正则？** —— 拿「最自然的确定性抽取器」去打，量它的得分。

⭐ 为什么必须先量这一步（台账 §200）：旧抽取面的金标是纯函数 ⇒ 忠实实现 96/96 ⇒ 面对能力零区分度。
   新面的金标来自**文档之外**，但这**不自动**说明题目难：如果一条正则也能 100%，
   那它同样被工具支配。⇒ 只有把确定性基线打出一个**明显低于 100%** 的分数，这个面才值得投。

两条基线（都是**能部署**的，⛔ 不用金标挑）：
  B1 「标签后第一个数」：找到标签串，取其后第一个数字 token。
     ⚠ 预期很差 —— 半年报的排版是**标签一横排、数字一横排**，标签后面紧跟的是**下一个标签**，不是数。
  B2 「本报告期后按序取数」：在 `主要会计数据` 块里找 `本报告期`，从其后按出现顺序取数字，
     依次当作 营业收入 / 归母 / 扣非 / 现金流；在 `本报告期末` 后第一个数当 总资产。
     ⚠ 这是**懂排版的人**会写的那条规则 —— 它才是「正则能到多高」的现实上界。

判分：四格**全部**逐分相等（|Δ| ≤ 0.005 元）才算这题对。

用法：python -X utf8 scripts/_finface_baseline_20261030.py
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
TASKS = REPO / "logs/tmp/_mc4/finface_20261030/tasks_finface_20261030.jsonl"
FIELDS = ("营业收入_元", "归母净利润_元", "经营现金流净额_元", "总资产_元")
MARK = "=== 财报节选 ===\n"

NUM = re.compile(r"-?[0-9][0-9,]*(?:\.[0-9]+)?")
LAB = {
    "营业收入_元": ("营业收入（元）", "营业收入(元)"),
    "归母净利润_元": ("归属于上市公司股东的净利润（元）", "归属于上市公司股东的净利润(元)",
                    "归属于上市公司股东的净利 润（元）"),
    "经营现金流净额_元": ("经营活动产生的现金流量净额（元）", "经营活动产生的现金流量净额(元)",
                       "经营活动产生的现金流量净 额（元）"),
    "总资产_元": ("总资产（元）", "总资产(元)"),
}


def half(i):
    return hashlib.md5(i.encode()).hexdigest()[-1] in "0123456789abcdef"[::2]


def to_num(tok: str):
    try:
        return float(tok.replace(",", ""))
    except ValueError:
        return None


def b1(head: str) -> dict:
    out = {}
    for f, labs in LAB.items():
        v = None
        for lb in labs:
            i = head.find(lb)
            if i < 0:
                continue
            m = NUM.search(head, i + len(lb))
            if m:
                v = to_num(m.group(0))
                break
        out[f] = v
    return out


def b2(head: str) -> dict:
    out = {f: None for f in FIELDS}
    i = head.find("主要会计数据")
    if i < 0:
        return out
    blk = head[i:i + 4000]
    j = blk.find("本报告期")
    if j >= 0:
        nums = [to_num(m.group(0)) for m in NUM.finditer(blk, j + 4)]
        nums = [x for x in nums if x is not None]
        for k, f in enumerate(("营业收入_元", "归母净利润_元")):
            if k < len(nums):
                out[f] = nums[k]
        # 现金流排在「扣非」之后 = 第 4 个数（营收/归母/扣非/现金流）
        if len(nums) >= 4:
            out["经营现金流净额_元"] = nums[3]
    k = blk.find("本报告期末")
    if k >= 0:
        m = NUM.search(blk, k + 5)
        if m:
            out["总资产_元"] = to_num(m.group(0))
    return out


def score(gold: dict, cand: dict) -> bool:
    for f in FIELDS:
        g, c = gold.get(f), cand.get(f)
        if g is None or c is None:
            return False
        if abs(float(g) - float(c)) > 0.005:
            return False
    return True


def main() -> int:
    tasks = [json.loads(l) for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()]
    print("[域] %d 题" % len(tasks))
    res = {}
    for t in tasks:
        head = t["input"].split(MARK, 1)[1]
        g = t["criteria"]["fields"]
        res[t["id"]] = {"b1": score(g, b1(head)), "b2": score(g, b2(head))}
    A = [t["id"] for t in tasks if half(t["id"])]
    B = [t["id"] for t in tasks if not half(t["id"])]
    for k in ("b1", "b2"):
        print("  %s 全 %3d/%d（%.1f%%）· A %3d/%d · B %3d/%d"
              % (k.upper(), sum(res[i][k] for i in res), len(res),
                 100.0 * sum(res[i][k] for i in res) / len(res),
                 sum(res[i][k] for i in A), len(A), sum(res[i][k] for i in B), len(B)))

    # 逐格诊断：B2 里哪一格最容易错
    print("\n[逐格] B2 的单格命中率：")
    for f in FIELDS:
        ok = 0
        for t in tasks:
            head = t["input"].split(MARK, 1)[1]
            c = b2(head).get(f)
            g = t["criteria"]["fields"].get(f)
            if c is not None and g is not None and abs(float(c) - float(g)) <= 0.005:
                ok += 1
        print("   %-16s %3d/%d（%.1f%%）" % (f, ok, len(tasks), 100.0 * ok / len(tasks)))

    out = REPO / "logs/tmp/_mc4/finface_20261030/FINFACE_BASELINE.json"
    out.write_text(json.dumps({
        "_what": "确定性基线在这个面上的得分（用来判「这个面是不是又被一条正则支配」）",
        "_n": len(tasks),
        "b1": sum(res[i]["b1"] for i in res), "b2": sum(res[i]["b2"] for i in res),
        "_rule": "四格逐分相等才算对；B2 = 懂排版的人会写的那条规则（现实上界）",
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n[落盘] %s" % out.name)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
