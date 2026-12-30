# -*- coding: utf-8 -*-
"""账本 `A79` 点名要的产物：**三类决策页 glob 的并集清单**（每页一行 + 它的类别）。

⚠ 它存在的理由（审计 `AUDIT-S3.json` 的 `A79` 逐字）：「**并集动作无产物 ⇒ 不许 close**」，
而它要的形态是「三类 glob 的**并集清单**落盘（`docs/decision-pages-index.md` 之类），
每页一行 + 它的首个待裁 id」+ ⭐ **反向**（全仓搜出所有用 glob 找决策页的地方）。

⛔ 本脚本只**读** docs/ 与全仓文本，⛔ 不碰生产库、⛔ 不写被跟踪文件（只生成这个索引自己）。
"""
from __future__ import annotations

import glob
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
# ⚠⚠ 名字必须【不匹配三类 glob】—— 否则索引会把自己算进去（2026-09-27 我当场踩过一次：
#   叫 decision-pages-index.md 时它匹配 decision-*.md ⇒ ① 从 11 变 12）。
#   ⭐ 所以前置下划线： ⛔ 不以 decision 起头 ⇒ 三类都不匹配 ✓
OUT = ROOT / "docs" / "_decision-pages-index.md"

CLASSES = [
    ("①单数", "docs/decision-*.md"),
    ("②复数", "docs/decisions-*.md"),
    ("③pending", "docs/pending-decisions-*.md"),
]
# ⚠ 反向：会被误当「决策页全集」的 glob 形态（⚠ 命中的地方要人读一遍）
GLOB_RE = re.compile(r"glob\([^)]*(decision-\*|decisions-\*|pending-decisions-\*)", re.I)
SKIP = {".git", ".venv", "node_modules", "__pycache__", ".wigoloo_inspect", ".wigolo_inspect"}


def pages():
    out = {}
    for label, pat in CLASSES:
        for h in sorted(glob.glob(str(ROOT / pat))):
            out.setdefault(pathlib.Path(h).name, []).append(label)
    return out


def first_ids(path: pathlib.Path, k: int = 3):
    """⚠ 只从**头部 800 字**里找『A12 / #34 / W7 / 5a』这类 id token；⛔ 不猜。"""
    try:
        head = path.read_text(encoding="utf-8", errors="replace")[:800]
    except OSError:
        return None
    toks = re.findall(r"`([A-Z]{1,3}\d{1,3})`|`(#\d{1,3})`|`([A-Z]\d{1,2})`", head)
    flat = [a or b or c for a, b, c in toks]
    return flat[:k] if flat else []


def glob_sites():
    hits = []
    for p in ROOT.rglob("*"):
        if p.is_dir() or any(x in p.parts for x in SKIP):
            continue
        if p.suffix.lower() not in (".py", ".md", ".bat", ".ps1", ".json"):
            continue
        if p == OUT:
            continue
        try:
            t = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for i, l in enumerate(t.splitlines(), 1):
            if GLOB_RE.search(l):
                hits.append((p.relative_to(ROOT).as_posix(), i, l.strip()[:110]))
    return hits


def main() -> int:
    pg = pages()
    sites = glob_sites()
    lines = [
        "# 决策页索引（**三条 glob 的并集**）—— ⚠ ⛔ 不是「决策页全集」",
        "",
        "> ⭐ **生成物，⛔ 别手改** —— 由 `scripts/_gen_decision_index.py` 生成。",
        "> ⚠ 存在理由（账本 `A79`）：决策页的命名空间**分裂成多个类**，而**任何一个 glob 都只覆盖其中一类**",
        "> ⇒ 谁按单数 glob 找「待裁清单」，都会**静默漏掉**另外几类。",
        "> ⚠⚠ **2026-10-02 订正**：本节原写「决策页有**三个**命名类」—— ⭐ **实测不成立**：",
        "> 同域至少还有 `pending-one-word-*.md`（3 页）· `PENDING_TRADING.md` · 中文名 `待裁决*.txt`（3 份，",
        "> ⚠ 且**被 .gitignore 忽略** ⇒ 盘上有、仓里无）⇒ ⛔ **本索引只覆盖下面 `CLASSES` 列的那三条 glob**，",
        "> ⛔ **它不声称、也不构成「全集」**（⭐ 覆盖边界见第四节）。",
        "> ⭐ 复跑：`python -X utf8 scripts/_gen_decision_index.py`（⚠ **数会腐烂 ⇒ 写命令别写数字**）。",
        "",
        "## 一、并集清单（每页一行）",
        "",
        "| 页 | 属类 | 头部可见的 id token（⚠ 最多 3 个，⛔ 不是「首个待裁 id」——那个要人读） |",
        "|---|---|---|",
    ]
    for name in sorted(pg):
        ids = first_ids(ROOT / "docs" / name)
        if ids is None:
            shown = "⚠ 读不到"
        elif not ids:
            shown = "（头部 800 字无 id token）"
        else:
            shown = " · ".join("`%s`" % x for x in ids)
        lines.append("| `%s` | %s | %s |" % (name, "+".join(sorted(pg[name])), shown))
    lines += [
        "",
        "## 二、⭐ 反向：全仓用 glob 找决策页的地方",
        "",
        "⚠ **这一节才是本索引的重点** —— 上面的清单只解决「我给你一份全集」，",
        "而**这一节解决「下一个用 glob 的人不会再漏」**。",
        "",
    ]
    if sites:
        lines += ["| 文件 | 行 | 那一行 |", "|---|---|---|"]
        for f, n, l in sites:
            lines.append("| `%s` | %d | `%s` |" % (f, n, l.replace("|", "/")))
    else:
        lines.append("（未命中 —— ⚠ 若你确信有，请检查本脚本的 `GLOB_RE`）")
    lines += [
        "",
        "## 三、⚠ 已知的通路缺口（⛔ 只登记，⛔ 未修）",
        "",
        "- `tests/test_handoff_tables_are_rectangular.py:56` 逐字 `+ list(_ROOT.glob(\"docs/pending-decisions-*.md\"))`",
        "  ⇒ ⭐ 它**只 glob 第③类**，⛔ **不覆盖 `decision-*.md`（①）与 `decisions-*.md`（②）**。",
        "  ⚠ 那是**矩形性检查**（表格行没被撑坏）的目标文件集 ⇒ **① ② 两类页面今天不受它保护**。",
        "- ⚠ 本索引**只登记**这个缺口，⛔ **没有改那个测试**（改它 = 改守卫覆盖面 ⇒ 归用户/下一轮裁）。",
        "",
        "## 四、⚠ 覆盖边界（⭐ 本索引【不是】「决策页全集」）",
        "",
        "⛔ 第一节只覆盖 `CLASSES` 里那**三条 glob**。同一域里**不匹配它们**的页，本索引**不管**，例如：",
        "",
        "- `docs/pending-one-word-*.md` —— 「只需回一个词就能推进的条目」（2026-09-30 起，3 页）",
        "- `docs/PENDING_TRADING.md` —— 涉交易的待批改动队列",
        "- 中文名 `docs/待裁决*-*.txt`（3 份）—— ⚠ 实测**被 `.gitignore` 忽略** ⇒ **盘上有、仓里无**",
        "",
        "⚠ 本节是**人工列举**，会腐烂。⭐ 现算（⛔ 别信本页的数）：跑",
        "`python -X utf8 -c \"import glob;print(sorted(glob.glob('docs/*pending*.md')))\"`",
        "，把结果与第一节的并集**比差集** ⇒ 差集就是本索引没覆盖的 ✓",
        "",
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("✅ 已写 %s" % OUT.relative_to(ROOT))
    print("   并集 %d 页 · 反向 glob 命中 %d 处" % (len(pg), len(sites)))
    for label, pat in CLASSES:
        print("   %-10s %s = %d" % (label, pat, len(glob.glob(str(ROOT / pat)))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
