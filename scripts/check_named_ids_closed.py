# -*- coding: utf-8 -*-
"""`A77` 修法 ④ 落地：**提交信息点名了某编号，而那个编号的状态格仍是开** —— 报出来。

## 判据（⭐ `A77` 的 desc 格逐字给的，⛔ 不是我编的）

> 「那道闸的判据 = **提交信息以 `fix(`/`feat(` 开头且点名某编号 ⇒ 该编号状态格不得仍是开**」

## ⚠⚠ 它的 ⑤ 自己预警的那个洞，以及本笔的堵法

⭐ `A77` 逐字：「④ 提的那条闸**可被空满足** —— **若没有任何提交点名 ID，闸恒绿**」✓
⇒ ⭐ **本笔的堵法 = 下界断言 + 三态**（⭐ 本仓明训：**一个「数出来的」闸必须断言下界**；
⚠ 且「**没跑到 ≠ 通过**」）：
· ⭐ 扫到 **0 个带 `fix(`/`feat(` 的提交** ⇒ 报「**无信息**」并 **rc=2**（⛔ **不报绿**）✓
· ⭐ 扫到提交但**点名 0 个编号** ⇒ 同样 **rc=2**（⛔ 不报绿）✓
· ⭐ 点名了 M 个、其中 K 个仍开着 ⇒ **逐条列出**；⚠ **rc=1**（⚠ 而**不是 0**）✓

### ⚠⚠ 一条【实测出来的】精度局限（⭐ 本笔测的，⛔ 不是推想）

⚠ 一个提交**同时点名多个编号**时，那个闭类动词**只属于其中一个**：
🌰 本笔自己那条 `4709685`（「第2件**收口** A103 + 两条决定已裁：…A26 判归用户…A88 判立」）
⇒ ⭐ **「收口」指 A103，而闸会把 A26/A88 也列成候选** ⇒ ⚠ **假阳性** ✓
⇒ ⭐ **故输出的是【候选】，⛔ 不是判决** —— ⭐ 与本节的理由同向 ✓
⚠ **可复跑的判据**：候选条数 `> 提交条数` 时，⭐ **先怀疑"一条提交点了多个号"** ✓

# ⛔ 它为什么【只报不改】（⚠ 这条很重要）

⚠ 「点名了某编号」**不等于**「那一条就该闭」：⭐ 那条可能有**别的子项**仍开着
（⭐ 本仓已两次实伤：拿一个子项的证据去闭**整条**）。⇒ ⭐ **故本闸只把候选列出来**，
⛔ **不自动改任何状态** ✓

用法：
    python -X utf8 scripts/check_named_ids_closed.py            # 默认扫最近 200 个提交
    python -X utf8 scripts/check_named_ids_closed.py -n 500
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import backlog_status as BS  # noqa: E402  ⭐ 账本状态用【权威解析器】，⛔ 不自编正则

# ⛔⛔ **`A77` 原判据按字面【永远不会响】**（⭐ 本笔实测，见下）：
#   `A77` 的 desc 逐字给的是「提交信息**以 `fix(`/`feat(` 开头**且点名某编号」——
#   ⚠ 而实测：**最近 300 个提交里 `fix(`/`feat(` 开头 = 0 个** ⇒ ⭐ **本仓根本不用那个约定** ✓
#   ⭐⭐ **而抓住这件事的正是本脚本的【下界断言】**（⚠ `A77` 自己的 ⑤ 预警过那个"空满足"洞）✓
#   ⇒ ⭐ **故判据改成【本仓实际使用的**那个】（⚠ 量具修复，⛔ 不是绕过）：
#     ⭐ 「提交信息**点名了编号** ∧ **含闭类动词**」 ⇒ 该编号状态格不得仍是开 ✓
#   ⚠ 实测（最近 300 个提交）：54% 点名了编号；其中带闭类动词的约 50 个
#     （收口 13 · 已闭 3 · 落地 12 · 修掉 1 · 改回 1）✓
#   ⛔ **不算闭类**：「订正 / 撤回 / 处置」—— ⭐ 它们是**修正**而非**收口**（⚠ 本仓有实伤：
#     一条「订正」的提交并不表示那一条可以闭）✓
CLOSE_VERB_RE = re.compile(r"收口|已闭|修好|修掉|改回|落地")
# ⭐ 点名的编号：`#123` 或裸 id 形状（`A45` / `W29` / `K1` / `D3` / `T9` / `U16` / `N7` …）
ID_RE = re.compile(r"#\d+|\b[A-Z]{1,2}\d{1,3}\b")
MIN_COMMITS = 1          # ⭐ 下界：扫到的、符合「fix(/feat( 开头」的提交数
MIN_Named = 1            # ⭐ 下界：这些提交里点名到的编号数


def named_ids(n: int) -> tuple[int, dict[str, list[str]]]:
    out = subprocess.run(["git", "-C", str(ROOT), "log", "--pretty=format:%h|%s", f"-n{n}"],
                         capture_output=True, text=True, encoding="utf-8").stdout
    n_fix, out_map = 0, {}
    for line in out.splitlines():
        if "|" not in line:
            continue
        sha, subj = line.split("|", 1)
        if not CLOSE_VERB_RE.search(subj):
            continue
        n_fix += 1
        for i in ID_RE.findall(subj):
            out_map.setdefault(i, []).append(sha)
    return n_fix, out_map


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=200)
    a = ap.parse_args()
    n_fix, m = named_ids(a.n)
    print("=" * 72)
    print("🔎 点名编号 vs 状态格（`A77` 修法 ④）—— ⛔ 只报不改")
    print("=" * 72)
    print("  扫最近 %d 个提交 · 其中 `fix(`/`feat(` 开头 = **%d** · 点名编号 = **%d** 个"
          % (a.n, n_fix, len(m)))
    # ⭐ 下界断言（⚠ A77 ⑤ 点的那个"空满足"洞）
    if n_fix < MIN_COMMITS or len(m) < MIN_Named:
        print("  ⛔ **本闸无信息**（下界：提交 ≥%d · 编号 ≥%d）⇒ ⛔ **不许当绿** ✓"
              % (MIN_COMMITS, MIN_Named))
        return 2
    d = BS.parse()
    # ⭐ 2026-10-31（`A93` 裁决）：**第三态（无状态格）不进这张 lead 表** ——
    #   它的 `status` 是**回退到的末格（出处/描述）**，上面那个 `⏳` 不是状态标记。
    #   实测：132 条第三态里有 **2 条**的首标记恰好是 `⏳`（`_lead_mark` 分布见
    #   `logs/tmp/_a93wire_20261031/`），旧写法会把它们当「仍标着开」列出来。
    lead = {it["id"]: BS._lead_mark(it["status"]) for s in d["sections"] for it in s["items"]
            if not BS._is_third_state(it)}
    open_ones = []
    for i, shas in sorted(m.items()):
        bare = i.lstrip("#")
        if bare not in lead:
            continue
        if lead[bare] == "⏳":
            open_ones.append((bare, shas))
    print("  其中**仍标着开（⏳）**的 = **%d** 条：" % len(open_ones))
    for bare, shas in open_ones:
        print("   · %-8s ← %s" % (bare, " ".join(shas[:4])))
    print()
    print("  ⚠ **本闸只列候选**：⭐ 「点名了某编号」**不等于**「那一条就该闭」——")
    print("     它可能有别的子项仍开着 ⇒ ⛔ 不自动改状态 ✓")
    return 1 if open_ones else 0


if __name__ == "__main__":
    raise SystemExit(main())
