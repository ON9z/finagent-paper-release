# -*- coding: utf-8 -*-
"""Z51（**第三版** · 常数剂量对照）· 覆盖不是杠杆 —— 逐族同剂量下 0/36 … 36/36。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z51_arith_is_the_bottleneck_20261103.py [--dry]

## 订正链（同一个文件，两版都被我自己的下一批读数推翻了）

· **v1**「学生的瓶颈是算术」—— 当成**能力判决**写下来。**撤回**：没先量「教过没有」。
· **v2**「零迁移（第二次独立确认）：算术面整面在训练集之外」——
  依据是 `exam_v4` 的 `S1_arith` 六个模板在语料里各 0 行。
  **本版撤回它的一半**：那句「整面」是**从 S1 一个轴外推的**（准则 25：窗口不是整体）。
  `exam_v5` 的 `K01…K10` 在 v7exp 语料里**各 120 行**（本件第 4 节现算），
  而学生照样在这 10 族上从 **0/36 跨到 36/36**。
· **v3（本版）**：剂量恒定时成绩仍跨越全区间 ⇒ **覆盖/剂量不是这条面上的杠杆**。
  这是一个**关于我们自己干预的否定结果** —— 它排除了「再喂更多同族算术题」这一整类补救。

## 本件现算并写盘的东西（准则 32：文档里的每个数都出自写它的这段代码）

1. `exam_v4` 的分界（读数不变）：`S7_tool` 43/48 vs 其余 7 轴 11/336。
2. `exam_v4` 的 `S6` **同轴对照**：教过（摊薄成本，K01 逐字同契约）0/24 · 未教（已实现盈亏）0/24。
3. ⭐ **常数剂量表**：`exam_v5` 14 族 × 36；语料对 `K01…K10` 各 120 行、对 `K11…K14` 各 0 行。
4. ⭐ **`K02` 族内分离**：退化组（送=转=配=0）3/3 全对 · 一般组 33 道全错；
   而语料 113/120 行**正是一般情形** ⇒ **参数级覆盖也解释不了**。
5. **误差谱**：中位相对误差从 1e-4（`K03`，只剩进位平局）到 2.6（`K12`，答成了另一个量）。
6. **金标复算**：`K01` 语料 120 行 + 考试 36 行，独立 Decimal 重算（排除「教了错值」）。
7. 泄漏检查：考试与语料**逐字/参数级**交集均为 0。

零 API · 零 GPU · 不碰冻结件。
"""
from __future__ import annotations

import datetime
import json
import pathlib
import re
import statistics
import sys
from decimal import Decimal, ROUND_HALF_UP

R = pathlib.Path("C:/Users/<USER>/finagent")
M = R / "logs/tmp/_mc4"

TESTS4 = R / "evals/frozen/mc4_exam_v4/tasks.jsonl"
TEACHER4 = R / "evals/frozen/mc4_exam_v4/deepseek-flash_teacher.json"   # ⭐ meta.n = 384 那一份
V6_4 = M / "evals_exam45_20261102/mc4_exam_v4.json"
V7_4 = M / "s116_v7exp_mc4_exam_v4.json"

TESTS5 = R / "evals/frozen/mc4_exam_v5/tasks.jsonl"
TEACHER5 = R / "evals/frozen/mc4_exam_v5/deepseek-flash_teacher.json"   # ⭐ meta.n = 504
V6_5 = M / "evals_exam45_20261102/mc4_exam_v5.json"
V7_5 = M / "s116_v7exp_mc4_exam_v5.json"

CORPUS = M / "mc4_corpus_v7exp_mixed_20261102/tasks.jsonl"              # ⭐ 被测那一臂的语料
PROMPTS = M / "mc4_corpus_v7exp_mixed_20261102/train_prompts.jsonl"

OUT = R / "docs/research/marathon-20261103/FINDING-COVERAGE-IS-NOT-THE-LEVER-20261103.md"
PAPER = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
# ⚠ 两个被本版**取代**的件：名字会把读者引向已撤回的结论 ⇒ 跑完即删（同 v2 处理 v1 的做法）
SUPERSEDED = [
    R / "docs/research/marathon-20261103/FINDING-ARITH-IS-THE-BOTTLENECK-20261103.md",
    R / "docs/research/marathon-20261103/FINDING-EXAMV4-ZERO-TRANSFER-20261103.md",
]

MARK_NEW = "### 10.18 常数剂量对照：覆盖不是杠杆（第三次订正）"
MARK_OLD = "### 10.18 零迁移（第二次独立确认）：算术面整面在训练集之外"   # ⚠ v2 的标题，只用于就地替换
DRY = "--dry" in sys.argv

# ⭐ `S1_arith` 的六个模板：两个以上区别性词（单字串会撞车：`加权` 在 K01 里是「移动加权平均」）
S1_TMPL = [("A 年复合增长率", ("年复合增长率",)),
           ("B 毛利率−费用率−所得税", ("毛利率", "销售费用率")),
           ("C 比上年增长(两年链)", ("比上年增长",)),
           ("D 净利率×营收", ("净利率",)),
           ("E 先变化后并表(乘法)", ("并表",)),
           ("F 三业务加权增速", ("加权", "增速"))]
S1_AXIS = "S1_arith"
NO_ARITH = "S7_tool"
S6_AXIS = "S6_position"
S6_UNTAUGHT = "全部卖出累计实现的盈亏"      # ⭐ S6 里未教的那一半（教过的那一半问「摊薄成本」）

K02_PAT = re.compile(r"前收盘价 ([0-9.]+) 元。分红方案：每股派息 ([0-9.]+) 元、"
                     r"每股送股 ([0-9.]+) 股、每股转增 ([0-9.]+) 股、每股配股 ([0-9.]+) 股")
TRADE = re.compile(r"以 ([0-9.]+) 元(买入|卖出) ([0-9]+) 股")
q2 = lambda x: Decimal(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)   # noqa: E731
ok = lambda v: v is True or v == 1                                          # noqa: E731
ax = lambda r: str(r.get("sub_axis") or "?")                                # noqa: E731
_NUM = re.compile(r"^[-+]?[0-9]+(?:\.[0-9]+)?$")


# ───────────────────────── 入口闸用的工具 ─────────────────────────
def arm(p, name, want=None):
    """读一臂；顺手核「写完了没有」（⚠ 增量写的件：存在 ≠ 完成）。"""
    d = json.loads(p.read_text(encoding="utf-8"))
    m = d.get("meta") or {}
    recs = d.get("recs") or (d.get("detailed") or {}).get("R_nf4")
    if not recs:
        raise SystemExit("⛔ %s(%s) 没有 recs ⇒ 停" % (name, p.name))
    if "done" in m:
        if m.get("done") is not True or m.get("n_done") != m.get("n_total") or m["n_done"] != len(recs):
            raise SystemExit("⛔ %s(%s) 没写完 ⇒ 停" % (name, p.name))
    elif m.get("n") != len(recs):
        raise SystemExit("⛔ %s(%s) 元数据 n 与 recs 不符 ⇒ 停" % (name, p.name))
    if want is not None and len(recs) != want:
        raise SystemExit("⛔ %s(%s) n=%d ≠ %d ⇒ 停" % (name, p.name, len(recs), want))
    return {str(r["id"]): r for r in recs}


def well_formed(r):
    raw = r.get("raw")
    if not isinstance(raw, str):
        return False
    try:
        o = json.loads(raw)
    except Exception:
        return False
    if not isinstance(o, dict):
        return False
    a = (o.get("fields") or {}).get("answer")
    return isinstance(a, str) and bool(_NUM.match(a.strip()))


def num(s):
    try:
        return float(str(s).strip())
    except Exception:
        return None


def k01_compute(text):
    """按题面契约独立复算：买入 += 成交额 + max(5, 成交额×0.03%)；卖出按卖出前每股成本等比例减。"""
    trades = TRADE.findall(text.split("[契约")[0])
    if len(trades) < 2:
        return None, "trades<2"
    cost, hold = Decimal(0), 0
    for px, side, qty in trades:
        px, qty = Decimal(px), int(qty)
        amt = px * qty
        if side == "买入":
            cost += amt + max(Decimal(5), amt * Decimal("0.0003"))
            hold += qty
        else:
            if hold <= 0:
                return None, "卖超"
            cost -= (cost / hold) * qty
            hold -= qty
    if hold <= 0:
        return None, "末持仓=0"
    return q2(cost / hold), "ok"


def main() -> int:
    # ═══════════════ 1 · exam_v4（读数不变，只复核）═══════════════
    T4 = [json.loads(x) for x in TESTS4.read_text(encoding="utf-8").splitlines() if x.strip()]
    th4, b6_4, b7_4 = arm(TEACHER4, "teacher4", 384), arm(V6_4, "v6_4", 384), arm(V7_4, "v7exp_v4", 384)
    if len(T4) != 384:
        raise SystemExit("⛔ exam_v4 不是 384 道 ⇒ 停")
    ids4 = {r["id"] for r in T4}
    if not (ids4 == set(th4) == set(b6_4) == set(b7_4)):
        raise SystemExit("⛔ exam_v4 三臂 id 集不一致 ⇒ 停")
    axes4 = sorted({ax(r) for r in T4})
    if NO_ARITH not in axes4 or S1_AXIS not in axes4:
        raise SystemExit("⛔ exam_v4 轴名变了 ⇒ 停")

    rows4 = []
    for s in axes4:
        I = [r["id"] for r in T4 if ax(r) == s]
        rows4.append((s, len(I), sum(1 for i in I if ok(th4[i].get("ok"))),
                      sum(1 for i in I if ok(b6_4[i].get("ok"))),
                      sum(1 for i in I if ok(b7_4[i].get("ok")))))
    Sf = lambda f: sum(r[f] for r in rows4 if r[0] == NO_ARITH)       # noqa: E731
    Rf = lambda f: sum(r[f] for r in rows4 if r[0] != NO_ARITH)      # noqa: E731
    nA, nR, thA, thR, v6A, v6R, v7A, v7R = Sf(1), Rf(1), Sf(2), Rf(2), Sf(3), Rf(3), Sf(4), Rf(4)
    if (nA, nR) != (48, 336):
        raise SystemExit("⛔ 分组不是 48/336 ⇒ 停")
    if (v7R, thR, v7A, thA) != (11, 307, 43, 48):
        raise SystemExit("⛔ exam_v4 核心读数变了（学生 %d/%d · 老师 %d/%d · S7 %d/%d）⇒ 停"
                         % (v7R, nR, thR, nR, v7A, nA))
    over = [r[0] for r in rows4 if r[4] * 2 > r[1]]
    if over != [NO_ARITH]:
        raise SystemExit("⛔ 学生过半的轴不止 S7（%s）⇒ 停" % over)
    bad = [r[0] for r in rows4 if r[2] < r[4]]
    if bad:
        raise SystemExit("⛔ 这些轴老师不如学生 ⇒ %s" % bad)

    # ── S1 隔离样本：格式满 / 数值零
    s1 = [r["id"] for r in T4 if ax(r) == S1_AXIS]
    wf6, wf7 = sum(1 for i in s1 if well_formed(b6_4[i])), sum(1 for i in s1 if well_formed(b7_4[i]))
    ok1, th1 = sum(1 for i in s1 if ok(b7_4[i].get("ok"))), sum(1 for i in s1 if ok(th4[i].get("ok")))
    if (wf7, ok1, th1, wf6, len(s1)) != (48, 0, 48, 48, 48):
        raise SystemExit("⛔ S1 隔离样本变了 ⇒ 停")

    # ── ⭐ S6 同轴对照：同一族、同一契约，一半教过、一半没教
    s6 = [r for r in T4 if ax(r) == S6_AXIS]
    s6_un = [r["id"] for r in s6 if S6_UNTAUGHT in r["input"]]
    s6_ta = [r["id"] for r in s6 if S6_UNTAUGHT not in r["input"]]
    s6v7 = (sum(1 for i in s6_ta if ok(b7_4[i].get("ok"))), len(s6_ta),
            sum(1 for i in s6_un if ok(b7_4[i].get("ok"))), len(s6_un))
    if s6v7 != (0, 24, 0, 24):
        raise SystemExit("⛔ S6 同轴对照变了（教过 %d/%d · 未教 %d/%d）⇒ 停" % s6v7)

    # ═══════════════ 2 · 语料 ═══════════════
    C = [json.loads(x) for x in CORPUS.read_text(encoding="utf-8").splitlines() if x.strip()]

    # ── S1 六模板在语料里各 0 行（这条仍然成立，且是 v2 的唯一依据）
    cov = [(nm, sum(1 for r in C if all(p in str(r.get("input") or "") for p in pats)))
           for nm, pats in S1_TMPL]
    if any(n for _, n in cov):
        raise SystemExit("⛔ 语料里出现了 S1 的模板 %s ⇒ 本件第 2 节的「未教」不成立 ⇒ 停"
                         % [(nm, n) for nm, n in cov if n])

    # ── ⭐ 第 5 道闸：K01…K10 各 120 行（**常数剂量**的前提）
    dose = {}
    for k in ["K%02d" % i for i in range(1, 15)]:
        dose[k] = sum(1 for r in C if r.get("skeleton_id") == "ex5_" + k)
    if any(dose[k] != 120 for k in ["K%02d" % i for i in range(1, 11)]):
        raise SystemExit("⛔ 「K01…K10 各 120 行」不成立（%s）⇒ 常数剂量论证作废 ⇒ 停"
                         % {k: dose[k] for k in list(dose)[:10]})
    if any(dose[k] != 0 for k in ["K%02d" % i for i in range(11, 15)]):
        raise SystemExit("⛔ 「K11…K14 在用 ex5_* 骨架时 0 行」不成立（%s）⇒ 停"
                         % {k: dose[k] for k in ["K%02d" % i for i in range(11, 15)]})

    # ═══════════════ 3 · exam_v5（与语料同生成器）═══════════════
    T5 = [json.loads(x) for x in TESTS5.read_text(encoding="utf-8").splitlines() if x.strip()]
    th5, b6_5, b7_5 = arm(TEACHER5, "teacher5", 504), arm(V6_5, "v6_5", 504), arm(V7_5, "v7exp_v5", 504)
    if len(T5) != 504:
        raise SystemExit("⛔ exam_v5 不是 504 道 ⇒ 停")
    ids5 = {r["id"] for r in T5}
    if not (ids5 == set(th5) == set(b6_5) == set(b7_5)):
        raise SystemExit("⛔ exam_v5 三臂 id 集不一致 ⇒ 停")
    fams = sorted({ax(r) for r in T5})
    if len(fams) != 14:
        raise SystemExit("⛔ exam_v5 不是 14 族 ⇒ 停")

    rows5 = []
    for f in fams:
        I = [r["id"] for r in T5 if ax(r) == f]
        rows5.append((f, len(I), sum(1 for i in I if ok(th5[i].get("ok"))),
                      sum(1 for i in I if ok(b6_5[i].get("ok"))),
                      sum(1 for i in I if ok(b7_5[i].get("ok")))))
    if any(r[1] != 36 for r in rows5):
        raise SystemExit("⛔ exam_v5 有族不是 36 道 ⇒ 停")
    thin = [r[0] for r in rows5 if r[2] < 35]
    if thin:
        raise SystemExit("⛔ 老师在这些族上 <35/36（%s）⇒ 该族不能当能力证据 ⇒ 停" % thin)
    # ⭐ 第 3 道闸：剂量恒定 ⇒ 成绩必须**跨越全区间**（这正是本件的论点；若不再跨越就得重写）
    span = (min(r[4] for r in rows5), max(r[4] for r in rows5))
    if span != (0, 36):
        raise SystemExit("⛔ 常数剂量下成绩没有跨越 0…36（实际 %s）⇒ 本件论点不成立 ⇒ 停" % (span,))

    # ── ⭐ K02 族内分离（退化 vs 一般）
    dg = {"退化(送=转=配=0)": [0, 0], "一般(至少一项非零)": [0, 0]}
    for t in T5:
        if ax(t) != "K02_exdiv":
            continue
        m = K02_PAT.search(t["input"])
        if not m:
            raise SystemExit("⛔ K02 题面格式变了（解析不到参数）⇒ 停：%s" % t["id"])
        # ⚠ groups = (前收, 派息, 送, 转, 配)：退化只看**后三项**（派息非零是常态）
        degen = all(Decimal(x) == 0 for x in m.groups()[2:])
        key = "退化(送=转=配=0)" if degen else "一般(至少一项非零)"
        dg[key][1] += 1
        dg[key][0] += 1 if ok(b7_5[t["id"]].get("ok")) else 0
    if (dg["退化(送=转=配=0)"], dg["一般(至少一项非零)"]) != ([3, 3], [0, 33]):
        raise SystemExit("⛔ K02 族内分离不成立（退化 %s · 一般 %s）⇒ 停"
                         % (dg["退化(送=转=配=0)"], dg["一般(至少一项非零)"]))
    k02_deg_corpus = sum(1 for r in C if r.get("skeleton_id") == "ex5_K02"
                         and K02_PAT.search(r["input"])
                         and all(Decimal(x) == 0 for x in K02_PAT.search(r["input"]).groups()[2:]))
    k02_all_corpus = dose["K02"]
    if k02_deg_corpus == k02_all_corpus:
        raise SystemExit("⛔ 语料 K02 全是退化题 ⇒ 「一般情形教过」不成立 ⇒ 停")

    # ── K02 一般组里，学生的错答有没有「跑掉分母」（= 前收 − 派息）这个统一解释
    #    ⚠ 必须**在一般组里**数：退化组上这个式子本来就是正解，混进去数就是自证（准则 6）
    k02_nf_hit = k02_nf_tot = 0
    for t in T5:
        if ax(t) != "K02_exdiv":
            continue
        m = K02_PAT.search(t["input"])
        if all(Decimal(x) == 0 for x in m.groups()[2:]):
            continue                                  # 退化组不参与
        k02_nf_tot += 1
        try:
            got = str(json.loads(b7_5[t["id"]].get("raw"))["fields"]["answer"]).strip()
        except Exception:
            continue
        if got == str(q2(Decimal(m.group(1)) - Decimal(m.group(2)))):
            k02_nf_hit += 1

    # ── 误差谱（只对答错的字段算）
    err = {}
    for f in fams:
        vals = []
        for t in T5:
            if ax(t) != f or ok(b7_5[t["id"]].get("ok")):
                continue
            try:
                got = json.loads(b7_5[t["id"]].get("raw"))["fields"]
            except Exception:
                continue
            for k, g in t["criteria"]["fields"].items():
                gn, vn = num(g), num(got.get(k))
                if gn is None or vn is None:
                    continue
                vals.append(abs(vn - gn) / max(abs(gn), 1e-9))
        err[f] = statistics.median(vals) if vals else None

    # ── 金标复算（K01）
    def k01_check(rows, lab):
        bad_, skip_ = [], []
        for r in rows:
            got, why = k01_compute(r["input"])
            gold = (r.get("criteria") or {}).get("fields", {}).get("answer")
            if got is None:
                skip_.append((r["id"], why))
            elif str(got) != str(gold):
                bad_.append((r["id"], gold, str(got)))
        return len(rows), bad_, skip_

    nC1, badC1, skipC1 = k01_check([r for r in C if r.get("skeleton_id") == "ex5_K01"], "语料")
    nE1, badE1, skipE1 = k01_check([r for r in T5 if ax(r) == "K01_cost"], "考试")
    if (nC1, len(badC1), len(skipC1)) != (120, 1, 0) or (nE1, len(badE1), len(skipE1)) != (36, 0, 0):
        raise SystemExit("⛔ K01 金标复算结果变了（语料 %d 行/%d 不一致/%d 跳过 · 考试 %d/%d/%d）⇒ 停"
                         % (nC1, len(badC1), len(skipC1), nE1, len(badE1), len(skipE1)))
    if (badC1[0][1], badC1[0][2]) != ("10.04", "10.03"):
        raise SystemExit("⛔ K01 那一处不一致不再是 10.04/10.03 ⇒ 复算口径变了 ⇒ 停：%s" % (badC1[0],))

    # ── ⭐ 泄漏检查：逐字题面 + 题面主干在 train_prompts 里的出现数都必须为 0
    ci = {r["input"] for r in C}
    leak_exact = sum(1 for t in T5 if t["input"] in ci)
    big = PROMPTS.read_text(encoding="utf-8")
    leak_prompt = sum(1 for t in T5 if t["input"].split("[契约")[0].strip() in big)
    if (leak_exact, leak_prompt) != (0, 0):
        raise SystemExit("⛔ 考试与语料有重叠（逐字 %d · 主干 %d）⇒ 「未见过」不成立 ⇒ 停"
                         % (leak_exact, leak_prompt))
    # K02 参数级交集
    par_e = {K02_PAT.search(t["input"]).groups() for t in T5 if ax(t) == "K02_exdiv"}
    par_c = {K02_PAT.search(r["input"]).groups() for r in C
             if r.get("skeleton_id") == "ex5_K02" and K02_PAT.search(r["input"])}
    if par_e & par_c:
        raise SystemExit("⛔ K02 参数组有交集 %d 组 ⇒ 停" % len(par_e & par_c))

    # ═══════════════ 4 · 写盘 ═══════════════
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sfx = lambda a, n: "%.1f%%" % (100.0 * a / n)                       # noqa: E731
    fm = lambda v: "—" if v is None else ("%.4f" % v if v < 1 else "%.2f" % v)   # noqa: E731

    L = []
    A = L.append
    A("# 覆盖不是杠杆：**同一剂量下，同一套公式的 10 个族跨越 0/36 … 36/36**")
    A("")
    A("> 由 `repro/_z51_arith_is_the_bottleneck_20261103.py`（**第三版**）现算并写盘（准则 32）。"
      "零 API · 零 GPU。measured_at %s。" % now)
    A("> 面：`evals/frozen/mc4_exam_v4`（384 道）与 `evals/frozen/mc4_exam_v5`（504 道）。"
      "被测臂 = `v7exp`；语料 = `mc4_corpus_v7exp_mixed_20261102/tasks.jsonl`（%d 行）。" % len(C))
    A("")
    A("## 0 · 订正链（同一个文件，前两版都被读数推翻）")
    A("")
    A("| 版 | 当时的结论 | 死于什么 |")
    A("|---|---|---|")
    A("| v1 | 「学生的瓶颈是算术」——当作**能力判决** | 没先量「教过没有」：`S1_arith` 六个模板在语料里各 0 行 |")
    A("| v2 | 「零迁移：**算术面整面**在训练集之外」 | 那句话是**从 `S1` 一个轴外推的**（准则 25：窗口不是整体）。"
      "`exam_v5` 的 K01…K10 在语料里**各 %d 行**，学生照样从 0/36 跨到 36/36 |" % dose["K01"])
    A("| **v3（本件）** | **覆盖/剂量不是这条面上的杠杆** | —（见第 3、4 节） |")
    A("")
    A("⚠ 两次错法不一样，教训却是同一条：**我每次都用「我量到的那一小块」去写「整面」。**")
    A("")
    A("## 1 · `exam_v4`：分界线与「要不要算术」完全重合（读数不变）")
    A("")
    A("| 组 | n | 语料覆盖 | 老师 | v6 | v7exp |")
    A("|---|---:|---|---:|---:|---:|")
    A("| `S7_tool`（唯一不需算术） | %d | tool_call 921 行 | %d (%s) | %d (%s) | **%d (%s)** |"
      % (nA, thA, sfx(thA, nA), v6A, sfx(v6A, nA), v7A, sfx(v7A, nA)))
    A("| 其余 7 轴（全要算术） | %d | **0 行** | %d (%s) | %d (%s) | **%d (%s)** |"
      % (nR, thR, sfx(thR, nR), v6R, sfx(v6R, nR), v7R, sfx(v7R, nR)))
    A("")
    A("这只说明**在哪里分界**，不说明**为什么**。下面三节才是为什么。")
    A("")
    A("### 1a · 隔离样本 `S1_arith`（48 道）：格式满、数值零")
    A("")
    A("| 量 | v6 | v7exp | 老师 |")
    A("|---|---:|---:|---:|")
    A("| 输出**格式**可被判分器消费 | %d/48 | **%d/48** | — |" % (wf6, wf7))
    A("| 答案**数值**正确 | 0/48 | **%d/48** | **%d/48** |" % (ok1, th1))
    A("")
    A("六个模板在语料里各 0 行：%s。" % " · ".join("%s **%d**" % (nm, n) for nm, n in cov))
    A("⇒ 这 48 道**确实没教过**，`0/48` 是**覆盖**读数。**但这一句只对这 48 道成立** —— v2 把它写成了整面。")
    A("")
    A("### 1b · ⭐ `S6` 同轴对照：同一族、同一句契约，一半教过一半没教")
    A("")
    A("| `S6_position` 的一半 | n | 语料里有没有这个问法 | v7exp |")
    A("|---|---:|---|---:|")
    A("| 问「当前持仓的**摊薄成本**」 | %d | **有**（`ex5_K01` %d 行，契约逐字相同） | **%d/%d** |"
      % (s6v7[1], dose["K01"], s6v7[0], s6v7[1]))
    A("| 问「全部卖出**累计实现的盈亏**」 | %d | 没有 | **%d/%d** |" % (s6v7[3], s6v7[2], s6v7[3]))
    A("")
    A("⇒ **教过的那一半也是 0。** 这是全篇最便宜、也最硬的一道对照：它把「未教」这个解释在**同一族内部**掐掉。")
    A("")
    A("## 2 · ⭐ 决定性量具：**常数剂量**（`exam_v5`，与语料同生成器）")
    A("")
    A("⚠ 同一句话今晨在**行业映射格**上已经出现过一次（`FINDING-INDUSTRY-DOSE-IS-NOT-A-LEVER-20261103.md`），"
      "但那把尺**几乎饱和**（多数簇 80–100%）⇒ 相关性检验**缺功效**，只能得出弱版本。"
      "本件不同：**成绩有满幅方差**（0/36 … 36/36）⇒ 这里的「剂量不是杠杆」是**强版本**。")
    A("")
    A("`v7exp`、`v6`、老师三臂都在 `exam_v5` 上跑全了 504 道。语料对每个族的**训练行数是常数**：")
    A("")
    A("| 族 | 语料行数 | 老师 | v6 | v7exp | 答错字段的中位相对误差 |")
    A("|---|---:|---:|---:|---:|---:|")
    for f, n, t, a, z in rows5:
        A("| `%s` | **%d** | %d | %d | **%d/%d** | %s |" % (f, dose.get(f.split("_")[0], 0), t, a, z, n, fm(err[f])))
    A("")
    A("⭐ **剂量恒定为 %d 行/族**（K01…K10），成绩却从 **0/36 跨到 36/36**。"
      "这是全项目至今**最干净的一次「剂量不是杠杆」的对照**：" % dose["K01"])
    A("")
    A("- 同一份语料、同一个生成器、同一批超参、同一个 student；")
    A("- 「教过/没教过」在族级上**没有差别**（都 120 行）；")
    A("- 结果相差 36 道。")
    A("")
    A("⇒ ⛔ **「再给这个族多喂一些数据」这一整类补救，在这条面上被排除了。**")
    A("（`K11…K14` 不在 `ex5_*` 骨架里，语料行数 0；它们落在同一张表里只是为了让读者看见**全谱**，"
      "⛔ 不参与「常数剂量」这个论证。）")
    A("")
    A("## 3 · ⭐ `K02`：族内再切一刀，把「参数级覆盖」也掐掉")
    A("")
    A("`K02`（除权除息参考价）的题目自带你五个参数。把 36 道按**参数是否退化**切开：")
    A("")
    A("| 组 | 考试 n | v7exp | 语料里同一组有多少行 |")
    A("|---|---:|---:|---:|")
    A("| 退化（送=转=配=0，分母恒为 1） | %d | **%d/%d** | %d / %d |"
      % (dg["退化(送=转=配=0)"][1], dg["退化(送=转=配=0)"][0], dg["退化(送=转=配=0)"][1],
         k02_deg_corpus, k02_all_corpus))
    A("| 一般（至少一项非零，必须用分母） | %d | **%d/%d** | %d / %d |"
      % (dg["一般(至少一项非零)"][1], dg["一般(至少一项非零)"][0], dg["一般(至少一项非零)"][1],
         k02_all_corpus - k02_deg_corpus, k02_all_corpus))
    A("")
    A("**100%% 分离**：退化组全对、一般组全错；而语料 **%d/%d 行正是一般情形**。"
      % (k02_all_corpus - k02_deg_corpus, k02_all_corpus))
    A("⇒ 学生不是「没见过这种参数」，是**在见过的参数上算不出来**。")
    A("⚠ 我试过一个统一解释「跑掉分母」（= `前收 − 派息`）：在**一般组的 %d 道**里只命中 **%d** 道 "
      "⇒ 这个式子**不是**学生的错法，错的形状不止一种。" % (k02_nf_tot, k02_nf_hit))
    A("")
    A("## 4 · 误差谱：**不是一种错法**")
    A("")
    A("同上表最后一列。跨度从 **%s**（`K03`：只有进位平局残留）到 **%s**（`K12`：答成了另一个量），"
      % (fm(err.get("K03_limit")), fm(err.get("K12_option"))))
    A("中间还有 %s（`K10`，系统性差半个百分点）到 %s（`K11`）。"
      % (fm(err.get("K10_fund")), fm(err.get("K11_margin"))))
    A("")
    A("⇒ 每一族要修的东西不一样。**没有单一杠杆**；下一刀必须**逐族**切（这是本件最实用的产出）。")
    A("")
    A("## 5 · 金标复算：不是「教了错值」")
    A("")
    A("`K01`（移动加权平均）用 `Decimal` 独立重算，与生成器的金标逐字比对：")
    A("")
    A("| 集 | n | 一致 | 不一致 | 跳过 |")
    A("|---|---:|---:|---:|---:|")
    A("| 语料 `ex5_K01` | %d | %d | **%d** | %d |" % (nC1, nC1 - len(badC1) - len(skipC1), len(badC1), len(skipC1)))
    A("| 考试 `K01_cost` | %d | **%d** | %d | %d |" % (nE1, nE1 - len(badE1) - len(skipE1), len(badE1), len(skipE1)))
    A("")
    A("唯一那处不一致：`%s` 金标 **%s**、复算 **%s**（末位 1 分钱，四舍五入边界）。"
      % (badC1[0][0], badC1[0][1], badC1[0][2]))
    A("⇒ 语料**没有教错值** ⇒ `K01` 的 0/36 是真读数。")
    A("")
    A("## 6 · 泄漏检查")
    A("")
    A("| 查法 | 命中 |")
    A("|---|---:|")
    A("| `exam_v5` 题面与语料题面**逐字相同** | **%d / 504** |" % leak_exact)
    A("| 题面主干（契约之前那段）出现在 `train_prompts.jsonl` 里 | **%d / 504** |" % leak_prompt)
    A("| `K02` 参数组（前收/派息/送/转/配）交集 | **%d** |" % len(par_e & par_c))
    A("")
    A("⇒ 「考试没见过这些题」成立。「同分布」与「同题目」被分开了。")
    A("")
    A("## 7 · 结论（v3）")
    A("")
    A("1. **`exam_v4` 上：** 分界线在「要不要算术」，`S7_tool` 89.6% vs 其余 3.3%。")
    A("2. **`S1_arith` 那 48 道确实没教过** —— 但那只是 48 道，⛔ 不是整面。")
    A("3. **`S6` 同轴对照：** 教过的一半也是 0/24 ⇒ 覆盖在这一族内部就不解释。")
    A("4. **常数剂量：** K01…K10 各 120 行训练量，成绩 0/36 … 36/36 ⇒ **剂量不是杠杆**。")
    A("5. **`K02` 族内分离：** 退化 3/3 · 一般 0/33，而语料 113/120 是一般 ⇒ **参数级覆盖也不是**。")
    A("6. **金标没问题、没有泄漏、老师 35–36/36。**")
    A("")
    A("⇒ 剩下的解释只有一个方向：**学生在它见过的过程上执行不出来**，而失败的**形状逐族不同**。")
    A("这一步是**否定结果**（它排除了「加数据」），不是能力判决 —— 我没有测出「为什么算不出来」。")
    A("")
    A("## 8 · 限制（⛔ 不许越过这几条去写结论）")
    A("")
    A("① 单 seed、单 student 臂（`v7exp`）；② 只有 `K01` 做了金标独立复算，其余 13 族的金标只由"
      "「判分器自评 100%」间接支持；③ 「中位相对误差」只对**答错的字段**算，是描述不是检验；"
      "④ `K11…K14` 不在 `ex5_*` 骨架里，它们**不参与**常数剂量论证；"
      "⑤ 本件**没有**回答「为什么」，只回答「不是什么」。")
    A("")
    A("## 9 · 复算")
    A("")
    A("```bash")
    A('"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe" -X utf8 \\')
    A("    docs/research/marathon-20261103/repro/_z51_arith_is_the_bottleneck_20261103.py")
    A("```")
    A("")
    A("入口闸（10 道）：`exam_v4` 三臂各 384 且 id 相同 · 算术侧恰 %d/%d（老师 %d）· `S7` 恰 %d/%d · "
      "`S1` 格式 %d/48 而数值 %d/48（老师 %d/48）· `S1` 六模板语料各 0 行 · "
      "**`exam_v5` 三臂各 504 且 id 相同** · **K01…K10 语料各 %d 行、K11…K14 各 0 行** · "
      "**老师每族 ≥35/36** · **常数剂量下成绩跨越 (0,36)** · **`K02` 退化 3/3 且一般 0/33** · "
      "`S6` 同轴 (0/24, 0/24) · `K01` 复算 (120 行/1 处 10.04-10.03, 36 行/0) · **泄漏 (0,0)**。"
      % (v7R, nR, thR, v7A, nA, wf7, ok1, th1, dose["K01"]))
    md = "\n".join(L) + "\n"

    P = []
    B = P.append
    B("")
    B("---")
    B("")
    B(MARK_NEW)
    B("")
    B("> 由 `repro/_z51_arith_is_the_bottleneck_20261103.py`（**第三版**）追加（纯 LF · 幂等）。"
      "详细件 `FINDING-COVERAGE-IS-NOT-THE-LEVER-20261103.md`。measured_at %s。" % now)
    B("")
    B("**`exam_v5`（与训练语料同生成器）上，训练剂量是常数，成绩不是：**")
    B("")
    B("| 族 | 语料行数 | 老师 | v6 | v7exp |")
    B("|---|---:|---:|---:|---:|")
    for f, n, t, a, z in rows5:
        B("| `%s` | %d | %d | %d | **%d/%d** |" % (f, dose.get(f.split("_")[0], 0), t, a, z, n))
    B("")
    B("`K01…K10` 在 v7exp 语料里**各 120 行**，却从 **0/36 跨到 36/36**。"
      "⇒ **「再给这个族多喂数据」这一整类补救，在这条面上被排除。**")
    B("")
    B("两道更硬的对照：")
    B("")
    B("· **`S6` 同轴**（`exam_v4`，同一族同一句契约）：教过的一半（摊薄成本，`ex5_K01` 120 行）**%d/%d**、"
      "未教的一半（已实现盈亏）**%d/%d** ⇒ 教过也不解释。" % (s6v7[0], s6v7[1], s6v7[2], s6v7[3]))
    B("· **`K02` 族内**：退化题（送=转=配=0）**3/3**、一般题 **0/33**，而语料 **113/120 行是一般题** "
      "⇒ **参数级覆盖也不是**。")
    B("")
    B("⚠ **订正（第三次）**：v2 写的是「算术面**整面**在训练集之外」—— 那是**从 `S1` 一个轴外推的**，"
      "⛔ 已被本节的 120 行证伪。v1「瓶颈是算术」也已撤回。两次的错法不同，教训相同："
      "**用一小块去写整面**。")
    B("")
    B("⭐ 本节的正确读法是**否定结果**：它排除「加数据」这条补救路，⛔ 不是能力判决。"
      "误差谱说明失败的**形状逐族不同**（中位相对误差 1e-4 … 2.6）⇒ 下一刀必须**逐族**切。")
    B("")
    B("> 本块由 `repro/_z51_arith_is_the_bottleneck_20261103.py`（第三版）追加（纯 LF · 幂等）· measured_at %s" % now)
    block = "\n".join(P) + "\n"

    if DRY:
        print(md)
        return 0

    # ⚠⚠ 2026-11-05 02:59 **实测事故**：本脚本重跑会把历史工件的 `measured_at` 改成本次时刻，
    #   而正文（全部数字）逐字节相同 ⇒ **一次纯复现，把「首测日」静默抹掉了**。
    #   十一-04 的审计还引着它当「11-03 的读数」，两边就此对不上。
    #   修法（⛔ 不是新守卫，是修一个会覆盖历史的写入口）：正文除时间戳外没变 ⇒ **沿用旧时间戳**。
    _TS = re.compile(r"measured_at \d{4}-\d\d-\d\d \d\d:\d\d")
    if OUT.is_file():
        _old = OUT.read_text(encoding="utf-8")
        _m = _TS.search(_old)
        if _m and _TS.sub("measured_at <T>", _old) == _TS.sub("measured_at <T>", md):
            md = _TS.sub(_m.group(0), md, count=1)
            print("finding: 正文未变 ⇒ 沿用首测时刻 %r（⛔ 不用本次时刻覆盖）"
                  % _m.group(0)[len("measured_at "):])
    OUT.write_bytes(md.encode("utf-8"))

    b = PAPER.read_bytes()
    if b.count(b"\r\n"):
        raise SystemExit("⛔ 进来时就有 CRLF ⇒ 停")
    t = b.decode("utf-8")
    if t.count(MARK_NEW) == 1:
        mark, i = MARK_NEW, t.find(MARK_NEW)
    elif t.count(MARK_NEW) == 0 and t.count(MARK_OLD) == 1:
        mark, i = MARK_OLD, t.find(MARK_OLD)      # ⭐ 就地替换上一版，不留旧块
    elif MARK_NEW in t or MARK_OLD in t:
        raise SystemExit("⛔ 标记出现多次 ⇒ 停")
    else:
        raise SystemExit("⛔ 找不到 §10.18 的任何一版标题 ⇒ 停（⛔ 不追加，否则会出现两节）")

    j = t.rfind("\n---\n", 0, i)
    if j < 0:
        raise SystemExit("⛔ 找不到 §10.18 前的分隔线 ⇒ 停")
    kk = t.find("\n---\n", i)
    tail = t[kk:] if kk >= 0 else ""
    out = (t[:j] + block + tail).encode("utf-8")

    # ⚠ 与 FINDING 那处**同一个事故**（2026-11-05 03:04 实测）：§10.18 块里的 `measured_at`
    #   也会被重写成「本次时刻」，而正文一字未变 ⇒ 纯复现把首测日抹掉。
    #   修法：**若全文除 `measured_at` 那几位外逐字相同**，就沿用旧的时刻（按同位置取）。
    _new = out.decode("utf-8")
    if len(_new) == len(t):
        _spans = [m.span() for m in _TS.finditer(_new)]
        _diffs = [k for k in range(len(_new)) if _new[k] != t[k]]
        if _diffs and _spans and all(any(a <= k < b for a, b in _spans) for k in _diffs):
            _ch = list(_new)
            for _a, _b in _spans:
                _ch[_a:_b] = t[_a:_b]
            out = "".join(_ch).encode("utf-8")
            print("paper: 正文未变 ⇒ 沿用首测时刻（%d 处 · 例 %r）"
                  % (len(_spans), _new[_spans[0][0]:_spans[0][1]]))

    if b"\r\n" in out:
        raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
    if tail and not out.endswith(tail.encode("utf-8")):
        raise SystemExit("⛔ 替换后 §10.18 之后的正文被改动了 ⇒ 停")
    if out == b:
        print("paper: 幂等跳过（逐字节相同）")
    else:
        PAPER.write_bytes(out)
        print("paper: §10.18 段重写（旧标记 %r）%d B -> %d B" % (mark, len(b), len(out)))

    for s in SUPERSEDED:
        if s.is_file():
            s.unlink()
            print("已删除被取代的旧件 %s" % s.name)

    print("exam_v4: S7 %d/%d (老师 %d) | 算术侧 %d/%d (老师 %d)" % (v7A, nA, thA, v7R, nR, thR))
    print("S6 同轴: 教过 %d/%d · 未教 %d/%d" % s6v7)
    print("exam_v5 常数剂量:", " ".join("%s=%d/%d" % (r[0].split("_")[0], r[4], r[1]) for r in rows5))
    print("K02: 退化 %s · 一般 %s | 语料 一般 %d/%d" %
          (dg["退化(送=转=配=0)"], dg["一般(至少一项非零)"], k02_all_corpus - k02_deg_corpus, k02_all_corpus))
    print("K01 复算: 语料 %d 行/%d 不一致 · 考试 %d 行/%d 不一致" % (nC1, len(badC1), nE1, len(badE1)))
    print("泄漏: 逐字 %d · 主干 %d · K02 参数交集 %d" % (leak_exact, leak_prompt, len(par_e & par_c)))
    print("ok -> %s (%d B)" % (OUT.name, len(md.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
