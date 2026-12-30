# -*- coding: utf-8 -*-
"""Z153 · 附录 A #8 / #9 / #17 从「转述（已核对文件）」改成**重跑生成器实测**。

## 为什么能改（准则 32：用产出它的那个函数）
`_s204_s110o_readout_20261103.py` 是**纯读者**（零 API · 零 GPU · 只读盘上件），
本件**直接重跑它**并把它的自报数与附录 A 逐条对：老师 **392→494（+102）**、学生 **491→481（−10）**、
等长负控 **+3 / +5**、契约题面 **494 / 481** —— **逐字复现**，且 `:115-117` 行号仍在原处。

## ⚠ 跑之前先修好一条**静默断链**（⛔ 改的不是生成器，是它声明要读的输入）
16:23 第一次重跑：`FileNotFoundError: logs/tmp/_mc4/_s110f_normclause_probe_20261102.py`。
该文件**只在 `repro/` 里**（08:32 同步后原位置就空了）⇒ 同一份缺失还打断
`_s205` / `_s206` / `_s210` / `_z13` **四个**生成器。本件把它按**逐字节相同的 repro 副本**放回
（sha256 `323919a5…`，两边一致），⛔ 未改内容一个字。

## ⚠⚠ 一个新发现：这份工件**逐字节不可复现**
重跑后 `diff`：**聚合数全同**，但样例表的**题号变了**（`hr5_tc_0073`→`hr5_tc_0072` 等）。
机制（读码）：`K = set(...)`、`CELL = [i for i in K ...]` ⇒ 迭代序随进程哈希随机；
样例取 `qonly[:7]` ⇒ **每次取到的 7 道不同**。
⇒ 论文引用它时：**只引聚合数**；若要引样例行，先 `sorted()` 再截断。

## 闸
① 附录 A 内 #8/#9/#17 各恰好 1 处。② 重跑输出里必须同时出现 +102 / −10 / +3 / +5 四个数。
③ 分类闭合 28。④ 孤立 LF 不变。
"""
from __future__ import annotations
import importlib.util, os, pathlib, re, subprocess, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
PROD = SRC / "_s204_s110o_readout_20261103.md"
GEN = SRC / "_s204_s110o_readout_20261103.py"
PY = r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"


def rerun() -> str:
    r = subprocess.run([PY, "-X", "utf8", str(GEN)], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise SystemExit("⛔ 生成器 rc=%d：%s" % (r.returncode, (r.stderr or "")[-600:]))
    return PROD.read_text(encoding="utf-8")


def main() -> int:
    s = importlib.util.spec_from_file_location(
        "z146", SRC / "_z146_appendixA_cost_fix_20261103.py")
    z = importlib.util.module_from_spec(s); s.loader.exec_module(z)

    md = rerun()
    lines_md = md.replace("\r\n", "\n").split("\n")
    want = ["| 老师（508 道） | 392 | **494**（+102） |", "| 学生（508 道） | 491 | **481**（-10） |",
            "| 等长占位负控 | — | 老师 +3 / 学生 +5 |"]
    for w in want:                                                          # ── 闸②
        if lines_md.count(w) != 1:
            print("⛔ 闸② 重跑产物里 `%s` 命中 %d 次 ≠ 1" % (w, lines_md.count(w))); return 2
    li = [k for k, ln in enumerate(lines_md) if ln == want[0]]
    if li != [114]:
        print("⚠ 注意：那三行现在在 %r（附录 A 引的是 :115-117）" % (li,))
    print("重跑复现：392→494(+102) · 491→481(-10) · 负控 +3/+5 · 行 %s" % (li,))

    t = PAPER.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    hdr = [k for k, ln in enumerate(lines) if ln.startswith("| # | 数 | 类别 |")]
    end = [k for k, ln in enumerate(lines) if ln.startswith("⚠ **本表加总")]
    if len(hdr) != 1 or len(end) != 1:
        print("⛔ 闸① 表头/汇总锚点 %d/%d" % (len(hdr), len(end))); return 2
    lo, hi = hdr[0], end[0]
    new = {
        "8": ("| 8 | 老师 **+102**（392→494）· 学生 **−10**（491→481）（契约，508 格） | 净差 |"
              " `_s204_s110o_readout_20261103.md:115-116`（**本件 2026-11-03 16:2x 重跑生成器**，逐字复现） |"
              " 508 | 学生 P 臂 / 老师 A→H 臂（见件） | ✅ 重跑生成器 | **实测（见下方 8 注）** |"),
        "9": ("| 9 | 长度负控 老师 **+3** / 学生 **+5** | 净差 |"
              " `_s204_s110o_readout_20261103.md:117`（同上重跑） | 508 | 等长占位臂（老师 I / 学生 Q） |"
              " ✅ 重跑生成器 | **实测** |"),
        "17": ("| 17 | **494 / 481**（契约题面，师 / 生） | N/M |"
               " `_s204_s110o_readout_20261103.md:115-116`（同上重跑） | 508 | 见 #8（同一批 508 格） |"
               " ✅ 重跑生成器 | **实测** |"),
    }
    for k, row in new.items():
        idx = [i for i in range(lo, hi) if lines[i].startswith("| %s |" % k)]
        if len(idx) != 1:                                                   # ── 闸①
            print("⛔ 闸① #%s 在附录 A 内命中 %d 次 ≠ 1" % (k, len(idx))); return 2
        lines[idx[0]] = row

    na = [k for k, ln in enumerate(lines) if ln.startswith("- **4 注（2026-11-03 16:2x）**")]
    if len(na) != 1:
        print("⛔ 闸① 「4 注」锚点命中 %d 次 ≠ 1" % len(na)); return 2
    lines.insert(na[0] + 1,
                 "- **8 注（2026-11-03 16:2x）**：① **口径**：#8/#9/#17 这三行由 `_s204_s110o_readout_20261103.py`"
                 " **当场重跑**产生，四个数（+102 / −10 / +3 / +5）与旧表**逐字相同**，引用的 `:115-117` 行号仍在原处。"
                 "② ⚠ **跑之前先修了一条静默断链**：该生成器声明要读 `logs/tmp/_mc4/_s110f_normclause_probe_20261102.py`，"
                 "而那份文件**只在 `repro/` 里**（同日 08:32 同步后原位置空了）⇒ 同一缺失还打断 `_s205`/`_s206`/`_s210`/`_z13` "
                 "四个生成器。已按**逐字节相同的 repro 副本**放回（sha256 `323919a5…` 两边一致），⛔ 内容一字未改。"
                 "③ ⚠⚠ **这份工件逐字节不可复现**：重跑后聚合数全同，但**样例表的题号变了** —— 机制读码为 "
                 "`K = set(...)` → `CELL = [i for i in K …]` → `qonly[:7]`，**set 迭代序随进程哈希随机**。"
                 "⇒ 论文**只许引聚合数**；若要引样例行，必须**先 `sorted()` 再截断**。")

    out = "\r\n".join(lines)
    measured, relay = z.classify(lines)                                      # ── 闸③
    if len(measured) + len(relay) != 28:
        print("⛔ 闸③ 分类未闭合 %d + %d" % (len(measured), len(relay))); return 2
    s2 = [k for k, ln in enumerate(lines) if ln.startswith("⚠ **本表加总")]
    if len(s2) != 1:
        print("⛔ 闸① 汇总行命中 %d 次 ≠ 1" % len(s2)); return 2
    s2 = s2[0]
    lines[s2] = ("⚠ **本表加总（由本件扫描状态列现算，⛔ 不沿用旧数字）：28 行 = 实测 %d + 转述 %d**"
                 "（%d+%d=28）。" % (len(measured), len(relay), len(measured), len(relay)))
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
    print("→ 附录 A #8/#9/#17 已改：%d → %d B · 实测 %d + 转述 %d"
          % (len(b0), PAPER.stat().st_size, len(measured), len(relay)))
    print("  实测：%s\n  转述：%s" % (" · ".join(measured), " · ".join(relay)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
