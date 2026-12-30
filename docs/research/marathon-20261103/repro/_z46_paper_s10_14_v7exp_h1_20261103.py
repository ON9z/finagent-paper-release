# -*- coding: utf-8 -*-
"""Z46 · 把 v7exp 的 H1 判决追加成论文 §10.14（数字从 Z45 的 RESULT 取，⛔ 不手抄）。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z46_paper_s10_14_v7exp_h1_20261103.py [--dry]

## 为什么要进正文
预注册的 H1 是「教过的计算族能**迁移**到未教的计算族」。v7exp 是这条主张的第一次实测。
判决是 **否**，而且否得很干净（`b = 0`）。⇒ 这是**结果**，不是流水账，必须进 §10。

⛔ 本节**不得**被写成「v7exp 涨了 +60」—— 涨的是**教过的族**；被检验的那一半（未教）**没动**。
"""
from __future__ import annotations

import datetime
import importlib.util
import pathlib
import re
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
HERE = R / "docs/research/marathon-20261103/repro"
PAPER = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"
Z45 = HERE / "_z45_v7exp_h1_verdict_20261103.py"

MARK = "### 10.14 v7exp × `exam_v5`"
DRY = "--dry" in sys.argv


def load_z45():
    spec = importlib.util.spec_from_file_location("_z45", Z45)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main() -> int:
    z = load_z45()
    if z.main() != 0:
        raise SystemExit("⛔ Z45 自己没过闸 ⇒ 停（⛔ 不许拿上一轮的数写正文）")
    v = z.RESULT
    rows, perfam, top2, sat = v["rows"], v["perfam"], v["top2"], v["sat"]
    dT, dU, dP, dOld = v["dT"], v["dU"], v["dP"], v["dOld"]
    t_ok, tot6, tot7 = v["t_ok"], v["tot6"], v["tot7"]
    Urow = next(r for r in rows if r[0].startswith("U "))
    if dU >= 0 or Urow[3] != 0:
        raise SystemExit("⛔ 判决变了：Δ_U=%+d b=%d —— ⛔ 不许照抄「被否」" % (dU, Urow[3]))

    # ⭐ 「公式印在题面」这个作用域数字不是我编的：从预注册修正件原件取，取不到就停。
    ADD = R / "docs/research/marathon-20261103/ADDENDUM-H1-control-bucket-20261103.md"
    at = ADD.read_text(encoding="utf-8")
    m_eq = re.search(r"\*\*(\d+)/(\d+) 题的契约块里写着等号\*\*", at)
    if not m_eq:
        m_eq = re.search(r"\*\*(\d+)/(\d+)\*\* 题的契约块里写着等号", at)
    m_fam = re.search(r"覆盖 \*\*(\d+)/(\d+) 个族\*\*", at)
    if not (m_eq and m_fam) or (m_eq.group(1), m_eq.group(2), m_fam.group(1), m_fam.group(2)) != ("432", "504", "12", "14"):
        raise SystemExit("⛔ 预注册件里的「公式印在题面」读数（432/504、12/14）对不上 ⇒ 停")
    n_eq, n_fam_eq = int(m_eq.group(1)), int(m_fam.group(1))

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    L = []
    A = L.append
    A("")
    A("---")
    A("")
    A(MARK + "：**预注册 H1 被否** —— 未教计算族 **0 道新对**，增益 %.0f%% 压在两个教过的族" % v["share"])
    A("")
    A("> 由 `repro/_z46_paper_s10_14_v7exp_h1_20261103.py` 追加（纯 LF · 幂等）。")
    A("> 数字全部来自 `repro/_z45_v7exp_h1_verdict_20261103.py::RESULT`（**同一生产者**，⛔ 不手抄）。")
    A("> 详细件：`FINDING-V7EXP-H1-20261103.md`。measured_at %s。" % now)
    A("")
    A("**（a.1）判决。** 预注册的主统计量是 `Δ_U = b − c`（U = K11/K12/K14，108 道**未教**计算题；"
      "b = 新对旧错，c = 旧对新错）：")
    A("")
    A("| H1 主张 | 读数 | 判决 |")
    A("|---|---:|---|")
    A("| 教过的计算族**迁移**到**未教**的计算族 | **Δ_U = %+d**（b = **%d**, c = %d） | **⛔ 否** |"
      % (dU, Urow[3], Urow[4]))
    A("")
    A("⭐ **判决全在 `b = %d` 这个数上**：未教计算族里**一道题都没有从错变对**。"
      % Urow[3])
    A("若只看 Δ（%+d），它会被读成「持平」；只有把 b 与 c 拆开才看得出**这就是零**。" % dU)
    A("同族教训：[[work-style-flip-count-is-noise-net-diff-is-effect]] 的**镜像** —— "
      "净差相消会把「零效应」和「有来有回」压成同一个数，所以 b/c 必须并列报。")
    A("")
    A("**（a.2）三个桶并排（⛔ 只报 T 会让 +%d 冒充「整面都涨了」）。**" % dT)
    A("")
    A("| 桶 | n | v6 基线 | v7exp | b | c | **Δ = b−c** |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for name, a, zz, bb, cc, d, n in rows:
        A("| %s | %d | %d/%d = %.1f%% | %d/%d = %.1f%% | %d | %d | **%+d** |"
          % (name, n, a, n, 100.0 * a / n, zz, n, 100.0 * zz / n, bb, cc, d))
    A("")
    A("⚠ **旧口径会把判决读反**：把 `K11–K14` 合起来看是 **%+d**，像是「未教也涨了」。"
      "拆开后 `P`(K13) = **%+d**、`U`(真计算) = **%+d** ⇒ **+%d 全部来自 K13**。"
      % (dOld, dP, dU, dOld))
    A("K13 的 36 道金标**全是「是/否」、零算术**（`ADDENDUM-H1-control-bucket-20261103.md`）⇒ "
      "它涨 +%d 只说明「查表更熟了」，⛔ 不是计算迁移。" % dP)
    A("这是**分桶口径直接决定判决符号**的一个实例：同一批数据，合桶 **%+d** / 分桶 **%+d**。"
      % (dOld, dU))
    A("")
    A("**（a.3）分族：前二族吃掉 %.0f%% 的增益。**" % v["share"])
    A("")
    A("`%s` **%+d** · `%s` **%+d** ⇒ 合计 **%+d** / Δ_T **%+d**。"
      % (top2[0][0], top2[0][5], top2[1][0], top2[1][5], top2[0][5] + top2[1][5], dT))
    A("**剔掉这两族后，T 的净差 = %+d**，只剩 %d 族 / %d 道还有非零 Δ（%s）。"
      % (v["rest_sum"], len(v["rest"]), v["rest_n"],
         " · ".join("%s %+d" % (r[0], r[5]) for r in v["rest"])))
    A("")
    if sat:
        s = sat[0]
        A("⚠ **饱和族 `%s`：%d/%d → %d/%d。** 36/36 **只能读成「覆盖了」，不能读成「学会了」**——"
          % (s[0], s[1], s[6], s[2], s[6]))
        A("[[work-style-branch-firing-100pct-is-a-constant]]：命中率 100%% 通常意味着这一类已退化成模板，"
          "而模板可以来自**语料逐字覆盖**。⛔ 在补上「同族未教」对照之前，不许把它记成迁移证据。")
        A("")
    A("**（a.4）与老师的距离（⛔ 这不是「超越老师」）。** 老师 **%d/504 = %.2f%%**（maj3 · 同面同预算 8192）"
      "· v7exp **%d/504 = %.2f%%** · v6 基线 **%d/504 = %.2f%%**。"
      % (t_ok, 100.0 * t_ok / 504, tot7, 100.0 * tot7 / 504, tot6, 100.0 * tot6 / 504))
    A("⇒ 学生离老师仍差 **%d 道**。按预注册原话：「⛔ 不许把 v7exp 的涨幅写成『超越老师』——"
      "该面老师 99.8%%，学生上限 = 赢 1 道。」" % (t_ok - tot7))
    A("")
    A("**（a.5）限制。** ① 单 seed、单面（`mc4_exam_v5` 504 道），⛔ 不许外推到 tc1095 或 K-906；"
      "② 「未教」= 该族在 v7exp 的训练语料里**没有行**（`ADDENDUM-H1-control-bucket-20261103.md` §2 已核），"
      "**不等于**模型没见过该题的同类表述；"
      "③ `b = 0` 是**这一个 arm** 的读数，⛔ 不能说「这个能力不可教」，只能说「这一剂量下没迁移」。")
    A("")
    A("④ ⚠ **更关键的一条作用域**：本面 **%d/504** 道题的契约块里**印着公式**（覆盖 **%d/14** 个族）⇒ "
      "T 桶的 **%+d** 也只能读成「**执行更准**」，⛔ 不能读成「学会了公式」。"
      % (n_eq, n_fam_eq, dT))
    A("这条限制**同时**限制「涨」与「没涨」两侧：涨的那半量的是执行，没涨的那半才是「没学过的东西有没有迁移」。")
    A("")
    A("> 本块由 `repro/_z46_paper_s10_14_v7exp_h1_20261103.py` 追加（纯 LF · 幂等）· measured_at %s" % now)
    block = "\n".join(L) + "\n"

    b = PAPER.read_bytes()
    if b.count(b"\r\n"):
        raise SystemExit("⛔ 进来时就有 CRLF ⇒ 停")
    t = b.decode("utf-8")
    if MARK in t:
        print("✅ 幂等跳过")
        return 0
    if DRY:
        print(block)
        return 0
    out = (t.rstrip("\n") + "\n" + block).encode("utf-8")
    if b"\r\n" in out:
        raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
    PAPER.write_bytes(out)
    print("ok: %d B -> %d B" % (len(b), len(out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
