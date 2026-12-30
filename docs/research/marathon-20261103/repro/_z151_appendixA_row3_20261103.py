# -*- coding: utf-8 -*-
"""Z151 · 附录 A #3（学生版契约 **201 字**）从「转述」改成**现算实测**，并把**尺子**写明。

## 现算（零 API · 只读两份源码里的常量）
· 学生 P 臂：`logs/tmp/_mc4/_s110o_student_contract_20261102.py` 的 `RULE_F` + `NORM`
  ⇒ 109 + 92 = **201**（`BLOCK_P = RULE_F + "\\n" + NORM`，⛔ 不计拼接换行）
· 老师臂（交叉对照）：`repro/_s110f_normclause_probe_20261102.py` 的 `RULE_F` + `NORM`
  ⇒ 103 + 56 = **159**（与附录 A #1 一致）
⇒ 主稿 `PROGRESS.md:3419` 那句「159 字 vs 201 字，**两段都不同**」**当场对上**：
  RULE_F 103→109、NORM 56→92，**两段都变了**，⛔ 不是只加了一段。

## 尺子（准则：指标名 ⛔ 不是它的定义）
「字数」= **Python `len(str)`，单位 = Unicode 码点**，取 `RULE_F` 与 `NORM` 两段之和，
⛔ **不含**拼接用的 `"\\n"`。⇒ 同一段文本换成「UTF-8 字节」或「中文词数」都会得到别的数。
本行**写明这把尺子**，⛔ 不让读者把 201 当成与别的「字数」可比。

## 出处订正
旧出处 `_s110l_…md:235-246` 实测是**作用域讨论**（§8.3），⛔ 不定义这段契约 ⇒ 换成
`s110o_student_contract_20261102.py:34-37`（定义处）**+** `PROGRESS.md:3419`（引用处）。

## 闸
① 附录 A 内 #3 行恰好 1 处。② 现算必须 == (201, 159) 且 s110o 的 NORM 含三组例句。
③ 分类闭合 28。④ 孤立 LF 不变。
"""
from __future__ import annotations
import ast, importlib.util, os, pathlib, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
F_STU = SRC / "_s110o_student_contract_20261102.py"
F_TCH = REPO / "docs" / "research" / "marathon-20261103" / "repro" / "_s110f_normclause_probe_20261102.py"
EXAMPLES = ("白酒→食品饮料", "半导体→电子", "券商→非银金融")


def consts(path: pathlib.Path) -> dict:
    """只取模块级 `NAME = "字符串字面量"` 的赋值（⛔ 不执行脚本）。"""
    v = {}
    for n in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) \
                and n.targets[0].id in ("RULE_F", "NORM"):
            v[n.targets[0].id] = ast.literal_eval(n.value)
    if set(v) != {"RULE_F", "NORM"}:
        raise SystemExit("⛔ %s 里取不到 RULE_F/NORM" % path.name)
    return v


def main() -> int:
    s = importlib.util.spec_from_file_location(
        "z146", SRC / "_z146_appendixA_cost_fix_20261103.py")
    z = importlib.util.module_from_spec(s); s.loader.exec_module(z)

    stu, tch = consts(F_STU), consts(F_TCH)
    d = {"stu_rule": len(stu["RULE_F"]), "stu_norm": len(stu["NORM"]),
         "tch_rule": len(tch["RULE_F"]), "tch_norm": len(tch["NORM"])}
    d["stu"] = d["stu_rule"] + d["stu_norm"]; d["tch"] = d["tch_rule"] + d["tch_norm"]
    print("现算：", d)
    if (d["stu"], d["tch"]) != (201, 159):                                   # ── 闸②
        print("⛔ 闸② 现算 %d/%d ≠ 201/159 ⇒ 契约文本变了，先查再改" % (d["stu"], d["tch"])); return 2
    if not all(e in stu["NORM"] for e in EXAMPLES):
        print("⛔ 闸② 学生版 NORM 里找不到三组例句 ⇒ 「带例句」这句不再成立"); return 2

    t = PAPER.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    hdr = [k for k, ln in enumerate(lines) if ln.startswith("| # | 数 | 类别 |")]
    end = [k for k, ln in enumerate(lines) if ln.startswith("⚠ **本表加总")]
    if len(hdr) != 1 or len(end) != 1:
        print("⛔ 闸① 表头/汇总锚点 %d/%d" % (len(hdr), len(end))); return 2
    lo, hi = hdr[0], end[0]
    idx = [i for i in range(lo, hi) if lines[i].startswith("| 3 |")]
    if len(idx) != 1:
        print("⛔ 闸① #3 在附录 A 内命中 %d 次 ≠ 1" % len(idx)); return 2
    i = idx[0]
    lines[i] = ("| 3 | 学生版契约 **%d 字** = `RULE_F` **%d** + `NORM` **%d**（⛔ 不含拼接换行）；"
                "老师版对照 **%d 字** = %d + %d | 字数（`len(str)` = Unicode 码点） |"
                " `logs/tmp/_mc4/_s110o_student_contract_20261102.py:34-37`（定义处）· "
                "`repro/_s110f_normclause_probe_20261102.py:74-78`（老师版）· `PROGRESS.md:3419`（引用处） |"
                " — | — | ✅ `ast.literal_eval` 取常量现算 | **实测** |"
                % (d["stu"], d["stu_rule"], d["stu_norm"], d["tch"], d["tch_rule"], d["tch_norm"]))

    na = [k for k, ln in enumerate(lines) if ln.startswith("- **27 注（2026-11-03 16:2x）**")]
    if len(na) != 1:
        print("⛔ 闸① 「27 注」锚点命中 %d 次 ≠ 1" % len(na)); return 2
    note3 = ("- **3 注（2026-11-03 16:2x）**：**尺子先说清** —— 「字数」= Python `len(str)`（Unicode 码点），"
             "取 `RULE_F` 与 `NORM` 两段之和，⛔ **不含**拼接用的 `\"\\n\"`；换成 UTF-8 字节或词数都会得到别的数。"
             "⚠ 现算同时**证实**了 `PROGRESS.md:3419` 那句「两段都不同」：老师版 %d + %d **→** 学生版 %d + %d —— "
             "**两段都变了**（⛔ 不是只加了一段例句）。⚠ 旧出处 `_s110l_…md:235-246` 实测是**作用域讨论**（§8.3），"
             "⛔ 不定义这段契约，已换成脚本定义处。"
             % (d["tch_rule"], d["tch_norm"], d["stu_rule"], d["stu_norm"]))
    # ⚠ 幂等（2026-11-03 实伤，Z241）：原实现**无条件** insert ⇒ 跑第二遍又插一份，
    #    附录 A 里真的出现过**两条逐字节相同**的「3 注」（已由 `_z241_dedup_3note_20261103.py` 删除）。
    #    准则 13：准入必须自带去重，⛔ 否则漏过去的每一份都会永久驻留。
    _prev = [ln for ln in lines if ln.startswith("- **3 注（2026-11-03 16:2x）**")]
    if _prev and _prev[0] != note3:
        print("⛔ 闸① 「3 注」已存在但**内容不同** ⇒ 契约或出处变了，先人工比对再跑"); return 2
    if not _prev:
        lines.insert(na[0] + 1, note3)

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
    print("→ 附录 A #3 已改：%d → %d B · 实测 %d + 转述 %d"
          % (len(b0), PAPER.stat().st_size, len(measured), len(relay)))
    print("  实测：%s\n  转述：%s" % (" · ".join(measured), " · ".join(relay)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
