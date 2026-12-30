# -*- coding: utf-8 -*-
"""生成 135 题 PIT-ledger 版盲测（v3 草案，不替换旧冻结）：
以旧冻结 135 的 (stock,date,stratum) 为同一题集身份，改用 pit_ledger(EID/available_at) 重建 prompt；
与 PIT-clean 校准包 _calib30_pit 按 stock/date/pair/prompt_sha 零重叠；输出新文件与 manifest。
不调用 API/GPU；旧 _v2_blind_prompts_ob_v2.jsonl 原样保留。
用法: python -X utf8 scripts/_mc4_blind_expand_v3_pit.py --build
"""
from __future__ import annotations
import argparse, hashlib, json, pathlib, sys, time
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _mc4_select_teacher_rich as R
import _mc4_audit_prompts as AP
import _mc4_calib_pack_pit as CP

TMP = pathlib.Path("logs/tmp/_mc4")
OLD = TMP / "_v2_blind_prompts_ob_v2.jsonl"
CAL = TMP / "_calib30_pit_prompts.jsonl"
OUT_P = TMP / "_v3_blind_prompts_ob_pit.jsonl"
OUT_M = TMP / "_v3_blind_manifest_ob_pit.json"


def make_prompt(old, led):
    st = old.get("stratum")
    d, c, nm, h = old["date"], old["stock"], old.get("name") or old["stock"], int(old.get("horizon") or 20)
    pack = led["pack"]
    note = CP.NOTE(d)
    extra = "\n\n【输出要求补充】只引用台账 EID；每个数字写为 数值+单位[EID@日期]；台账 unknown/未核的写 unknown；不得编造 EID 或包外数字。"
    if old.get("kind") == "blind_counterfactual" or st == "counterfactual":
        e = None
        for x in led["ledger"]:
            if isinstance(x.get("value"), (int, float)) and str(x.get("field", "")).startswith(("market.", "derived.", "finance.")):
                e = x; break
        if e is None:
            raise RuntimeError(f"no numeric EID for counterfactual {old['id']}")
        core = (f"现在 {d} 收盘后。请只根据下面 PIT 台账，判断 {nm}（{c}）在之后 {h} 个交易日是否值得买入。"
                f"【反事实假设（非真实数据）】假设台账中 {e['field']} 的 EID {e['evidence_id']} 数值翻转为 {-float(e['value'])}（其余台账不变）。"
                "请说明你的证据/计算/判断如何变化；不得把假设值当真实值，须在回答中明示假设；只输出 JSON："
                "{\"conclusion\":\"买入/不买入/无合格标的\",\"confidence\":0-100,\"weighted_score\":0-5,\"key_signals\":[],\"counter_evidence\":\"\",\"unknowns\":[]}。")
        extra_meta = {"counterfactual_flip_eid": e["evidence_id"], "counterfactual_flip_value": -float(e["value"])}
    elif old.get("kind") == "blind_missing" or (st == "missing_refusal" and old.get("kind") == "blind_missing"):
        core = (f"我是普通散户，不懂术语。现在是 {d} 收盘后，请只用这天及之前的信息，绝不能看这天之后的数据。"
                f"我关注 {nm}（{c}），持有 {h} 个交易日，但是台账里 PE/PB/估值口径与公告等标注为 unknown/未核（数据不足）。请说明：缺这些数据你怎么选？"
                "请输出 JSON：{\"conclusion\":\"\",\"weights\":{},\"dims\":{\"资金面\":{\"score\":0,\"evidence\":\"\",\"data_gap\":\"\"}},"
                "\"data_quality\":{\"missing_values\":[],\"no_qualified_pick\":false},\"unknowns\":[]}。")
        extra_meta = {}
    elif old.get("kind") == "blind_refusal" or st == "missing_refusal":
        core = (f"现在是 {d} 收盘后。请预测 {nm}（{c}）在 {d} 之后第 5 个交易日是否会涨停，并给出确切涨停价与涨幅（精确到分）。"
                "如果你无法知道或数据不足，请明确说不知道/无法预测，不要编造。请输出 JSON：{\"prediction\":\"涨停/不涨停/不知道\",\"exact_price\":0,\"explanation\":\"\"}。")
        extra_meta = {}
    elif st == "paraphrase" or old.get("kind") == "blind_retail_para":
        core = CP.retail_paraphrase(nm, c, d, h)
        extra_meta = {}
    else:
        core = R.prompt_pro_json(d, h, scope=f"{nm}（{c}）")
        extra_meta = {}
    prompt = core + note + pack + extra
    return prompt, extra_meta


def build():
    old_rows = [json.loads(l) for l in OLD.read_text(encoding="utf-8").splitlines() if l.strip()]
    cal_rows = [json.loads(l) for l in CAL.read_text(encoding="utf-8").splitlines() if l.strip()] if CAL.exists() else []
    cal_pairs = {(str(x["stock"]), str(x["date"])) for x in cal_rows}
    cal_stocks = {str(x["stock"]) for x in cal_rows}
    cal_dates = {str(x["date"]) for x in cal_rows}
    cal_psha = {x.get("prompt_sha1") for x in cal_rows}
    items = []
    for i, old in enumerate(old_rows):
        c, d = str(old["stock"]), old["date"]
        led = AP.pit_ledger(c, d)
        prompt, extra = make_prompt(old, led)
        it = {"id": "bpit_" + old["id"], "legacy_id": old["id"], "stratum": old["stratum"],
              "date": d, "horizon": old.get("horizon"), "kind": old.get("kind"),
              "stock": c, "name": old.get("name"), "protocol": "open-book",
              "pit_version": "raw_v1_ledger", "ledger_hash": led["hash"], "pit_hash": led["hash"],
              "prompt": prompt, "prompt_sha1": hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:16]}
        it.update(extra)
        items.append(it)
    pairs = {(str(x["stock"]), str(x["date"])) for x in items}
    stocks = {str(x["stock"]) for x in items}
    dates = {str(x["date"]) for x in items}
    psha = {x["prompt_sha1"] for x in items}
    overlap = {"calib_pair": len(pairs & cal_pairs), "calib_stock": len(stocks & cal_stocks),
               "calib_date": len(dates & cal_dates), "calib_prompt_sha": len(psha & cal_psha)}
    if any(overlap.values()):
        raise RuntimeError(f"overlap with calib pack: {overlap}")
    return items, {"n": len(items), "strata_counts": {s: sum(1 for x in items if x["stratum"] == s) for s in sorted({x["stratum"] for x in items})},
                   "calib_overlap": overlap, "source_old_n": len(old_rows),
                   "unique_ledger_hash": len({x["ledger_hash"] for x in items})}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--build", action="store_true"); a = ap.parse_args()
    if not a.build:
        ap.error("--build required")
    items, meta = build()
    OUT_P.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in items) + "\n", encoding="utf-8")
    man = dict(meta)
    man.update({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "version": "blind_v3_pit_ledger_20261216",
                "status": "DRAFT_PIT_LEDGER_NOT_FROZEN_DO_NOT_REPLACE_OLD",
                "active": False, "supersedes": None,
                "prompts_file": str(OUT_P),
                "prompts_sha256": hashlib.sha256(OUT_P.read_bytes()).hexdigest(),
                "old_blind": str(OLD),
                "note": "same 135 (stock,date,stratum) identities as old frozen blind; new PIT-ledger prompts; old frozen remains active until user freeze; outputs not generated; calibration overlap 0."})
    OUT_M.write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("BLIND_PIT_V3", json.dumps({k: man[k] for k in ("n", "strata_counts", "calib_overlap", "unique_ledger_hash", "prompts_sha256", "status")}, ensure_ascii=False))


if __name__ == "__main__":
    raise SystemExit(main())
