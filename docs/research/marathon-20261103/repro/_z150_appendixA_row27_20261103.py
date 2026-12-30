# -*- coding: utf-8 -*-
"""Z150 · 附录 A #27（语料 1212 行 / 1152 共享 / 402 段 / 0.25%）—— 能现算的现算，不能的**写明转引**。

## 现算（本件·零 API·只读盘上语料）
`logs/tmp/_mc4/magnet_corpus_v5_axes_20261026/tasks.jsonl` × `..._v6_distract_20261030/tasks.jsonl`
  · v5 **1212** 行 · v6 **1212** 行
  · **逐字节相同 1152** 行 · v5 独有 **60** · v6 独有 **60**（= META 里的 `n_new/n_drop 60`）
  ⇒ 与主稿 `docs/research-marathon-llm-lifecycle-20261102.md:242`（「共享 1152 行逐字节相同」）**逐字对上**。

## ⛔ 不现算的（保持转引，且**写清楚转引谁**）
`124 文件 → 402 段` 与 `n∈[1211,1215]`、`位移 ≤3 行 = 0.25%` 出自 **C11/C12 的复算**，
落在 `LIFECYCLE-MAP.md` §1.2 与 `research-marathon-llm-lifecycle-20261102.md:242,:266`。
本件**没有**重跑那个复算 ⇒ ⛔ 不把它写成实测。

## 顺带订正一处**指代不明**（⛔ 不是错数）
附录 #27 与 §2 面表第 4 行的出处都写「**主稿 :242、:266**」。仓里能叫「主稿」的至少三份
（`marathon-20261102/PROGRESS.md` / `research-marathon-llm-lifecycle-20261102.md` / 本论文）。
实测：那三串字（`0.25%` / `124 文件` / `1211,1215`）在 `marathon-20261102/PROGRESS.md` 里 **0 命中**，
而在 `research-marathon-llm-lifecycle-20261102.md:242,:266` **逐字都在** ⇒ 出处正确、**称呼**要写成文件名。

## 闸
① 附录 A 内 #27 行恰好 1 处（⛔ 全文 `| 27 |` 会命中别处，夹在表头/汇总之间）。② 现算值必须等于登记值。
③ 分类闭合 28。④ 孤立 LF 不变。⑤ §2 面表那一行的「主稿」串恰好 1 处。
"""
from __future__ import annotations
import importlib.util, json, os, pathlib, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
V5 = REPO / "logs" / "tmp" / "_mc4" / "magnet_corpus_v5_axes_20261026"
V6 = REPO / "logs" / "tmp" / "_mc4" / "magnet_corpus_v6_distract_20261030"
SRCNAME = "research-marathon-llm-lifecycle-20261102.md"


def measure() -> dict:
    la = [x for x in (V5 / "tasks.jsonl").read_bytes().split(b"\n") if x.strip()]
    lb = [x for x in (V6 / "tasks.jsonl").read_bytes().split(b"\n") if x.strip()]
    sa, sb = set(la), set(lb)
    m5 = json.loads((V5 / "META.json").read_text(encoding="utf-8"))
    m6 = json.loads((V6 / "META.json").read_text(encoding="utf-8"))
    return {"n5": len(la), "n6": len(lb), "shared": len(sa & sb),
            "only5": len(sa - sb), "only6": len(sb - sa),
            "meta5": m5.get("n_total"), "meta6": m6.get("n"),
            "new6": m6.get("n_new"), "drop6": m6.get("n_drop")}


def main() -> int:
    s = importlib.util.spec_from_file_location(
        "z146", SRC / "_z146_appendixA_cost_fix_20261103.py")
    z = importlib.util.module_from_spec(s); s.loader.exec_module(z)

    d = measure()
    print("现算：", d)
    if (d["n5"], d["n6"], d["shared"], d["only5"], d["only6"]) != (1212, 1212, 1152, 60, 60):   # ── 闸②
        print("⛔ 闸② 现算 %r ≠ 1212/1212/1152/60/60 ⇒ 事实变了，先查再改" % (d,)); return 2

    t = PAPER.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    hdr = [k for k, ln in enumerate(lines) if ln.startswith("| # | 数 | 类别 |")]
    end = [k for k, ln in enumerate(lines) if ln.startswith("⚠ **本表加总")]
    if len(hdr) != 1 or len(end) != 1:
        print("⛔ 闸① 表头/汇总锚点 %d/%d" % (len(hdr), len(end))); return 2
    lo, hi = hdr[0], end[0]
    idx = [i for i in range(lo, hi) if lines[i].startswith("| 27 |")]
    if len(idx) != 1:
        print("⛔ 闸① #27 在附录 A 内命中 %d 次 ≠ 1" % len(idx)); return 2
    i = idx[0]
    lines[i] = ("| 27 | 语料 v5/v6 **各 %d 行**、**逐字节相同 %d 行**（独有 %d / %d）"
                " —— **本件现算**；124 文件 → **402 段**；`n∈[1211,1215]`、位移 ≤3 行 = **0.25%%**"
                " —— **转引（⛔ 本件未重跑）** | 计数 |"
                " `logs/tmp/_mc4/magnet_corpus_v5_axes_20261026/tasks.jsonl` × "
                "`magnet_corpus_v6_distract_20261030/tasks.jsonl`（本件 2026-11-03 16:2x 现算；"
                "META 自报 n=%r/%r、n_new=%r、n_drop=%r）；段数/位移率见 `%s:242,266` → `LIFECYCLE-MAP.md` §1.2（C11/C12） |"
                " %d | — | ✅ 行数/共享行 · ❌ 段数/位移率 |"
                " 实测（**部分**：行数与共享行现算；段数/位移率仍转引，见 27 注） |"
                % (d["n5"], d["shared"], d["only5"], d["only6"], d["meta5"], d["meta6"],
                   d["new6"], d["drop6"], SRCNAME, d["n5"]))
    # 面表第 4 行：只把「主稿 :242、:266」换成文件名（⛔ 不动该行任何数）           ── 闸⑤
    face = [k for k, ln in enumerate(lines) if ln.startswith("| 4 | 语料/数据构建 |")]
    if len(face) != 1:
        print("⛔ 闸⑤ 面表第 4 行命中 %d 次 ≠ 1" % len(face)); return 2
    if lines[face[0]].count("（主稿 :242、:266）") != 1:
        print("⛔ 闸⑤ 面表第 4 行的「主稿」串命中 ≠ 1"); return 2
    lines[face[0]] = lines[face[0]].replace("（主稿 :242、:266）", "（`%s:242,266`）" % SRCNAME)

    # 27 注：挂在 14 注之后
    na = [k for k, ln in enumerate(lines) if ln.startswith("- **14 注（2026-11-03 16:1x）**")]
    if len(na) != 1:
        print("⛔ 闸① 「14 注」锚点命中 %d 次 ≠ 1" % len(na)); return 2
    lines.insert(na[0] + 1,
                 "- **27 注（2026-11-03 16:2x）**：本行是**部分实测** —— **行数 %d/%d 与共享 %d 行**由本件"
                 "**直接读两份 `tasks.jsonl`** 现算（且与两边 META 的 `n_new/n_drop = %r/%r` 对得上）；"
                 "而 **402 段**与 **0.25%%（3/1212）** 出自 **C11/C12 的复算**，本件**没有重跑** ⇒ ⛔ 不许当实测引用。"
                 "⚠ 另：原出处写「主稿 :242、:266」—— 那三串字在 `marathon-20261102/PROGRESS.md` 里 **0 命中**、"
                 "在 `%s` 里逐字都在 ⇒ 出处本来就对，**只是称呼不明**；现已改成文件名（面表第 4 行同改）。"
                 % (d["n5"], d["n6"], d["shared"], d["new6"], d["drop6"], SRCNAME))

    out = "\r\n".join(lines)
    measured, relay = z.classify(lines)                                      # ── 闸③
    if len(measured) + len(relay) != 28:
        print("⛔ 闸③ 分类未闭合 %d + %d" % (len(measured), len(relay))); return 2
    s2 = [k for k, ln in enumerate(lines) if ln.startswith("⚠ **本表加总")]
    if len(s2) != 1:
        print("⛔ 闸① 汇总行命中 %d 次 ≠ 1" % len(s2)); return 2
    s2 = s2[0]
    lines[s2] = ("⚠ **本表加总（由本件扫描状态列现算，⛔ 不沿用旧数字）：%d 行 = 实测 %d + 转述 %d**"
                 "（%d+%d=%d）。" % (28, len(measured), len(relay),
                                    len(measured), len(relay), 28))
    lines[s2 + 1] = ("- **实测 %d 行**（%s）可直接进稿；⚠ 其中 **#15 只有「计数」是实测，文字版本未核**；"
                     "⚠ **#27 只有「行数 / 共享行」是实测**，段数与 0.25%% 仍转引 C11/C12。"
                     % (len(measured), " · ".join(measured)))
    lines[s2 + 2] = ("- **转述 %d 行**（%s）在投稿前必须逐条重跑，或改写成「转引自 X、未复算」。"
                     % (len(relay), " · ".join(relay)))
    out = "\r\n".join(lines)

    lone0 = t.count("\n") - t.count("\r\n"); lone1 = out.count("\n") - out.count("\r\n")
    if lone1 != lone0:                                                       # ── 闸④
        print("⛔ 闸④ 孤立 LF %d → %d" % (lone0, lone1)); return 2
    b0 = PAPER.read_bytes()
    tmp = PAPER.with_suffix(".tmp"); tmp.write_bytes(out.encode("utf-8")); os.replace(tmp, PAPER)
    print("→ 附录 A #27 + 面表第 4 行出处已改：%d → %d B · 实测 %d + 转述 %d"
          % (len(b0), PAPER.stat().st_size, len(measured), len(relay)))
    print("  实测：%s\n  转述：%s" % (" · ".join(measured), " · ".join(relay)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
