# -*- coding: utf-8 -*-
"""MC-4 exam v3 —— 污染 / 题面互斥 / 校准 闸门（带**两向**自检）。

判什么：
  A 结构   —— n、session、难度分层、id/input 唯一、工具名、题型的判据形状
  B 污染   —— **四层**：id 重合 · 输入全等 · 去掉契约补充后的**题干**全等 · 字符 12-gram 重合
              （8-gram 只报不判：中文 8-gram 几乎题题都有，判它等于判「都是中文」）
  C 骨架   —— 与 hard_ruler_v2 的 skeleton_id 交集必须为 0
  D 校准   —— 老师每个 session 的准确率须落在 0.35–0.85；<4 个合格 session ⇒ VOID

为什么要有 D：**饱和的参照 = 单向判决**。「老师 100%」时学生赢的题数**结构上必为 0**，
那不是「学生弱」，是**没有可赢的空间**（记忆 `work-style-saturated-reference-makes-verdict-one-sided`）。

⛔ 本闸**不写**任何文件（只读）；输出走 stdout。
⛔ 不扫 `evals/frozen/mc4_exam_v3` 自己（准则 31）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import random
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
EXAM = REPO / "evals" / "frozen" / "mc4_exam_v3"
V2 = REPO / "logs" / "tmp" / "_mc4" / "hard_ruler_v2" / "tasks.jsonl"

SESSIONS = ("S1_industry", "S2_factor", "S3_event", "S4_boundary",
            "S5_compose", "S6_timeq", "S7_format")
ABILITY = SESSIONS[:-1]          # S7 是对照，⛔ 不进能力判决
N_SESSION = 60                   # 每个能力 session
N_CONTROL = 30
N_TOTAL = 60 * 6 + 30            # 390
NGRAM_GATE = 12
NGRAM_REPORT = 8

SUPP = re.compile(r"\n?\[契约补充\][^\n]*")
PUNCT = re.compile(r"[\s，。、；：？！“”‘’（）()\[\]【】「」《》<>*#`~\-—_/\\|]+")


def norm_question(s: str) -> str:
    """去掉契约补充段（那是**共用的口径**，不是题目）+ 去空白标点。"""
    return PUNCT.sub("", SUPP.sub("", s or ""))


def ngrams(s: str, n: int) -> set:
    return {s[i:i + n] for i in range(0, max(0, len(s) - n + 1))}


def load_jsonl(p: pathlib.Path) -> list:
    out = []
    with p.open("rb") as f:
        for ln, raw in enumerate(f, 1):
            raw = raw.strip()
            if not raw:
                continue
            try:
                out.append(json.loads(raw.decode("utf-8")))
            except Exception as e:
                raise SystemExit("⛔ %s:%d 不是合法 JSON: %s" % (p, ln, e))
    return out


# ───────────────────────────────────────────────── A 结构
def check_structure(rows) -> list:
    bad = []
    ids = [r.get("id") for r in rows]
    if len(set(ids)) != len(ids):
        bad.append("id 不唯一（%d/%d）" % (len(set(ids)), len(ids)))
    ins = [r.get("input") for r in rows]
    if len(set(ins)) != len(ins):
        bad.append("input 不唯一（%d/%d）" % (len(set(ins)), len(ins)))
    if len(rows) != N_TOTAL:
        bad.append("n=%d ≠ %d" % (len(rows), N_TOTAL))
    for s in SESSIONS:
        sub = [r for r in rows if r.get("sub_axis") == s]
        want = N_CONTROL if s == "S7_format" else N_SESSION
        if len(sub) != want:
            bad.append("%s n=%d ≠ %d" % (s, len(sub), want))
        per = {}
        for d in ("easy", "medium", "hard"):
            per[d] = sum(1 for r in sub if r.get("difficulty") == d)
        want_d = want // 3
        for d, n in per.items():
            if n != want_d:
                bad.append("%s/%s n=%d ≠ %d" % (s, d, n, want_d))
    for r in rows:
        if r.get("type") not in ("tool_call", "classify", "extract", "format"):
            bad.append("%s 未知 type" % r.get("id"))
        if r.get("type") == "format":
            for k, v in r["criteria"]["schema"].items():
                if v not in ("string", "number", "array", "object", "boolean"):
                    bad.append("%s schema %s 类型非法" % (r.get("id"), k))
    return bad


# ───────────────────────────────────────────────── B 污染
def corpus_files() -> list:
    """冻结语料 + 训练清单实际指向的语料。⛔ 排除本闸自己的产出。"""
    out, seen = [], set()

    def add(p: pathlib.Path, why: str):
        rp = p.resolve()
        if rp in seen or not p.is_file():
            return
        if "mc4_exam_v3" in p.parts:
            return
        seen.add(rp)
        out.append((p, why))

    for p in sorted((REPO / "evals" / "frozen").glob("*/tasks.jsonl")):
        add(p, "frozen")
    for m in sorted((REPO / "logs" / "tmp" / "_mc4" / "arms").glob("*/s*/TRAIN_MANIFEST.json")):
        try:
            c = json.loads(m.read_text(encoding="utf-8")).get("corpus")
        except Exception:
            continue
        if c:
            add(REPO / c / "tasks.jsonl", "manifest")
    add(V2, "v2")
    return out


def load_corpus():
    files = corpus_files()
    if len(files) < 10:
        raise SystemExit("⛔ 语料分母过小：只读到 %d 个 tasks.jsonl（下界 10）" % len(files))
    qs, ids = [], set()
    for p, why in files:
        for r in load_jsonl(p):
            ids.add(r.get("id"))
            qs.append(norm_question(r.get("input") or r.get("prompt") or ""))
    qs = [q for q in qs if q]
    return files, ids, qs


def check_contamination(rows, corpus_ids, corpus_qs) -> dict:
    v3_q = [norm_question(r["input"]) for r in rows]
    v3_ids = {r["id"] for r in rows}
    res = {}
    res["files"] = len(corpus_qs)
    res["id_overlap"] = sorted(v3_ids & corpus_ids)
    cq = set(corpus_qs)
    res["input_overlap"] = [r["id"] for r, q in zip(rows, v3_q) if q in cq]
    # 12-gram：题目字符的 12-gram 有多少落在语料里
    pool = set()
    for q in corpus_qs:
        pool |= ngrams(q, NGRAM_GATE)
    hit12 = []
    for r, q in zip(rows, v3_q):
        g = ngrams(q, NGRAM_GATE)
        if g and (len(g & pool) / len(g)) > 0:
            hit12.append((r["id"], round(len(g & pool) / len(g), 4)))
    res["ngram12_hits"] = hit12
    pool8 = set()
    for q in corpus_qs:
        pool8 |= ngrams(q, NGRAM_REPORT)
    frac8 = []
    for r, q in zip(rows, v3_q):
        g = ngrams(q, NGRAM_REPORT)
        frac8.append(len(g & pool8) / len(g) if g else 0.0)
    res["ngram8_max"] = max(frac8) if frac8 else 0.0
    res["ngram8_mean"] = sum(frac8) / len(frac8) if frac8 else 0.0
    return res


def contamination_bad(res) -> list:
    bad = []
    if res["id_overlap"]:
        bad.append("id 重合 %d 条：%s" % (len(res["id_overlap"]), res["id_overlap"][:5]))
    if res["input_overlap"]:
        bad.append("题干全等 %d 条：%s" % (len(res["input_overlap"]), res["input_overlap"][:5]))
    if res["ngram12_hits"]:
        bad.append("12-gram 有重合 %d 条（首条 %s）"
                   % (len(res["ngram12_hits"]), res["ngram12_hits"][:3]))
    return bad


# ───────────────────────────────────────────────── C 骨架
def check_skeleton(rows) -> list:
    v2 = load_jsonl(V2)
    v2_sk = {r.get("skeleton_id") for r in v2}
    v3_sk = {r.get("skeleton_id") for r in rows}
    inter = sorted(x for x in (v3_sk & v2_sk) if x)
    return ["与 v2 骨架重合：%s" % inter] if inter else []


# ───────────────────────────────────────────────── D 校准
def session_acc(recs, rows) -> dict:
    """recs: [{id, ok}] 或 teacher 输出的 recs（带 type/ok）。"""
    by_id = {r["id"]: r for r in rows}
    agg = {}
    for r in recs:
        t = by_id.get(r.get("id"))
        if t is None:
            continue
        a = agg.setdefault(t["sub_axis"], [0, 0])
        a[0] += 1 if r.get("ok") else 0
        a[1] += 1
    return {k: (v[0], v[1], v[0] / v[1]) for k, v in agg.items()}


def admissible(acc, lo=0.35, hi=0.85) -> dict:
    valid = {k: v for k, v in acc.items() if k in ABILITY and lo <= v[2] <= hi}
    out = {k: v for k, v in acc.items()}
    return {"acc": out, "valid": sorted(valid), "n_valid": len(valid),
            "void": len(valid) < 4,
            "excluded": sorted(k for k in acc if k in ABILITY and k not in valid)}


# ───────────────────────────────────────────────── 自检（两向）
def selftest(rows, corpus_ids, corpus_qs) -> list:
    """每条自检都声明【期望哪一边红】。⛔ 只喂会红的一半 = 恒真自检。"""
    log = []

    def run(name, mutated, expect_green: bool, layers="all"):
        bad = []
        if layers in ("all", "structure"):
            bad += check_structure(mutated)
        if layers in ("all", "contam"):
            bad += contamination_bad(check_contamination(mutated, corpus_ids, corpus_qs))
        green = not bad
        ok = (green == expect_green)
        log.append((name, "PASS" if ok else "FAIL",
                    "[%s] green=%s expect=%s %s" % (layers, green, expect_green,
                                                    ("|" + bad[0][:70]) if bad else "")))
        return ok

    # ① 原样 ⇒ 必须绿（全层）
    run("clean_pristine", list(rows), True)
    # ② 复制一条 ⇒ 结构层必须红（隔离：只看 uniqueness，不看污染）
    run("inject_duplicate", list(rows) + [dict(rows[0])], False, "structure")
    # ③ 塞一条 v2 原题 ⇒ 污染层必须红（题干全等）
    v2 = load_jsonl(V2)
    stolen = dict(v2[0])
    stolen["id"] = "xv3_s1_9999"
    stolen["sub_axis"] = "S1_industry"
    run("inject_v2_item", list(rows) + [stolen], False, "contam")
    # ④ 给**语料原题**改一个字 ⇒ 近重复仍应被 12-gram 层抓住（⛔ 不是靠「题干全等」）
    #    （⛔ 不能拿 v3 自己的题来改：它本来就不在语料里，改了当然还绿 —— 那样这条自检恒真）
    src = max(v2, key=lambda r: len(norm_question(r.get("input", ""))))
    oq = norm_question(src.get("input", ""))
    mut = ("替" if oq[0] != "替" else "换") + oq[1:]
    assert mut != oq and len(mut) > 30, "变异没生效 ⇒ 该自检会恒真"
    near = {"id": "xv3_s1_9998", "type": src.get("type", "tool_call"),
            "sub_axis": "S1_industry", "skeleton_id": "xv3_ind_near",
            "pair": "NEAR", "difficulty": "easy", "input": mut,
            "criteria": src.get("criteria", {"no_tool": True})}
    run("inject_one_char_off", list(rows) + [near], False, "contam")
    # ⑤ 塞一条**全新**题 ⇒ 污染层必须绿（证明闸不是「见谁咬谁」）
    fresh = {"id": "xv3_s1_9997", "type": "tool_call", "sub_axis": "S1_industry",
             "skeleton_id": "xv3_ind_new", "pair": "NEW", "difficulty": "easy",
             "input": "请列出「铀矿采选」这一冷僻概念对应的全部标的，并给出其申万一级归属与最新价。",
             "criteria": {"tool": "get_stock_industry", "args": {"symbol": "000001"}}}
    run("inject_clean_new", list(rows) + [fresh], True, "contam")

    # ⑥ 校准两向
    rng = random.Random(7)
    good = [{"id": r["id"], "ok": rng.random() < 0.6} for r in rows]
    sat = [{"id": r["id"], "ok": True if r["sub_axis"] == "S1_industry" else rng.random() < 0.6}
           for r in rows]
    a_good = admissible(session_acc(good, rows))
    a_sat = admissible(session_acc(sat, rows))
    log.append(("calib_balanced_green", "PASS" if a_good["n_valid"] >= 6 and not a_good["void"] else "FAIL",
                "valid=%d void=%s" % (a_good["n_valid"], a_good["void"])))
    log.append(("calib_saturated_red", "PASS" if "S1_industry" in a_sat["excluded"] else "FAIL",
                "S1 acc=%.3f excluded=%s" % (a_sat["acc"]["S1_industry"][2], a_sat["excluded"])))
    # ⑦ 全饱和 ⇒ VOID
    void = [{"id": r["id"], "ok": True} for r in rows]
    a_void = admissible(session_acc(void, rows))
    log.append(("calib_all_saturated_void", "PASS" if a_void["void"] else "FAIL",
                "n_valid=%d" % a_void["n_valid"]))
    return log


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(EXAM))
    args = ap.parse_args()
    d = pathlib.Path(args.dir)
    tp = d / "tasks.jsonl"
    rows = load_jsonl(tp)
    raw = tp.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()

    print("exam      = %s" % tp)
    print("n         = %d   sha256=%s" % (len(rows), sha))
    files, cids, cqs = load_corpus()
    print("corpora   = %d 个 tasks.jsonl / %d 条题干（分母，⛔ 不是覆盖数）"
          % (len(files), len(cqs)))

    bad = check_structure(rows)
    con = check_contamination(rows, cids, cqs)
    bad += contamination_bad(con)
    bad += check_skeleton(rows)

    print("\n[A] 结构      %s" % ("OK" if not check_structure(rows) else "BAD"))
    print("[B] 污染      id_overlap=%d  input_overlap=%d  ngram12=%d  ngram8 max/mean=%.3f/%.3f"
          % (len(con["id_overlap"]), len(con["input_overlap"]), len(con["ngram12_hits"]),
             con["ngram8_max"], con["ngram8_mean"]))
    skb = check_skeleton(rows)
    print("[C] 骨架      %s" % ("OK（与 v2 交集 0）" if not skb else skb[0]))

    print("\n[D] 自检（每条声明期望哪一边）")
    logs = selftest(rows, cids, cqs)
    for name, st, info in logs:
        print("  %-24s %s  %s" % (name, st, info))
    st_bad = [x for x in logs if x[1] != "PASS"]

    if bad or st_bad:
        print("\n⛔ FAIL")
        for b in bad:
            print("  - %s" % b)
        for n, s, i in st_bad:
            print("  - selftest %s %s %s" % (n, s, i))
        return 1
    print("\n✅ PASS   n=%d  sha256=%s" % (len(rows), sha))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
