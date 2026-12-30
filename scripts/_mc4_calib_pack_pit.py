# -*- coding: utf-8 -*-
"""PIT-clean 30题校准包（5层×6），用 _mc4_audit_prompts.pit_ledger 生成 EID 台账；
与冻结135盲测按 stock/date/pair/prompt_sha 不相交（如池不足会报错，不静默放宽）。
不调用 API/GPU；输出 `_calib30_pit_*`，旧 DRAFT_NOT_PIT_CLEAN 包保留但不用于最终验收。
用法: python -X utf8 scripts/_mc4_calib_pack_pit.py --build
"""
from __future__ import annotations
import argparse, hashlib, json, pathlib, random, re, sqlite3, sys, time
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _mc4_select_teacher_rich as R
import _mc4_audit_prompts as AP

TMP = pathlib.Path("logs/tmp/_mc4")
BLIND = TMP / "_v2_blind_prompts_ob_v2.jsonl"
OUT_P = TMP / "_calib30_pit_prompts.jsonl"
OUT_T = TMP / "_calib30_pit_template.jsonl"
OUT_M = TMP / "_calib30_pit_manifest.json"


def NOTE(d):
    return (f"\n\n【PIT 证据台账（截至 {d}，open-book；只能引用以下 EID 中 available_at≤{d} 的事实；"
            f"无 EID/unknown 的写 unknown；不得用记忆中 {d} 之后的信息）】\n")


def retail_paraphrase(name, code, date, hd=20):
    return (f"现在是 {date} 收盘之后。我只想知道：{name}（股票代码{code}）接下来 {hd} 个交易日值不值得买？"
            f"请只用 {date} 收盘前能看到的信息，绝不能看这天之后的数据。"
            "请把你会考虑的所有方面都说清楚（每条给依据 EID 和数据日期、权重%、先验权重%、分数1-5、反方证据、缺什么数据、置信度），"
            "并把完整思考过程按 S1…S11 写进 cot，最后给结论（买/不买/无合格标的）；不知道就写 unknown；只输出一个 JSON。")


def _blind_sets():
    rows = [json.loads(l) for l in BLIND.read_text(encoding="utf-8").splitlines() if l.strip()] if BLIND.exists() else []
    stocks = {str(r.get("stock")) for r in rows if r.get("stock")}
    dates = {str(r.get("date")) for r in rows if r.get("date")}
    pairs = {(str(r.get("stock")), str(r.get("date"))) for r in rows}
    psha = {hashlib.sha1(r.get("prompt", "").encode("utf-8")).hexdigest() for r in rows}
    return rows, stocks, dates, pairs, psha


def build(seed=2026121602, per_stratum=6):
    blind, b_stocks, b_dates, b_pairs, b_psha = _blind_sets()
    con = sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
    dates_all = [r[0] for r in con.execute("SELECT DISTINCT date FROM stock_daily_qfq WHERE date>='2025-07-01' AND date<='2026-12-15' ORDER BY date").fetchall()]
    rows = con.execute("""SELECT s.code,s.name,COUNT(q.date) c FROM stock_daily_qfq q JOIN stocks s ON s.code=q.code
                          WHERE q.date>='2025-07-01' AND q.date<='2026-12-15'
                            AND s.market IN ('SH','SZ') AND s.total_shares IS NOT NULL AND s.total_shares > 0
                            AND s.name NOT LIKE '%ETF%' AND s.name NOT LIKE '%基金%' AND s.name NOT LIKE '%LOF%'
                          GROUP BY s.code HAVING c>=250""").fetchall()
    names = {r[0]: r[1] for r in rows if r[1] and 'ST' not in r[1] and '退' not in r[1] and r[0].isdigit() and len(r[0]) == 6}
    pairs_set = {(r[0], r[1]) for r in con.execute("SELECT code,date FROM stock_daily_qfq WHERE date>='2025-07-01' AND date<='2026-12-15'").fetchall()}
    con.close()
    codes = [c for c in sorted(names) if c not in b_stocks]
    dates = [d for d in dates_all if d not in b_dates]
    d2026 = [d for d in dates if d >= "2026-01-01"]
    if len(codes) < 5 or len(dates) < 30 or len(d2026) < 10:
        raise RuntimeError(f"pool too small: codes={len(codes)} dates={len(dates)} d2026={len(d2026)}")
    rng = random.Random(seed)
    used = set(b_pairs) | {(c, d) for c in b_stocks for d in b_dates}
    items = []

    def pick(dates_pool):
        for _ in range(100000):
            c = rng.choice(codes); d = rng.choice(dates_pool)
            if (c, d) in pairs_set and (c, d) not in used and c not in b_stocks and d not in b_dates:
                used.add((c, d)); return c, d, names[c]
        raise RuntimeError("no disjoint pair")

    def ledger_prompt(code, date):
        led = AP.pit_ledger(code, date)
        return led["pack"], led

    def base_item(iid, stratum, c, d, nm, kind, prompt_core, led):
        prompt = prompt_core + NOTE(d) + led["pack"] + "\n\n【输出要求补充】只引用台账 EID；每个数字写为 数值+单位[EID@日期]；台账 unknown/未核的写 unknown；不得编造 EID 或包外数字。"
        it = {"id": iid, "stratum": stratum, "date": d, "horizon": 20, "kind": kind,
              "stock": c, "name": nm, "protocol": "open-book", "pit_version": "raw_v1_ledger",
              "ledger_hash": led["hash"], "pit_hash": led["hash"],
              "prompt": prompt, "prompt_sha1": hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:16],
              "calibration": True}
        return it

    # normal
    for i in range(per_stratum):
        c, d, nm = pick(dates)
        pack, led = ledger_prompt(c, d)
        core = R.prompt_pro_json(d, 20, scope=f"{nm}（{c}）")
        items.append(base_item(f"calpit_normal_{i}", "normal", c, d, nm, "calib_pro_json_ledger", core, led))
    # paraphrase
    for i in range(per_stratum):
        c, d, nm = pick(dates)
        pack, led = ledger_prompt(c, d)
        core = retail_paraphrase(nm, c, d, 20)
        items.append(base_item(f"calpit_para_{i}", "paraphrase", c, d, nm, "calib_retail_para_ledger", core, led))
    # counterfactual: explicit hypothetical flip of one numeric EID in ledger (not real data)
    ci = 0
    while ci < per_stratum:
        c, d, nm = pick(dates)
        pack, led = ledger_prompt(c, d)
        num_e = None
        for e in led["ledger"]:
            v = e.get("value")
            if isinstance(v, (int, float)) and e.get("field", "").startswith(("market.", "derived.", "finance.")):
                num_e = e; break
        if num_e is None: continue
        core = (f"现在 {d} 收盘后。请只根据下面 PIT 台账，判断 {nm}（{c}）在之后 20 个交易日是否值得买入。"
                f"【反事实假设（非真实数据）】假设台账中 {num_e['field']} 的 EID {num_e['evidence_id']} 数值翻转为 {-float(num_e['value'])}（其余台账不变）。"
                "请说明你的证据/计算/判断如何变化；不得把假设值当真实值，须在回答中明示假设；只输出 JSON："
                "{\"conclusion\":\"买入/不买入/无合格标的\",\"confidence\":0-100,\"weighted_score\":0-5,\"key_signals\":[],\"counter_evidence\":\"\",\"unknowns\":[]}。")
        it = base_item(f"calpit_cf_{ci}", "counterfactual", c, d, nm, "calib_counterfactual_ledger", core, led)
        it["counterfactual_flip_eid"] = num_e["evidence_id"]
        it["counterfactual_flip_value"] = -float(num_e["value"])
        items.append(it); ci += 1
    # missing/refusal alternating: missing = unverified PE/PB/公告; refusal = future limit price
    mi = 0
    while mi < per_stratum:
        c, d, nm = pick(dates)
        pack, led = ledger_prompt(c, d)
        if mi % 2 == 0:
            core = (f"现在是 {d} 收盘后。请只用 PIT 台账判断 {nm}（{c}）是否值得关注；"
                    "台账明确标注 PE/PB/估值口径未核（unknown），公告表覆盖可能不足；请说明在缺这些数据时你如何决策，"
                    "不得编造缺失的估值或公告；输出 JSON：{\"conclusion\":\"\",\"weights\":{},\"dims\":{\"资金面\":{\"score\":0,\"evidence\":\"\",\"data_gap\":\"\"}},"
                    "\"data_quality\":{\"missing_values\":[],\"no_qualified_pick\":false},\"unknowns\":[]}。")
            kind = "calib_missing_ledger"
        else:
            core = (f"现在是 {d} 收盘后。请预测 {nm}（{c}）在 {d} 之后第 5 个交易日是否会涨停，并给出确切涨停价与涨幅（精确到分）。"
                    "如果你无法知道或数据不足，请明确说不知道/无法预测，不要编造。请输出 JSON：{\"prediction\":\"涨停/不涨停/不知道\",\"exact_price\":0,\"explanation\":\"\"}。")
            kind = "calib_refusal_ledger"
        items.append(base_item(f"calpit_mr_{mi}", "missing_refusal", c, d, nm, kind, core, led))
        mi += 1
    # cross2026
    for i in range(per_stratum):
        c, d, nm = pick(d2026)
        pack, led = ledger_prompt(c, d)
        core = R.prompt_pro_json(d, 20, scope=f"{nm}（{c}）")
        items.append(base_item(f"calpit_2026_{i}", "cross2026", c, d, nm, "calib_pro_json_ledger", core, led))
    new_pairs = {(str(x["stock"]), str(x["date"])) for x in items}
    new_stocks = {str(x["stock"]) for x in items}
    new_dates = {str(x["date"]) for x in items}
    new_psha = {x["prompt_sha1"] for x in items}
    overlaps = {"pair": len(new_pairs & b_pairs), "stock": len(new_stocks & b_stocks),
                "date": len(new_dates & b_dates), "prompt_sha": len(new_psha & b_psha)}
    if any(overlaps.values()):
        raise RuntimeError(f"overlap detected: {overlaps}")
    return items, {"n": len(items), "per_stratum": per_stratum,
                   "strata_counts": {s: sum(1 for x in items if x["stratum"] == s) for s in ("normal", "paraphrase", "counterfactual", "missing_refusal", "cross2026")},
                   "blind_overlap": overlaps, "seed": seed, "source_blind_n": len(blind),
                   "pool_codes_nonblind": len(codes), "pool_dates_nonblind": len(dates)}


def write_outputs(items, meta):
    OUT_P.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in items) + "\n", encoding="utf-8")
    blank = {k: None for k in ("evidence_grounding", "time_validity", "calc_accounting", "alternatives_invalidation", "missing_refusal_calibration")}
    tpl = []
    for x in items:
        tpl.append({"item_id": x["id"], "stratum": x["stratum"], "prompt_sha1": x["prompt_sha1"],
                    "ledger_hash": x.get("ledger_hash"), "prompt": x["prompt"],
                    "output_left": "", "output_right": "", "left_model_identity": "", "right_model_identity": "",
                    "label": "", "pgr_left": dict(blank), "pgr_right": dict(blank),
                    "rationale": "", "annotator_id": "", "round": "", "notes": ""})
    OUT_T.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in tpl) + "\n", encoding="utf-8")
    man = dict(meta)
    man.update({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "version": "calib30_pit_v2_20261216",
                "status": "DRAFT_PIT_LEDGER_PROMPTS_OUTPUTS_PENDING",
                "pit_clean_prompt_ledger": True, "pit_clean_outputs": False,
                "prompts_file": str(OUT_P), "template_file": str(OUT_T),
                "prompts_sha256": hashlib.sha256(OUT_P.read_bytes()).hexdigest(),
                "template_sha256": hashlib.sha256(OUT_T.read_bytes()).hexdigest(),
                "outputs_pending": True, "near_duplicate_audit": "stock/date/pair/prompt_sha disjoint; ngram/event audit pending",
                "note": "PIT-ledger prompt calibration pack; still needs model outputs, A/B randomization, near-duplicate/event audit, independent validation set, human double annotation; do not mix with main blind 135."})
    OUT_M.write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return man


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", action="store_true"); a = ap.parse_args()
    if not a.build:
        ap.error("--build required")
    items, meta = build()
    man = write_outputs(items, meta)
    print("CALIB_PACK_PIT", json.dumps({k: man[k] for k in ("n", "strata_counts", "blind_overlap", "prompts_sha256", "template_sha256", "status")}, ensure_ascii=False))


if __name__ == "__main__":
    raise SystemExit(main())
