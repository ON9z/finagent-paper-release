# -*- coding: utf-8 -*-
"""Z152 · 附录 A #4（答案长度 61 字符，师/生同长）—— 改成**重跑生成器实测**，并订正**分母**。

## 订正的不是数字，是**它属于哪个总体**
旧行：`答案长度 61 字符` · 分母列写 **K-906**。
实测：这个 61/61 是 **508 格**（`s110d_toolchoice_A.json` vs `s110o_S0.json`，同一 `build_prompt`）上的
**raw 字符中位数**，由 `_s211_cost_axis_20261103.py` 产出 —— ⛔ 不是 K-906 的 906 题。
⇒ 两个总体**不许互相顶替**（本仓反复踩过：两个分母都对，⛔ 不许相减 / 更不许张冠李戴）。

## 本件怎么核（准则 32：用产出它的那个函数）
**直接重跑那个生成器**（零 API · 零 GPU · 只读），读它自己打出来的数，⛔ 不另写一把尺子。

## ⚠ 保留的限定（写进行内与注里）
raw 字符数是**代理量** —— DeepSeek 分词器本地没有，⛔ 不许当 token 数，也⛔ 不许据此断言「总成本持平」
（那条已由 `COST-TOTAL-TOKENS-20261103.md` 按 token 另量，倍率 1.26×–1.38×）。

## 闸
① 附录 A 内 #4 行恰好 1 处。② 生成器输出里必须同时出现 `61 | 61` 与 `60.5 | 60.6`，否则不写。
③ 分类闭合 28。④ 孤立 LF 不变。
"""
from __future__ import annotations
import importlib.util, os, pathlib, re, subprocess, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
GEN = SRC / "_s211_cost_axis_20261103.py"
PY = r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"


def rerun() -> tuple[str, str]:
    r = subprocess.run([PY, "-X", "utf8", str(GEN)], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise SystemExit("⛔ 生成器 rc=%d：%s" % (r.returncode, (r.stderr or "")[-500:]))
    out = r.stdout
    med = re.search(r"raw 字符数 中位 \| (\d+) \| (\d+) \|", out)
    avg = re.search(r"raw 字符数 均值 \| ([\d.]+) \| ([\d.]+) \|", out)
    n = re.search(r"\| n \| (\d+) \| (\d+) \|", out)
    if not (med and avg and n):
        raise SystemExit("⛔ 生成器输出里找不到 中位/均值/n 三行")
    return med.groups(), avg.groups(), n.groups()


def main() -> int:
    s = importlib.util.spec_from_file_location(
        "z146", SRC / "_z146_appendixA_cost_fix_20261103.py")
    z = importlib.util.module_from_spec(s); s.loader.exec_module(z)

    med, avg, nn = rerun()
    print("重跑生成器：n=%s 中位=%s 均值=%s" % (nn, med, avg))
    if med != ("61", "61") or avg != ("60.5", "60.6") or nn != ("508", "508"):   # ── 闸②
        print("⛔ 闸② 重跑 %r %r %r ≠ 61/61 · 60.5/60.6 · 508/508 ⇒ 数变了，先查再改"
              % (med, avg, nn)); return 2

    t = PAPER.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    hdr = [k for k, ln in enumerate(lines) if ln.startswith("| # | 数 | 类别 |")]
    end = [k for k, ln in enumerate(lines) if ln.startswith("⚠ **本表加总")]
    if len(hdr) != 1 or len(end) != 1:
        print("⛔ 闸① 表头/汇总锚点 %d/%d" % (len(hdr), len(end))); return 2
    lo, hi = hdr[0], end[0]
    idx = [i for i in range(lo, hi) if lines[i].startswith("| 4 |")]
    if len(idx) != 1:
        print("⛔ 闸① #4 在附录 A 内命中 %d 次 ≠ 1" % len(idx)); return 2
    i = idx[0]
    lines[i] = ("| 4 | 答案长度 **raw 字符中位 %s / %s**（均值 %s / %s） | 字数（**raw 字符数** —— ⚠ 代理量，⛔ 非 token） |"
                " `logs/tmp/_mc4/_s211_cost_axis_20261103.py`（**本件 2026-11-03 16:2x 重跑**；"
                "产物 `S110O-COST-AXIS-20261103.md`） | **%s**（⛔ **不是** K-906 的 906，见 4 注） |"
                " 老师 A 臂 / 学生 S0 臂 · 同一 `build_prompt` | ✅ 重跑生成器 |"
                " **实测（口径已订正，见下方 4 注）** |" % (med[0], med[1], avg[0], avg[1], nn[0]))

    na = [k for k, ln in enumerate(lines) if ln.startswith("- **3 注（2026-11-03 16:2x）**")]
    if len(na) != 1:
        print("⛔ 闸① 「3 注」锚点命中 %d 次 ≠ 1" % len(na)); return 2
    lines.insert(na[0] + 1,
                 "- **4 注（2026-11-03 16:2x）**：⚠ **订正的是分母，不是数字** —— 61/61 是 **508 格**"
                 "（`s110d_toolchoice_A.json` vs `s110o_S0.json`）上的 raw 字符中位，⛔ **不是 K-906 的 906 题**；"
                 "旧行把两者写成一个，会让读者以为它覆盖 906。⇒ 本行分母已改 **%s**。"
                 "⚠ 另两条限定照旧：① **字符数是代理量**（DeepSeek 分词器本地没有，⛔ 不许当 token）；"
                 "② ⛔ 「输出等长」**推不出**「总成本持平」—— 那条按 token 另量过（`COST-TOTAL-TOKENS-20261103.md`，"
                 "倍率 1.26×–1.38×）。" % nn[0])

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
    print("→ 附录 A #4 已改：%d → %d B · 实测 %d + 转述 %d"
          % (len(b0), PAPER.stat().st_size, len(measured), len(relay)))
    print("  实测：%s\n  转述：%s" % (" · ".join(measured), " · ".join(relay)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
