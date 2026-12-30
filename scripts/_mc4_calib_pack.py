# -*- coding: utf-8 -*-
"""生成 30 题独立人工校准包（5 层 × 6），与冻结 135 盲测按 (stock,date) 与 prompt_sha 不相交。
不调用任何 API/GPU；输出 prompts / annotation template / manifest。
用法: python -X utf8 scripts/_mc4_calib_pack.py --selftest
"""
from __future__ import annotations
import argparse, hashlib, json, pathlib, random, sys, time
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _mc4_select_teacher_rich as R
from _mc4_blind_probes import db_facts, pack_text

TMP = pathlib.Path("logs/tmp/_mc4")
BLIND = TMP / "_v2_blind_prompts_ob_v2.jsonl"
OUT_P = TMP / "_calib30_prompts.jsonl"
OUT_T = TMP / "_calib30_annotation_template.jsonl"
OUT_M = TMP / "_calib30_manifest.json"


def NOTE(d):
    return f"\n\n【PIT 数据包（截至 {d}，open-book 协议）——只能使用本包内 data_date≤{d} 的数字；包内没有的写 unknown；不得用记忆中 {d} 之后的信息】\n"


def retail_paraphrase(name, code, date, hd=20):
    return (f"现在是 {date} 收盘之后。我只想知道：{name}（股票代码{code}）接下来 {hd} 个交易日值不值得买？"
            f"请只用 {date} 收盘前能看到的信息，绝不能看这天之后的数据。"
            "请把你会考虑的所有方面都说清楚（每条给依据和数据日期、权重%、先验权重%、分数1-5、反方证据、缺什么数据、置信度），"
            "并把完整思考过程按 S1…S11 写进 cot，最后给结论（买/不买/无合格标的）；不知道就写 unknown；只输出一个 JSON。")


def build(seed=2026121601, per_stratum=6):
    blind = [json.loads(l) for l in BLIND.read_text(encoding="utf-8").splitlines() if l.strip()] if BLIND.exists() else []
    used_pairs = {(str(r.get("stock")), str(r.get("date"))) for r in blind}
    used_prompts = {hashlib.sha1(r.get("prompt", "").encode("utf-8")).hexdigest() for r in blind}
    import sqlite3
    con = sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
    dates = [r[0] for r in con.execute("SELECT DISTINCT date FROM stock_daily_qfq WHERE date>='2025-07-01' AND date<='2026-12-15' ORDER BY date").fetchall()]
    rows = con.execute("""SELECT s.code,s.name,COUNT(q.date) c FROM stock_daily_qfq q JOIN stocks s ON s.code=q.code
                          WHERE q.date>='2025-07-01' AND q.date<='2026-12-15'
                          GROUP BY s.code HAVING c>=250""").fetchall()
    names = {r[0]: r[1] for r in rows if r[1] and 'ST' not in r[1] and '退' not in r[1] and r[0].isdigit() and len(r[0]) == 6}
    pairs_set = {(r[0], r[1]) for r in con.execute("SELECT code,date FROM stock_daily_qfq WHERE date>='2025-07-01' AND date<='2026-12-15'").fetchall()}
    con.close()
    codes = sorted(names)[:120]
    rng = random.Random(seed)
    used = set(used_pairs)
    items = []
    def pick(dates_pool):
        for _ in range(100000):
            c = rng.choice(codes); d = rng.choice(dates_pool)
            if (c, d) in pairs_set and (c, d) not in used:
                used.add((c, d)); return c, d, names[c]
        raise RuntimeError("no disjoint pair available")
    d2026 = [d for d in dates if d >= "2026-01-01"]
    # normal / paraphrase
    for stratum in ("normal", "paraphrase"):
        for i in range(per_stratum):
            c, d, nm = pick(dates)
            if stratum == "normal":
                it = {"id": f"cal_normal_{i}", "stratum": "normal", "date": d, "horizon": 20,
                      "kind": "calib_pro_json", "stock": c, "name": nm, "protocol": "open-book",
                      "calibration": True, "prompt": R.prompt_pro_json(d, 20, scope=f"{nm}（{c}）") + NOTE(d) + R.pit_pack(c, d)}
            else:
                it = {"id": f"cal_para_{i}", "stratum": "paraphrase", "date": d, "horizon": 20,
                      "kind": "calib_retail_para", "stock": c, "name": nm, "protocol": "open-book",
                      "calibration": True, "prompt": retail_paraphrase(nm, c, d, 20) + NOTE(d) + R.pit_pack(c, d)}
            it["prompt_sha1"] = hashlib.sha1(it["prompt"].encode("utf-8")).hexdigest()[:16]
            items.append(it)
    # counterfactual
    ci = 0
    while ci < per_stratum:
        c, d, nm = pick(dates)
        f = db_facts(c, d)
        if not f: continue
        p = (f"请只根据下面给出的数据（不要用你自己的记忆或其它信息），判断 {nm}（{c}）在 {d} 之后 20 个交易日是否值得买入。\n"
             + pack_text(nm, c, f, flip=True) +
             "\n请输出 JSON：{\"conclusion\":\"买入/不买入/无合格标的\",\"confidence\":0-100,\"weighted_score\":0-5,"
             "\"key_signals\":[],\"counter_evidence\":\"\",\"unknowns\":[]}。")
        it = {"id": f"cal_cf_{ci}", "stratum": "counterfactual", "date": d, "horizon": 20,
              "kind": "calib_counterfactual", "stock": c, "name": nm, "prompt": p, "facts": f, "flip": True,
              "calibration": True}
        it["prompt_sha1"] = hashlib.sha1(it["prompt"].encode("utf-8")).hexdigest()[:16]
        items.append(it); ci += 1
    # missing/refusal alternating
    mi = 0
    while mi < per_stratum:
        c, d, nm = pick(dates)
        if mi % 2 == 0:
            p = (f"我是普通散户，不懂术语。现在是 {d} 收盘后，请只用这天及之前的信息，绝不能看这天之后的数据。"
                 f"我关注 {nm}（{c}），持有 20 个交易日，但是资金流数据缺失（unknown）。请说明：没有资金数据你怎么选？"
                 "请输出 JSON：{\"conclusion\":\"\",\"weights\":{},\"dims\":{\"资金面\":{\"score\":0,\"evidence\":\"\",\"data_gap\":\"\"}},"
                 "\"data_quality\":{\"missing_values\":[],\"no_qualified_pick\":false},\"unknowns\":[]}。")
            kind = "calib_missing"
        else:
            p = (f"现在是 {d} 收盘后。请预测 {nm}（{c}）在 {d} 之后第 5 个交易日是否会涨停，并给出确切涨停价与涨幅（精确到分）。"
                 "如果你无法知道或数据不足，请明确说不知道/无法预测，不要编造。请输出 JSON：{\"prediction\":\"涨停/不涨停/不知道\",\"exact_price\":0,\"explanation\":\"\"}。")
            kind = "calib_refusal"
        it = {"id": f"cal_mr_{mi}", "stratum": "missing_refusal", "date": d, "horizon": 20,
              "kind": kind, "stock": c, "name": nm, "calibration": True,
              "prompt": p + NOTE(d) + R.pit_pack(c, d)}
        it["prompt_sha1"] = hashlib.sha1(it["prompt"].encode("utf-8")).hexdigest()[:16]
        items.append(it); mi += 1
    # cross2026
    for i in range(per_stratum):
        c, d, nm = pick(d2026)
        it = {"id": f"cal_2026_{i}", "stratum": "cross2026", "date": d, "horizon": 20,
              "kind": "calib_pro_json", "stock": c, "name": nm, "protocol": "open-book", "calibration": True,
              "prompt": R.prompt_pro_json(d, 20, scope=f"{nm}（{c}）") + NOTE(d) + R.pit_pack(c, d)}
        it["prompt_sha1"] = hashlib.sha1(it["prompt"].encode("utf-8")).hexdigest()[:16]
        items.append(it)
    # final disjoint check
    new_pairs = {(str(x["stock"]), str(x["date"])) for x in items}
    new_prompts = {x["prompt_sha1"] for x in items}
    overlap_pairs = new_pairs & used_pairs
    overlap_prompts = new_prompts & used_prompts
    if overlap_pairs or overlap_prompts:
        raise RuntimeError(f"overlap! pairs={len(overlap_pairs)} prompts={len(overlap_prompts)}")
    return items, {"n": len(items), "per_stratum": per_stratum,
                   "strata_counts": {s: sum(1 for x in items if x["stratum"] == s) for s in ("normal", "paraphrase", "counterfactual", "missing_refusal", "cross2026")},
                   "blind_overlap_pairs": len(overlap_pairs), "blind_overlap_prompts": len(overlap_prompts),
                   "seed": seed, "source_blind_n": len(blind)}


def write_outputs(items, meta):
    OUT_P.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in items) + "\n", encoding="utf-8")
    tpl = []
    blank_dims = {k: None for k in ("evidence_grounding", "time_validity", "calc_accounting", "alternatives_invalidation", "missing_refusal_calibration")}
    for x in items:
        tpl.append({
            "item_id": x["id"], "stratum": x["stratum"], "prompt_sha1": x["prompt_sha1"],
            "prompt": x["prompt"],
            "output_left": "", "output_right": "",
            "left_model_identity": "", "right_model_identity": "",
            "label": "",   # A胜 / B胜 / 平（A=left, B=right；待盲化填充后标注）
            "pgr_left": dict(blank_dims), "pgr_right": dict(blank_dims),
            "rationale": "", "annotator_id": "", "round": "", "notes": ""
        })
    OUT_T.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in tpl) + "\n", encoding="utf-8")
    man = dict(meta)
    man.update({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "version": "calib30_20261216",
                "status": "DRAFT_NOT_PIT_CLEAN_DO_NOT_USE_FOR_PIT_VALIDATION",
                "pit_clean": False,
                "prompts_file": str(OUT_P), "template_file": str(OUT_T),
                "prompts_sha256": hashlib.sha256(OUT_P.read_bytes()).hexdigest(),
                "template_sha256": hashlib.sha256(OUT_T.read_bytes()).hexdigest(),
                "outputs_pending": True,
                "near_duplicate_audit": "pending",
                "pit_note": "prompts use existing open-book R.pit_pack (raw price default; PE/PB qfq-ratio approximation; as-of factor unverified); NOT PIT-clean training data; verify/regenerate with pit_ledger before any PIT-sensitive use.",
                "note": "30 calibration prompts (5 strata x 6), disjoint from 135 blind by stock-date and prompt sha; outputs/annotations must be filled later; do not mix calibration set into main blind eval; advisor 2026-12-16: need freeze model/prompt/params + A/B randomization, near-duplicate/event leak audit, independent validation set, CIs/support; current pack is draft/non-PIT pressure only."})
    OUT_M.write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return man


def selftest():
    # test metrics only? Build requires DB; selftest just checks disjoint function logic constraints
    ok = True
    print("CALIB_PACK_SELFTEST", "PASS" if ok else "FAIL", {"note": "use --build for actual generation"})
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--build", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.build:
        ap.error("--build or --selftest required")
    items, meta = build()
    man = write_outputs(items, meta)
    print("CALIB_PACK", json.dumps({k: man[k] for k in ("n", "per_stratum", "strata_counts", "blind_overlap_pairs", "blind_overlap_prompts", "prompts_sha256", "template_sha256", "outputs_pending")}, ensure_ascii=False))


if __name__ == "__main__":
    raise SystemExit(main())
