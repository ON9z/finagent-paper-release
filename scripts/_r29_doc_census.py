# -*- coding: utf-8 -*-
r"""轮 29 · 设计文档普查（只读、可复跑）—— 回答用户 item 2 的「分类」这一步。

## 口径（⚠ 全部可在输出里回溯，⛔ 不写死数字）

对 `docs/*.md`（顶层，⛔ 不含子目录）每一份，机械量三个量：
  ① **代码引用数** `n_code`：其 `docs/<name>` 出现在 `src/ scripts/ tests/ .githooks/` 里的**文件数**
  ② **文档被引数** `n_doc`：其 basename 出现在**其它** `docs/*.md` 里的**文件数**
  ③ **被账本引用** `in_ledger`：basename 是否出现在 `docs/backlog-master-20260917.md`

分类**只按文件名**（⚠ 可回溯、⛔ 不用内容判类——内容判类会引入我的偏好）：
  `decision-*` / `decisions-*` → 裁决页
  `design-*` / `*-design-*` / `DESIGN-*` / `ARCHITECTURE*` / `*-spec*` / `*-plan*` → 设计/规格
  `evidence-*` / `audit-*` / `*audit*` / `*-report*` / `*-probe*` → 证据/审计
  `HANDOFF*` / `*HANDOFF*` / `AUTONOMOUS-BRIEF*` / `ACTIONABLE*` / `STALL*` / `W*HANDOFF*` → 交接/状态
  `decision-pages-index` / `*-index*` / `*map*` / `*inventory*` / `capability-map` → 索引/地图
  其它 → 未分类

## ⛔ 本器只报不改（不删、不改文档、不动账本）
"""
from __future__ import annotations

import collections
import pathlib
import re
import subprocess

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DOCS = ROOT / "docs"
CODE_DIRS = ["src", "scripts", "tests", ".githooks"]
LEDGER = "backlog-master-20260917.md"


def tracked(pat: str) -> list[str]:
    out = subprocess.run(["git", "ls-files", pat], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    return [l for l in out.splitlines() if l.strip()]


def category(name: str) -> str:
    n = name.lower()
    if n.startswith("decision-") or n.startswith("decisions-"):
        return "裁决页"
    if (n.startswith("design-") or "-design-" in n or n.startswith("design-")
            or n.startswith("architecture") or "-spec" in n or n.endswith("-plan.md")):
        return "设计/规格"
    if (n.startswith("evidence-") or n.startswith("audit-") or "audit" in n
            or "-report" in n or "-probe" in n):
        return "证据/审计"
    if ("handoff" in n or n.startswith("autonomous-brief") or n.startswith("actionable")
            or n.startswith("stall") or n.startswith("open-for-you")):
        return "交接/状态"
    if ("index" in n or "-map" in n or "map-" in n or "inventory" in n
            or n.startswith("capability")):
        return "索引/地图"
    return "未分类"


def main() -> int:
    # ⛔ 先声明【分母】，塌了要看得见（否则分子塌了看着像成功）
    # ⚠ 真伤（本轮自捉）：`git ls-files docs/*.md` 的 `*` **跨 `/`** ⇒ 会把
    #   `docs/anchor/handoff/NNNNNN.md` 全部卷进来（639 vs 真值 187）；且纯数字 stem
    #   （`000001`）做子串匹配命中的是**股票代码** ⇒ n_code 是假阳性。
    #   ⇒ 两处收紧：① 只要 `docs/` 下【一层】；② 引用模式必须是 `<stem>.md` 或 `docs/<stem>`。
    all_docs = tracked("docs/*.md")
    docs = [d for d in all_docs if d.count("/") == 1]
    assert len(docs) > 100, "⛔ docs/ 顶层只有 %d 份 ⇒ 通路坏了，停手" % len(docs)

    code_text = {}
    for cd in CODE_DIRS:
        for f in tracked(cd + "/**/*"):
            # ⛔ 生成物不许落在它自己扫描的命名空间里：本器搬进 `scripts/` 后，`LEDGER` 常量
            #    （`backlog-master-20260917.md`）会被自己当成一次「代码引用」⇒ 自排除 `_r29_*`。
            if pathlib.Path(f).name.startswith("_r29_"):
                continue
            p = ROOT / f
            if not p.is_file():
                continue
            try:
                code_text[f] = p.read_bytes().decode("utf-8", "ignore")
            except OSError:
                pass
    # .claude 下的 skill/hook 也算「代码说自己引用它」
    for f in tracked(".claude/**/*"):
        p = ROOT / f
        if p.is_file() and p.suffix in (".md", ".py", ".json", ".sh", ".bat"):
            try:
                code_text[f] = p.read_bytes().decode("utf-8", "ignore")
            except OSError:
                pass
    assert len(code_text) > 100, "⛔ 代码/钩子文件只有 %d ⇒ 通路坏了" % len(code_text)

    doc_text = {}
    for f in docs:
        try:
            doc_text[f] = (ROOT / f).read_bytes().decode("utf-8", "ignore")
        except OSError:
            pass
    assert len(doc_text) == len(docs)

    rows = []
    for f in docs:
        base = pathlib.Path(f).name
        stem = base[:-3]
        # ① 代码引用：⛔ 不许裸子串（`000001` 会命中股票代码）⇒ 必须是 `<stem>.md` 或 `docs/<stem>`
        pat = re.compile(r"%s\.md|docs/%s(?![\w-])" % (re.escape(stem), re.escape(stem)))
        n_code = sum(1 for t in code_text.values() if pat.search(t))
        # ② 文档被引：同上口径（`<stem>.md` 或 `docs/<stem>`）
        n_doc = sum(1 for k, t in doc_text.items() if k != f and pat.search(t))
        in_ledger = bool(pat.search(doc_text.get("docs/" + LEDGER, "")))
        rows.append({"doc": f, "cat": category(base), "n_code": n_code,
                     "n_doc": n_doc, "ledger": in_ledger, "bytes": len(doc_text[f])})

    print("=" * 100)
    print("分母: docs/*.md = %d 份 · 代码/钩子文件 = %d 份" % (len(docs), len(code_text)))
    print("=" * 100)

    print("\n## A) 分类分布（按文件名）")
    c = collections.Counter(r["cat"] for r in rows)
    for k, v in c.most_common():
        print("   %-10s %3d" % (k, v))
    print("   合计       %3d" % sum(c.values()))

    print("\n## B) 被代码引用 >= 2 的『权威文档』（按 n_code 降序）")
    auth = sorted([r for r in rows if r["n_code"] >= 2], key=lambda r: -r["n_code"])
    print("   共 %d 份；分母=%d ⇒ ⛔ 若为 0 则通路坏了" % (len(auth), len(docs)))
    for r in auth:
        print("   n_code=%-3d n_doc=%-3d ledger=%-5s %-9s %s"
              % (r["n_code"], r["n_doc"], r["ledger"], r["cat"], r["doc"]))

    print("\n## C) 零代码引用【且】零文档被引 = 『孤岛』（无人引用的权威？）")
    iso = [r for r in rows if r["n_code"] == 0 and r["n_doc"] == 0 and not r["ledger"]]
    print("   共 %d 份（分母 %d = %.1f%%）" % (len(iso), len(docs), 100.0 * len(iso) / len(docs)))
    for r in iso[:40]:
        print("   %-9s %6d B  %s" % (r["cat"], r["bytes"], r["doc"]))
    if len(iso) > 40:
        print("   …（余 %d 份）" % (len(iso) - 40))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
