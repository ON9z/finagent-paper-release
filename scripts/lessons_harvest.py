# -*- coding: utf-8 -*-
"""教训收割器 —— 把**整个会话**的批评条目**全量**抽出，聚类，再对照 taxonomy 报覆盖缺口。

存在理由（2026-09-18 用户 #110 / #112）:
  用户在 09-18 09:49 要求：「总结这次空转的批评教训，**还有之前所有任务（这个会话窗口
  打开对话那一刻）**，深入到代码执行、日志层面，写入记忆，最终建成机制」。
  我交付了 `lessons_gate.py`（18 条 work-style）并宣布「**本会话完整收口**」。
  **9 分钟后用户回复：「你还没完成！你有遗漏，！？」** —— 用户是对的。

  实测（本脚本首跑，2026-09-18）:
    该会话 = 09-17 09:04 → 09-18 12:46（28h），**119 条 user 消息**，
    其中 **45 条含编号清单**，共 **497 条编号条目**。
    而我的 taxonomy 只有 **13 类**，且主要来自最近几小时的几条消息
    ⇒ **「全量收割」从未做过，只有抽样。**

本脚本就是那个缺失的机制：**不靠我回忆「我覆盖了什么」，靠脚本数。**

用法:
    python scripts/lessons_harvest.py                    # 最新会话
    python scripts/lessons_harvest.py --session <path>   # 指定会话
    python scripts/lessons_harvest.py --json
设计目标: **纯读、零网络、零 DB、零副作用** —— 可安全挂 SessionStart。
"""
from __future__ import annotations

import collections
import glob
import json
import os
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PROJ = Path(__file__).resolve().parent.parent
TAXONOMY = PROJ / "docs" / "lessons-taxonomy.md"
# 会话可能在两个位置（工作目录变化过）
SESS_DIRS = [
    Path.home() / ".claude" / "projects" / "C--Users-<USER>",
    Path.home() / ".claude" / "projects" / "C--Users-<USER>-finagent",
]

# 排除「非用户手写」的 user 消息（分身回报 / 任务通知 / 压缩摘要 / 技能正文）
# ⚠ 2026-10-14 订正（死闸修复）：本表**原本就宣称**要排除「分身回报 / 技能正文」，
#   但键写的是 "agent-message"（连字符）—— 而真实形态是
#     · 跨会话/分身注入 ⇒ 前缀逐字 `Another Claude session sent a message:`
#     · skill 正文注入  ⇒ 前缀逐字 `Base directory for this skill:`
#   两条都**不在**原表里 ⇒ **那两处排除从未触发过**（守卫存在、看起来在工作、对真实形态失明）。
#   实测（本会话 jsonl，用本文件自己的 `harvest()`）：810 条「条目」里 **187 条(30.2%)**
#   来自 **5 条队友消息**；skill 正文（L31）还被算成 17 项清单 —— 两者都排在
#   「条目最多的消息 = 我漏答风险最高」**前 4 名**（假警报，差点让我去答队友的话）。
#   ⚠ skill 正文那条 **2026-10-11 已报**（`logs/tmp/_mc4/_anchor_000717.md:12`，当时判「只报不改」）
#     —— 现按 2026-10-07 解冻 S1「修复死闸」修**类**（⛔ 不只修队友那一个形状，准则 17/18）。
#   ⚠ 两个新键都锚在**第 0 位**（精确）⇒ ⛔ 不误伤真用户消息。
_NON_USER = ("agent-message", "task-notification",
             "This session is being continued", "# Update Config",
             "Another Claude session sent a message",   # 跨会话/分身注入（2026-10-14 实测 10 条）
             "Base directory for this skill:")           # skill 正文注入（2026-10-11 anchor 000717 已报）

# taxonomy 的每类 → 该类的**可检测关键词**。用于算「这类被覆盖了吗」。
# ⚠ 关键词要宽（宁可多命中），因为目的是**发现没被任何类覆盖的主题**。
TYPE_KEYWORDS = {
    "0 任务管理":   ("余项", "挂起", "轻重", "优先", "排序", "判据", "重复补", "忘"),
    "1 批评教训":   ("准则", "work-style"),
    "2 会话遗漏":   ("遗漏", "未答", "没回答", "只答", "跳过", "哪一项"),
    "3 阅读遗漏":   ("读过", "注释", "docstring", "设计如此", "没看到", "原文"),
    "4 多任务遗漏": ("挂起", "挤掉", "总账", "grep 总账", "合并"),
    # ⚠ 09-18 抽样校准（8 条抽 3 条零命中 = 漏报 37.5%）：漏的全是「未验证/覆盖不足」族
    #    ⇒ 补词。这是**本脚本自己被测试过**的第一次（原词表凭印象写，没验）。
    "5 乱下论断":   ("来源", "出处", "实测", "证据", "断言", "夸大", "过度概括", "声称",
                    "未验", "未明确", "未确认", "未知", "如何处理", "仍未", "未做",
                    "只覆盖", "未覆盖", "是否重叠", "不确定", "是推断", "推断非"),
    "6 缺陷没发现": ("没发现", "未发现", "漏检", "首次运行", "对账", "覆盖", "只做了",
                    "其他", "未验", "缺口"),
    "7 代码错误":   ("作用域", "静默", "NameError", "重构", "原子写", "回归"),
    "8 未用并行":   ("分身", "子智能体", "并行", "后台", "worktree", "独立复核"),
    "9 机制自伤":   ("机制", "钩子", "hook", "脚本", "看板", "卡片", "自动化"),
    "10 判断力倒置": ("果断", "保守", "不可逆", "宣布", "收口", "已解决", "已验证"),
    "11 记忆混乱":  ("时刻", "时间戳", "口径", "不一致", "矛盾", "对不上", "算术", "加总"),
    "12 投入不足":  ("查资料", "开源", "没查", "不深", "维度", "反例", "备选"),
}


def _latest_session() -> Path | None:
    best = None
    for d in SESS_DIRS:
        for p in glob.glob(str(d / "*.jsonl")):
            try:
                m = os.path.getmtime(p)
            except OSError:
                continue
            if best is None or m > best[0]:
                best = (m, Path(p))
    return best[1] if best else None


def _text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content
                         if isinstance(b, dict) and b.get("type") == "text")
    return ""


def harvest(path: Path) -> dict:
    """扫一遍会话，返回 {msgs, items, per_msg, ts_range}。"""
    items, per_msg = [], []
    first_ts = last_ts = ""
    n_user = 0
    with open(path, encoding="utf-8", errors="replace") as fh:
        for i, line in enumerate(fh):
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("type") != "user":
                continue
            msg = o.get("message") or {}
            if msg.get("role") != "user":
                continue
            t = _text_of(msg.get("content"))
            if not t.strip():
                continue                      # 纯 tool_result
            ts = o.get("timestamp", "")
            if ts:
                first_ts = first_ts or ts
                last_ts = ts
            if any(k in t[:200] for k in _NON_USER):
                continue
            n_user += 1
            # 切编号条目：行首 `N.` / `N、` / `N)`，允许 ** 包裹
            # ⚠ 09-18 修（用户要求「验证机制真会触发」时当场抓到）：
            # 原正则 `^\s*\**(\d{1,2})[.、)]` **锚定行首** ⇒ 用户把多项写在同一行时
            # （如 `1. **甲**：aa。 2. **乙**：bb。 3. **丙**：cc。`）**只抽到第 1 项**。
            # 实测：3 项输入 → 抽出 1 项。
            # 新规则：`(?<!\d)(\d{1,2})[.、)](?!\d)`
            #   · 负后顾 `(?<!\d)` ⇒ 排除 `2026.5` 里的 `6`
            #   · 负前瞻 `(?!\d)` ⇒ 排除 `3.1`（小数点后是数字）
            #   ⇒ `1.内容` / `1. **甲**` / `1、甲` 都能命中，而小数/日期不会误抓。
            parts = re.split(r"(?<!\d)\**(\d{1,2})[.、)](?!\d)\s*", t)
            got = []
            for j in range(1, len(parts), 2):
                s = parts[j + 1].strip().replace("\n", " ")
                if len(s) > 15:
                    got.append(s)
            if got:
                items.extend(got)
                if len(got) >= 3:
                    per_msg.append((i, ts[11:19] if ts else "", len(got)))
    return {"msgs": n_user, "items": items, "per_msg": per_msg,
            "first": first_ts, "last": last_ts}


def theme_counts(items: list[str]) -> collections.Counter:
    c = collections.Counter()
    for s in items:
        for name, kws in TYPE_KEYWORDS.items():
            if any(k in s for k in kws):
                c[name] += 1
    return c


def taxonomy_types() -> dict[str, str]:
    """从 taxonomy 读「# 类型 N · 标题」→ {N: 标题}。"""
    out = {}
    if TAXONOMY.exists():
        for m in re.finditer(r"^# 类型 (\d+) · \**(.+?)\**\s*$",
                             TAXONOMY.read_text(encoding="utf-8", errors="replace"),
                             re.M):
            out[m.group(1)] = m.group(2).strip()
    return out


def main() -> int:
    args = sys.argv[1:]
    path = None
    if "--session" in args:
        path = Path(args[args.index("--session") + 1])
    if path is None:
        path = _latest_session()
    if path is None or not path.exists():
        print("⚠ 找不到会话文件")
        return 0

    h = harvest(path)
    items, per_msg = h["items"], h["per_msg"]
    cnt = theme_counts(items)
    types = taxonomy_types()

    if "--json" in args:
        print(json.dumps({"msgs": h["msgs"], "items": len(items),
                          "themes": dict(cnt), "types": types},
                         ensure_ascii=False, indent=1))
        return 0

    print("=" * 78)
    print(f"🌾 教训收割器 —— {path.name}")
    print("=" * 78)
    print(f"会话时间: {h['first'][:16]} → {h['last'][:16]}")
    print(f"用户消息: **{h['msgs']}** 条  ·  含编号清单(≥3项): **{len(per_msg)}** 条"
          f"  ·  编号条目总计: **{len(items)}**")
    print(f"taxonomy 类型数: **{len(types)}**")
    print()
    # ⚠ 09-18 修：原写死「497 条」⇒ 换会话就错。改为动态。
    print(f"── {len(items)} 条批评的**反复主题**（按命中条目数）──")
    for name, c in cnt.most_common():
        bar = "█" * max(1, int(c / max(1, len(items)) * 40))
        print(f"  {name:<14} {c:4d} 条 ({100*c/max(1,len(items)):>3.0f}%)  {bar}")
    print()
    uncovered = [n for n in cnt if n.split()[0] not in types]
    if uncovered:
        print(f"⚠ **没有任何 taxonomy 类型覆盖的主题**: {uncovered}")
    else:
        print("✅ 每个主题都有对应类型")
    print()
    print("── 条目最多的消息（= 我漏答风险最高的）──")
    for i, ts, n in sorted(per_msg, key=lambda x: -x[2])[:8]:
        print(f"  L{i:<6} {ts}  {n:>2} 项")
    print()
    print("📌 本脚本治的病：**「我覆盖了什么」不靠我回忆，靠脚本数**")
    print("   （2026-09-18：#110 要求覆盖「所有任务」，我只覆盖最近几条就宣布「完整收口」）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
