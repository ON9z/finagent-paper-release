# -*- coding: utf-8 -*-
"""复算 team-lead 给的 A118 ②(b) 四提交读数 + (a) 存在性/改一字负控。只读 git。"""
from __future__ import annotations

import pathlib
import subprocess

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
PATH = "backfill_money_standalone.py"
ANCHOR = "本脚本**没有每日 08:30 的调度**"
R = ["git", "-C", str(ROOT)]


def run(*a):
    r = subprocess.run(R + list(a), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout


# 该路径的全部提交
rc, out = run("log", "--format=%h", "--", PATH)
commits = [x for x in out.split() if x]
print("PATH commits =", commits, "rc =", rc)

print("\n(b) HEAD 内容锚：每个提交里该串出现几次")
for c in commits:
    rc, body = run("show", f"{c}:{PATH}")
    print(f"  {c} hit={body.count(ANCHOR)} rc={rc}")

print("\n(a) 存在性：该路径提交标题集合里是否存在逐字等于期望的那一条")
rc, subj = run("log", "--format=%s", "--", PATH)
titles = [x for x in subj.split("\n") if x.strip()]
want = "W3 订正 backfill_money_standalone.py 文件头那句错的调度声明 (零行为变更, AST 已证明)"
print("  标题数 =", len(titles), "· 命中 =", sum(1 for t in titles if t == want))
print("  ✓ 存在" if want in titles else "  ✗ 不存在")

print("\n(a) 负控：期望标题改一个字")
mut = want.replace("订正", "订証", 1)
print("  改后仍存在？", mut in titles, "（必须 False）")

print("\n附加：HEAD 当前内容锚（即 65ca0580 那一版）")
rc, head = run("show", f"HEAD:{PATH}")
print("  HEAD hit =", head.count(ANCHOR), "rc =", rc)
