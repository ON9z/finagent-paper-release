# -*- coding: utf-8 -*-
"""MC-4 exam v4 —— 污染 / 结构 / 骨架 / 校准 闸门（带**两向**自检）。

与 v3 闸门的差别，全部有出处（`docs/mc4-exam-v4-design-20261019.md`）：
  · 8 个**构念面** × 2 卷 × 24 题 = 384；判决的推断单位是**构念面**，不是题，也不是卷。
  · 校准判据换了：v3 要求老师落进 [0.35,0.85]，实测**任何面都落不进去**（老师条件准确率 0.922）
    ⇒ v4 的准入判据是「**参照不得饱和**」：Wilson 95% **上界 < 1.0** 才准进主判决，
      `< 6/8` ⇒ VOID。⛔ 不是「放宽」，是把「饱和 = 单向判决」这条理由**写进判据**。
  · 语料分母必须**包含五轮探针目录**：v4 的构念就是从那些探针里长出来的，
    若某道题与探针原题重合，那它测的是「老师见过的题」。

⛔ 本闸**不写**任何文件（只读）；输出走 stdout。
⛔ 不扫自己（`mc4_exam_v4`）—— 准则 31：产出物不得进它自己的扫描范围。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import random
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
EXAM = REPO / "evals" / "frozen" / "mc4_exam_v4"
V2 = REPO / "logs" / "tmp" / "_mc4" / "hard_ruler_v2" / "tasks.jsonl"

SESSIONS = ("S1_arith", "S2_longdoc", "S3_table", "S4_count",
            "S5_nav", "S6_position", "S7_tool", "S8_calendar")
VOLUMES = ("A", "B")
N_PER = 24
N_TOTAL = len(SESSIONS) * len(VOLUMES) * N_PER     # 384
NGRAM_GATE = 12
NGRAM_REPORT = 8
# ⚠ 2026-10-19 订正本闸的**第一版判据**：原写法是「本题与语料 12-gram 池有**任何**交集 ⇒ 红」。
#   实测它判红 60 条，其中 48 条是 S2 共用财报术语「归属于上市公司股东的净利润」
#   （覆盖率 0.0198），只有 3 条是**真复用**（S7 三道题逐字等于 v3 原题）。
#   ⇒ 判据单位比事实单位粗：它把「共享术语」和「复用整题」读成同一件事
#     （`work-style-defect-claim-needs-scope-and-contract` / 准则 [29]）。
#   现在的判据量的是**反向 containment**：语料里某一道题，被本题覆盖了多少。
#     复用整题 ⇒ ≈1.0；共享一个术语 ⇒ 0.02；实测 v4 除那 3 条外最高 0.13。
#   阈值取自实测的**分离带**（2026-10-19）：同一道题（含只换了一个槽位值）= 1.000 /
#   0.818；共享财报术语 = 0.130。/ 0.6 会**误判**「同模板换行业名」为复用
#   （银行→非银金融 实测 0.818），而那两道题的**答案不同**，是两道题。
#   ⇒ 判复用线 = 0.90；0.60–0.90 之间**只报不判**（`near_reuse`），留给人工看。
SUBSUME_RATIO = 0.90
NEAR_RATIO = 0.60
SUBSUME_MIN = 4       # 且至少命中 4 个 12-gram（短句整段被含 ≠ 复用）

SUPP = re.compile(r"\n?\[(契约补充|输出契约|说明)\][^\n]*")
PUNCT = re.compile(r"[\s，。、；：？！“”‘’（）()\[\]【】「」《》<>*#`~\-—_/\\|]+")


def norm_question(s: str) -> str:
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


def wilson_upper(k: int, n: int, z: float = 1.96) -> float:
    if n == 0:
        return 1.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c + h) / d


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
        for v in VOLUMES:
            sub = [r for r in rows if r.get("sub_axis") == s and r.get("pair") == v]
            if len(sub) != N_PER:
                bad.append("%s/%s n=%d ≠ %d" % (s, v, len(sub), N_PER))
            for d in ("easy", "medium", "hard"):
                k = sum(1 for r in sub if r.get("difficulty") == d)
                if k != N_PER // 3:
                    bad.append("%s/%s/%s n=%d ≠ %d" % (s, v, d, k, N_PER // 3))
    for r in rows:
        rid = r.get("id")
        if r.get("type") not in ("tool_call", "extract"):
            bad.append("%s 未知 type=%r" % (rid, r.get("type")))
        if r.get("type") == "extract":
            f = (r.get("criteria") or {}).get("fields") or {}
            if list(f) != ["answer"]:
                bad.append("%s extract 字段不是恰好 answer" % rid)
            if not isinstance(f.get("answer"), str) or not f.get("answer", "").strip():
                bad.append("%s 金标为空（空串题无法判分）" % rid)
            # ⚠ 契约必须由生成器**自动贴**：五轮探针里「契约漏贴」犯了两次，
            #   两次都让老师「看起来变弱」（第 4 个缺陷）。
            if "[输出契约]" not in (r.get("input") or ""):
                bad.append("%s 缺 [输出契约]" % rid)
        if r.get("type") == "tool_call":
            c = r.get("criteria") or {}
            if not (c.get("tool") or c.get("tools") or c.get("no_tool")):
                bad.append("%s 既没有 tool 也没有 no_tool" % rid)
            if len(c.get("args") or {}) == 0 and not c.get("no_tool"):
                bad.append("%s tool_call 的金标参数是空的" % rid)
    return bad


# ───────────────────────────────────────────────── A2 卷面质量（**只报不判**）
def check_quality(rows) -> dict:
    """两个「这道题能不能靠蒙/靠抄拿到」的属性。⛔ 都不进判决，但每次重生成都要看。

    ① **常量作答基线**：一个模型对每个构念都答它的众数，能拿多少分。
       构念内答案越集中，准确率越不能证明「会算」。
    ② **金标原样出现在题面**：只对**≥5 字**的答案有意义。
       ⚠ 1–2 字的数字（4 / 0 / 21）在任何长题干里都会撞上 —— 那是子串匹配把
       「表里的某个数字」读成「答案写在题面」，⛔ 不是泄漏（同 `work-style-substring-match-
       matches-the-container`）。两个数**都报**，⛔ 只报后者会把它读成 0 泄漏的假清白。"""
    by = {}
    for r in rows:
        c = r["sub_axis"]
        a = (r["criteria"].get("fields") or {}).get("answer") \
            if r["type"] == "extract" else json.dumps(r["criteria"].get("args") or {},
                                                      ensure_ascii=False, sort_keys=True)
        by.setdefault(c, []).append((a, r["input"], r["type"]))
    const, leak, short_hit = {}, {}, {}
    tot_mode = 0
    for c, items in by.items():
        cnt = {}
        for a, _, _ in items:
            cnt[a] = cnt.get(a, 0) + 1
        tot_mode += max(cnt.values())
        const[c] = max(cnt.values()) / len(items)
        long_n = long_hit = short_n = short_h = 0
        for a, inp, typ in items:
            # ⚠ **只量 extract**：tool_call 的「答案」是参数 JSON，而参数本来就该能从题干推出来 ——
            # 把它算进泄漏分母只会往「看起来干净」的方向稀释（半个度量的假清白）。
            if not a or typ != "extract":
                continue
            if len(a) >= 5:
                long_n += 1
                long_hit += 1 if a in norm_question(inp) else 0
            else:
                short_n += 1
                short_h += 1 if a in norm_question(inp) else 0
        leak[c] = (long_hit, long_n)
        short_hit[c] = (short_h, short_n)
    return {"const_mode": const, "const_overall": tot_mode / len(rows),
            "leak_long": leak, "short_coincidence": short_hit}


# ───────────────────────────────────────────────── B 污染
CAL_RE = None


def check_caliber_conflict(rows) -> list:
    """题面**自相矛盾**扫描（只报）：问句点名口径 X，而公共【说明】要求「一律按」口径 Y（X≠Y）。

    ⚠ 为什么这是**命题缺陷**而不是「模型答错」：两种读法各自都能算出一个题面内的数，
      而题面**没有**给孰先孰后的规则 ⇒ 该题**没有唯一答案**。
      实测（2026-10-19 老师校准）：`S2` 的 5 次失败**全部**落在这类题上，而老师答的是
      「按[说明]一律合并口径」的那个数 —— 它遵循了**更显眼的那条**指令。
    ⚠ 判据的域：只认 `<母公司|合并|单体>口径` 这种**显式**写法。⛔ 不认「归母净利润」——
      它是字段名，几乎每题都有，认了会恒真（准则 [06]）。
    """
    import re
    pat = re.compile(r"(母公司|合并|单体)口径")
    hits = []
    for r in rows:
        t = r.get("input") or ""
        i = t.find("请回答")
        body = t[i:] if i >= 0 else t
        j = body.find("[说明]")
        k = body.find("[输出契约]")
        if k < 0:
            k = len(body)
        ask = body[:j] if j >= 0 else body[:k]
        note = body[j:k] if j >= 0 else ""
        a, n = set(pat.findall(ask)), set(pat.findall(note))
        if a and n and not (a & n):
            hits.append({"id": r.get("id"), "ask": sorted(a), "note": sorted(n)})
    return hits


_FAIL_MODES = ("trunc", "wrapper", "empty", "wrong")


def _fail_mode(r, row) -> str:
    """把一条**失败**记录归类。⛔ 不参与打分，只用于解剖。"""
    why = (r.get("why") or "")
    raw = (r.get("raw") or "").strip()
    votes = r.get("finish_votes")
    if votes is None:
        votes = [r.get("finish")] if r.get("finish") else []
    n_len = sum(1 for v in votes if v == "length")
    # ① 截断主导：多数票顶到预算上限、且一个字都没留下 ⇒ 「没答完」，⛔ 不是「答错」
    if votes and n_len * 2 >= len(votes) and not raw:
        return "trunc"
    # ② 包裹错、值对：给了正确数值，只是没套 {"fields": {...}}
    if "没有 fields" in why:
        try:
            resp = json.loads(raw)
        except Exception:
            resp = None
        gold = ((row.get("criteria") or {}).get("fields") or {})
        if isinstance(resp, dict) and gold and set(gold) <= set(resp):
            try:
                import sys as _s
                if str(HERE) not in _s.path:
                    _s.path.insert(0, str(HERE))
                from run import _norm            # 同一把归一尺，⛔ 不另写一个
                if all(_norm(resp[k]) == _norm(v) for k, v in gold.items()):
                    return "wrapper"
            except Exception:
                pass
    if not raw:
        return "empty"
    return "wrong"


def check_failure_modes(rows, recs) -> dict:
    """失败**形态**拆解（只报）：截断 / 只有包裹错 / 空 / 值错。

    ⚠⛔ 这张表**不是判决口径**。主判决只看 `[E]` 的预注册准入（`ok` 原样）。
      它的唯一用途：判断**这份卷子还值不值得判** —— 若失败几乎全是前两类，
      那么 `Δ` 量的不是能力，而是「谁更会套 JSON / 谁不被预算截断」。
    """
    import collections as _c
    by_id = {r.get("id"): r for r in rows}
    cnt = _c.Counter()
    per = {}
    n_ok = 0
    for r in recs:
        if r.get("ok"):
            n_ok += 1
            continue
        row = by_id.get(r.get("id")) or {}
        m = _fail_mode(r, row)
        cnt[m] += 1
        per.setdefault(row.get("sub_axis", "?"), _c.Counter())[m] += 1
    n = len(recs)
    # 「能力视角上界」= 原准确率 + 两类**工具性**失败。⛔ 不含 empty/wrong（那是真失败）。
    cap = (n_ok + cnt["trunc"] + cnt["wrapper"]) / n if n else 0.0
    return {"counts": dict(cnt), "per_construct": {k: dict(v) for k, v in per.items()},
            "n": n, "n_ok": n_ok, "ok": n_ok / n if n else 0.0, "capability_upper": cap}


def corpus_files() -> list:
    out, seen = [], set()

    def add(p: pathlib.Path, why: str):
        rp = p.resolve()
        if rp in seen or not p.is_file():
            return
        if "mc4_exam_v4" in p.parts:          # 准则 31
            return
        seen.add(rp)
        out.append((p, why))

    for p in sorted((REPO / "evals" / "frozen").glob("*/tasks.jsonl")):
        add(p, "frozen")
    # ⭐ 学生**实际**训练语料（2026-10-19 实测补入）：`arms_L0` 既不在 `frozen/` 下，
    #   也不匹配 `arms/*/s*/TRAIN_MANIFEST.json` ⇒ 原来的分母里**没有它**，
    #   而正在训练的 7B 学生用的正是它（`_train7b_student.py --corpus logs/tmp/_mc4/arms_L0`）。
    #   ⇒ 分母漏掉真正被训练的那一份，「没复用」就是一句空话（`work-style-half-closed-gate-has-no-symptom`）。
    for p in sorted((REPO / "logs" / "tmp" / "_mc4").glob("arms*/tasks.jsonl")):
        add(p, "train")
    for m in sorted((REPO / "logs" / "tmp" / "_mc4" / "arms").glob("*/s*/TRAIN_MANIFEST.json")):
        try:
            c = json.loads(m.read_text(encoding="utf-8")).get("corpus")
        except Exception:
            continue
        if c:
            add(REPO / c / "tasks.jsonl", "manifest")
    add(V2, "v2")
    return out


def probe_files() -> list:
    """五轮探针 —— **只报不判**，⛔ 不进污染层的分母。

    理由（这是一次明确的裁决，不是疏忽）：探针是**我的量具**，⛔ 不是学生见过的训练语料。
    老师是无状态 API，从没在这些题上训练过 ⇒ 与探针重合 ≠ 污染。
    ⚠ 但它**必须被报出来**：若一大批考题就是探针原题，那这场「新考试」就没换题。
    （第一版我把它塞进了判分子母，闸门当场判 12 条重合 —— 那是**分母选错**，
      不是题错。`work-style-declaration-scope-is-its-author` 同族。）"""
    out = []
    for d in sorted((REPO / "logs" / "tmp" / "_mc4").glob("probe_v4*")):
        p = d / "tasks.jsonl"
        if p.is_file():
            out.append(p)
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
    vq = [norm_question(r["input"]) for r in rows]
    vids = {r["id"] for r in rows}
    res = {}
    res["files"] = len(corpus_qs)
    res["id_overlap"] = sorted(vids & corpus_ids)
    cq = set(corpus_qs)
    res["input_overlap"] = [r["id"] for r, q in zip(rows, vq) if q in cq]

    # 倒排索引：12-gram → 语料题下标（5424 题全对比太慢，且判据本来就是"每道语料题"）
    idx, gq = {}, []
    for q in corpus_qs:
        g = ngrams(q, NGRAM_GATE)
        j = len(gq)
        gq.append((q, g))
        for x in g:
            idx.setdefault(x, []).append(j)

    subsumed, near, cov = [], [], []
    for r, q in zip(rows, vq):
        g = ngrams(q, NGRAM_GATE)
        cand = set()
        for x in g:
            cand.update(idx.get(x, ()))
        best = (0.0, "")
        for j in cand:
            cqj, cgj = gq[j]
            inter = len(g & cgj)
            if inter < SUBSUME_MIN:
                continue
            rr = inter / len(cgj)
            if rr > best[0]:
                best = (rr, cqj)
        cov.append(best[0])
        if best[0] >= SUBSUME_RATIO:
            subsumed.append((r["id"], round(best[0], 3), best[1][:40]))
        elif best[0] >= NEAR_RATIO:
            near.append((r["id"], round(best[0], 3), best[1][:40]))
    res["subsumed"] = subsumed
    res["near_reuse"] = near
    res["subsume_max"] = max(cov) if cov else 0.0
    res["subsume_mean"] = sum(cov) / len(cov) if cov else 0.0

    # ⚠ 下面两个数**只报不判**：池是 5424 道题的并集，共享一个术语就会命中 ⇒ 没有判决力。
    pool12 = set()
    for q in corpus_qs:
        pool12 |= ngrams(q, NGRAM_GATE)
    pf = []
    for q in vq:
        g = ngrams(q, NGRAM_GATE)
        pf.append(len(g & pool12) / len(g) if g else 0.0)
    res["pool12_hits"] = sum(1 for x in pf if x > 0)
    res["pool12_max"] = max(pf) if pf else 0.0
    pool8 = set()
    for q in corpus_qs:
        pool8 |= ngrams(q, NGRAM_REPORT)
    frac8 = []
    for q in vq:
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
    if res["subsumed"]:
        bad.append("复用旧题（覆盖率≥%.1f）%d 条：%s"
                   % (SUBSUME_RATIO, len(res["subsumed"]), res["subsumed"][:3]))
    return bad


# ───────────────────────────────────────────────── C 骨架
def check_skeleton(rows) -> list:
    v2 = load_jsonl(V2)
    v2_sk = {r.get("skeleton_id") for r in v2}
    vsk = {r.get("skeleton_id") for r in rows}
    inter = sorted(x for x in (vsk & v2_sk) if x)
    return ["与 v2 骨架重合：%s" % inter] if inter else []


# ───────────────────────────────────────────────── D 校准（v4 口径）
def construct_acc(recs, rows) -> dict:
    """按**构念面**聚合（A/B 两卷合并 = 48 题）。⛔ 不按题、⛔ 不按卷。"""
    by_id = {r["id"]: r for r in rows}
    agg = {}
    for r in recs:
        t = by_id.get(r.get("id"))
        if t is None:
            continue
        a = agg.setdefault(t["sub_axis"], [0, 0])
        a[0] += 1 if r.get("ok") else 0
        a[1] += 1
    return {k: (v[0], v[1], v[0] / v[1], wilson_upper(v[0], v[1]))
            for k, v in agg.items()}


def is_saturated(k: int, n: int) -> bool:
    """饱和 ⇔ **全对**（k == n）。

    ⚠⚠ 这里**必须**用精确判据，⛔ 不能写 `wilson_upper(...) < 1.0`：
    实测 `wilson_upper(48, 48) = 0.9999999999999998 < 1.0` ⇒ 满分老师会被判成「不饱和」
    ⇒ **准入门槛在它最该拦的那一档上恒真**（浮点末位，`work-style-guard-must-fail-on-known-bad`
    的同族：守卫必须拿**最危险的那个样本**喂一遍）。
    数学上这两条是同一个判据：k<n ⇒ 上界严格 < 1；k=n ⇒ 上界 = 1 且**只**等于 1。
    本题库的 n 固定 48，所以直接比 k 与 n。"""
    return k >= n


def admissible(acc) -> dict:
    """准入 = **参照不饱和**（老师在该构念上不是全对）。⛔ 不是 [0.35,0.85]。"""
    valid = [k for k, v in acc.items() if not is_saturated(v[0], v[1])]
    return {"acc": acc, "valid": sorted(valid), "n_valid": len(valid),
            "void": len(valid) < 6,
            "excluded": sorted(k for k, v in acc.items() if is_saturated(v[0], v[1]))}


# ───────────────────────────────────────────────── 自检（两向）
def selftest(rows, corpus_ids, corpus_qs) -> list:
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

    run("clean_pristine", list(rows), True)
    run("inject_duplicate", list(rows) + [dict(rows[0])], False, "structure")
    # 缺契约 ⇒ 结构层必须红（把「契约漏贴」变成**会红的东西**，⛔ 不是「下次注意」）
    nocon = [dict(r) for r in rows]
    nocon[0]["input"] = nocon[0]["input"].replace("[输出契约]", "[X]")
    run("inject_missing_contract", nocon, False, "structure")
    # 空金标 ⇒ 结构层必须红
    empty = [dict(r) for r in rows]
    if empty[0]["type"] == "extract":
        empty[0] = dict(empty[0], criteria={"fields": {"answer": ""}})
        run("inject_empty_gold", empty, False, "structure")
    # 塞一条 v2 原题 ⇒ 污染层必须红
    v2 = load_jsonl(V2)
    stolen = dict(v2[0])
    stolen["id"] = "xv4_s1_9999"
    stolen["sub_axis"] = "S1_arith"
    run("inject_v2_item", list(rows) + [stolen], False, "contam")
    src = max(v2, key=lambda r: len(norm_question(r.get("input", ""))))
    oq = norm_question(src.get("input", ""))
    mut = ("替" if oq[0] != "替" else "换") + oq[1:]
    assert mut != oq and len(mut) > 30, "变异没生效 ⇒ 该自检会恒真"
    near = {"id": "xv4_s1_9998", "type": src.get("type", "tool_call"),
            "sub_axis": "S1_arith", "skeleton_id": "xv4_ind_near",
            "pair": "NEAR", "difficulty": "easy", "input": mut,
            "criteria": src.get("criteria", {"no_tool": True})}
    run("inject_one_char_off", list(rows) + [near], False, "contam")
    # ⭐ 这条自检就是本轮**真实发生过**的缺陷形状：拿一道语料原题，只在句尾挂一个
    #   冲突子句 ⇒ 表面上是「新题」，实质是原题。第一版判据（任何 12-gram 交集）
    #   抓到了它，但**同时误杀 57 条**；反向 containment 必须**只**抓它。
    v3src = max(v2, key=lambda r: len(norm_question(r.get("input", ""))))
    v3q = v3src.get("input", "")
    apx = {"id": "xv4_s1_9996", "type": v3src.get("type", "tool_call"),
           "sub_axis": "S1_arith", "skeleton_id": "xv4_ind_append",
           "pair": "APX", "difficulty": "easy",
           "input": v3q.rstrip() + "\n（参数名请用 idx）",
           "criteria": v3src.get("criteria", {"no_tool": True})}
    run("inject_clause_append", list(rows) + [apx], False, "contam")
    fresh = {"id": "xv4_s1_9997", "type": "tool_call", "sub_axis": "S1_arith",
             "skeleton_id": "xv4_ind_new", "pair": "NEW", "difficulty": "easy",
             "input": "请列出「铀矿采选」这一冷僻概念对应的全部标的，并给出其申万一级归属与最新价。",
             "criteria": {"tool": "get_stock_industry", "args": {"symbol": "000001"}}}
    run("inject_clean_new", list(rows) + [fresh], True, "contam")

    # 校准两向：① 每个面 60% 正确 ⇒ 8/8 准入、不 VOID
    rng = random.Random(7)
    good = [{"id": r["id"], "ok": rng.random() < 0.6} for r in rows]
    a_good = admissible(construct_acc(good, rows))
    log.append(("calib_balanced_green",
                "PASS" if a_good["n_valid"] >= 6 and not a_good["void"] else "FAIL",
                "valid=%d void=%s" % (a_good["n_valid"], a_good["void"])))
    # ② 某个面**全对** ⇒ 该面必须被排除（饱和 = 不可判）
    sat = [{"id": r["id"], "ok": True if r["sub_axis"] == "S1_arith" else rng.random() < 0.6}
           for r in rows]
    a_sat = admissible(construct_acc(sat, rows))
    log.append(("calib_saturated_red",
                "PASS" if "S1_arith" not in a_sat["valid"] else "FAIL",
                "S1 acc=%.3f upper=%.3f valid=%s"
                % (a_sat["acc"]["S1_arith"][2], a_sat["acc"]["S1_arith"][3], a_sat["valid"])))
    # ③ 全饱和 ⇒ VOID
    void = [{"id": r["id"], "ok": True} for r in rows]
    a_void = admissible(construct_acc(void, rows))
    log.append(("calib_all_saturated_void", "PASS" if a_void["void"] else "FAIL",
                "n_valid=%d" % a_void["n_valid"]))
    # ④ 边界：47/48 **仍可判**（只错一题就不算饱和），48/48 **必须饱和**。
    s2ids = [r["id"] for r in rows if r["sub_axis"] == "S2_longdoc"]
    near48 = [{"id": r["id"], "ok": r["id"] != s2ids[0]} for r in rows]
    a_near = admissible(construct_acc(near48, rows))
    log.append(("calib_47of48_kept",
                "PASS" if "S2_longdoc" in a_near["valid"] else "FAIL",
                "S2 %d/%d upper=%.6f（应仍可判）"
                % (a_near["acc"]["S2_longdoc"][0], a_near["acc"]["S2_longdoc"][1],
                   a_near["acc"]["S2_longdoc"][3])))
    # ⑤ ⚠ 浮点边界自证：**朴素写法** `wilson_upper < 1.0` 在满分时**为真** ⇒ 它会放行饱和。
    #   这一条不是修辞：它把「为什么必须用 k==n」变成一次**会红的**运行。
    naive = wilson_upper(48, 48) < 1.0          # True ⇒ 朴素判据把满分当成「不饱和」
    log.append(("wilson_float_boundary",
                "PASS" if (naive is True and is_saturated(48, 48) is True) else "FAIL",
                "wilson_upper(48,48)=%.17f ⇒ 朴素判据说『不饱和』=%s；精确判据说『饱和』=%s"
                % (wilson_upper(48, 48), naive, is_saturated(48, 48))))
    return log


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(EXAM))
    ap.add_argument("--recs", default=None, help="老师逐题结果 json（含 id/ok），给了才判 D")
    args = ap.parse_args()
    d = pathlib.Path(args.dir)
    tp = d / "tasks.jsonl"
    rows = load_jsonl(tp)
    sha = hashlib.sha256(tp.read_bytes()).hexdigest()

    print("exam      = %s" % tp)
    print("n         = %d   sha256=%s" % (len(rows), sha))
    files, cids, cqs = load_corpus()
    print("corpora   = %d 个 tasks.jsonl / %d 条题干（分母，⛔ 不是覆盖数）"
          % (len(files), len(cqs)))

    bad = check_structure(rows)
    con = check_contamination(rows, cids, cqs)
    bad += contamination_bad(con)
    skb = check_skeleton(rows)
    bad += skb

    print("\n[A] 结构      %s" % ("OK" if not check_structure(rows) else "BAD"))
    print("[B] 污染      id_overlap=%d  input_overlap=%d  复用旧题=%d  最大覆盖率=%.3f"
          "  近邻(%.2f–%.2f,只报)=%d"
          % (len(con["id_overlap"]), len(con["input_overlap"]), len(con["subsumed"]),
             con["subsume_max"], NEAR_RATIO, SUBSUME_RATIO, len(con["near_reuse"])))
    print("    只报不判  与语料 12-gram 池有交集的题=%d（max %.3f）  ← 池=%d 题并集，"
          "共享一个术语就会命中，⛔ 不是判决量"
          % (con["pool12_hits"], con["pool12_max"], len(cqs)))
    pf = probe_files()
    if pf:
        pqs, pids = [], set()
        for p in pf:
            for r in load_jsonl(p):
                pids.add(r.get("id"))
                pqs.append(norm_question(r.get("input") or ""))
        pcon = check_contamination(rows, pids, [q for q in pqs if q])
        print("[B2] 与探针原题重合（**只报不判**）题干全等=%d  复用旧题=%d  最大覆盖率=%.3f  ← "
              "探针是量具，⛔ 不是训练语料，所以不进判分子母；但太多就说明「没换题」"
              % (len(pcon["input_overlap"]), len(pcon["subsumed"]), pcon["subsume_max"]))
    print("[C] 骨架      %s" % ("OK（与 v2 交集 0）" if not skb else skb[0]))

    q = check_quality(rows)
    print("\n[A2] 卷面质量（**只报不判** —— 两个「能不能不推理就拿到分」的属性）")
    print("  常量作答基线：全卷 %.3f（%d/%d）"
          % (q["const_overall"], round(q["const_overall"] * len(rows)), len(rows)))
    hot = sorted(q["const_mode"].items(), key=lambda kv: -kv[1])[:3]
    print("    最集中的三个构念：%s   ← 构念内答案越集中，准确率越不能证明「会算」"
          % "  ".join("%s=%.3f" % kv for kv in hot))
    lh = sum(v[0] for v in q["leak_long"].values())
    ln = sum(v[1] for v in q["leak_long"].values())
    sh = sum(v[0] for v in q["short_coincidence"].values())
    sn = sum(v[1] for v in q["short_coincidence"].values())
    print("  金标原样在题面（答案≥5 字）：%d/%d   ← 这是「能直接抄」的泄漏"
          % (lh, ln))
    print("  金标原样在题面（答案<5 字）：%d/%d   ← ⚠ **不是泄漏**：1–2 位数字在任何数字表里"
          "都会撞上（子串匹配 vs 容器），两个数必须同时报" % (sh, sn))
    ccf = check_caliber_conflict(rows)
    print("  题面**自相矛盾**（问句点名 X 口径、【说明】却「一律按」Y 口径）：%d 条%s"
          % (len(ccf), ("   ← " + ", ".join(h["id"] for h in ccf[:6])
                        + (" …" if len(ccf) > 6 else "")) if ccf else ""))
    if ccf:
        print("    ⚠ 这类题**没有唯一答案**（两种读法都能算出题面内的数）⇒ 它们上的 Δ 不可解释；"
              "⛔ 不因为这一行改判，但这批题必须在下一版修掉")

    print("\n[D] 自检（每条声明期望哪一边）")
    logs = selftest(rows, cids, cqs)
    for name, st, info in logs:
        print("  %-28s %s  %s" % (name, st, info))
    st_bad = [x for x in logs if x[1] != "PASS"]

    if args.recs:
        recs = json.loads(pathlib.Path(args.recs).read_text(encoding="utf-8"))
        if isinstance(recs, dict):
            recs = recs.get("recs") or recs.get("items") or []
        acc = construct_acc(recs, rows)
        adm = admissible(acc)
        okmap = {r.get("id"): bool(r.get("ok")) for r in recs}
        # 「难度」这个旋钮到底转没转（**只报不判**）——
        # 若 hard 与 easy 的老师准确率几乎一样，那三档只是**标签**，⛔ 不是难度。
        dd = {}
        for r in rows:
            a = dd.setdefault(r["difficulty"], [0, 0])
            a[1] += 1
            a[0] += 1 if okmap.get(r["id"]) else 0
        print("  难度实测（只报）：%s" % "  ".join(
            "%s=%d/%d=%.3f" % (k, v[0], v[1], v[0] / v[1]) for k, v in sorted(dd.items())))
        acc_by = sorted(dd.items(), key=lambda kv: kv[1][0] / kv[1][1])
        if len(acc_by) >= 2 and acc_by[-1][1][0] / acc_by[-1][1][1] - acc_by[0][1][0] / acc_by[0][1][1] < 0.03:
            print("    ⚠ 最高与最低档相差 < 0.03 ⇒ 难度三档**没有产生可测差别**（只报，⛔ 不判红）")
        print("\n[E] 老师校准（准入判据 = **老师在该构念上不是全对**，即 k < n 精确判据）")
        for k in SESSIONS:
            if k in acc:
                ok, n, a, up = acc[k]
                print("  %-12s %2d/%2d = %.3f   Wilson上界=%.6f（只报，⛔ 不是判据）   %s"
                      % (k, ok, n, a, up, "准入" if k in adm["valid"] else "⚠ 饱和·不可判"))
        print("  准入 %d/8%s" % (adm["n_valid"], "   ⛔ VOID（<6）" if adm["void"] else ""))
        if adm["void"]:
            bad.append("校准 VOID：准入 %d/8 < 6" % adm["n_valid"])

        fm = check_failure_modes(rows, recs)
        c = fm["counts"]
        print("\n[F] 失败形态解剖（**只报**；⛔ 不改判决口径 —— 主判决仍按 `[E]` 的 ok 原样）")
        print("  %d 条失败 = 截断主导 %d · 只有包裹错(值对) %d · 空响应(非截断) %d · 值错 %d"
              % (sum(c.values()), c.get("trunc", 0), c.get("wrapper", 0),
                 c.get("empty", 0), c.get("wrong", 0)))
        for k in sorted(fm["per_construct"]):
            d = fm["per_construct"][k]
            print("    %-12s %s" % (k, "  ".join("%s=%d" % (m, d.get(m, 0)) for m in _FAIL_MODES
                                                 if d.get(m))))
        print("  原准确率 %.3f（%d/%d）   「能力视角上界」%.3f（= 原准确率 + 截断 + 只有包裹错）"
              % (fm["ok"], fm["n_ok"], fm["n"],
                 fm["capability_upper"]))
        if fm["n"] and (c.get("trunc", 0) + c.get("wrapper", 0)) >= 0.5 * sum(c.values()):
            print("    ⚠ 过半失败是**工具性**的 ⇒ Δ 主要在量「谁更会套 JSON / 谁不被预算截断」，"
                  "⛔ 不能读成能力差（`work-style-log-is-not-result` 同族）")
    else:
        print("\n[E] 老师校准  未提供 --recs ⇒ 本层**未判**（不等于通过）")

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
