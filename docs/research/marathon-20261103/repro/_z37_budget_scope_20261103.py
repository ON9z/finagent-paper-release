# -*- coding: utf-8 -*-
"""Z37 · 附录 A 的预算列之上补一句【跨面不可比较】—— 并且用三对面的实测值当证据。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z37_budget_scope_20261103.py [--dry]

## 为什么
附录 A 只约定了「预算/票数列**怎么填**」（老师写 `max_tokens`+票数，学生写
`max_new_tokens`+解码方式），却**没有说这列填了之后能拿来干什么**。
读者顺着表往下读，最容易做的一件事就是**把两个面的数相减**。而实测：
  · `mc4_exam_v5`  两侧**同为 8192**（老师 3 票 503/504 · 学生 greedy 28/504）
  · `tc1095`       学生 greedy **4096** vs 老师 **3000** 3 票（783/1095）
  ⇒ 同一份表里，一面同预算、一面不同预算 ⇒ 跨面相减**没有任何意义**，
     而表面上这些数**长得一模一样**。

## 硬约束
只读 / 零 API / 零 GPU。四个数逐个从**各自工件**读出并断言（准则 32）：
⛔ 不从论文、不从记忆、不从任何 md 里抄。
"""
from __future__ import annotations

import json
import pathlib
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
P = R / "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md"

V5_T = R / "evals/frozen/mc4_exam_v5/deepseek-flash_teacher.json"
V5_S = R / "logs/tmp/_mc4/evals_exam45_20261102/mc4_exam_v5.json"
TC_T = R / "logs/holdout/tc1095_run_20261026/deepseek-flash_teacher_meta.json"
TC_S = R / "logs/tmp/_mc4/evals_v6_20261030/s20261019_tc1095_arms_v6_20261030.json"

DRY = "--dry" in sys.argv
ok = lambda v: v is True or v == 1

ANCHOR = "> 「预算/票数」列：老师读数写 `max_tokens` 与票数；学生读数写 `max_new_tokens` + 解码方式；N/A = 不适用。"


def okn(recs) -> int:
    return sum(1 for x in recs if isinstance(x, dict) and ok(x.get("ok")))


def gate(v5t, v5s, t9t, s9) -> list:
    """四个元组 vs 已用于正文的读数。返回不等的那些（空 = 过闸）。

    四种「坏」都要红：分母变、答对数变、预算变、票数变 —— 任一项不同都算。
    """
    want = ((504, 503, 8192, 3), (504, 28, 8192, True),
            (1095, 783, 3000, 3), (4096, "greedy(do_sample=False)"))
    names = ("exam_v5 老师", "exam_v5 学生", "tc1095 老师", "tc1095 学生")
    return ["%s = %r（期望 %r）" % (n, g, w)
            for n, g, w in zip(names, (v5t, v5s, t9t, s9), want) if g != w]


def selftest() -> int:
    """准则 10：拿已知坏样本喂这道闸，证明它真的会红。"""
    good = ((504, 503, 8192, 3), (504, 28, 8192, True),
            (1095, 783, 3000, 3), (4096, "greedy(do_sample=False)"))
    if gate(*good):
        print("⛔ 自测失败：好样本被判红 ⇒ 闸恒真/恒假"); return 2
    cases = [
        ((504, 503, 8192, 1), good[1], good[2], good[3]),      # 票数 3→1
        (good[0], (504, 29, 8192, True), good[2], good[3]),    # 答对数 +1
        (good[0], good[1], (1095, 783, 4096, 3), good[3]),     # 老师预算 3000→4096
        (good[0], good[1], good[2], (3000, "greedy(do_sample=False)")),  # 学生预算
        (good[0], (504, 28, 4096, True), good[2], good[3]),    # 学生预算 8192→4096
    ]
    red = 0
    for i, c in enumerate(cases):
        b = gate(*c)
        print("  坏样本%d -> %s" % (i + 1, ("红 ✅ " + b[0]) if b else "绿 ❌（闸失明）"))
        if b:
            red += 1
    if red != len(cases):
        print("⛔ 自测失败：%d/%d 坏样本变红" % (red, len(cases))); return 2
    print("✅ 自测通过：好样本绿 · %d/%d 坏样本红" % (red, len(cases)))
    return 0


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    # ---- ① exam_v5 老师（3 票）与 ② exam_v5 学生（greedy）--------------------------
    t5 = json.loads(V5_T.read_text(encoding="utf-8"))
    m5t, r5t = t5.get("meta") or {}, t5.get("recs") or []
    n5t, k5t = len(r5t), okn(r5t)
    bt5, rep5 = m5t.get("max_tokens"), m5t.get("repeat")

    s5 = json.loads(V5_S.read_text(encoding="utf-8"))
    m5s, r5s = s5.get("meta") or {}, s5.get("recs") or []
    n5s, k5s = len(r5s), okn(r5s)
    bs5 = m5s.get("max_new")
    done5 = m5s.get("done")

    # ---- ③ tc1095 老师（3 票）与 ④ tc1095 学生（greedy）-------------------------
    t9 = json.loads(TC_T.read_text(encoding="utf-8"))
    m9t, r9t = t9.get("meta") or {}, t9.get("recs") or []
    n9t, k9t = len(r9t), okn(r9t)
    bt9, rep9 = m9t.get("max_new_tokens"), m9t.get("repeat")

    s9 = json.loads(TC_S.read_text(encoding="utf-8"))
    bs9, dec9 = s9.get("max_new_tokens"), s9.get("decoding")

    # ---- 入口闸：四个数与「已知且已用于正文」的那几个必须逐位相等 -------------------
    bad = gate((n5t, k5t, bt5, rep5), (n5s, k5s, bs5, done5),
               (n9t, k9t, bt9, rep9), (bs9, dec9))
    if bad:
        for b in bad:
            print("⛔", b)
        raise SystemExit("⛔ 入口闸不过 ⇒ 工件与正文已不一致，停（⛔ 不写）")

    pct = lambda k, n: "%.2f%%" % (100.0 * k / n)
    note = (
        ">\n"
        "> ⚠ **跨面不可比较（本题现算，`repro/_z37_budget_scope_20261103.py`）**："
        "预算与票数**逐面不同**，本文所有读数只在**同一面、同一预算**内可比。已实测两面：\n"
        "> - `mc4_exam_v5`：**两侧同为 8192** —— 老师 `max_tokens=8192` · %d 票 ⇒ **%d/%d = %s**；"
        "学生 `max_new=8192` · greedy 单票 ⇒ **%d/%d = %s**。\n"
        "> - `tc1095`：**两侧不同** —— 学生 `max_new_tokens=%d` · greedy 单票；"
        "老师 `max_new_tokens=%d` · %d 票 ⇒ %d/%d。\n"
        "> ⇒ ⛔ 不许把**不同面**的两个数相减或相加；**同面**比较时也必须先看这一列是否两侧相等。\n"
        % (rep5, k5t, n5t, pct(k5t, n5t), k5s, n5s, pct(k5s, n5s), bs9, bt9, rep9, k9t, n9t)
    )

    b = P.read_bytes()
    if b.count(b"\r\n"):
        raise SystemExit("⛔ 进来时就有 CRLF（%d）⇒ 停" % b.count(b"\r\n"))
    t = b.decode("utf-8")
    if "跨面不可比较（本题现算" in t:
        print("✅ 幂等跳过")
        return 0
    c = t.count(ANCHOR)
    print("anchor hit =", c)
    if c != 1:
        raise SystemExit("⛔ 锚点命中 %d 次（要求 1）⇒ 不改" % c)
    out = t.replace(ANCHOR, ANCHOR + "\n" + note, 1).encode("utf-8")
    if b"\r\n" in out:
        raise SystemExit("⛔ 产出里有 CRLF ⇒ 停")
    print("exam_v5 老师 %d/%d · 学生 %d/%d | tc1095 老师 %d/%d (b=%s,rep=%s) · 学生 b=%s"
          % (k5t, n5t, k5s, n5s, k9t, n9t, bt9, rep9, bs9))
    if DRY:
        print("\n[dry] 未写盘")
        return 0
    P.write_bytes(out)
    print("ok: %d B -> %d B" % (len(b), len(out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
