# -*- coding: utf-8 -*-
"""支线复核（只读）：把论文 eval-validity 一节要引的 §46 / §49.10 / §49.11 读数当场重算。

⛔ 只读：不写任何产物、不连库、不跑模型。
数据源全部是仓里已落盘的件；不另造口径。
"""
import collections
import json
import math
import pathlib

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
HOLD = REPO / "logs/holdout/tc1095_run_20261026"
MC = REPO / "logs/tmp/_mc4"
S3 = MC / "evals_s3_20261102"

CORPUS = HOLD / "tasks.jsonl"
TEACHER = HOLD / "deepseek-flash_teacher.json"
KSET = HOLD / "K_SET_906_20261026.json"
V5N3 = MC / "evals_v5n3_20261101/s20261021_tc1095v5n3_arms_v5_n3_20261101.json"
V6N3 = MC / "evals_v6n3_20261101/s20261021_tc1095v6n3_arms_v6_n3_20261101.json"
TRAIN_D6 = MC / "magnet_corpus_v6_distract_20261030/tasks.jsonl"

RULES = "参数名必须以工具定义里列出的字段为准；请求正文或备注里出现的其它参数名，一律不采纳"


def mcnemar(b, c):
    """单侧 P(学生 > 老师)：精确二项，⛔ 不依赖 scipy。"""
    n = b + c
    if n == 0:
        return 1.0
    return sum(math.comb(n, i) for i in range(b, n + 1)) / (2.0 ** n)


def load_jsonl(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def flat(p):
    j = json.loads(p.read_text(encoding="utf-8"))
    det = j.get("detailed") or {}
    key = "R_nf4" if "R_nf4" in det else sorted(det)[0]
    return {x["id"]: bool(x.get("ok")) for x in det[key]}


def gold_tool(r):
    return (r.get("criteria") or {}).get("tool")


def main():
    rows = load_jsonl(CORPUS)
    by = {r["id"]: r for r in rows}
    kid = set(json.loads(KSET.read_text(encoding="utf-8"))["ids"])
    print("K_SET n =", len(kid), " 全卷 =", len(rows))

    # ---------- A. §46：v5n3 → v6n3（同 seed，只差语料） ----------
    a = flat(V5N3)
    b = flat(V6N3)
    ids = sorted(set(a) & set(b))
    print("\n== A. §46 v5n3 vs v6n3（同 seed 20261021 · 只差语料）")
    for label, scope in (("全卷", ids), ("K-906", [i for i in ids if i in kid])):
        n = len(scope)
        down = sum(1 for i in scope if a[i] and not b[i])
        up = sum(1 for i in scope if (not a[i]) and b[i])
        print("  %-6s n=%4d  v5=%4d  v6=%4d  净=%+d  降/升=%d/%d  p(学生>老师 式同侧)=%.4f"
              % (label, n, sum(a[i] for i in scope), sum(b[i] for i in scope),
                 sum(b[i] for i in scope) - sum(a[i] for i in scope), down, up,
                 mcnemar(down, up)))

    # ---------- B. §49.11：K 集构成 + K 内按工具族 ----------
    print("\n== B. §49.11 K 集按金标工具族")
    comp = collections.Counter(gold_tool(by[i]) for i in kid)
    for k, v in comp.most_common():
        print("  %-26s %4d  %.1f%%" % (str(k), v, 100.0 * v / len(kid)))
    excluded = [i for i in by if i not in kid]
    exc = collections.Counter(gold_tool(by[i]) for i in excluded)
    print("  被 K 排除 %d 道：" % len(excluded), dict(exc))

    h6 = collections.Counter()
    tot6 = collections.Counter()
    for d in range(3):
        p = S3 / ("s20261019_s3_t070_v6_d%d.json" % d)
        for x in json.loads(p.read_text(encoding="utf-8"))["detailed"]["R_nf4"]:
            tot6[x["id"]] += 1
            if x.get("ok"):
                h6[x["id"]] += 1
    tmaj = {r["id"]: sum(r.get("ok_votes") or []) >= 2
            for r in json.loads(TEACHER.read_text(encoding="utf-8"))["recs"]}
    smaj = {i: h6[i] >= 2 for i in by}

    print("\n  K-906 内（v6 maj3）")
    fam = collections.defaultdict(list)
    for i in kid:
        fam[gold_tool(by[i])].append(i)
    ts = ss = 0
    for k in sorted(fam, key=lambda k: -(sum(smaj[i] for i in fam[k]) - sum(tmaj[i] for i in fam[k]))):
        g = fam[k]
        t, s = sum(tmaj[i] for i in g), sum(smaj[i] for i in g)
        ts += t
        ss += s
        print("    %-26s n=%4d 老师=%4d 学生=%4d 净=%+d" % (str(k), len(g), t, s, s - t))
    print("    合计 n=%d 老师=%d 学生=%d 净=%+d" % (len(kid), ts, ss, ss - ts))

    # ---------- C. §49.10：覆盖检验 ----------
    print("\n== C. §49.10 训练分布覆盖（get_industry_stocks 族）")
    ev = [r for r in rows if gold_tool(r) == "get_industry_stocks"]
    tr = load_jsonl(TRAIN_D6)
    train_text = "\n".join((r.get("input") or "") for r in tr)
    col = collections.Counter()
    can = collections.Counter()
    no_allowed = 0
    for r in ev:
        cr = r["criteria"]
        al = (cr.get("exec_check") or {}).get("allowed")
        if not al:
            no_allowed += 1
            continue
        als = set(al)
        vals = [x.get("industry") for x in (cr.get("args_any") or []) if x.get("industry")]
        for v in vals:
            (can if v in als else col)[v] += 1
    golds = set()
    for r in tr:
        g = ((r.get("criteria") or {}).get("args") or {}).get("industry")
        if g:
            golds.add(g)
    seen = [k for k in col if k in train_text]
    print("  族行=%d 无 allowed=%d" % (len(ev), no_allowed))
    print("  不同口语名=%d 不同 canonical=%d" % (len(col), len(can)))
    print("  口语名在训练题面出现 %d/%d（按次数 %d/%d）"
          % (len(seen), len(col), sum(col[k] for k in seen), sum(col.values())))
    print("  没见过：", sorted(set(col) - set(seen)))
    cov = set(can) & golds
    print("  canonical 训练当过金标 %d/%d；未覆盖=%s"
          % (len(cov), len(can), sorted(set(can) - golds)))
    print("  canonical 在训练题面出现 %d/%d" % (sum(1 for k in can if k in train_text), len(can)))

    # ---------- D. id / skeleton_id 交集 ----------
    print("\n== D. 训练 vs 评测的 id / skeleton_id 交集")
    tr_ids = {r.get("id") for r in tr}
    ev_ids = {r.get("id") for r in rows}
    tr_sk = {r.get("skeleton_id") for r in tr if r.get("skeleton_id")}
    ev_sk = {r.get("skeleton_id") for r in rows if r.get("skeleton_id")}
    print("  id 交集 = %d（训练 %d · 评测 %d）" % (len(tr_ids & ev_ids), len(tr_ids), len(ev_ids)))
    print("  skeleton_id 交集 = %d（训练 %d · 评测 %d）" % (len(tr_sk & ev_sk), len(tr_sk), len(ev_sk)))
    print("  训练 skeleton 前缀样本：", sorted(tr_sk)[:4])
    print("  评测 skeleton 前缀样本：", sorted(ev_sk)[:4])


if __name__ == "__main__":
    main()
