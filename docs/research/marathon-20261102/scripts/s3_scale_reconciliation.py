# -*- coding: utf-8 -*-
r"""F3 — 三把尺子量同一组 16 面，**没有一把是另一把的细化**。

仓里有三套互不相干的「面状态」读数：
  (1) **census**（`docs/lifecycle-face-census-20261018.md` §复核58 §四）：
      实测 5 · 半实测 7 · 部分 1 · 收线 2 · PENDING 1。
      它问的是：这一面有没有一件 **(A) 型判据件**（判该面的对象 · 红的是该面的结论 · 在自动通路上）。
  (2) **matrix**（`FACES-COVERAGE-MATRIX-20261101.md`）：三值 `recomputed/reprinted/no` + 缺口有无。
      它问的是：**账行的命令重跑，能不能得出同一个数**。
  (3) **marathon**（`DRAFT-SECTION-MARATHON.md`）：REAL-N / REAL-E / GAP / N/A。
      它问的是：**训练学的那个构念，在本仓有没有它自己的量**。

本件把这些逐面并排，并检验一条可证伪的结构主张：
  H：**两把「状态」尺（census / matrix）互不包含** —— 存在 A 判「好」而 B 判「差」的面，且反方向也有。
     ⚠ 首版把 H 写成「**任意两把**互不包含」，**被本件自己证伪**：`marathon REAL-N ⊂ matrix recomputed`
     （4/4 成立，反向不成立）⇒ 保留这句订正，⛔ 不改成含糊说法：
     **REAL-N 是比 recomputed 更严的一把尺**（有自己量的面必然能复算；能复算不等于有自己量）。

⚠ 两处**分母陷阱**，本件显式处理，⛔ 不把它们当成不一致：
  · matrix 的三值计数写在 **T15 口径**（15 面，⛔ 不含 `部署`）；16 行逐行数是 13/3/0，
    两个数都对 —— 差的就是 `部署` 这一行。P15 才含 `部署`。
  · marathon 表的**行号**与 matrix 的**面号**不同：marathon #4 = 部署（matrix #16），
    marathon #16 = 硬件（matrix #15）⇒ ⛔ 按名字连，⛔ 不按序号连。

rc: 0 全部成立 · 4 有一条不成立 · 2 缺前置
输出：`s3_table.md`（逐面并排）+ stdout 的交叉表
⛔ 只读 · 零 GPU · 零 API · 不写仓外
"""
from __future__ import annotations

import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
CENSUS = REPO / "docs/lifecycle-face-census-20261018.md"
MATRIX = REPO / "docs/llm-lifecycle-paper-20261029/FACES-COVERAGE-MATRIX-20261101.md"
MARATHON = REPO / "docs/llm-lifecycle-paper-20261029/DRAFT-SECTION-MARATHON.md"
OUT = pathlib.Path(__file__).resolve().parent
BAD: list[str] = []


def want(label, got, exp):
    ok = got == exp
    print(f"  {'✓' if ok else '⛔'} {label:<48} 期望 {exp!r:>14} · 复算 {got!r:>14}")
    if not ok:
        BAD.append(label)


# marathon 表用英文面名；⛔ 不按序号连（#4/#16 是对调的）
EN2ZH = {
    "design": "设计",
    "distillation": "蒸馏",
    "architecture": "结构",
    "deployment": "部署",
    "corpus construction": "语料/数据构建",
    "alignment / rlhf": "对齐/RLHF",
    "inference / decoding": "推理/解码",
    "evaluation / curriculum": "评测/课程",
    "context / memory": "上下文/记忆",
    "quantisation / compression": "量化/压缩",
    "continual learning / anti-forgetting": "持续学习/抗遗忘",
    "multimodal": "多模态",
    "safety / guardrails": "安全/护栏",
    "serving / observability": "服务化/观测",
    "version management": "版本管理",
    "hardware / topology": "硬件/拓扑",
}


def parse_census() -> dict[str, str]:
    """从 §复核58 §四 那一行现读五个档与括号里的面名。"""
    txt = CENSUS.read_text(encoding="utf-8")
    m = re.search(r"\*\*新合计\*\*：实测 \*\*(\d+)\*\*（(.*?)）· 半实测 \*\*(\d+)\*\*（(.*?)）"
                  r"· 部分 \*\*(\d+)\*\*（(.*?)）· 收线 \*\*(\d+)\*\*（(.*?)）"
                  r"· PENDING-D2 \*\*(\d+)\*\*（(.*?)）", txt, re.S)
    if not m:
        raise SystemExit("[FATAL] census §复核58 §四 的合计行找不到（锚点变了）")
    labels = ["实测", "半实测", "部分", "收线", "PENDING"]
    out: dict[str, str] = {}
    counts = {}
    for i, lab in enumerate(labels):
        n = int(m.group(1 + 2 * i))
        names = [x.strip().split("(")[0].strip() for x in m.group(2 + 2 * i).split("·")]
        names = [re.sub(r"\(.*", "", x).strip() for x in names]
        counts[lab] = n
        for nm in names:
            out[nm] = lab
    print("  census 原文档计数 =", counts)
    want("census 五档合计", sum(counts.values()), 16)
    want("census 面名个数", len(out), 16)
    return out


def parse_matrix() -> dict[str, dict]:
    txt = MATRIX.read_text(encoding="utf-8")
    rows: dict[str, dict] = {}
    for line in txt.splitlines():
        if not re.match(r"^\|\s*\d+\s*\|", line):
            continue
        p = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(p) < 7:
            continue
        # ⚠ 矩阵第 16 行的名字格带注（`部署（T15 之外）`）⇒ 去掉括注再连面名
        num, name, trich, gap, nature = p[0], re.sub(r"（.*", "", p[1]).strip(), p[3], p[4], p[6]
        t = "recomputed" if "recomputed" in trich else ("reprinted" if "reprinted" in trich else "no")
        rows[name] = {"num": int(num), "tri": t, "gap": gap, "nature": nature}
    print(f"  matrix 行 = {len(rows)}")
    return rows


def parse_marathon() -> dict[str, str]:
    txt = MARATHON.read_text(encoding="utf-8")
    rows: dict[str, str] = {}
    for line in txt.splitlines():
        if not re.match(r"^\|\s*\d+\s*\|", line):
            continue
        p = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(p) < 6:
            continue
        en = p[2]
        tier_cell = p[-2]                       # 末列 = 证伪句；倒数第二 = tier
        tier = None
        for cand in ("REAL-N", "REAL-E", "GAP", "N/A"):
            if cand in tier_cell:
                tier = cand
                break
        if tier is None:
            continue
        zh = EN2ZH.get(re.sub(r"\s+", " ", en).lower())
        if zh is None:
            raise SystemExit(f"[FATAL] marathon 面名未登记：{en!r}")
        rows[zh] = tier
    print(f"  marathon 行 = {len(rows)}")
    return rows


def main() -> int:
    for p in (CENSUS, MATRIX, MARATHON):
        if not p.exists():
            print(f"[FATAL] 缺前置 {p}")
            return 2
    print("[1] census")
    cen = parse_census()
    print("[2] matrix")
    mat = parse_matrix()
    print("[3] marathon")
    mar = parse_marathon()

    # ── 同一组面？──
    print("\n[4] 三份是否覆盖同一组 16 面")
    want("census 面集 == matrix 面集", set(cen), set(mat))
    want("census 面集 == marathon 面集", set(cen), set(mar))

    # ── 两套分母：T15 vs 全部 16 行 ──
    print("\n[5] 两套分母（⛔ 不许相减，两个数都对）")
    tri16 = {k: sum(1 for v in mat.values() if v["tri"] == k) for k in ("recomputed", "reprinted", "no")}
    t15 = {k: sum(1 for n, v in mat.items() if v["tri"] == k and n != "部署")
           for k in ("recomputed", "reprinted", "no")}
    print("   全部 16 行 =", tri16, "· T15（⛔ 去 部署）= ", t15)
    want("16 行三值合计", sum(tri16.values()), 16)
    want("T15 三值合计", sum(t15.values()), 15)
    want("矩阵写的 12/3/0 = T15 口径", (t15["recomputed"], t15["reprinted"], t15["no"]), (12, 3, 0))
    want("全 16 行 recomputed = 13（多出来的就是 部署）", tri16["recomputed"], 13)

    # ── 交叉表 ──
    print("\n[6] 交叉表（逐面）")
    lines = ["| # | 面 | census | matrix 三值 | matrix 缺口 | marathon |", "|---|---|---|---|---|---|"]
    for n, v in sorted(mat.items(), key=lambda kv: kv[1]["num"]):
        lines.append(f"| {v['num']} | {n} | {cen[n]} | {v['tri']} | {v['gap']} | {mar[n]} |")
    (OUT / "s3_table.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("   -> s3_table.md")

    sets = {
        "census实测": {n for n, v in cen.items() if v == "实测"},
        "matrix_recomputed": {n for n, v in mat.items() if v["tri"] == "recomputed"},
        "marathon_REALN": {n for n, v in mar.items() if v == "REAL-N"},
    }
    for k, s in sets.items():
        print(f"   {k}: {len(s)}  {sorted(s)}")

    # ── H：状态尺互不包含；REAL-N 是单向更严 ──
    print("\n[7] H：两把状态尺互不包含；REAL-N ⊆ recomputed（单向）")
    for a, b in (("census实测", "matrix_recomputed"),
                 ("census实测", "marathon_REALN")):
        only_a = sets[a] - sets[b]
        only_b = sets[b] - sets[a]
        print(f"   {a} \\ {b} = {sorted(only_a)}")
        print(f"   {b} \\ {a} = {sorted(only_b)}")
        want(f"{a} ⊄ {b}（有 {a} 独有的面）", bool(only_a), True)
        want(f"{b} ⊄ {a}（有 {b} 独有的面）", bool(only_b), True)
    a, b = "marathon_REALN", "matrix_recomputed"
    only_a, only_b = sets[a] - sets[b], sets[b] - sets[a]
    print(f"   {a} \\ {b} = {sorted(only_a)}   ← ⚠ 实测为**空**（首版预测非空，已订正）")
    print(f"   {b} \\ {a} = {sorted(only_b)}")
    want("REAL-N ⊆ recomputed（4/4）", only_a, set())
    want("recomputed ⊄ REAL-N（9 面有数无构念）", bool(only_b), True)
    print("   ⇒ 三对里两对互不包含，一对**单向**包含 ⇒ ⛔ 不能让并排表被读成重复计数，")
    print("     但要承认：**REAL-N 是更严的一把尺**，它给出的 4 面必然在 recomputed 的 13 面里。")

    # ── 一致性 / 分歧的具体计数 ──
    print("\n[8] 分歧的成因（逐面对照）")
    agree = [n for n in cen if (cen[n] == "实测") == (mat[n]["tri"] == "recomputed")]
    print(f"   census 实测 ⇔ matrix recomputed 同真同假的面 = {len(agree)}/16")
    for n in sorted(set(cen) - set(agree), key=lambda x: mat[x]["num"]):
        print(f"     {n}: census={cen[n]} · matrix={mat[n]['tri']} · marathon={mar[n]}")
    inter = sets["census实测"] & sets["matrix_recomputed"]
    want("交集（两边都判「好」）", len(inter), 4)
    want("同向面数（含两边都判「差」）= 6", len(agree), 6)
    print(f"   其中「都好」= {len(inter)}（{sorted(inter)}）· 「都差」= {len(agree) - len(inter)}")
    print("   ⚠ 「同向」= 都判好或都判差；它⛔ 不是「两把尺子一致」，只是**分类粗到重合**。")

    # ── 三个总账各自闭合 ──
    print("\n[9] 闭合")
    want("census 5+7+1+2+1", sum(1 for v in cen.values() if v in ("实测", "半实测", "部分", "收线", "PENDING")), 16)
    gap_t15 = [n for n, v in mat.items() if v["gap"] == "**有**" and n != "部署"]
    gap_p15 = [n for n, v in mat.items() if v["gap"] == "**有**"]
    print(f"   缺口 T15 = {len(gap_t15)} · P15 = {len(gap_p15)}")
    want("缺口 T15 == 10", len(gap_t15), 10)
    want("缺口 P15 == 11", len(gap_p15), 11)
    want("marathon REAL-N/REAL-E/GAP/N-A",
         tuple(sum(1 for v in mar.values() if v == k) for k in ("REAL-N", "REAL-E", "GAP", "N/A")),
         (4, 9, 2, 1))

    print("\n" + ("PASS" if not BAD else "FAIL: " + ", ".join(BAD)))
    return 0 if not BAD else 4


if __name__ == "__main__":
    sys.exit(main())
