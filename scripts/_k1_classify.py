# -*- coding: utf-8 -*-
"""`K1` 的**三分类精配**（⚠ 按【内容】量，⛔ 不按标题形状）—— 只读。

⭐ 为什么按内容：本条的判据逐字是「至少覆盖『Alpha 因子月报 / Level-2 系列 / CogAlpha』三类**正文**」
   ⇒ ⭐ 判据说的是**正文覆盖**，⛔ 全文没有一处要求「标题含目标词」
   （⚠ 那是**搜狗那条通路的筛法**，被我早先误当成了任务判据 —— 本格自己记过这次订正）。
"""
from __future__ import annotations

import collections
import pathlib
import re
import sys

sys.stdout.reconfigure(encoding="utf-8") if hasattr(sys.stdout, "reconfigure") else None

# ⚠⚠ 2026-09-29：本脚本原住 `logs/tmp/`（**被 gitignore**）⇒ ⭐ 而账本 `K1` 格内把它写成了
#   「复跑」命令 ⇒ ⚠ **那条判据对别人【结构上不可复跑】**（⚠ 实测：账本提到的 24 个 `logs/*.py`
#   **全部**被 ignore）✓ ⇒ ⭐ 已按先例（`scripts/_gf_quant_pull.py`）移进 `scripts/` ✓
#   ⭐ 顺带修掉一个【依赖 CWD】的写法：原来写的是相对路径 ⇒ ⚠ 从别的目录跑就找不到语料 ✓
ROOT = pathlib.Path(__file__).resolve().parent.parent
D = ROOT / "docs" / "gf-quant-articles"
# ⭐ **下界断言**（⚠ 本仓明训：「数出来的东西必须断言下界」——
#   ⚠ 而我自己就栽过一次：脚本搬家后 `ROOT` 指错，静默报 0 而【退出码 0】）
if not D.is_dir():
    sys.stderr.write("⛔ 语料目录不存在：%s（⚠ 这【不是】「语料为空」）\n" % D)
    raise SystemExit(2)

# ⚠ 词表按【类别定义】写，⛔ 不按标题里出现过的词写
FAM = {
    "level2": ("订单", "委托", "撤单", "逐笔", "长短单", "大小单", "市价单", "限价单", "Level", "L2"),
    "monthly": ("月报", "本月", "RankIC", "换仓", "跟踪月报", "历史胜率"),
}

# ⭐⭐ 2026-09-29（外部复核判「**改已有映射/输出 = 量具修复**，⛔ 不算机制新增」）——
#   把 `K1` 判据里那两处**已经实测过、但机器看不出来**的事实，落成**词表旁的两行标注**
#   （⚠ 这与 `K1` **重切判据本身**是两件事：⛔ 后者 = 机制，⭐ **需解冻**）✓
NOTES = {
    # ⚠ 判据第三类「CogAlpha」——实测它是**一个 AI 智能体架构**，⛔ 不是一份研报
    #   （出处：`docs/knowledge-sellside-quant-20260920.md:79` 逐字「CogAlpha：广发的因子挖掘 AI 智能体」）
    #   ⇒ ⭐ 所以「它的正文」**没有对应物** ⇒ ⛔ 别再去抓它 ✓
    "CogAlpha": "非研报对象（是一个 AI 智能体架构）⇒ 判据的第三类【对象不成立】, ⛔ 无正文可抓",
    # ⚠ 判据第二类「Alpha 因子月报」——实测**本通路天花板**：正文里的**表是图**，
    #   文字止于「各因子的周度换仓及分板块表现**详见本报告正文**」（两篇皆如此）
    "Alpha 因子月报": "本通路天花：正文里的表是【图】, 文字止于「详见本报告正文」⇒ 抓不到更多",
}
TAG = re.compile(r"<[^>]+>")
SEC = re.compile(r"^###\s+\S+", re.M)


def main() -> int:
    rows = []
    for p in sorted(D.glob("*.md")):
        t = p.read_text(encoding="utf-8", errors="replace")
        body = TAG.sub("", t)
        title = t.strip().splitlines()[0][:70].lstrip("# ").strip()
        c = {k: sum(body.count(w) for w in ws) for k, ws in FAM.items()}
        rows.append((p.stem.split("_")[0], len(body), title, c))
    print("id          去标签字  level2族 monthly族  标题")
    for i, n, title, c in rows:
        print("%-11s %6d %8d %9d  %s" % (i, n, c["level2"], c["monthly"], title))
    print()
    print("== 词表本身的自检（⚠ 防「恒 0 看着像正常」）==")
    tot = collections.Counter()
    for _i, _n, _t, c in rows:
        for k, v in c.items():
            tot[k] += v
    print("   两类词的合计命中 =", dict(tot), "（⭐ 都为 0 ⇒ 是词表写错了，⛔ 不是文章没有）")
    # ⭐⭐ 2026-09-29：把 `NOTES` 那两行**接进输出** —— ⚠ 否则它就是一段**没人读的注释**
    #   （本仓明训：「**一条不在任何通路上的断言 = 不存在**」·「零消费者 = 死代码」）
    print()
    print("== 判据那两处【已实测】的定性（⚠ 机器判不出，故在此显式印出）==")
    for k, v in NOTES.items():
        print("   · %-16s %s" % (k, v))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
