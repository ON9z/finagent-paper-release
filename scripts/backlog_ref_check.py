# -*- coding: utf-8 -*-
"""总账**引用健康度**检查 —— 行号会漂移，表名会改名，文件会消失。

背景（用户 2026-09-17 评审 #5）:
  实测引用过期/歧义的例子:
    #49 「/api/health 日期解析 bug (**line 760**)」→ 760 行现在是 miaoxiang cache 代码（**行号漂移**）
    #37 「chase_filters.py 注释无此常量」        → 常量在**另一个文件**(intelligent_sell.py:173)
    attribution.py:294                          → 仓里有 **2 个同名文件**（src/agent + src/analysis）⇒ 指向歧义
  光看 backlog 文字无法发现这些 ⇒ 条目看起来「还开着」, 实际**证据已失效或指向不明**。

⚠ 本脚本自身踩过的两个坑（都已修，留作教训）:
  1. **只查一个库** ⇒ 把 `market_state_daily` 误报成「表不存在」。
     实测它在 **minute_bars.db**（见 src/analysis/market_breadth.py:35）⇒ 必须扫 `ALL_DBS`。
  2. **按相对路径解析裸文件名** ⇒ 把 55 个存在的文件误报成「不存在」
     （总账写的是 `scheduler.py:228`，无目录前缀）⇒ 见 `_resolve()` 的全仓 glob。

本脚本把三类引用机器化:
  A. `path.py:LINE`  → 文件是否存在 + 是否还有那么多行
  B. `` `table_name` `` → 该表是否还在库里
  C. `path.py`(无行号) → 文件是否存在

用法:
    python scripts/backlog_ref_check.py            # 打印失效引用
    python scripts/backlog_ref_check.py --json
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
BACKLOG = ROOT / "docs" / "backlog-master-20260917.md"
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
# ⚠ 必须扫**全部库** —— 首版只查 market_data.db, 于是把 `market_state_daily` 误报为
# 「表不存在」; 实测它在 **minute_bars.db**（见 src/analysis/market_breadth.py:35）。
ALL_DBS = [r"<EXCLUDED_DATA_ROOT>\database\market_data.db",
           r"<EXCLUDED_DATA_ROOT>\minute_bars.db",
           r"<EXCLUDED_DATA_ROOT>\database\agent_memory.db"]

# 引用形如  foo/bar.py:123  或  `foo.py:123`  或  (bar.py:12)
RE_FILE_LINE = re.compile(r"([A-Za-z0-9_./\\-]+\.(?:py|bat|ps1|json|md|txt)):(\d+)")
RE_FILE_ONLY = re.compile(r"`([A-Za-z0-9_./\\-]+\.(?:py|bat|ps1))`")
# 表名候选: 反引号里的纯小写下划线标识符（足够长以免误伤普通词）
RE_TABLE = re.compile(r"`([a-z][a-z0-9_]{5,40})`")


def _line_count(p: Path) -> int:
    try:
        with p.open("r", encoding="utf-8", errors="replace") as f:
            return sum(1 for _ in f)
    except Exception:
        return -1


_FILE_CACHE: dict[str, Path | None] = {}

# ── 全仓 name→[paths] 索引（⭐ 2026-11-01：**只换解析通路，⛔ 不换判据**）────────────
# 起因：A 段对**每一个** `file:line` 匹配都跑一次 `ROOT.rglob(name)`（原 `:104` 与 `_resolve`
# 各一处，**都不缓存这次遍历**）。实测同一份总账：`file:line` 匹配 2199 个（唯一名 480）、
# `file`-only 2194 个（唯一名 658）、两路并集唯一名 **905**、一次 `ROOT.rglob` **0.45 s**
# ⇒ 仅 A 段 ≈ **16.4 分钟**，而真正需要的只是 **905** 次查找。
# ⇒ 改一次性建索引后整跑 **2.2 s**（**440×**）。
# ⚠ 等价性**不是"看起来一样"**：判据是**逐字节 diff** —— 慢版 968 s 与快版 2.2 s 的 stdout
#   **sha256 相同**（`10b4fb13…`）；**负控**：滤掉 `_TABLE_HINT` 后 diff 当场红 ⇒ 判据非平凡。
# ⚠ 结构层：`rglob(name)` 把 name 当 **glob 模式**，索引按**字面**查 ⇒ 只有含 `[]?*` 的名字会分歧；
#   本总账 905 个唯一名里**含元字符的有 0 个** ⇒ 本例上两种查法是**同一个映射**。⛔ 不外推。
_IDX: dict[str, list[Path]] | None = None


def _index() -> dict[str, list[Path]]:
    """一次遍历，name → [path, ...]，**保持遍历序**（与 `rglob(name)` 命中序一致）。"""
    global _IDX
    if _IDX is None:
        idx: dict[str, list[Path]] = {}
        for x in ROOT.rglob("*"):
            s = str(x)
            if "__pycache__" in s or ".git" in s:
                continue
            idx.setdefault(x.name, []).append(x)
        _IDX = idx
    return _IDX


def _resolve(rel: str) -> Path | None:
    """把 backlog 里的**裸文件名**解析成真实路径。

    ⚠ 总账多数引用写的是 `scheduler.py:228`（**无目录前缀**），
    直接 `ROOT / rel` 会全部判「不存在」（首版就这样误报 55 处）。
    这里：先试相对路径，再按**文件名**全仓查找（唯一命中才算，多个命中取第一个并记歧义）。
    """
    if rel in _FILE_CACHE:
        return _FILE_CACHE[rel]
    p = ROOT / rel
    hit = p if p.exists() else None
    if hit is None:
        cands = _index().get(Path(rel).name, [])   # ⭐ 原来这里是一次全仓 rglob
        hit = cands[0] if cands else None
    _FILE_CACHE[rel] = hit
    return hit


# 只把「看起来是表名」的候选纳入检查 —— 否则列名(ann_date/cash_div)、
# 配置键(busy_timeout)、变量名都会混进来（首版 107 处里绝大多数是这类误报）。
_TABLE_HINT = re.compile(
    r"(^_)|(_daily$)|(_state$)|(_snapshot$)|(_pool$)|(_history$)|(_stats$)"
    r"|(^sim_)|(^obs)|(^exec_)|(^agent_)|(^news_)|(^macro)|(^factor_)|(^gate_)|(^strategy_)")


def main() -> int:
    if not BACKLOG.exists():
        print(f"总账不存在: {BACKLOG}")
        return 1
    text = BACKLOG.read_text(encoding="utf-8", errors="replace")

    # ── A. file:line ──
    missing_line, drift_line, ambiguous = [], [], []
    for m in RE_FILE_LINE.finditer(text):
        rel, ln = m.group(1), int(m.group(2))
        cands = _index().get(Path(rel).name, [])   # ⭐ 原来这里是一次全仓 rglob
        p = _resolve(rel)
        if p is None:
            missing_line.append((rel, ln))
            continue
        if len(cands) > 1:
            ambiguous.append((rel, ln, len(cands)))
        n = _line_count(p)
        if 0 < n < ln:
            drift_line.append((rel, ln, n, p.relative_to(ROOT).as_posix()))

    # ── C. file only ──
    missing_file = sorted({m.group(1) for m in RE_FILE_ONLY.finditer(text)
                           if _resolve(m.group(1)) is None})

    # ── B. 表名 ──
    tables = set()
    for db in ALL_DBS:
        try:
            c = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=60)
            tables |= {r[0] for r in c.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            c.close()
        except Exception as e:
            print(f"⚠ 无法读库 {db}: {e}")
    cand = {m.group(1) for m in RE_TABLE.finditer(text)}
    missing_table = sorted(t for t in cand
                           if t not in tables and _TABLE_HINT.search(t) and tables)

    out = {"missing_file_with_line": missing_line, "line_drift": drift_line,
           "missing_file": missing_file, "missing_table": missing_table}
    if "--json" in sys.argv:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0

    print("=" * 80)
    print(f"总账引用健康度   ({BACKLOG.name}, {len(text.splitlines())} 行)")
    print("=" * 80)

    print(f"\n[A] `file.py:LINE` 但**文件不存在** — {len(missing_line)} 处")
    for rel, ln in missing_line[:15]:
        print(f"    {rel}:{ln}")

    print(f"\n[A2] **行号漂移**(文件现在不足该行数) — {len(drift_line)} 处")
    # ⚠ drift_line 是 4 元组 (rel, ln, n, real_path) —— 早先这里解 3 个,
    # 一旦真有漂移就 ValueError（现为 0 处才没暴露）。
    for rel, ln, n, real in drift_line[:20]:
        print(f"    {rel}:{ln}  → 实际文件 {real} (现仅 {n} 行)")
    if ambiguous:
        print(f"\n[A3] **同名文件多处**(需人工确认指向) — {len(ambiguous)} 处")
        for rel, ln, k in ambiguous[:8]:
            print(f"    {rel}:{ln}  ({k} 个同名文件)")

    print(f"\n[C] `file.py` 但**文件不存在** — {len(missing_file)} 处")
    for f in missing_file[:15]:
        print(f"    {f}")

    print(f"\n[B] 反引号里的**表名候选**已不在库中 — {len(missing_table)} 处")
    for t in missing_table[:25]:
        print(f"    {t}")

    tot = len(missing_line) + len(drift_line) + len(missing_file) + len(missing_table)
    print("\n" + "=" * 80)
    print(f"⇒ 失效引用合计 {tot} 处  "
          + ("✅ 全部引用有效" if tot == 0 else "⚠ 这些条目的**证据可能已过期**, 复现前先核实"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
