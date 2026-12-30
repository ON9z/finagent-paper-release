# -*- coding: utf-8 -*-
"""Z154 · 附录 A #10（例句覆盖 105 / 其余 403，净 +0 / −15）→ 实测，并**留证两个真缺陷**。

## 数怎么来的（准则 32）
`_s210_leak_split_20261103.py` 当场打印：
  `[自证] 切分闭合 ✓ · 两半和 = 整体 (481/496) ✓`
  `[B] 例句串 ['券商','半导体','电子','非银金融','食品饮料'] · 覆盖 105 道；Q 104→P 104（+0） | 其余 403 道；Q 392→P 377（-15）`
⇒ 与附录 A 旧行逐字相同。

## ⚠⚠ 跑它时暴露了两个**真缺陷**（都已从备份逐字节还原，⛔ 无残留）
1. **`_s110l_k906_parity_20261102.md` 是多写者件**：基础读数由 `_s110l_k906_parity_readout` 写，
   §8.x 由 `_s210` **追加**。⇒ 重跑**基础**生成器会把追加段**整段抹掉**（实测 **260 → 129 行**）。
   已还原（逐字节一致，`### 8.4` 计数 = 1）。
2. **`_s210` 的「只追加」幂等判据被它自己的时间戳击败**：`already = pre.endswith(bb)`，
   而 `bb` 里含 `### 8.4 · 例句泄漏切分（{ts}）` ⇒ **重跑必然 `already=False`** ⇒ 追加**第二份**
   （实测 `_s110l` +705 B、`_prereg` +2490 B）。已还原（两份都逐字节一致）。
   ⚠ 这正是**判据恒假**那一族：它不是「偶尔失败」，是**每次重跑都失败**，而它每一秒都看起来在工作。

## 结论（写进 10 注）
这两份件**不可重跑**。要复核 ⇒ 只能在**临时副本**上跑，或读脚本自己的 stdout；
⛔ 不许把「重跑」当成幂等操作。

## 闸
① 附录 A 内 #10 行恰好 1 处。② 分类闭合 28。③ 孤立 LF 不变。
"""
from __future__ import annotations
import importlib.util, os, pathlib, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"


def main() -> int:
    s = importlib.util.spec_from_file_location(
        "z146", SRC / "_z146_appendixA_cost_fix_20261103.py")
    z = importlib.util.module_from_spec(s); s.loader.exec_module(z)

    # 还原核对：两份多写者件必须各自只剩 1 个 8.4 / 且与备份逐字节一致   ── 前置
    for cur, bak in (("_s110l_k906_parity_20261102.md", "_s110l_BEFORE2_20261103_1626.md"),
                     ("_prereg_s110o_student_contract_20261102.md", "_prereg_BEFORE_20261103_1626.md")):
        if (SRC / cur).read_bytes() != (SRC / bak).read_bytes():
            print("⛔ 前置：%s 与备份不一致 ⇒ 先还原再改论文" % cur); return 2
    L = (SRC / "_s110l_k906_parity_20261102.md").read_bytes().decode("utf-8").replace("\r\n", "\n").split("\n")
    if sum(1 for x in L if x.startswith("### 8.4")) != 1 or len(L) != 260:
        print("⛔ 前置：s110l 的 §8.4 计数 %d 或行数 %d 不对"
              % (sum(1 for x in L if x.startswith("### 8.4")), len(L))); return 2

    t = PAPER.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    hdr = [k for k, ln in enumerate(lines) if ln.startswith("| # | 数 | 类别 |")]
    end = [k for k, ln in enumerate(lines) if ln.startswith("⚠ **本表加总")]
    if len(hdr) != 1 or len(end) != 1:
        print("⛔ 闸① 表头/汇总锚点 %d/%d" % (len(hdr), len(end))); return 2
    lo, hi = hdr[0], end[0]
    idx = [i for i in range(lo, hi) if lines[i].startswith("| 10 |")]
    if len(idx) != 1:
        print("⛔ 闸① #10 在附录 A 内命中 %d 次 ≠ 1" % len(idx)); return 2
    lines[idx[0]] = ("| 10 | 例句覆盖 **105 道**（Q 104→P 104，净 **+0**）· 其余 **403 道**"
                     "（Q 392→P 377，净 **−15**）· 切分自证「两半和 = 整体 481/496」 | 净差 + 计数 |"
                     " `logs/tmp/_mc4/_s110l_k906_parity_20261102.md:248-255`（§8.4，`_s210` 追加）；"
                     "**本件 2026-11-03 16:25 重跑 `_s210` 的 stdout 逐字复现** | 508 | Q 臂（原样）/ P 臂（契约） |"
                     " ✅ 重跑（⚠ 在**备份保护下**，见 10 注） | **实测（见下方 10 注）** |")

    na = [k for k, ln in enumerate(lines) if ln.startswith("- **8 注（2026-11-03 16:2x）**")]
    if len(na) != 1:
        print("⛔ 闸① 「8 注」锚点命中 %d 次 ≠ 1" % len(na)); return 2
    lines.insert(na[0] + 1,
                 "- **10 注（2026-11-03 16:2x）**：① 数由 `_s210_leak_split_20261103.py` **当场打印**复现"
                 "（`覆盖 105 / Q 104→P 104(+0) / 其余 403 / Q 392→P 377(−15)`，另带自证「两半和 = 整体 481/496」）。"
                 "② ⚠⚠ **跑这一条时暴露了两个真缺陷，两份件均已逐字节还原**："
                 "**(a) `_s110l_k906_parity_20261102.md` 是多写者件** —— 基础读数 + `_s210` 追加的 §8.x；"
                 "重跑**基础**生成器会把追加段**整段抹掉**（实测 **260 → 129 行**）；"
                 "**(b) `_s210` 的「只追加」判据 `pre.endswith(bb)` 被块内的 `（{ts}）` 击败** ⇒ 重跑必然追加**第二份**"
                 "（实测 `_s110l` +705 B、`_prereg` +2490 B）。"
                 "⇒ ⛔ **这两份件不可重跑**：复核只能在**临时副本**上跑或读脚本 stdout；"
                 "⛔ 不许把「重跑一次」当成幂等操作。")

    out = "\r\n".join(lines)
    measured, relay = z.classify(lines)                                      # ── 闸②
    if len(measured) + len(relay) != 28:
        print("⛔ 闸② 分类未闭合 %d + %d" % (len(measured), len(relay))); return 2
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
    if lone1 != lone0:                                                       # ── 闸③
        print("⛔ 闸③ 孤立 LF %d → %d" % (lone0, lone1)); return 2
    b0 = PAPER.read_bytes()
    tmp = PAPER.with_suffix(".tmp"); tmp.write_bytes(out.encode("utf-8")); os.replace(tmp, PAPER)
    print("→ 附录 A #10 已改：%d → %d B · 实测 %d + 转述 %d"
          % (len(b0), PAPER.stat().st_size, len(measured), len(relay)))
    print("  实测：%s\n  转述：%s" % (" · ".join(measured), " · ".join(relay)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
