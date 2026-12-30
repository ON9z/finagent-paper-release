# -*- coding: utf-8 -*-
"""Z155 · 附录 A #28 / #25 —— **两条都不改判为实测**，而是把「为什么现在不能量」与「转引链有多深」写死。

## 为什么 #28 不能改判
主稿 `docs/research-marathon-llm-lifecycle-20261102.md:244` 写「224 题 acc 9.38% → 89.73%」，
而它自己那一层的来源 `docs/research/lifecycle-marathon-formalization-20261031.md:55` **逐字标着
「（A6 §9，⚠ **转述，未重跑**）」** ⇒ 论文若把主稿当出处，等于把**两级转引**当成一手。
⇒ 本行改成**把转引链写出来**（⛔ 仍标转述），并写明重跑条件：224 题 × 4 预算（k=16/24/32/48）的真解码，
⚠ GPU 满时不许起。

## 为什么 #25 不能整体改判
它的主张是**二元组 (8/8, 6/12)**，来自 `_agentB_deploy_20261101.py`；重跑它要**真的 `ollama run`**
（= 真跑一次推理）。本件现读 `nvidia-smi`：**总显存 8188 MiB**（与文献一致 ✅），但**此刻 GPU 利用率/占用**
是训练在跑 ⇒ ⛔ 不叠加推理作业。
⇒ 只把**能在不跑推理的前提下核到的那一半**标成「现读一致」，判决主体仍为转述。

## 闸
① 附录 A 内 #25 / #28 各恰好 1 处。② 现读显存 == 8188 MiB（⛔ 变了 ⇒ 先查）。③ 分类闭合 28。④ 孤立 LF 不变。
"""
from __future__ import annotations
import importlib.util, os, pathlib, re, subprocess, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
CHAIN = "docs/research/lifecycle-marathon-formalization-20261031.md"


def gpu() -> tuple[str, str, str]:
    r = subprocess.run(["nvidia-smi", "--query-gpu=memory.total,memory.used,utilization.gpu",
                        "--format=csv,noheader,nounits"], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("⛔ nvidia-smi 失败：%s" % (r.stderr or "")[:300])
    tot, used, util = [x.strip() for x in r.stdout.strip().split("\n")[0].split(",")]
    return tot, used, util


def main() -> int:
    s = importlib.util.spec_from_file_location(
        "z146", SRC / "_z146_appendixA_cost_fix_20261103.py")
    z = importlib.util.module_from_spec(s); s.loader.exec_module(z)

    tot, used, util = gpu()
    print("nvidia-smi：总 %s MiB · 已用 %s MiB · 利用率 %s%%" % (tot, used, util))
    if tot != "8188":                                                        # ── 闸②
        print("⛔ 闸② 现读总显存 %s MiB ≠ 8188 ⇒ 换了机器？先查" % tot); return 2

    # 转引链实证：那一行确实自己标着「转述，未重跑」
    ch = (REPO / CHAIN).read_text(encoding="utf-8")
    if "转述，未重跑" not in ch:
        print("⛔ 闸② 上游件里找不到「转述，未重跑」⇒ 转引链的前提变了"); return 2

    t = PAPER.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    hdr = [k for k, ln in enumerate(lines) if ln.startswith("| # | 数 | 类别 |")]
    end = [k for k, ln in enumerate(lines) if ln.startswith("⚠ **本表加总")]
    if len(hdr) != 1 or len(end) != 1:
        print("⛔ 闸① 表头/汇总锚点 %d/%d" % (len(hdr), len(end))); return 2
    lo, hi = hdr[0], end[0]
    new = {
        "25": ("| 25 | 部署 **8/8 · 6/12**；硬件 **8188 MiB**（总显存）· **87.5%%** | N/M |"
               " 部署：`_agentB_deploy_20261101.py`（rc=1 `DEPLOY_BROKEN`）· 硬件：主稿 `:106`（2026-11-01 读数） |"
               " 8 / 12 / — | — | ❌ 部署两腿**未跑**（`ollama run` = 真跑一次推理）·"
               " ✅ 总显存**本件 2026-11-03 16:2x 现读一致** | **转述**（见下方 25 注） |"),
        "28": ("| 28 | 解码 **9.38%% → 89.73%%**（k 16→48，224 题） | 率 |"
               " ⛔ **两级转引**：主稿 `:244` → `lifecycle-marathon-formalization-20261031.md:55`"
               "（该行自己逐字标「**转述，未重跑**」）→ A6 §9；逐 k 表见同件 `:1823` | 224 | k 16 / 48 |"
               " ❌ 无人重跑过 | **转述（转引链已核，⛔ 非一手）** |"),
    }
    for k, row in new.items():
        idx = [i for i in range(lo, hi) if lines[i].startswith("| %s |" % k)]
        if len(idx) != 1:                                                    # ── 闸①
            print("⛔ 闸① #%s 在附录 A 内命中 %d 次 ≠ 1" % (k, len(idx))); return 2
        lines[idx[0]] = row

    na = [k for k, ln in enumerate(lines) if ln.startswith("- **10 注（2026-11-03 16:2x）**")]
    if len(na) != 1:
        print("⛔ 闸① 「10 注」锚点命中 %d 次 ≠ 1" % len(na)); return 2
    lines.insert(na[0] + 1,
                 "- **25 注（2026-11-03 16:2x）**：本条**仍是转述** —— 它的主张是二元组 **(8/8, 6/12)**，"
                 "要重跑就得真的 `ollama run`（= 起一次推理）。本件现读 `nvidia-smi`：总显存 **%s MiB** ✅ 与文献一致、"
                 "而此刻 **GPU 利用率 %s%% / 已用 %s MiB** 是 v7 训练在跑 ⇒ ⛔ 不叠加。"
                 "⭐ 复跑条件：训练结束后、且先用 `_agentB_deploy_20261101.py` 的**只读腿**（不跑推理那一半）核 6/12。"
                 % (tot, util, used))
    lines.insert(na[0] + 2,
                 "- **28 注（2026-11-03 16:2x）**：⚠⚠ 这条是**两级转引**，本件已把链子核出来："
                 "论文引的主稿 `:244` 自己不是一手 —— 它的上一层 `%s:55` **逐字写着**「（A6 §9，⚠ **转述，未重跑**）」。"
                 "⇒ 论文若只写「主稿 :244」，读者会把它读成实测。⭐ 重跑条件（⛔ 现在不行，GPU 满）："
                 "224 题 × 4 个预算（k=16/24/32/48）各跑一遍，产出逐 k 的 `通过数/224`，再与本行比对。" % CHAIN)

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
                     "⚠ 其中 **#28 是两级转引**（上游自己标着「转述，未重跑」）。"
                     % (len(relay), " · ".join(relay)))
    out = "\r\n".join(lines)

    lone0 = t.count("\n") - t.count("\r\n"); lone1 = out.count("\n") - out.count("\r\n")
    if lone1 != lone0:                                                       # ── 闸④
        print("⛔ 闸④ 孤立 LF %d → %d" % (lone0, lone1)); return 2
    b0 = PAPER.read_bytes()
    tmp = PAPER.with_suffix(".tmp"); tmp.write_bytes(out.encode("utf-8")); os.replace(tmp, PAPER)
    print("→ 附录 A #25/#28 已改：%d → %d B · 实测 %d + 转述 %d"
          % (len(b0), PAPER.stat().st_size, len(measured), len(relay)))
    print("  实测：%s\n  转述：%s" % (" · ".join(measured), " · ".join(relay)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
