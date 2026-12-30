# -*- coding: utf-8 -*-
"""记忆全量索引生成器（09-19 建）。

## 存在理由（用户 09-19 追问「这次的判断没有核实的原因是什么」）

根因之一是**基建层**：`MEMORY.md` 是每次会话自动加载的索引，但它**有条数/长度上限**，
于是一大批记忆文件**不在索引里** ⇒ **它们的内容仍可用 `memory_recall` 查到，
但索引里没有它们的名字，所以不会主动进入视野。**

实测（09-19 12:2x）：盘上 **325** 个 `.md`，`MEMORY.md` 只点名 **162** 个
⇒ **约 163 个文件对「默认可见性」不可见**。`finagent-anticrawl` / `finagent-baostock` /
`finagent-qfq-daily-baostock-spof` 都在这一类 —— **而它们恰是当天该读而没读的那批。**

**⇒ 修法 = 分层，不是全塞（塞了会超预算、且治长度不能做成删内容）：**
- `MEMORY.md`            —— **高频/关键**，每次会话加载（保持精简）
- `MEMORY-FULL-INDEX.md` —— **全量清单**，不自动加载，**可 grep/Read 按需查**

⚠ **与 `doc_consistency_check.py` 同源的病**：手写的数字会腐烂（19→28 那次）。
所以本脚本**每次重算并回写 MEMORY.md 的那一行**，不让人手写。

用法:
    python scripts/gen_memory_index.py            # 生成 + 报告
    python scripts/gen_memory_index.py --check    # 只报告不写（⚠ 它不是闸 —— 见下）
"""

# ⚠⚠ 2026-09-28 订正（账本 `A76`，案 B）：**本脚本的 `--check` 不是一道闸。**
#   原这一行写的是「只报告不写（**CI/巡检用**）」⇒ ⭐ 那是**假承诺**：
#   `main()` 里两条路走同一个 `gen()`，唯一差别是 `write=not a.check`
#   ⇒ ⭐ **它不做任何比较、出口码无条件 0 ⇒ 永远不红** ✓
#   ⇒ 一个「看起来像闸、其实永远绿」的东西比没有闸更坏（它会让人拿 `rc=0` 当判据）。
#   ⭐ **真闸在 `scripts/doc_consistency_check.py`**（带 `--strict`，且 `.githooks/pre-commit`
#   每次提交都在跑它）—— 「记忆索引过期」那条**由它拦**，⛔ 不由本脚本拦。
#   ⚠ 病例（我本人）：我曾跑完 `--check` 看 `rc=0` 就说「没有漂移」，
#   而当时真正的证据就在眼前的统计行里（写「共 389」、生成器数出「390」）。
#   ⚠ 为什么不把 `--check` 改成真会红（案 A）：DeepSeek 的裁定逐字 ——
#   「**不值得为『将来可能误接』去改 C 的出口码 —— 有 pre-commit 消费者时，
#   把『永不红』改成『可能误红』风险更高：误红会阻塞提交、诱发绕过、侵蚀信任**」✓
#   ⭐ 配套探针：`tests/test_fake_gate_not_wired_into_entrypoints.py`（3 passed）——
#   它断言「本脚本在执行入口里**真调用 = 0**」，⚠ 即**防止有人哪天把这道假闸接进钩子** ✓
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MEM = Path.home() / ".claude" / "projects" / "C--Users-<USER>" / "memory"
FULL = MEM / "MEMORY-FULL-INDEX.md"
MAIN = MEM / "MEMORY.md"
MARKER = "<!-- FULL-INDEX-STATS-->"


def _desc(p: Path) -> str:
    """取 frontmatter 的 description（单行截断）。"""
    try:
        head = p.read_text(encoding="utf-8", errors="replace")[:1200]
    except OSError:
        return ""
    m = re.search(r"^description:\s*(.+)$", head, re.M)
    if not m:
        return ""
    s = m.group(1).strip().strip('"').strip("'")
    return s[:110] + ("…" if len(s) > 110 else "")


def gen(write: bool = True) -> dict:
    files = sorted(p for p in MEM.glob("*.md")
                   if p.name not in ("MEMORY.md", "MEMORY-FULL-INDEX.md", "MEMORY-INDEX-B.md")
                   # ⚠⚠ 2026-09-29：**排除备份** —— 实测 `glob("*.md")` **会**命中
                   #   `.bak-*.md`（⚠ 点前缀**不是**屏障：实测 446 == 446、差 0）
                   #   ⇒ ⭐ 我的「改前先备份」把备份建在了**被扫描的命名空间里**，
                   #     而它们**以 `.md` 结尾** ⇒ 被算进了「记忆文件总数」
                   #   （⭐ 这就解释了我一直标【未核】的 442 → 443 那个 +1）✓
                   and ".bak-" not in p.name)
    # ⚠ 2026-09-24：**点名层有两个** —— `MEMORY.md`（行为规则）+
    #   `MEMORY-INDEX-B.md`（域知识钩子；2026-09-24 分层搬出，因为 MEMORY.md 实测 27.3 KB
    #   而 SessionStart 钩子的**读上限是 24.4 KB** ⇒ 新会话可能读不全它）。
    #   ⛔ 只扫 `MEMORY.md` 会把 B 点名的 111 个算成「未点名」⇒ **每次会话印一个误导的数**。
    _b = MEM / "MEMORY-INDEX-B.md"
    named = set(re.findall(r"\(([^()]+\.md)\)", MAIN.read_text(encoding="utf-8", errors="replace")))
    if _b.exists():
        named |= set(re.findall(r"\(([^()]+\.md)\)", _b.read_text(encoding="utf-8", errors="replace")))
    indexed = [p for p in files if p.name in named]
    missing = [p for p in files if p.name not in named]

    lines = [
        "# 记忆全量索引（**不自动加载** —— 供 grep / Read 按需查）",
        "",
        f"> 本文件由 `scripts/gen_memory_index.py` 生成，**不要手改**（手改会腐烂）。",
        # ⚠⚠ 2026-10-04 订正（记忆审计 §3 第 9 条）：原写「覆盖 memory 目录下**全部** `*.md`」
        #   ⇒ ⭐ **「全部」是绝对词，而实现是 `MEM.glob("*.md")`（`:72`）—— 非递归，子目录不计**。
        #   ⚠ 同一句**还漏了一个排除项**：`glob` 排的是**三个**文件（`:73`，
        #   含 `MEMORY-INDEX-B.md`），而原文只写「除 `MEMORY.md` 与本文件」。
        #   ⇒ 两处都在**这一行**，一次改掉（准则 17：改判据前先问「它作用在几处」）。
        f"> 覆盖 memory 目录下的**顶层** `*.md`（⚠ **不含子目录** —— 非递归 `glob`）。",
        f"> ⚠ 排除三个文件：`MEMORY.md` / `MEMORY-INDEX-B.md` / 本文件。",
        f"> `MEMORY.md` 是**精简版**（每次会话自动加载，有条数上限）—— 本文件是**全量版**。",
        "",
        f"- 记忆文件总数：**{len(files)}**",
        f"- 已被 `MEMORY.md` + `MEMORY-INDEX-B.md` 点名：**{len(indexed)}**",
        f"- **未被点名（本文件是它们的唯一索引）：{len(missing)}**",
        "",
        "## 未被 `MEMORY.md` 点名的（★ 默认不可见的那批）",
        "",
    ]
    for p in missing:
        lines.append(f"- `{p.name}` — {_desc(p)}")
    lines += ["", "## 已被点名的（列此备查）", ""]
    for p in indexed:
        lines.append(f"- `{p.name}` — {_desc(p)}")

    body = "\n".join(lines) + "\n"
    if write:
        FULL.write_text(body, encoding="utf-8")
        _refresh_marker(len(files), len(named), len(missing))
    return {"total": len(files), "indexed": len(named), "missing": len(missing)}


def _refresh_marker(total: int, named: int, missing: int) -> None:
    """把统计回写进 MEMORY.md 的 MARKER 行（**真幂等**；无 MARKER 则追加）。

    ⚠ 2026-09-20 修（**跑一次才发现的 bug**）：原实现是
        `txt = re.sub(re.escape(MARKER) + r".*", line, txt)`
    而 `line` **自身含两个 MARKER**（两行），且 `re.sub` **默认替换全部匹配**。
    ⇒ 原文件有 2 个 MARKER 行时，**每个被替换成 2 行 ⇒ 4 行**；再跑一次 ⇒ 8 行…
    **跑一次膨胀一倍。**

    ⚠⚠ 这条 bug 之所以活了一天：**该脚本 09-19 建好后没人接线、也没人跑** ——
    正属「买菜不做饭」家族（建了机制却没进任何调度/钩子）。**今天手动跑一次才炸出来。**
    ⇒ 修法：**先删掉所有旧 MARKER 行**，再**在末尾插一次** ⇒ 无论原来有几行都收敛到 2 行。
    """
    try:
        txt = MAIN.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    line = (MARKER + f" ⚠ 另有 **{missing}** 个记忆文件未列入本索引（共 {total} 个）"
            f" ⇒ 名字查不到时**主动 grep**：\n"
            f"{MARKER} `grep -rl \"关键词\" ~/.claude/projects/*/memory/`，"
            f"或读全量索引 `MEMORY-FULL-INDEX.md`")
    # 先清掉**所有**旧 MARKER 行（不论 2 行、4 行还是 8 行），再统一追加一次 ⇒ 真幂等
    kept = [l for l in txt.splitlines() if MARKER not in l]
    txt = "\n".join(kept).rstrip() + "\n\n" + line + "\n"
    MAIN.write_text(txt, encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只报告不写")
    a = ap.parse_args()
    r = gen(write=not a.check)
    print(f"记忆文件 {r['total']} 个 / MEMORY.md 点名 {r['indexed']} / **未点名 {r['missing']}**")
    if not a.check:
        print(f"已写 {FULL}")
        print("已刷新 MEMORY.md 的统计行")
