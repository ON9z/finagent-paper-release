# -*- coding: utf-8 -*-
"""第二能力面（抽取）· **判决**：学生 vs 老师，配对，题级 + 实体级。

⛔ 本件不跑模型、不调 API。只读两份逐题结果，输出冻结读数。
⚠ 「题数」「文档数」「实体数」**必须同时报**（记忆 `work-style-phrasing-variants-are-not-independent` 第 9 条：
  379 题只来自 190 个代码 ⇒ 题级 p 会被伪重复撑大）。

用法：
  python -X utf8 scripts/_extract_face_report_20261027.py \
      --student <student.json> --teacher <teacher_votes.json>
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import pathlib
import sys


def mcnemar_one_sided(b: int, c: int) -> float:
    """精确单侧：H1 = 学生比老师好 ⇒ P(X >= b | n=b+c, p=1/2)。"""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return min(1.0, tail) if b >= c else 1.0 - min(1.0, tail)


def sign_test(wins: int, losses: int) -> float:
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return min(1.0, tail) if wins >= losses else 1.0 - min(1.0, tail)


def _derive_fields_ok(r: dict) -> dict:
    """多票记录里没有 `fields_ok` ⇒ 从逐票的 `why` 取**逐字段多数**（≥2/3）。"""
    if isinstance(r.get("fields_ok"), dict):
        return r["fields_ok"]
    votes = r.get("votes") or []
    if not votes:
        return {}
    keys = set()
    for v in votes:
        keys |= set((v.get("why") or {}).keys())
    out = {}
    for k in keys:
        n = sum(1 for v in votes if (v.get("why") or {}).get(k) == "ok")
        out[k] = "ok" if n >= 2 else "red"
    return out


# ⚠ 事前声明（见 EXTRACT_SCORER_DECISION §9）：这 3 题的 `证券简称` 金标本身是瑕疵
#   （两例是模板占位符 `【】`，一例是**债券**简称 `26`）。⛔ 主判据仍用全部 379 题；
#   本脚本**无条件**再打一遍删掉这 3 题的敏感性读数 —— 让「挑分母」这个动作在输出里不可能被隐藏。
DEFECTIVE_GOLD = ("exd_0182", "exd_0183", "exd_0272")


def _core(ids, spass, tpass, tasks):
    b = sum(1 for i in ids if spass(i) and not tpass(i))
    c = sum(1 for i in ids if tpass(i) and not spass(i))
    ns = sum(spass(i) for i in ids)
    nt = sum(tpass(i) for i in ids)
    n = len(ids)
    ents = collections.defaultdict(lambda: [0, 0, 0])
    for i in ids:
        e = tasks[i]["doc"]["symbol"]
        ents[e][0] += 1
        ents[e][1] += spass(i)
        ents[e][2] += tpass(i)
    wins = sum(1 for e, (k, s, t) in ents.items() if s > t)
    loss = sum(1 for e, (k, s, t) in ents.items() if s < t)
    ties = sum(1 for e, (k, s, t) in ents.items() if s == t)
    return {"n": n, "ns": ns, "nt": nt, "b": b, "c": c,
            "p": mcnemar_one_sided(b, c), "ents": len(ents),
            "wins": wins, "loss": loss, "ties": ties,
            "pe": sign_test(wins, loss)}


def load_pairs(sp: pathlib.Path, tp: pathlib.Path):
    S = {r["id"]: r for r in json.loads(sp.read_text(encoding="utf-8"))["per_task"]}
    T = {r["id"]: r for r in json.loads(tp.read_text(encoding="utf-8"))["per_task"]}
    for d in (S, T):
        for r in d.values():
            r["fields_ok"] = _derive_fields_ok(r)
    ids = sorted(set(S) & set(T))
    return S, T, ids


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--student", required=True)
    ap.add_argument("--teacher", required=True)
    ap.add_argument("--tasks", default=str(pathlib.Path(__file__).resolve().parents[1] /
                                           "logs/tmp/_mc4/extract_face_20261027/tasks_extract_20261027.jsonl"))
    a = ap.parse_args()

    S, T, ids = load_pairs(pathlib.Path(a.student), pathlib.Path(a.teacher))
    tasks = {json.loads(l)["id"]: json.loads(l)
             for l in pathlib.Path(a.tasks).read_text(encoding="utf-8").splitlines() if l.strip()}

    # ⛔ 半轮的读数会被读成「学生很差」——而那只是**没跑完**（与 hard-slot 探针 `_complete` 同一条教训）
    missing = sorted(set(tasks) - set(ids))
    incomplete = bool(missing)
    if incomplete:
        print("=" * 84)
        print("⛔ **本判据域不是全量**：冻结题集 %d 题，两臂都有结果的只有 %d 题（缺 %d 题）"
              % (len(tasks), len(ids), len(missing)))
        print("   缺的例子：%s%s" % (", ".join(missing[:10]), " …" if len(missing) > 10 else ""))
        print("   ⇒ 下面的每一个数**只对已跑的这 %d 题成立**，⛔ 不许当判决；先把缺的题跑完。" % len(ids))
        print("=" * 84)
        print()

    def spass(i):
        return bool(S[i].get("pass"))

    def tpass(i):
        return bool(T[i].get("pass"))

    K = _core(ids, spass, tpass, tasks)
    n, ns, nt, b, c, p = K["n"], K["ns"], K["nt"], K["b"], K["c"], K["p"]

    print("=" * 84)
    print("抽取面 · 学生 vs 老师（冻结判据：逐字段全对 all-7）")
    print("=" * 84)
    print("题数 %d · 文档 %d（本面 1 题 = 1 篇，无措辞变体）· **实体（证券代码）%d**"
          % (n, n, K["ents"]))
    print("学生 %d/%d = %.1f%%" % (ns, n, 100 * ns / n))
    print("老师 %d/%d = %.1f%%" % (nt, n, 100 * nt / n))
    print("配对：学生赢 b=%d · 老师赢 c=%d · 净 %+d" % (b, c, b - c))
    print("题级 单侧精确 McNemar p = %.6g   （α=0.05；本轮只有一面 ⇒ m=1）" % p)
    print("实体级 学生>老师 %d 个 / < %d 个 / 平 %d 个 ⇒ 符号检验 p = %.6g"
          % (K["wins"], K["loss"], K["ties"], K["pe"]))
    print()
    print("⚠ 两个 p 一起报：题级受伪重复撑大（%d 题只来自 %d 个代码），实体级更保守。" % (n, K["ents"]))

    # ── 敏感性（⚠ 无条件打印，见 DEFECTIVE_GOLD 注释）──
    ids2 = [i for i in ids if i not in DEFECTIVE_GOLD]
    dropped = [i for i in ids if i in DEFECTIVE_GOLD]
    K2 = _core(ids2, spass, tpass, tasks)
    print()
    print("-" * 84)
    print("敏感性：删掉金标瑕疵 %d 题后（%s）" % (len(dropped), ",".join(dropped) or "—"))
    print("-" * 84)
    print("题数 %d（实体 %d）· 学生 %d/%d = %.1f%% · 老师 %d/%d = %.1f%%"
          % (K2["n"], K2["ents"], K2["ns"], K2["n"], 100 * K2["ns"] / K2["n"],
             K2["nt"], K2["n"], 100 * K2["nt"] / K2["n"]))
    print("配对 b=%d c=%d 净 %+d · 题级 p = %.6g · 实体级 p = %.6g"
          % (K2["b"], K2["c"], K2["b"] - K2["c"], K2["p"], K2["pe"]))
    delta = (K2["b"] - K2["c"]) - (b - c)
    print("⭐ 净差变化 = %+d ⇒ %s" % (delta, "与主判据同向同量（瑕疵不影响结论）" if delta == 0
                                     else "⚠ 瑕疵**确实**动了净差，必须逐条解释是哪一臂在猜它"))
    for i in dropped:
        print("   %s: 学生=%s 老师=%s" % (i, "绿" if spass(i) else "红", "绿" if tpass(i) else "红"))

    # ── 敏感性 2：剔除「表头依据」题（决定件 §15.2；⚠ 判决前定义，学生件当时不存在）──
    #    判据从 **tasks 自身**算（⛔ 不硬编码 id）：无金额 ∧ 依据语句 ≤16 字 ⇒ 那一栏 ≈ 抄表头
    ev_short = [i for i in ids
                if isinstance(tasks[i]["criteria"]["fields"].get("依据语句"), str)
                and len(tasks[i]["criteria"]["fields"]["依据语句"]) <= 16]
    header_ev = {i for i in ev_short if tasks[i]["criteria"]["fields"].get("首个金额_元") is None}
    ids3 = [i for i in ids if i not in header_ev]
    print()
    print("（分母：依据语句 ≤16 字共 %d 条，其中「无首个金额」%d 条 = 本栏剔除集）"
          % (len(ev_short), len(header_ev)))
    if not header_ev:
        print("⛔ 未识别到任何「表头依据」题 ⇒ **判据或数据变了**（§15.2 实测应有 89 条）"
              " —— 这一栏为空**不是**「没有问题」，是**量具失效**，判决前必须查。")
    else:
        K3 = _core(ids3, spass, tpass, tasks)
        print()
        print("-" * 84)
        print("敏感性 2：剔除「表头依据」题 %d 条后（无金额 ∧ 依据 ≤16 字）" % len(header_ev))
        print("-" * 84)
        print("题数 %d（实体 %d）· 学生 %d/%d = %.1f%% · 老师 %d/%d = %.1f%%"
              % (K3["n"], K3["ents"], K3["ns"], K3["n"], 100 * K3["ns"] / K3["n"],
                 K3["nt"], K3["n"], 100 * K3["nt"] / K3["n"]))
        print("配对 b=%d c=%d 净 %+d · 题级 p = %.6g · 实体级 p = %.6g"
              % (K3["b"], K3["c"], K3["b"] - K3["c"], K3["p"], K3["pe"]))
        d3 = (K3["b"] - K3["c"]) - (b - c)
        print("⭐ 净差相对主判据变化 = %+d（主判据 %+d → 本敏感性 %+d）"
              % (d3, b - c, K3["b"] - K3["c"]))

    # ── 公平性夹逼：学生**单次贪心**，老师是**三票多数** ⇒ 后者白拿自一致性 ──
    print()
    print("-" * 84)
    print("同票数口径（学生贪心 1 次 vs 老师【第 1 票】）")
    print("-" * 84)
    b1 = sum(1 for i in ids if spass(i) and not bool((T[i].get("votes") or [{}])[0].get("ok")))
    c1 = sum(1 for i in ids if (T[i].get("votes") or [{}])[0].get("ok") and not spass(i))
    nt1 = sum(1 for i in ids if (T[i].get("votes") or [{}])[0].get("ok"))
    p1 = mcnemar_one_sided(b1, c1)
    print("老师第 1 票 %d/%d = %.1f%%   配对 b=%d c=%d 净 %+d  p = %.6g"
          % (nt1, n, 100 * nt1 / n, b1, c1, b1 - c1, p1))
    # ── 同票数口径 ②：只留老师**三票一致**（0 或 3）的题 ──
    #    ⚠ 与上面的「第 1 票」不同：那一种仍含老师自己摇摆的题（一票红一票绿 = 学生跟谁知道？）
    #    本节先在老师数据上算过可行性（决定件 §17）：一致票 354/379 = 93.4% ⇒ 不会把检验做没。
    una = [i for i in ids
           if (T[i].get("votes") or [])
           and sum(1 for v in T[i]["votes"] if v.get("ok")) in (0, 3)]
    if una:
        bu = sum(1 for i in una if spass(i) and not tpass(i))
        cu = sum(1 for i in una if tpass(i) and not spass(i))
        print()
        print("同票数口径②：只留老师**三票一致**题 %d/%d = %.1f%%（学生贪心 1 次 vs 老师的一致结论）"
              % (len(una), n, 100 * len(una) / n))
        print("  学生 %d/%d = %.1f%% · 老师 %d/%d = %.1f%% · 配对 b=%d c=%d 净 %+d · p = %.6g"
              % (sum(spass(i) for i in una), len(una), 100 * sum(spass(i) for i in una) / len(una),
                 sum(tpass(i) for i in una), len(una), 100 * sum(tpass(i) for i in una) / len(una),
                 bu, cu, bu - cu, mcnemar_one_sided(bu, cu)))
    else:
        print("⛔ 同票数口径②为空 ⇒ 老师的 `votes` 字段结构变了，⛔ 别把它读成「没有一致票」")
    print("⚠ 若同票数口径与三票多数口径结论不同 ⇒ 结论依赖「给老师几票」，必须两个都报。")

    # ── 空回答 / 解析失败要不要单列 ──
    tbad = sum(1 for i in ids for v in (T[i].get("votes") or [])
               if v.get("cand") is None and not (v.get("raw") or "").strip())
    tprs = sum(1 for i in ids for v in (T[i].get("votes") or [])
               if v.get("cand") is None and (v.get("raw") or "").strip())
    sbad = sum(1 for i in ids if S[i].get("raw") in ("", None))
    s_oom = sum(1 for i in ids if S[i].get("err") == "oom")
    print()
    print("⚠ 量具健康：老师 空回答 %d 票 / 解析失败 %d 票（分母 %d）· 学生 空回答 %d 题"
          % (tbad, tprs, n * 3, sbad))
    if s_oom:
        print("   ⛔ 学生 **OOM %d 题** 已计入失败（`err=oom`）—— 那是**量具**不是能力；"
              "判决读数必须带这句，⛔ 不许把显存不足算成「学生不会」。" % s_oom)
    if tbad > n * 3 * 0.02:
        print("   ⛔ 空回答 >2% ⇒ 预算仍不足，这一版读数**不许当判决**")

    # ── 截断（⚠ 决定件 §12 的**事前**规则：截断>0 ⇒ 只重跑那几题到 2048）──
    # ⚠ 判据必须**出现在判决输出里**（准则 09「接线 ≠ 生效」）：不打印 = 这条规则
    #   只住在文档里，而我每轮都会漏看它。
    tr_ids = [i for i in ids if S[i].get("trunc")]
    print()
    if tr_ids:
        print("⚠ 学生截断 %d / %d 题（MAX_NEW=%s）⇒ **触发 §12 事前规则**："
              "只重跑这 %d 题到 2048，⛔ 不许拿本次读数当最终判决"
              % (len(tr_ids), n, S[tr_ids[0]].get("max_new") or "?", len(tr_ids)))
        print("   重跑清单：%s" % ", ".join(tr_ids[:20]) + (" …" if len(tr_ids) > 20 else ""))
    else:
        print("✅ 学生无截断（MAX_NEW 足够）⇒ §12 的触发条件未成立，不必重跑")

    # 逐字段（只对**两边都能解析**的题，比"该字段对不对"）
    print()
    print("%-8s %-14s %-14s %s" % ("字段", "学生命中", "老师命中", "净"))
    print("-" * 60)
    for f in ("证券代码", "证券简称", "公告类型", "是否关联交易",
              "首个金额_元", "金额单位原文", "依据语句"):
        sc = sum(1 for i in ids if (S[i].get("fields_ok") or {}).get(f) == "ok")
        tc = sum(1 for i in ids if (T[i].get("fields_ok") or {}).get(f) == "ok")
        if sc == 0 and tc == 0:
            print("%-8s %-14s %-14s %s" % (f, "（未落此字段）", "（未落此字段）", "—"))
            continue
        print("%-8s %-14s %-14s %+d" % (f, "%d (%.0f%%)" % (sc, 100 * sc / n),
                                        "%d (%.0f%%)" % (tc, 100 * tc / n), sc - tc))

    # ── 失败分类（R+2 的输入，§11.4 要求；⚠ 只描述**红在哪**，⛔ 不动判据、不改尺）──
    print()
    print("-" * 84)
    print("失败分类（学生侧逐字段；why 串的**已知词表**，⛔ 不是相似度）")
    print("-" * 84)
    rules = [
        ("缺字段或空", "缺失（键都没给）"),      # ⚠ 喂靶实测到的真词：模型整键省略
        ("实得 None", "缺失（该填没填）"),
        ("枚举外取值", "枚举越界"),
        ("不是原文子串", "幻觉（依据语句不在正文里）"),
        ("不含金标金额", "定位（依据语句不含金标金额）"),
        ("无金额题不含证券代码", "定位（依据语句不含证券代码）"),
        ("判不了", "判不了（金标换算不出原文写法）"),
        ("实得", "值不符（填了但不对）"),
    ]
    per_field = collections.defaultdict(collections.Counter)
    unclassified = []
    n_parse = 0
    for i in ids:
        for f, w in (S[i].get("fields_ok") or {}).items():
            if w == "ok":
                continue
            if f not in ("证券代码", "证券简称", "公告类型", "是否关联交易",
                         "首个金额_元", "金额单位原文", "依据语句"):
                n_parse += 1                     # `_解析` 等整题级键，不是字段级
                continue
            for pat, name in rules:
                if pat in w:
                    per_field[f][name] += 1
                    break
            else:
                per_field[f]["⛔未分类"] += 1
                if len(unclassified) < 5:
                    unclassified.append((i, f, w))
    if n_parse:
        print("（整题级红的题 %d 道 —— 多数是 `_解析`：回复不是 JSON）" % n_parse)
    for f in ("证券代码", "证券简称", "公告类型", "是否关联交易",
              "首个金额_元", "金额单位原文", "依据语句"):
        if not per_field.get(f):
            continue
        print("%-8s %s" % (f, " · ".join("%s %d" % (k, v) for k, v in per_field[f].most_common())))
    if unclassified:
        print("⛔ 有 why 串不属于任何已知类 ⇒ 判据词表变了，先读这几条（⛔ 别硬塞进桶里）：")
        for i, f, w in unclassified:
            print("   %s %s: %s" % (i, f, w))

    if b + c == 0:
        print()
        print("⛔ b+c=0 ⇒ 两臂逐题结论完全相同 ⇒ **无配对信息**，判决不可做。")
        return 3
    if incomplete:
        print()
        print("⛔ rc=4：本次域不全（%d/%d 题）⇒ 上面的数**不是判决**。" % (len(ids), len(tasks)))
        return 4
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
