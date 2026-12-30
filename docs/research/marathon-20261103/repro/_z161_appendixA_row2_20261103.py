# -*- coding: utf-8 -*-
"""Z161 · 附录 A #2（「102 + 62 = 164」）→ **实测（否证 + 出处订正）**，并把形近的 164 分域。

## 为什么要改：不是「没人跑过」，是「论文自己两处说法相反」
§5(d) 早就写了**源码实测 159 字**（`ast.literal_eval`），而附录 A #2 那一格仍写着
「❌ 转述未复算（已作废）」⇒ 同一份稿子里，一处说「已实测」、一处说「未复算」。

## 本件现算两件事（零 API · 零 GPU · 只读源码与预注册正文）
1. **字面量**：`repro/_s110f_normclause_probe_20261102.py` 的 `RULE_F` / `NORM`
   ⇒ **103 + 56 = 159**（复用 `_z151.consts()` —— **同一个产出者**，准则 32）。
2. ⚠⚠ **出处那句被夸大**：`_prereg_s110o:167` 写「三个预注册（§110f / §110h / §110j）
   都把那段写成『102 字 + 62 字 = 164』」。**逐份 token 级普查**（正则 `(?<!\\d)…(?!\\d)`）：
      · `102` —— §110f **有** · §110h **有** · §110j **0 次**
      · `62`  —— §110f **0 次** · §110h **有** · §110j **有**
      · `= 164` —— 三份**全 0 次**（164 只出现在**更晚**的 §110o，且是它自己并出来的）
   ⇒ 真形状是**接力**（§110f 给 102 → §110h 补上 62 → §110j 只谈那 62 字），⛔ 不是「三份都写了完整那一句」。

## ⚠ 字形相同、两个域（准则：同一个「」在两个域指两类词）
`_prereg_s110r:23,33` 里的 **164 是「行」**（修 164 行答案），与这里 **164「字」** 无任何关系。

## 闸
① 附录 A 表头/汇总/`#2` 行锚点各恰好 1 处。
② `_z151.consts()` 现算必须 == (103, 56, 159)。
③ token 级普查必须复现 (102: f/h/j = 1/1/0) · (62: 0/有/有) · (164: 0/0/0) —— ⛔ 变了就停。
④ 分类闭合 28；三条汇总行改写各命中恰好 1 次，且写下的数字由 `classify()` 现算。
⑤ 孤立 LF 不变。
"""
from __future__ import annotations
import importlib.util, os, pathlib, re, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
F_TCH = REPO / "docs" / "research" / "marathon-20261103" / "repro" / "_s110f_normclause_probe_20261102.py"
P_F, P_H, P_J = (SRC / "_prereg_s110f_normclause_20261102.md",
                 SRC / "_prereg_s110h_normonly_20261102.md",
                 SRC / "_prereg_s110j_student_norm_20261102.md")


def tok(path: pathlib.Path, word: str) -> int:
    """token 级命中数 —— ⛔ 用 `in`/`count()`，那会把 `20261102` 里的 `102` 算进来。"""
    p = re.compile(r"(?<![0-9])%s(?![0-9])" % word)
    return sum(1 for ln in path.read_text(encoding="utf-8").split("\n") if p.search(ln))


def main() -> int:
    s151 = importlib.util.spec_from_file_location(
        "z151", SRC / "_z151_appendixA_row3_20261103.py")
    z151 = importlib.util.module_from_spec(s151); s151.loader.exec_module(z151)
    s146 = importlib.util.spec_from_file_location(
        "z146", SRC / "_z146_appendixA_cost_fix_20261103.py")
    z146 = importlib.util.module_from_spec(s146); s146.loader.exec_module(z146)

    c = z151.consts(F_TCH)                                                   # ── 闸②
    n_rule, n_norm = len(c["RULE_F"]), len(c["NORM"]); n_sum = n_rule + n_norm
    print("现算：RULE_F=%d · NORM=%d ⇒ %d" % (n_rule, n_norm, n_sum))
    if (n_rule, n_norm, n_sum) != (103, 56, 159):
        print("⛔ 闸② 现算 %d/%d/%d ≠ 103/56/159 ⇒ 契约文本变了，先查再改" % (n_rule, n_norm, n_sum))
        return 2

    c102 = (tok(P_F, "102"), tok(P_H, "102"), tok(P_J, "102"))                # ── 闸③
    c62 = (tok(P_F, "62"), tok(P_H, "62"), tok(P_J, "62"))
    c164 = (tok(P_F, "164"), tok(P_H, "164"), tok(P_J, "164"))
    print("普查：102 f/h/j = %s · 62 = %s · 164 = %s" % (c102, c62, c164))
    if not (c102[0] >= 1 and c102[1] >= 1 and c102[2] == 0
            and c62[0] == 0 and c62[1] >= 1 and c62[2] >= 1 and c164 == (0, 0, 0)):
        print("⛔ 闸③ 预注册正文的命中形状变了 ⇒ 那段「接力」叙述不再成立，停止改写"); return 2

    t = PAPER.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    hdr = [k for k, ln in enumerate(lines) if ln.startswith("| # | 数 | 类别 |")]
    end = [k for k, ln in enumerate(lines) if ln.startswith("⚠ **本表加总")]
    if len(hdr) != 1 or len(end) != 1:                                       # ── 闸①
        print("⛔ 闸① 表头/汇总锚点 %d/%d" % (len(hdr), len(end))); return 2
    idx = [i for i in range(hdr[0], end[0]) if lines[i].startswith("| 2 |")]
    if len(idx) != 1:
        print("⛔ 闸① #2 在附录 A 内命中 %d 次 ≠ 1" % len(idx)); return 2
    i = idx[0]
    lines[i] = (
        "| 2 | 「102 + 62 = 164」→ **源码实测 `RULE_F` %d + `NORM` %d = %d** |"
        " 字数（`len(str)` = Unicode 码点，⛔ 不含拼接换行） |"
        " 转述端：`_prereg_s110f:26`（`RULE_F` 102）· `_prereg_s110h:8`（102 字 + 62 字）·"
        " `_prereg_s110j:1`（那 62 字）；对照端：`repro/_s110f_normclause_probe_20261102.py` 的"
        " `RULE_F` / `NORM` 字面量 | 3 份预注册（分母 = 3 个**文件**，⛔ 不是 3 个样本） | — |"
        " ✅ 本件 2026-11-03 16:5x 用 `_z151.consts()` 现算 | **实测（否证 + 出处订正）** |"
        % (n_rule, n_norm, n_sum))

    # 2 注插在 3 注之前（⛔ 不用字符串替换插裸 `\\n` —— 那份 CRLF 文档会被孤立 LF 闸咬）
    na = [k for k, ln in enumerate(lines) if ln.startswith("- **3 注（2026-11-03 16:2x）**")]
    if len(na) != 1:
        print("⛔ 闸① 「3 注」锚点命中 %d 次 ≠ 1" % len(na)); return 2
    note = (
        "- **2 注（2026-11-03 16:5x）**：这条改判成「实测」**不是因为「有人跑过一次」**，"
        "是因为 `repro/_z161_appendixA_row2_20261103.py` 的**源码字面量现算**：`RULE_F` = **%d** · `NORM` = **%d** ⇒ **%d**，"
        "与转述的 102 + 62 = 164 对不上。"
        " ⚠⚠ **同时纠正一处出处夸大**：`_prereg_s110o:167` 写「三个预注册（§110f / §110h / §110j）"
        "都把那段写成『102 字 + 62 字 = 164』」，而**逐份 token 级普查**"
        "（正则 `(?<![0-9])…(?![0-9])`，⛔ 不用 `in` —— 那会把 `20261102` 里的 `102` 算进来）后："
        "**`102` 在 §110f / §110h 各 1 处、§110j 里 0 处；`62` 在 §110f 里 0 处、§110h / §110j 各有；"
        "「= 164」三份里 0 处**（164 只出现在**更晚**的 §110o，是它自己把两个加数并成一句）。"
        " ⇒ 真形状是**接力**（§110f 给 102 → §110h 补上 62 → §110j 只谈那 62 字），"
        "⛔ 不是「三份都写了完整那一句」；论文只写「接力转述」，⛔ 不转引 s110o 那句把三份并成一句的说法。"
        " ⚠ 另：`_prereg_s110r:23,33` 里的 **164 是「行」**（修 164 行答案），与这里 **164「字」**"
        "**同一个字形、两个域**，⛔ 不许互相引用。"
        % (n_rule, n_norm, n_sum))
    # ⚠ 幂等（2026-11-03 实伤，Z241）：原实现**无条件** insert ⇒ 重跑会多插一份「2 注」。
    #    与 `_z151` 同一个坑（那边已真出现过两条相同的「3 注」）。
    _prev = [ln for ln in lines if ln.startswith("- **2 注（2026-11-03 16:5x）**")]
    if _prev and _prev[0] != note:
        print("⛔ 闸① 「2 注」已存在但**内容不同** ⇒ 现算值变了，先人工比对再跑"); return 2
    if not _prev:
        lines.insert(na[0], note)

    measured, relay = z146.classify(lines)                                   # ── 闸④
    if len(measured) + len(relay) != 28 or "2" not in measured:
        print("⛔ 闸④ 分类 %d + %d ≠ 28 或 #2 没进实测桶（实测=%s）"
              % (len(measured), len(relay), measured)); return 2
    reps = [
        ("实测 25 + 转述 3", "实测 %d + 转述 %d" % (len(measured), len(relay))),
        ("（25+3=28）", "（%d+%d=28）" % (len(measured), len(relay))),
        ("**实测 25 行**（1 · 3 · 4", "**实测 %d 行**（1 · 2 · 3 · 4" % len(measured)),
        ("**转述 3 行**（2 · 25 · 28）", "**转述 %d 行**（%s）" % (len(relay), " · ".join(relay))),
    ]
    # ⚠ 三条汇总行**住在 `⚠ **本表加总` 那一行及其后两行** ⇒ 改写窗口必须扩到 `end[0]+3`；
    #   只取 `hdr[0]:end[0]` 会让四个锚点全部命中 0 次（本件第一版就是这么错的，rc=2 挡住了）。
    hi = end[0] + 3
    if hi > len(lines):
        print("⛔ 闸④ 汇总窗口越界 %d > %d" % (hi, len(lines))); return 2
    blk = "\r\n".join(lines[hdr[0]:hi])
    # ⚠ 幂等（2026-11-03 实伤，Z241）：本件是**一次性**转写器，但它跑完后会**永远**红 ——
    #   因为四个 `old` 锚点写的是**转写前**的字面（"实测 25 + 转述 3"），而文件里已经换成转写后的字面，
    #   ⇒ 重跑命中 0 次。那个红 **⛔ 不是缺陷**，是「它自己已经跑过了」。
    #   （我 2026-11-03 22:5x 就是照这条红去查的，白查一轮。）
    #   ⇒ 判据改成：一个锚点要么命中 `old` 1 次（要改），要么命中 `new` 1 次（已改，跳过）；
    #     两者都不命中才红。
    _applied = 0
    for old, new in reps:
        if blk.count(old) == 1:
            blk = blk.replace(old, new)
        elif blk.count(new) == 1:
            _applied += 1
        else:
            print("⛔ 闸④ 汇总改写锚点 old=%r 命中 %d 次、new=%r 命中 %d 次 —— 两者皆非 1"
                  % (old, blk.count(old), new, blk.count(new))); return 2
    if _applied == len(reps):
        print("== 已是转写后状态（%d/%d 锚点命中 new）⇒ 无需写入 · 分类 %d + %d"
              % (_applied, len(reps), len(measured), len(relay)))
        return 0
    if _applied:
        print("⛔ 闸④ 半改状态：%d/%d 锚点已是 new、其余仍是 old ⇒ ⛔ 不写，先查"
              % (_applied, len(reps))); return 2
    lines[hdr[0]:hi] = blk.split("\r\n")
    out = "\r\n".join(lines)

    lone0 = t.count("\n") - t.count("\r\n"); lone1 = out.count("\n") - out.count("\r\n")
    if lone1 != lone0:                                                       # ── 闸⑤
        print("⛔ 闸⑤ 孤立 LF %d → %d" % (lone0, lone1)); return 2
    b0 = PAPER.read_bytes()
    tmp = PAPER.with_suffix(".tmp"); tmp.write_bytes(out.encode("utf-8")); os.replace(tmp, PAPER)
    print("→ #2 已改：%d → %d B · 实测 %d + 转述 %d（转述：%s）"
          % (len(b0), PAPER.stat().st_size, len(measured), len(relay), " · ".join(relay)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
