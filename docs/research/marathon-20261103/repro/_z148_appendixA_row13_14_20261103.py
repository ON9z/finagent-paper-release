# -*- coding: utf-8 -*-
"""Z148 · 附录 A #13 改成**复算实测**；#14 写明「为什么现在跑不了」并留可跑的窗口。

## #13（老师三票不一致 95/906）
从**冻结工件** `logs/holdout/tc1095_run_20261026/deepseek-flash_teacher.json` 的 `ok_votes`
× `K_SET_906_20261026.json` 的 `ids` **当场复算**：不一致 **95/906 = 10.49%**、三票全对 **714/906**、
全 1095 不一致 **131/1095 = 11.96%** —— 与主稿 `PROGRESS.md:2682-2683` **逐字相同**（三条都对上）。
⚠ 状态写「实测（复算，⛔ 未重跑 API）」：复算的是**盘上那一次三票运行**，⛔ 不是新跑一次 API。

## #14（同 prompt 地板 64/696 = 9.20%）
它要**同一批 696 题**在**间隔 14 分钟**再跑一次老师 ⇒ 是**两次 API**、696×2 次调用。
⚠ 现在是工作日峰时窗（14:00–18:00）⇒ ⛔ 不出网。故本行**保持「转述」**，只把
「为什么现在不能跑 / 什么时候能跑 / 要花什么」写清楚（⛔ 不把「没跑」写成「跑不了」）。

## 准则 32
所有数由本件**现读工件**后注入；表下汇总由 `_z146.classify()` 同一函数重算。
## 闸 ①锚点各 1 处 ②分类闭合 28 ③孤立 LF 不变 ④tmp+os.replace
"""
from __future__ import annotations
import importlib.util, json, os, pathlib, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
H = REPO / "logs" / "holdout" / "tc1095_run_20261026"


def load_z146():
    s = importlib.util.spec_from_file_location(
        "z146", SRC / "_z146_appendixA_cost_fix_20261103.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def measure() -> dict:
    recs = json.loads((H / "deepseek-flash_teacher.json").read_text(encoding="utf-8"))["recs"]
    ids = json.loads((H / "K_SET_906_20261026.json").read_text(encoding="utf-8"))["ids"]
    R = {r["id"]: r for r in recs}
    dis = lambda v: len(set(v)) > 1
    d = {
        "k_n": len(ids),
        "k_dis": sum(1 for i in ids if dis(R[i]["ok_votes"])),
        "k_all3": sum(1 for i in ids if len(R[i]["ok_votes"]) == 3 and all(R[i]["ok_votes"])),
        "a_n": len(recs),
        "a_dis": sum(1 for r in recs if dis(r["ok_votes"])),
    }
    return d


def main() -> int:
    z = load_z146()
    d = measure()
    print("现算：", d)
    # 双向夹逼：复算必须**同时**命中主稿登记的三条数（任何一条不符 ⇒ 不写）
    if (d["k_n"], d["k_dis"], d["k_all3"], d["a_n"], d["a_dis"]) != (906, 95, 714, 1095, 131):
        print("⛔ 闸③ 复算 %r ≠ 主稿登记的 (906, 95, 714, 1095, 131) ⇒ 不写" % (d,)); return 2

    t = PAPER.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    # ⚠ 全文**别的表**也有 `| 13 |`（实测 5 处）⇒ 扫描必须夹在附录 A 表头与汇总行之间。
    hdr = [k for k, ln in enumerate(lines) if ln.startswith("| # | 数 | 类别 |")]
    end = [k for k, ln in enumerate(lines) if ln.startswith("⚠ **本表加总")]
    if len(hdr) != 1 or len(end) != 1:
        print("⛔ 闸① 附录 A 表头/汇总锚点 %d/%d ≠ 1" % (len(hdr), len(end))); return 2
    lo, hi = hdr[0], end[0]
    idx = [i for i in range(lo, hi) if lines[i].startswith("| 13 |")]
    if len(idx) != 1:
        print("⛔ 闸① #13 在附录 A 内命中 %d 次 ≠ 1" % len(idx)); return 2
    i = idx[0]
    kp = 100.0 * d["k_dis"] / d["k_n"]; ka = 100.0 * d["k_all3"] / d["k_n"]; ap = 100.0 * d["a_dis"] / d["a_n"]
    lines[i] = ("| 13 | 老师三票不一致 **%d/%d = %.2f%%**（三票全对 **%d/%d = %.2f%%**）· "
                "全 %d 题不一致 **%d/%d = %.2f%%** | N/M 票 | `logs/holdout/tc1095_run_20261026/"
                "deepseek-flash_teacher.json` 的 `ok_votes` × `K_SET_906_20261026.json`｜本件 2026-11-03 16:1x 复算 |"
                " %d / %d | 三票 / T=0 | ✅ 复算（⛔ 未重跑 API） | **实测（复算，非重跑）** |"
                % (d["k_dis"], d["k_n"], kp, d["k_all3"], d["k_n"], ka,
                   d["a_n"], d["a_dis"], d["a_n"], ap, d["k_n"], d["a_n"]))

    idx14 = [i for i in range(lo, hi) if lines[i].startswith("| 14 |")]
    if len(idx14) != 1:
        print("⛔ 闸① #14 在附录 A 内命中 %d 次 ≠ 1" % len(idx14)); return 2
    j = idx14[0]
    old14 = lines[j]
    lines[j] = (old14[:-2] + " **转述（⛔ 现在跑不了，见下方 14 注）** |") if old14.endswith(" |") else old14

    na = [k for k, ln in enumerate(lines) if ln.startswith("- **26 注（2026-11-03 16:1x）**")]
    if len(na) != 1:
        print("⛔ 闸① 「26 注」锚点命中 %d 次 ≠ 1" % len(na)); return 2
    lines.insert(na[0] + 1,
                 "- **13 注（2026-11-03 16:1x）**：本条是**复算**，⛔ 不是重跑 —— 复算的对象是"
                 "盘上 2026-10-26 那一次三票运行；三条数（%d/%d、%d/%d、%d/%d）与主稿 `PROGRESS.md:2682-2683`"
                 "**逐字相同**。⚠ 但这**只证明「主稿抄得对」**，不证明「今天再跑还是 10.49%%」——"
                 "那要新跑 API，见 14 注。"
                 % (d["k_dis"], d["k_n"], d["k_all3"], d["k_n"], d["a_dis"], d["a_n"]))
    lines.insert(na[0] + 2,
                 "- **14 注（2026-11-03 16:1x）**：`64/696 = 9.20%` 要**同一批 696 题、间隔 14 分钟再跑一次老师**"
                 "⇒ 两次 API、共 1392 次调用。⚠ 本件写于**工作日峰时窗**（14:00–18:00）⇒ ⛔ 不出网，"
                 "故本行**保持「转述」**。⭐ 可跑窗口 = **18:00 之后**；⚠ 若要跑，必须先冻结「哪些 696 题、"
                 "两次间隔、判据」再跑（⛔ 不许跑完再挑）。⛔ 在此之前，正文引用它必须写「转引自主稿、未复算」。")

    out = "\r\n".join(lines)
    measured, relay = z.classify(lines)
    if len(measured) + len(relay) != 28:
        print("⛔ 闸② 分类未闭合 %d + %d" % (len(measured), len(relay))); return 2
    s = [k for k, ln in enumerate(lines) if ln.startswith("⚠ **本表加总")]
    if len(s) != 1:
        print("⛔ 闸① 汇总行命中 %d 次 ≠ 1" % len(s)); return 2
    s = s[0]
    lines[s] = ("⚠ **本表加总（由本件扫描状态列现算，⛔ 不沿用旧数字）：%d 行 = 实测 %d + 转述 %d**"
                "（%d+%d=%d）。" % (len(measured) + len(relay), len(measured), len(relay),
                                   len(measured), len(relay), len(measured) + len(relay)))
    lines[s + 1] = ("- **实测 %d 行**（%s）可直接进稿；⚠ 其中 **#15 只有「计数」是实测，文字版本未核**。"
                    % (len(measured), " · ".join(measured)))
    lines[s + 2] = ("- **转述 %d 行**（%s）在投稿前必须逐条重跑，或改写成「转引自 X、未复算」。"
                    % (len(relay), " · ".join(relay)))
    out = "\r\n".join(lines)

    lone0 = t.count("\n") - t.count("\r\n"); lone1 = out.count("\n") - out.count("\r\n")
    if lone1 != lone0:
        print("⛔ 闸③ 孤立 LF %d → %d ⇒ 一个字都没写" % (lone0, lone1)); return 2
    b0 = PAPER.read_bytes()
    tmp = PAPER.with_suffix(".tmp"); tmp.write_bytes(out.encode("utf-8")); os.replace(tmp, PAPER)
    print("→ 附录 A #13/#14 已更新：%d → %d B · 实测 %d + 转述 %d"
          % (len(b0), PAPER.stat().st_size, len(measured), len(relay)))
    print("  实测：%s\n  转述：%s" % (" · ".join(measured), " · ".join(relay)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
