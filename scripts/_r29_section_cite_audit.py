# -*- coding: utf-8 -*-
r"""轮 29 · 设计文档【章节号引用】审计（只读、可复跑）。

## 病灶（用户 item 2「所有设计文档可能存在问题」的一个可机械执行面）

代码/测试按 **`docs/<doc>.md §N`** 引设计文档（并在括号里写上它以为那一节是什么），
形如 `spec: docs/dynamic-constraint-evolution.md §7 (L2 约束本体)`。
⚠ 文档一旦**重排章节 / 插一节 / 拆并**，`§N` 会**静默指到别的节** ——
与「裸行号引用」同病（见 [[work-style-citation-needs-symbol-not-line]]），
而**唯一能自动抓到的信号**就是：代码写的括号标签，与文档该节标题是否还对得上。

## 判据（三类，⚠ 三值不是二值）

  ① `章节缺失`：文档里找不到编号 `N` 的标题 ⇒ **引用已断**（必红）
  ② `标签不符`：找到 `§N`，但标题文本与代码括号里的标签**无词元重叠** ⇒ 疑似指错地方（必红）
  ③ `无标签`：引用只写 `§N` 不写标签 ⇒ ⭐ **无从核**（⚠ 本器**不判它对错**，只列出来）

⚠ 词元重叠口径：把标题与标签都按非字母数字汉字切分，取【长度>=2 的 token】求交集。
⚠ 标题里的 `修正 #5`、括号补充等噪声 token 不参与（只要求【交集非空】即算对上，
   ⛔ 本器不判「意思对不对」—— 那是人读的事）。

## ⛔ 本器只报不改
"""
from __future__ import annotations

import collections
import pathlib
import re
import subprocess

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
SCAN_DIRS = ["src", "scripts", "tests", ".claude", ".githooks"]

CITE = re.compile(
    r"(?P<doc>docs/[A-Za-z0-9_./\-]+\.md)"
    r"[^\n]{0,40}?"
    # ⚠ `(?:-[a-z])?` = 破折号后缀。本仓有 `## 2-c xxx` 这种编号（`PLAN-TICK-NET-FIX.md`），
    #   ⛔ 不加这截会把 `§2-c` 读成 `§2` ⇒ 指到**另一节**（`## 2. 两处改单`）★ 2026-10-02 自捉
    r"§\s*(?P<sec>\d+(?:\.\d+)*(?:-[a-z])?)"
    r"(?:\s*[（(]\s*(?P<label>[^）)\n]{2,48})\s*[）)])?")

TOK = re.compile(r"[A-Za-z][A-Za-z0-9_]{1,}|[\u4e00-\u9fff]{2,}")
NOISE = {"修正", "新增", "重构", "见", "复用", "背景", "铁律", "框架", "规格",
         "docs", "spec", "L1", "L2", "L3", "L4", "L0"}


def tokens(s: str) -> set[str]:
    out = set()
    for t in TOK.findall(s or ""):
        if t in NOISE or t.isdigit():
            continue
        if re.fullmatch(r"L[0-4]", t):
            continue
        out.add(t)
    return out


def headings(text: str) -> dict[str, str]:
    """编号 -> 标题全文。

    ⚠ 本轮自捉的两个盲区（原版只认 `#{1,6} N.` ⇒ 把两种【合法】编号读成「缺失」）：
      ① **有序列表项**被当章节引：`factor-composite-framework.md §5.4` 在文档里是 `§5` 下的
         第 **④** 条（`4. **成本/容量附条件**`）⇒ 要把 `N.` 列表项也收进来，键记成 `父.序`。
      ② **破折号编号**：`PLAN-TICK-NET-FIX.md §2-c` 的标题是 `## 2-c …` ⇒ 正则要收 `N-x`。
    """
    h = {}
    # ① 破折号编号：`## 2-c xxx`（⚠ 必须【真的有横杠】才认 —— 我上一版写成 `[A-Za-z]?`，
    #    结果把 `## 7. L2 约束本体` 的 `L` 当成后缀字母 ⇒ 键变 `7-l`，三条原本相符的一起塌红）
    for m in re.finditer(r"^#{1,6}\s*§?\s*(\d+)\s*-\s*([A-Za-z])\b\s*[.、]?\s*(.*)$", text, re.M):
        h.setdefault("%s-%s" % (m.group(1), m.group(2).lower()), m.group(3).strip())
    # ② 常规标题：`## 7. xxx` / `## 7 xxx` / `### 4.1 xxx`（⚠ 也容忍标题里自带 `§`）
    for m in re.finditer(r"^#{1,6}\s*§?\s*(\d+(?:\.\d+)*)\s*[.、]?\s+(.*)$", text, re.M):
        h.setdefault(m.group(1), m.group(2).strip())
    # ③ 有序列表项：`N. **标题**` ⇒ 记成 <最近标题编号>.<N>（本仓把 §5 的第 ④ 条引成 `§5.4`）
    cur = ""
    for m in re.finditer(r"^#{1,6}\s*§?\s*(\d+(?:\.\d+)*)\s*[.、]?\s+.*$|^[ \t]{0,3}(\d+)[.、]\s+(.{2,80})$",
                         text, re.M):
        if m.group(1):
            cur = m.group(1)
        elif m.group(2) and cur:
            h.setdefault("%s.%s" % (cur, m.group(2)), m.group(3).strip())
    return h


def main() -> int:
    files = subprocess.run(["git", "ls-files"] + [d + "/**/*" for d in SCAN_DIRS],
                           cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    files = [f for f in files if pathlib.Path(f).suffix in (".py", ".md", ".json", ".sh", ".bat")]
    # ⛔ 生成物不许落在它自己扫描的命名空间里（本仓已记过的坑）：本器搬进 `scripts/` 后被自己扫到 ——
    #    本文件的 **docstring 里逐字写着一条 `docs/dynamic-constraint-evolution.md §7 (...)` 示例**，
    #    不自排除的话分母会 19→20、并多出一条指向本器的假引用。⇒ 自排除 `_r29_*`。
    files = [f for f in files if not pathlib.Path(f).name.startswith("_r29_")]
    assert len(files) > 200, "⛔ 扫描面只有 %d 个文件 ⇒ 通路坏了，停手" % len(files)

    found = []           # (文件, 行号, doc, sec, label)
    for f in files:
        try:
            txt = (ROOT / f).read_bytes().decode("utf-8", "ignore")
        except OSError:
            continue
        for i, line in enumerate(txt.splitlines(), 1):
            for m in CITE.finditer(line):
                found.append((f, i, m.group("doc"), m.group("sec"),
                              (m.group("label") or "").strip()))
    assert found, "⛔ 一条 `docs/*.md §N` 引用都没扫到 ⇒ 通路坏了"

    # ── ⭐ 喂靶自证（已知好 + 已知坏各喂一遍；⛔ 不喂就不许报数）──────────────────
    _h7 = headings((ROOT / "docs/dynamic-constraint-evolution.md").read_bytes().decode("utf-8", "ignore"))
    assert "7" in _h7 and "L2 约束本体" in _h7["7"], "⛔ 喂靶失败: §7"
    assert "8" in _h7 and "六关" in _h7["8"], "⛔ 喂靶失败: §8"
    _h5 = headings((ROOT / "docs/factor-composite-framework.md").read_bytes().decode("utf-8", "ignore"))
    assert "5.4" in _h5 and "成本/容量附条件" in _h5["5.4"], "⛔ 喂靶失败: §5.4（列表项编号）"
    assert "0" in _h5 and "本体" in _h5["0"], "⛔ 喂靶失败: §0"
    assert "999" not in _h5, "⛔ 喂靶失败: 不存在的编号被判存在 ⇒ 判据恒真"
    print("✅ 喂靶: §7/§8/§5.4(列表项)/§0 均解析到正确文本 · 不存在的 §999 判为缺 ✓")

    # ⛔ 先打【分母】
    print("=" * 96)
    print("分母: 扫描文件 %d · 命中 `docs/*.md §N` 引用 %d 条 · 涉及文档 %d 份"
          % (len(files), len(found), len({x[2] for x in found})))
    print("=" * 96)

    hcache: dict[str, dict[str, str]] = {}
    buckets = collections.OrderedDict([("章节缺失", []), ("标签不符", []), ("标签相符", []), ("无标签", [])])
    for f, i, doc, sec, label in found:
        p = ROOT / doc
        if not p.is_file():
            buckets["章节缺失"].append((f, i, doc, sec, label, "⛔ 文档文件不存在"))
            continue
        if doc not in hcache:
            hcache[doc] = headings(p.read_bytes().decode("utf-8", "ignore"))
        hs = hcache[doc]
        if sec not in hs:
            buckets["章节缺失"].append((f, i, doc, sec, label, "该编号无标题"))
            continue
        if not label:
            buckets["无标签"].append((f, i, doc, sec, label, hs[sec][:44]))
            continue
        inter = tokens(label) & tokens(hs[sec])
        if inter:
            buckets["标签相符"].append((f, i, doc, sec, label, hs[sec][:44]))
        else:
            buckets["标签不符"].append((f, i, doc, sec, label, "§%s 标题= %s" % (sec, hs[sec][:52])))

    for k, v in buckets.items():
        print("\n## %s：%d 条" % (k, len(v)))
        for f, i, doc, sec, label, extra in v:
            print("   %-46s:%-4d  %s §%-4s (%s)  %s"
                  % (f, i, pathlib.Path(doc).name, sec, label, extra[:60]))

    # ── ② 面更宽：代码里提到的【任何】 docs/**.md 路径，文件还在不在 ─────────────
    ANY = re.compile(r"docs/[A-Za-z0-9_./\-]+\.md")
    seen: dict[str, list[str]] = collections.OrderedDict()
    for f in files:
        try:
            txt = (ROOT / f).read_bytes().decode("utf-8", "ignore")
        except OSError:
            continue
        for i, line in enumerate(txt.splitlines(), 1):
            for m in ANY.finditer(line):
                seen.setdefault(m.group(0), []).append("%s:%d" % (f, i))
    missing = {d: w for d, w in seen.items() if not (ROOT / d).is_file()}
    # ⭐ 2026-10-02 补：**在磁盘上 ≠ 在 git 里**。一个路径可以【存在但未被跟踪】
    #   （`docs/handoff-20260925/` 被 .gitignore 整目录忽略）⇒ 新克隆/清理后该引用就断，
    #   而「文件存在性」这条路**永远看不见它**。⇒ 加第二问。
    tracked_set = set(subprocess.run(["git", "ls-files", "docs/"], cwd=ROOT,
                                     capture_output=True, text=True, check=True).stdout.splitlines())
    untracked = {d: w for d, w in seen.items()
                 if (ROOT / d).is_file() and d not in tracked_set}
    print("\n" + "=" * 96)
    print("② 代码提到的 `docs/**.md` 路径：%d 个不同路径（分母）· 磁盘缺失 = %d · ⚠ 在盘但【未被 git 跟踪】= %d"
          % (len(seen), len(missing), len(untracked)))
    print("=" * 96)
    assert len(seen) > 5, "⛔ 只提到 %d 个路径 ⇒ 通路坏了" % len(seen)
    for d, w in sorted(missing.items()):
        print("   ⛔ 磁盘上缺 %-58s  被 %d 处引用（首: %s）" % (d, len(w), w[0]))
    for d, w in sorted(untracked.items()):
        print("   ⚠ 未跟踪   %-58s  被 %d 处引用（首: %s）" % (d, len(w), w[0]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
