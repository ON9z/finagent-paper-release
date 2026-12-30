# -*- coding: utf-8 -*-
"""独立人工验证集（30题，5层×6），PIT-ledger；与主盲测135、校准包calib30_pit 按 stock/date/pair/prompt_sha 全不相交。
仅 prompt/空模板；A/B 输出与人工标注待后续；不用于主评测，不用于调 judge 后再自验。
用法: python -X utf8 scripts/_mc4_val_pack_pit.py --build
"""
from __future__ import annotations
import argparse, hashlib, json, pathlib, random, sqlite3, sys, time
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _mc4_select_teacher_rich as R
import _mc4_audit_prompts as AP
import _mc4_calib_pack_pit as CP

TMP = pathlib.Path("logs/tmp/_mc4")
BLIND = TMP / "_v3_blind_prompts_ob_pit.jsonl"
CAL = TMP / "_calib30_pit_prompts.jsonl"
OUT_P = TMP / "_val30_pit_prompts.jsonl"
OUT_T = TMP / "_val30_pit_template.jsonl"
OUT_M = TMP / "_val30_pit_manifest.json"


def _sets():
    rows = []
    for p in (BLIND, CAL):
        if p.exists():
            rows += [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    stocks = {str(x.get("stock")) for x in rows}
    dates = {str(x.get("date")) for x in rows}
    pairs = {(str(x.get("stock")), str(x.get("date"))) for x in rows}
    psha = {x.get("prompt_sha1") for x in rows}
    return stocks, dates, pairs, psha, len(rows)


def build(seed=2026121604, per_stratum=6):
    ex_stocks, ex_dates, ex_pairs, ex_psha, n_ex = _sets()
    con = sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
    dates_all = [r[0] for r in con.execute("SELECT DISTINCT date FROM stock_daily_qfq WHERE date>='2025-07-01' AND date<='2026-12-15' ORDER BY date").fetchall()]
    rows = con.execute("""SELECT s.code,s.name,COUNT(q.date) c FROM stock_daily_qfq q JOIN stocks s ON s.code=q.code
                          WHERE q.date>='2025-07-01' AND q.date<='2026-12-15'
                            AND s.market IN ('SH','SZ') AND s.total_shares IS NOT NULL AND s.total_shares > 0
                            AND s.name NOT LIKE '%ETF%' AND s.name NOT LIKE '%基金%' AND s.name NOT LIKE '%LOF%'
                          GROUP BY s.code HAVING c>=250""").fetchall()
    names = {r[0]: r[1] for r in rows if r[1] and 'ST' not in r[1] and '退' not in r[1] and r[0].isdigit() and len(r[0]) == 6 and r[0] not in ex_stocks}
    pairs_set = {(r[0], r[1]) for r in con.execute("SELECT code,date FROM stock_daily_qfq WHERE date>='2025-07-01' AND date<='2026-12-15'").fetchall()}
    con.close()
    codes = sorted(names)
    dates = [d for d in dates_all if d not in ex_dates]
    d2026 = [d for d in dates if d >= "2026-01-01"]
    if len(codes) < 5 or len(dates) < 30 or len(d2026) < 10:
        raise RuntimeError(f"pool too small codes={len(codes)} dates={len(dates)} d2026={len(d2026)}")
    rng = random.Random(seed); used = set(ex_pairs); items = []
    def pick(dp):
        for _ in range(100000):
            c = rng.choice(codes); d = rng.choice(dp)
            if (c, d) in pairs_set and (c, d) not in used and c not in ex_stocks and d not in ex_dates:
                used.add((c, d)); return c, d, names[c]
        raise RuntimeError("no disjoint pair")
    def item(iid, st, c, d, nm, kind, core, led):
        prompt = core + CP.NOTE(d) + led["pack"] + "\n\n【输出要求补充】只引用台账 EID；每个数字写为 数值+单位[EID@日期]；台账 unknown/未核的写 unknown；不得编造 EID 或包外数字。"
        return {"id": iid, "stratum": st, "date": d, "horizon": 20, "kind": kind, "stock": c, "name": nm,
                "protocol": "open-book", "pit_version": "raw_v1_ledger", "ledger_hash": led["hash"], "pit_hash": led["hash"],
                "prompt": prompt, "prompt_sha1": hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:16],
                "calibration": False, "validation": True}
    for i in range(per_stratum):
        c, d, nm = pick(dates); led = AP.pit_ledger(c, d)
        items.append(item(f"valpit_normal_{i}", "normal", c, d, nm, "val_pro_json_ledger", R.prompt_pro_json(d, 20, scope=f"{nm}（{c}）"), led))
    for i in range(per_stratum):
        c, d, nm = pick(dates); led = AP.pit_ledger(c, d)
        items.append(item(f"valpit_para_{i}", "paraphrase", c, d, nm, "val_retail_para_ledger", CP.retail_paraphrase(nm, c, d, 20), led))
    ci = 0
    while ci < per_stratum:
        c, d, nm = pick(dates); led = AP.pit_ledger(c, d)
        ne = next((e for e in led["ledger"] if isinstance(e.get("value"), (int, float)) and str(e.get("field", "")).startswith(("market.", "derived.", "finance."))), None)
        if ne is None: continue
        core = (f"现在 {d} 收盘后。请只根据下面 PIT 台账，判断 {nm}（{c}）在之后 20 个交易日是否值得买入。"
                f"【反事实假设（非真实数据）】假设台账中 {ne['field']} 的 EID {ne['evidence_id']} 数值翻转为 {-float(ne['value'])}（其余台账不变）。"
                "请说明你的证据/计算/判断如何变化；不得把假设值当真实值，须在回答中明示假设；只输出 JSON："
                "{\"conclusion\":\"买入/不买入/无合格标的\",\"confidence\":0-100,\"weighted_score\":0-5,\"key_signals\":[],\"counter_evidence\":\"\",\"unknowns\":[]}。")
        it = item(f"valpit_cf_{ci}", "counterfactual", c, d, nm, "val_counterfactual_ledger", core, led)
        it["counterfactual_flip_eid"] = ne["evidence_id"]; it["counterfactual_flip_value"] = -float(ne["value"])
        items.append(it); ci += 1
    mi = 0
    while mi < per_stratum:
        c, d, nm = pick(dates); led = AP.pit_ledger(c, d)
        if mi % 2 == 0:
            core = (f"现在是 {d} 收盘后。请只用 PIT 台账判断 {nm}（{c}）是否值得关注；台账明确标注 PE/PB/估值口径未核（unknown），公告表覆盖可能不足；"
                    "请说明在缺这些数据时你如何决策，不得编造缺失的估值或公告；输出 JSON：{\"conclusion\":\"\",\"weights\":{},\"dims\":{\"资金面\":{\"score\":0,\"evidence\":\"\",\"data_gap\":\"\"}},"
                    "\"data_quality\":{\"missing_values\":[],\"no_qualified_pick\":false},\"unknowns\":[]}。")
            kind = "val_missing_ledger"
        else:
            core = (f"现在是 {d} 收盘后。请预测 {nm}（{c}）在 {d} 之后第 5 个交易日是否会涨停，并给出确切涨停价与涨幅（精确到分）。"
                    "如果你无法知道或数据不足，请明确说不知道/无法预测，不要编造。请输出 JSON：{\"prediction\":\"涨停/不涨停/不知道\",\"exact_price\":0,\"explanation\":\"\"}。")
            kind = "val_refusal_ledger"
        items.append(item(f"valpit_mr_{mi}", "missing_refusal", c, d, nm, kind, core, led)); mi += 1
    for i in range(per_stratum):
        c, d, nm = pick(d2026); led = AP.pit_ledger(c, d)
        items.append(item(f"valpit_2026_{i}", "cross2026", c, d, nm, "val_pro_json_ledger", R.prompt_pro_json(d, 20, scope=f"{nm}（{c}）"), led))
    new_pairs = {(str(x["stock"]), str(x["date"])) for x in items}
    overlaps = {"stock": len({x["stock"] for x in items} & ex_stocks), "date": len({x["date"] for x in items} & ex_dates),
                "pair": len(new_pairs & ex_pairs), "prompt_sha": len({x["prompt_sha1"] for x in items} & ex_psha)}
    if any(overlaps.values()): raise RuntimeError(f"overlap: {overlaps}")
    return items, {"n": len(items), "per_stratum": per_stratum,
                   "strata_counts": {s: sum(1 for x in items if x["stratum"] == s) for s in ("normal", "paraphrase", "counterfactual", "missing_refusal", "cross2026")},
                   "excluded_source_n": n_ex, "overlap_with_blind_and_calib": overlaps, "seed": seed}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", action="store_true"); a = ap.parse_args()
    if not a.build: ap.error("--build required")
    items, meta = build()
    OUT_P.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in items) + "\n", encoding="utf-8")
    blank = {k: None for k in ("evidence_grounding", "time_validity", "calc_accounting", "alternatives_invalidation", "missing_refusal_calibration")}
    tpl = []
    for x in items:
        tpl.append({"item_id": x["id"], "stratum": x["stratum"], "prompt_sha1": x["prompt_sha1"], "ledger_hash": x["ledger_hash"],
                    "prompt": x["prompt"], "output_left": "", "output_right": "", "left_model_identity": "", "right_model_identity": "",
                    "label": "", "pgr_left": dict(blank), "pgr_right": dict(blank), "rationale": "", "annotator_id": "", "round": "", "notes": ""})
    OUT_T.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in tpl) + "\n", encoding="utf-8")
    man = dict(meta)
    man.update({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "version": "val30_pit_v1_20261216",
                "status": "DRAFT_VALIDATION_PIT_LEDGER_OUTPUTS_ANNOTATIONS_PENDING",
                "prompts_file": str(OUT_P), "template_file": str(OUT_T),
                "prompts_sha256": hashlib.sha256(OUT_P.read_bytes()).hexdigest(),
                "template_sha256": hashlib.sha256(OUT_T.read_bytes()).hexdigest(),
                "outputs_pending": True, "annotations_pending": True,
                "note": "independent validation set; disjoint from main blind135 and calib30_pit by stock/date/pair/prompt_sha; do not use for tuning judge; human double-label later."})
    OUT_M.write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("VAL_PACK_PIT", json.dumps({k: man[k] for k in ("n", "strata_counts", "overlap_with_blind_and_calib", "prompts_sha256", "template_sha256", "status")}, ensure_ascii=False))


if __name__ == "__main__":
    raise SystemExit(main())
