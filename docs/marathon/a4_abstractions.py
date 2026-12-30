#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""a4_abstractions.py —— A4 抽象层图谱的自检 lint（GOAL §6 R2 / §2 S3 的机械化）。

规则（S3 机械化）：
  每一层（标题 `### L<n> ...` 或 `### C<n> ...`）必须是下面二者之一：
    (K) 保留层 L：四件齐 —— 「买到什么 / 花什么代价 / 禁止什么 / 可测差别」，
                  且「禁止什么」「可测差别」必须非空（写成「无」= 空值 ⇒ 判缺）；
    (X) 收线层 C：① 有一条非空「收线理由」；② §4 收线表里该 C 行的「复活条件」单元格
                  （列按**表头名** `复活条件` 定位，⛔ 不按第几格）必须非空
                  （文档 `A4-abstractions.md:29` 逐字要求「收线的层不删……并写明复活条件」；
                    准则 27：⛔ 不拿「当初该立」当「现在该留」）。
  两者都不满足 ⇒ 该层**列名报出**，退出码非 0。

分母：打印 层总数 / L 层数 / C 层数 / L 合规 / C 合规 / C 复活条件合规。⛔ 不许只打「通过」。
层数下界 + F8 判决清单对账（2026-10-17 用户点名补）：
  ⛔ 层总数 < `MIN_TOTAL` ⇒ 红；且 F8 判决清单点名的层（`F8_VERDICT_LAYERS`）必须**都在**。
  ⚠ 动机：「判决落了没有」原先**没有闸管** —— 2026-10-16 13:27 的 F8 判决要求「新增 L11/L12/L13 + C4
     收线 1 条」，而 lint 的旧下界是 `8` ⇒ 13 层也过、判决缺席两天**一路 rc=0**。
自证：--selftest 用已知样本喂闸 —— 缺字段、空字段必须**红**，齐全必须**绿**
      （双向夹逼：既证它会红，也证它不是恒红）。
      ⚠ 收线层这一族有三格：无理由 ⇒ 红 · 有理由但复活条件空 ⇒ 红 · 两样齐 ⇒ 绿
      （且红的那两格必须红在「复活条件」这条判据上，⛔ 不许被「无理由」蕴含）。
      ⭐ --selftest 还跑【report 级】喂靶（`selftest_report`）：层数下界 ↔ F8 清单 ↔ 齐全三格。
      ⚠ 那三格**必须**走 `report()` —— 旧 `selftest()` 只走 `check()`，`MIN_TOTAL`/F8 这两条判据
         **根本没被喂过**（「一条不在自动通路上的断言 = 不存在」）。

用法：
  python -X utf8 docs/marathon/a4_abstractions.py docs/marathon/A4-abstractions.md
  python -X utf8 docs/marathon/a4_abstractions.py --selftest
"""
import re
import sys
import pathlib

DEFAULT_MD = "docs/marathon/A4-abstractions.md"

KEPT_FIELDS = ["买到什么", "花什么代价", "禁止什么", "可测差别"]
CLOSED_FIELD = "收线理由"
REVIVAL_FIELD = "复活条件"   # §4 收线表第 4 列的**表头名**（按名字找列，⛔ 不按位置）

# 写成这些 = 空值（「禁止什么：无」不应算「齐」—— 这正是闸要抓的已知坏样本）
EMPTY_MARKERS = {"", "无", "none", "null", "n/a", "na", "nil", "tbd", "todo",
                 "待补", "待定", "—", "-", "–", "n.a."}

HEAD_RE = re.compile(r"^###\s+([LC])(\d+)\b(.*)$")
CLOSED_ROW_RE = re.compile(r"^\|\s*\**\s*(C\d+)\b")

MIN_TOTAL = 17  # 覆盖下界。⭐ 2026-10-17 用户点名：8 → 17。
#   来源 = F8 判决（`abstractions-v2-audit-20261016.md`，10-16 13:27 裁决「新增 L11/L12/L13 + C4 收线 1 条」）
#   + `A4-abstractions.md:6` 逐字「新增 L11 · L12 · L13 · C4，层总数 **13 → 17**」（该扩容已于 2026-10-17 落地）。
#   ⚠ 层总数是【设计值】不是【随工作向下漂】的量 ⇒ 固定下界安全（⛔ 不是「定时炸弹」那种）。
#   ⚠ 旧值 8 是「用户点名 ≥8 个框架」—— 它拦不住「判决该落未落」：13 也过（G-9 那三层缺席两天而 rc=0）。
F8_VERDICT_LAYERS = ("L11", "L12", "L13", "C4")  # F8 判决清单点名的层（按【id】对账，⛔ 不只看总数）
F8_VERDICT_SRC = "abstractions-v2-audit-20261016.md（10-16 13:27 裁决）+ A4-abstractions.md:6"


def field_value(block, label):
    """在层块里找 `**<label>**` 后跟的文本；找不到返回 None。"""
    token = "**%s**" % label
    for ln in block:
        if token in ln:
            rest = ln.split(token, 1)[1]
            rest = rest.lstrip("：:　 \t*->")
            return rest.strip()
    return None


def is_empty(v):
    if v is None:
        return True
    t = v.strip().strip("`* ").strip()
    return (len(t) == 0) or (t.lower() in EMPTY_MARKERS)


def parse(text):
    """抽出所有层：kind(L/C)、id(L1/C2…)、title、块内行、行号。"""
    layers = []
    cur = None
    for i, ln in enumerate(text.splitlines(), 1):
        m = HEAD_RE.match(ln)
        if m:
            if cur is not None:
                layers.append(cur)
            cur = {"kind": m.group(1), "num": int(m.group(2)),
                   "id": "%s%s" % (m.group(1), m.group(2)),
                   "title": m.group(3).strip(), "lines": [], "lineno": i}
        elif cur is not None:
            cur["lines"].append(ln)
    if cur is not None:
        layers.append(cur)
    return layers


def check(text):
    """→ (layers, kept, closed, problems, bad)。

    `bad` = 各类不合规层的 **id 集合**（分母直接从它数 ⇒ 打印的数与 problems 同源，准则 32）。
    """
    layers = parse(text)
    kept = [l for l in layers if l["kind"] == "L"]
    closed = [l for l in layers if l["kind"] == "C"]
    revival = closed_table_revival(text)
    problems = []  # (id, title, reason)
    bad = {"kept": set(), "reason": set(), "revival": set()}
    for l in kept:
        missing = [f for f in KEPT_FIELDS if is_empty(field_value(l["lines"], f))]
        if missing:
            bad["kept"].add(l["id"])
            problems.append((l["id"], l["title"], "缺/空字段: " + ",".join(missing)))
    for l in closed:
        if is_empty(field_value(l["lines"], CLOSED_FIELD)):
            bad["reason"].add(l["id"])
            problems.append((l["id"], l["title"], "收线层缺非空「收线理由」"))
        if is_empty(revival.get(l["id"])):
            bad["revival"].add(l["id"])
            problems.append((l["id"], l["title"], "收线层缺非空「复活条件」（§4 收线表该行）"))
    return layers, kept, closed, problems, bad


def closed_table_ids(text):
    ids = set()
    for ln in text.splitlines():
        m = CLOSED_ROW_RE.match(ln.strip())
        if m:
            ids.add(m.group(1))
    return ids


def table_cells(ln):
    """一行 markdown 表格 → 单元格列表；不是表格行 ⇒ None。"""
    s = ln.strip()
    if not s.startswith("|"):
        return None
    return [c.strip() for c in s.strip("|").split("|")]


def closed_table_revival(text):
    """§4 收线表 → {C id: 「复活条件」单元格原文}。

    列的**位置**按表头名 `复活条件` 现找（准则：第 N 格是什么由表头定，⛔ 不按位置取列）；
    出表或遇到别的表头 ⇒ 该列作废，⛔ 不跨表沿用（宁可判「缺」红出来，⛔ 不静默读到别的格子）。
    """
    col = None
    out = {}
    for ln in text.splitlines():
        cells = table_cells(ln)
        if cells is None:
            col = None                                  # 出了表格 ⇒ 表头作废
            continue
        if set("".join(cells)) <= set("-: "):
            continue                                    # 分隔行 |---|---|
        m = CLOSED_ROW_RE.match(ln.strip())
        if m:
            if col is not None:
                out[m.group(1)] = cells[col] if 0 <= col < len(cells) else ""
            continue
        col = next((i for i, c in enumerate(cells) if REVIVAL_FIELD in c), None)
    return out


def report(text, md_path, strict_floor=True, fails=None):
    """`fails`（可选，list）会被逐个 append 本条失败面的**标签**（"floor"/"f8"/"fields"/"xtable"/"gate"）
    —— ⭐ 供 report 级喂靶【逐条隔离】：光知道「红了」不够，要知道【红在哪一条】（准则：被别条蕴含的断言恒真）。"""
    if fails is None:
        fails = []
    layers, kept, closed, problems, bad = check(text)
    total = len(layers)
    kept_ok = len(kept) - len(bad["kept"])
    reason_ok = len(closed) - len(bad["reason"])
    revival_ok = len(closed) - len(bad["revival"])

    print("[分母] 层总数=%d  保留层(L)=%d  收线层(C)=%d" % (total, len(kept), len(closed)))
    print("[分母] 保留层四件齐=%d/%d   收线层理由齐=%d/%d   收线层复活条件齐=%d/%d"
          % (kept_ok, len(kept), reason_ok, len(closed), revival_ok, len(closed)))

    ok = True

    if strict_floor and total < MIN_TOTAL:
        print("[FAIL] 层总数 %d < 覆盖下界 %d" % (total, MIN_TOTAL))
        fails.append("floor")
        ok = False

    # ⭐ F8 判决清单对账：判决点名的层必须【都在】（按 id，⛔ 不只看总数）
    ids = {l["id"] for l in layers}
    miss_f8 = [i for i in F8_VERDICT_LAYERS if i not in ids]
    if miss_f8:
        print("[FAIL] F8 判决清单未落地：缺 %s（清单=%s · 来源=%s）"
              % (",".join(miss_f8), ",".join(F8_VERDICT_LAYERS), F8_VERDICT_SRC))
        fails.append("f8")
        ok = False

    if problems:
        ok = False
        fails.append("fields")
        print("[FAIL] 不合规层（列名）共 %d 条：" % len(problems))
        for lid, title, why in problems:
            print("       - %s  %s  :: %s" % (lid, title, why))
    else:
        print("[OK] 每一层都满足 : 要么四件齐，要么带非空收线理由 + 非空复活条件")

    # 交叉核：§4 收线表 的 C 集合 必须 == C 层集合
    tids = closed_table_ids(text)
    cids = {l["id"] for l in closed}
    if tids == cids:
        print("[交叉核] 收线表 C 集合 == C 层集合 : OK  (%s)" % ",".join(sorted(cids)))
    else:
        ok = False
        fails.append("xtable")
        print("[FAIL] 收线表 C 集合 %s != C 层集合 %s"
              % (sorted(tids), sorted(cids)))

    # 闸的入口：文档必须带「## 可执行判据」段 + 调用本脚本的命令
    has_section = "## 可执行判据" in text
    has_cmd = "a4_abstractions.py" in text
    if has_section and has_cmd:
        print("[闸] 含「## 可执行判据」段 + 命令 : OK")
    else:
        ok = False
        fails.append("gate")
        print("[FAIL] 缺「## 可执行判据」段(=%s) 或缺命令(=%s)" % (has_section, has_cmd))

    print("RESULT: %s (rc=%d)" % ("OK" if ok else "FAIL", 0 if ok else 2))
    return 0 if ok else 2


def selftest():
    print("=== selftest：拿已知样本喂闸（准则 10：会红 + 不是恒红）===")
    cases = []

    missing = ("缺字段样本", """### L1 假层·缺禁止
- **买到什么**：能算出 A
- **花什么代价**：要观测 B
- **可测差别**：预测 C
""", True, "缺/空字段")

    empty = ("空值样本", """### L1 假层·禁止写「无」
- **买到什么**：能算出 A
- **花什么代价**：要观测 B
- **禁止什么**：无
- **可测差别**：预测 C
""", True, "缺/空字段")

    good = ("齐全样本（负向对照）", """### L1 假层·齐全
- **买到什么**：能算出 A
- **花什么代价**：要观测 B
- **禁止什么**：排除 D
- **可测差别**：预测 C
""", False, "")

    closed_noreason = ("收线层·无理由", """### C1 假收线层
**对象**：x
""", True, "收线理由")

    # ⚠ 收线层这一族：红的两个方向（单元格空 / 整列缺） + 绿的一半（其余逐字相同）
    closed_revival_empty = ("收线层·有理由·复活条件空（已知必红）", """### C1 假收线层·复活条件写「—」
- **收线理由**：理由非空（这一半是绿的）

| 层 | 名称 | 为什么收线（S3 判据） | 复活条件（仍可达？） |
|---|---|---|---|
| **C1** | 假收线层 | 理由非空 | — |
""", True, "复活条件")

    closed_revival_col_missing = ("收线层·表里根本没有复活条件列（已知必红）", """### C1 假收线层·没有那一列
- **收线理由**：理由非空

| 层 | 名称 | 为什么收线（S3 判据） |
|---|---|---|
| **C1** | 假收线层 | 理由非空 |
""", True, "复活条件")

    closed_revival_ok = ("收线层·有理由+复活条件（负向对照）", """### C1 假收线层·齐全
- **收线理由**：理由非空

| 层 | 名称 | 为什么收线（S3 判据） | 复活条件（仍可达？） |
|---|---|---|---|
| **C1** | 假收线层 | 理由非空 | 找到一个不变量标量并让它能被实测打红 |
""", False, "")

    cases = [missing, empty, good, closed_noreason,
             closed_revival_empty, closed_revival_col_missing, closed_revival_ok]

    all_pass = True
    for name, text, expect_red, must_mention in cases:
        _, kept, closed, problems, _bad = check(text)
        got_red = len(problems) > 0
        verdict = "RED" if got_red else "GREEN"
        want = "RED" if expect_red else "GREEN"
        hit = (got_red == expect_red)
        # ⚠ 光「红了」不够：还要红在【本条判据】上（被别条蕴含的断言恒真）
        if hit and must_mention:
            hit = any(must_mention in p[2] for p in problems)
        all_pass = all_pass and hit
        detail = "; ".join("%s::%s" % (p[0], p[2]) for p in problems) or "(无问题)"
        print("  [%s] %-34s 期望=%s 实际=%s 判据命中=%s  %s"
              % ("PASS" if hit else "FAIL", name, want, verdict, must_mention or "-", detail))

    print("RESULT: %s (rc=%d)" % ("OK" if all_pass else "FAIL", 0 if all_pass else 2))
    return 0 if all_pass else 2


def _synth_doc(kept_ids, closed_ids):
    """造一份【除层数 / F8 id 外全部合规】的合成文档（⛔ 不是仓库文件，只在内存里）——
    这样每一次红都只能归因到【本轮要证的那一条】，⛔ 不会被别的判据抢红（准则：喂靶先红的那条不一定是你要证的）。"""
    out = ["# 合成件（selftest 夹具 · ⛔ 非仓库文件）", ""]
    for lid in kept_ids:
        out += ["### %s 合成保留层" % lid,
                "- **买到什么**：能算出 A",
                "- **花什么代价**：要观测 B",
                "- **禁止什么**：排除 D",
                "- **可测差别**：预测 C", ""]
    for cid in closed_ids:
        out += ["### %s 合成收线层" % cid, "- **收线理由**：理由非空", ""]
    out += ["## §4 收线表", "",
            "| 层 | 名称 | 为什么收线（S3 判据） | 复活条件（仍可达？） |",
            "|---|---|---|---|"]
    for cid in closed_ids:
        out += ["| **%s** | 合成 | 理由非空 | 某条复活条件 |" % cid]
    out += ["", "## 可执行判据", "", "```",
            "python -X utf8 docs/marathon/a4_abstractions.py", "```", ""]
    return "\n".join(out)


def selftest_report():
    """⭐ report 级喂靶：把层数下界 ↔ F8 判决清单 ↔ 齐全 三格喂进 `report()` 本身。

    ⚠ 为什么必须单独做：旧 `selftest()` 只调 `check()`，而 `MIN_TOTAL` 与 F8 对账**只活在 `report()` 里**
    ⇒ 那条判据此前**从未被喂过任何样本**（「一条不在自动通路上的断言 = 不存在」）。
    """
    print()
    print("=== selftest·report 级：层数下界 / F8 判决清单 / 齐全（准则 10：会红 + 不是恒红）===")
    L13 = ["L%d" % i for i in range(1, 14)]
    C4 = ["C1", "C2", "C3", "C4"]
    cases = [
        # 缺一个【非 F8】层 ⇒ 只打 floor，⛔ 不碰 f8（隔离）
        ("层数下界（16<17）", _synth_doc([x for x in L13 if x != "L1"], C4), ["floor"]),
        # 层数够 17、但 F8 点名的 C4 不在 ⇒ 只打 f8（隔离）
        ("F8 清单缺 C4", _synth_doc(L13, ["C1", "C2", "C3", "C5"]), ["f8"]),
        # 负向对照：17 层且 F8 齐 ⇒ 必须【一条都不红】
        ("齐全（负向对照）", _synth_doc(L13, C4), []),
    ]
    all_pass = True
    for name, text, expect in cases:
        fails = []
        rc = report(text, "<selftest:%s>" % name, fails=fails)
        got = sorted(set(fails))
        hit = (got == sorted(set(expect))) and ((rc == 0) == (not expect))
        all_pass = all_pass and hit
        print("  [%s] %-18s 期望红在=%-9s 实际=%-9s rc=%d"
              % ("PASS" if hit else "FAIL", name, ",".join(expect) or "（无）",
                 ",".join(got) or "（无）", rc))
    print("RESULT: %s" % ("OK" if all_pass else "FAIL"))
    return 0 if all_pass else 2


def main(argv):
    if "--selftest" in argv:
        rc1 = selftest()
        rc2 = selftest_report()
        return 0 if (rc1 == 0 and rc2 == 0) else 2
    args = [a for a in argv[1:] if not a.startswith("-")]
    md = args[0] if args else DEFAULT_MD
    p = pathlib.Path(md)
    if not p.is_file():
        print("[FAIL] 找不到文档：%s" % md)
        return 2
    text = p.read_text(encoding="utf-8")
    return report(text, md)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
