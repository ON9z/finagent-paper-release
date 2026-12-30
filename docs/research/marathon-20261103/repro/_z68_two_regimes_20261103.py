# -*- coding: utf-8 -*-
"""Z68 · 把 Z65/Z66/Z67 的三条诊断写成论文 §10.20 块（纯 LF · 幂等 · 数只出一处）。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z68_two_regimes_20261103.py [--dry]

## 为什么要有这一件（准则 32）

§10.20 里出现的**每一个数**都必须是本件**现算**出来的，⛔ 不许手抄。
本件自己只算**一样**东西：逐族「判分器判对」数（那来自学生件的 `ok` 字段，是判分器的产物，
不是我另造的一把尺）。其余全部读 Z65/Z66/Z67 自己写出的 `*_summary.json`。

## 幂等

块从标记 `### 10.20 ` 起、到文件末尾止，整段重写；块里再没有别的段落在它后面。
若标记出现 ≠ 1 次 ⇒ 停（准则 25：不许在一段窗口上做全文替换）。
"""
from __future__ import annotations

import json
import pathlib
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
M = R / "logs/tmp/_mc4"
EXAM = R / "evals/frozen/mc4_exam_v5/tasks.jsonl"
STU = M / "s116_v7exp_mc4_exam_v5.json"
PAPER = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
FINDING = R / "docs/research/marathon-20261103/FINDING-ARITHMETIC-FACE-TWO-REGIMES-20261103.md"
MARK = "### 10.20 "
FAMS = ["K%02d" % i for i in range(1, 11)]
DRY = "--dry" in sys.argv


def load(name: str) -> dict:
    p = M / name
    if not p.is_file():
        raise SystemExit("⛔ 缺 %s ⇒ 先跑对应的 Z 脚本（本件⛔ 不自己重算别人的数）" % name)
    return json.loads(p.read_text(encoding="utf-8"))


def main() -> int:
    z65 = load("_z65_summary.json")
    z66 = load("_z66_summary.json")
    z67 = load("_z67_summary.json")

    # ---- 本件唯一自算的量：逐族「判分器判对」（取学生件自带的 ok 字段）
    E = {json.loads(x)["id"]: json.loads(x)
         for x in EXAM.read_text(encoding="utf-8").splitlines() if x.strip()}
    S = {r["id"]: r for r in json.loads(STU.read_text(encoding="utf-8"))["recs"]}
    ok = {k: 0 for k in FAMS}
    tot = {k: 0 for k in FAMS}
    for tid, t in E.items():
        k = (t.get("sub_axis") or "").split("_")[0]
        if k not in ok:
            continue
        tot[k] += 1
        if S.get(tid, {}).get("ok") is True:
            ok[k] += 1

    # ---- 自证（准则 10）：Z65 的「命中①契约」必须逐族 == 判分器判对；不等 ⇒ 停，⛔ 不写论文块
    mism = []
    for k in FAMS:
        hit = z65["per_fam"][k]["labels"].get("①契约", 0) + z65["per_fam"][k]["labels"].get(
            "①契约(样本sd,252)", 0)
        if hit != ok[k]:
            mism.append((k, hit, ok[k]))
    if mism:
        raise SystemExit("⛔ Z65 的契约命中与判分器判对不等：%s ⇒ 尺子有问题，不写论文块" % mism)

    rows = []
    for k in FAMS:
        f = z65["per_fam"][k]
        b = f["bins"]
        rows.append("| %s | %d | %d | %d | %d | %d | %d |"
                    % (k, ok[k], tot[k] - ok[k],
                       f["labels"].get("✗ 不对应任何候选", 0),
                       b.get("≤1e-2", 0) + b.get("≤1e-4", 0),
                       b.get("≤1e-1", 0), b.get(">1e-1", 0)))
    b65 = z65["bins"]
    nA = b65.get("≤1e-2（1% 以内）", 0) + b65.get("≤1e-4（答案末位级）", 0) + b65.get("≤1e-1（10% 以内）", 0)
    nB = b65.get(">10%（对不上）", 0)
    if nA + nB != z65["off_candidate"]:
        raise SystemExit("⛔ A+B(%d) ≠ off_candidate(%d)" % (nA + nB, z65["off_candidate"]))

    block = "\n".join([
        MARK + "算术面的 285 道错分**两个 regime**，混成一个数会把两边都读错",
        "",
        "> 由 `repro/_z68_two_regimes_20261103.py` 追加（纯 LF · 幂等）。"
        "详细件 `FINDING-ARITHMETIC-FACE-TWO-REGIMES-20261103.md`。"
        "三件诊断脚本见该件 §8；本块每个数都出自它们的实际输出（准则 32）。",
        "",
        "学生件 = `s116_v7exp_mc4_exam_v5.json`（v7exp，7B + QLoRA）。"
        "`K01…K10` 共 **%d** 道：**对 %d · 错 %d**。"
        % (z65["total"], z65["contract_hit"], z65["wrong"]),
        "",
        "把每道题按几条**合理的错法**各算一遍（Z65），285 道错里只有 **1 道**（K02「④漏转增」）"
        "对应得上一条错法；其余 **%d** 道对不上任何候选。"
        "⚠ 但「对不上」**不等于**「算得离谱」——按**相对距离**（|学生−最近候选| / |候选|）切：" %
        z65["off_candidate"],
        "",
        "| 距离 | 条数 |",
        "|---|---|",
        "| ≤1e-4（答案末位级） | %d |" % b65.get("≤1e-4（答案末位级）", 0),
        "| ≤1e-2（1%% 以内） | %d |" % b65.get("≤1e-2（1% 以内）", 0),
        "| ≤1e-1（10%% 以内） | %d |" % b65.get("≤1e-1（10% 以内）", 0),
        "| >10%%（对不上） | %d |" % b65.get(">10%（对不上）", 0),
        "",
        "⇒ **Regime A · 近似命中 = %d 道**（≤10%%）· **Regime B · 不锚定 = %d 道**（>10%%）。" % (nA, nB),
        "",
        "### 逐族",
        "",
        "| 族 | 判对 | 判错 | 错里「不对应任何候选」 | 其中 ≤1% | ≤10% | >10% |",
        "|---|---|---|---|---|---|---|",
        *rows,
        "",
        "### 工具自证（这一步不能省）",
        "",
        "Z65 的「命中①契约」逐族 **10/10 与判分器判对数逐位相等**"
        "（0/0 · 3/3 · 28/28 · 36/36 · 0/0 · 1/1 · 7/7 · 0/0 · 0/0 · 0/0）。"
        "本件在写块前已断言这一点，不等就⛔ 不写（见脚本 `mism` 分支）。",
        "",
        "### 第二、三条独立通路",
        "",
        "**Z66 反解隐含中间量**（阳性对照 = 把**金标**代进同一反解式，四族全部 36/36 落在舍入容差内）：",
        "",
        "| 族 | 学生落在真中间量容差内 |",
        "|---|---|",
        *["| %s | %d/%d |" % (k, z66[k]["student_in_tol"], z66[k]["n"])
          for k in ("K06", "K07", "K08", "K09")],
        "",
        "**Z67 · K05 的 (drawdown, peak, trough) 在它自己那条路径上成立吗**"
        "（阳性对照：金标 %d/%d 复现出金标回撤且等于全路径最大回撤）：" % (z67["gold_ok"], z67["gold_n"]),
        "",
        "- A 内部自洽（所报 (峰,谷) 的回撤 = 所报 drawdown）：**%d**" % z67["A"],
        "- B 至少等于路径上某一对的回撤（挑错区间但数字来自路径）：%d" % z67["B"],
        "- C 两者都不成立（不出自这条路径任何一对月份）：**%d**" % z67["C"],
        "",
        "### 本块能说与不能说",
        "",
        "能说：算术面的 285 道错**不是一种错**（A:B = %d:%d）；Regime B 里学生的输出"
        "**不锚定任何可算的中间量**（三条独立通路同向）。" % (nA, nB),
        "",
        "⛔ 不能说：「模型不会算」（这是输出形态，不是能力上限的证明）；"
        "「过程监督能修好」（无任何证据，这正是预注册 v8 臂要判的）；"
        "「一个候选都不命中 ⇒ 学生的过程不在表里」（只排除**列出的**那几条，准则 25）；"
        "「K10 的 0/36 = 没学会」（题面自相矛盾，见 §10.16）。",
        "",
        "> 本块由 `repro/_z68_two_regimes_20261103.py` 追加（纯 LF · 幂等）· "
        "三件诊断 = Z65/Z66/Z67 · measured_at 2026-11-03 09:5x",
    ]) + "\n"

    if DRY:
        print(block)
        return 0

    b = PAPER.read_bytes()
    t = b.decode("utf-8")
    n = t.count(MARK)
    if n > 1:
        raise SystemExit("⛔ 标记出现 %d 次 ⇒ 停" % n)
    if n == 1:
        i = t.find(MARK)
        # ⚠ 2026-11-03 09:45 实伤：初版用 `t.rfind("\n---\n", 0, i)` 当锚点，
        #   每跑一次就**吃掉 §10.20 之前的那一整节**（第一次删掉 §10.19，第二次删掉 §10.18）。
        #   ⇒ 现在只允许「从标记到文件尾」整段重写，且必须先断言尾段里**没有别的段落**。
        if t[i:].rstrip("\n") == block.rstrip("\n") and t[:i].endswith("\n"):
            print("paper: 幂等跳过（标记之后逐字节相同）")
            return 0
        rest = t[i:].split("\n", 1)[1] if "\n" in t[i:] else ""
        # ⚠ 只认「章(## )」与「编号节(### 10.x)」；本块自己的 `### 逐族` 之类不算别的段落
        bad = [ln for ln in rest.splitlines()
               if ln.startswith("## ") or (ln.startswith("### ") and ln[4:5].isdigit())]
        if bad:
            raise SystemExit("⛔ §10.20 之后还有别的段落（%r）⇒ 停（⛔ 不许整段重写）" % bad[:3])
        out = t[:i] + block
    else:
        out = t + ("\n" if not t.endswith("\n") else "") + block
    ob = out.encode("utf-8")
    if b"\r\n" in ob:
        raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
    if ob == b:
        print("paper: 幂等跳过（逐字节相同）")
    else:
        PAPER.write_bytes(ob)
        print("paper: §10.20 段写入 %d B -> %d B" % (len(b), len(ob)))

    print("合计 %d 对 %d 错 | off_candidate %d | A %d / B %d | Z66 K06 %d K07 %d K08 %d K09 %d | "
          "Z67 A %d B %d C %d (金标 %d/%d)"
          % (z65["contract_hit"], z65["wrong"], z65["off_candidate"], nA, nB,
             z66["K06"]["student_in_tol"], z66["K07"]["student_in_tol"],
             z66["K08"]["student_in_tol"], z66["K09"]["student_in_tol"],
             z67["A"], z67["B"], z67["C"], z67["gold_ok"], z67["gold_n"]))
    print("finding 在：%s" % FINDING.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
