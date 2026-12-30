# -*- coding: utf-8 -*-
"""split manifest v2（2026-12-16，框架 v1.5 / 顾问 P0-3 修复）
覆盖全部来源（i问财 raw、DeepSeek raw、WorkBuddy W2/W2b、盲测/探针清单）：
- 显式日期带：train: date <= 2024-06-30；dev: 2024-07-01 <= date <= 2025-06-30；blind: date >= 2025-07-01（含 2026）
- 未知/缺失日期 -> quarantine（⛔ 绝不默认 train）
- i问财 fast（teacher=iw, mode=fast）-> quarantine（未来 data_date 系统性泄漏，禁训禁评）
- WorkBuddy 全部 -> quarantine（context_dirty=1，用户裁定单窗口；只 D2/D3）
- 显式 blind id（blind_* / probe_* / ds_blind_*）-> blind（即使日期落在 dev 带；记录 split_rule=explicit_blind_id）
- 分组 group = date|stock；断言同组不跨 split、prompt_sha1 不跨 split；输出独立组/独立 memo 计数
用法：
  python -X utf8 scripts/_mc4_split_manifest_v2.py            # 写 _v2_split_manifest_v2.json
  python -X utf8 scripts/_mc4_split_manifest_v2.py --selftest # 已知好/坏样本自证
"""
from __future__ import annotations
import argparse, hashlib, json, pathlib, re, sys, time
from datetime import date as _date
from collections import Counter, defaultdict
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TMP = pathlib.Path("logs/tmp/_mc4")
OUT = TMP / "_v2_split_manifest_v2.json"
TRAIN_END = "2024-06-30"
DEV_START = "2024-07-01"
DEV_END = "2025-06-30"
BLIND_START = "2025-07-01"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def norm_prompt(p):
    return re.sub(r"\s+", " ", str(p or "")).strip()


def sha16(s):
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]


def stock_of_prompt(p):
    m = re.search(r"[（(]\s*(\d{6})\s*[）)]", str(p or ""))
    return m.group(1) if m else "MARKET"


def date_band(date):
    if not date or not DATE_RE.match(str(date)):
        return "quarantine", "unknown_or_missing_date"
    if date <= TRAIN_END:
        return "train", "date_le_2024-06-30"
    if DEV_START <= date <= DEV_END:
        return "dev", "date_2024-07-01_to_2025-06-30"
    if date >= BLIND_START:
        return "blind", "date_ge_2025-07-01"
    return "quarantine", "date_unmapped"


def classify(rec):
    """rec: dict with id, date, prompt/stock, teacher, mode, kind, source, context_dirty(optional)"""
    iid = str(rec.get("id") or "")
    date = rec.get("date")
    stock = rec.get("stock") or stock_of_prompt(rec.get("prompt"))
    # 1) explicit blind
    if re.match(r"^(blind_|probe_|ds_blind_|bx_)", iid) or rec.get("role") == "blind_eval":
        return "blind", "explicit_blind_id", stock
    # 2) WorkBuddy / context dirty
    if rec.get("context_dirty") or rec.get("source") == "workbuddy" or iid.startswith(("w2_", "w2r_")):
        return "quarantine", "context_dirty_workbuddy_single_session", stock
    # 3) i问财 fast
    if rec.get("teacher") == "iw" and rec.get("mode") == "fast":
        return "quarantine", "iw_fast_future_leak_banned", stock
    # 4) date band
    sp, reason = date_band(date)
    return sp, reason, stock


def build_manifest(records):
    recs = {}
    for iid, r in records.items():
        sp, reason, stock = classify(r)
        p = norm_prompt(r.get("prompt"))
        ps = sha16(p)
        date = r.get("date") if r.get("date") and DATE_RE.match(str(r.get("date"))) else None
        group = f"{date}|{stock}" if date else f"UNKNOWN|{iid}"
        recs[iid] = {
            "id": iid, "source": r.get("source"), "teacher": r.get("teacher"), "mode": r.get("mode"),
            "kind": r.get("kind"), "date": date, "stock": stock, "group": group,
            "prompt_sha1": ps, "split": sp, "split_reason": reason,
            "context_dirty": 1 if (sp == "quarantine" and reason.startswith("context_dirty")) else int(r.get("context_dirty") or 0),
            "context_reason": reason if reason.startswith("context_dirty") else None,
            "session_id": r.get("session_id"), "turn_idx": r.get("turn_idx"),
            "role": r.get("role"), "horizon": r.get("horizon"),
        }
    # 断言：组不跨 split（仅比较非 quarantine 与 quarantine 分别？：同组有两个不同 split 才是泄漏；quarantine 不算 split 进入训练/评测，但若同组同时有 train 与 quarantine 也报警？按 advisor：同组不得跨 train/dev/blind；quarantine 单独检查）
    gs = defaultdict(set)
    for x in recs.values():
        if x["split"] != "quarantine":
            gs[x["group"]].add(x["split"])
    bad_groups = [g for g, s in gs.items() if len(s) > 1]
    shs = defaultdict(set)
    for x in recs.values():
        if x["split"] != "quarantine":
            shs[x["prompt_sha1"]].add(x["split"])
    bad_sha = [k for k, v in shs.items() if len(v) > 1]
    # quarantine group overlap report (not failure, but list)
    q_overlap = [g for g, s in gs.items() if any(x["group"] == g and x["split"] == "quarantine" for x in recs.values())]
    # cross-split 5-gram jaccard diagnostic (optional compute on norm prompts for non quarantine)
    shingles = {}
    def sh(t):
        return frozenset(t[i:i+5] for i in range(max(0, len(t)-4)))
    ids = [i for i, x in recs.items() if x["split"] != "quarantine"]
    for i in ids:
        shingles[i] = sh(norm_prompt(records[i].get("prompt")))
    max_cross = 0.0
    for a_i in range(len(ids)):
        for b_i in range(a_i + 1, len(ids)):
            a, b = ids[a_i], ids[b_i]
            if recs[a]["split"] != recs[b]["split"]:
                sa, sb = shingles[a], shingles[b]
                if sa and sb:
                    j = len(sa & sb) / len(sa | sb)
                    if j > max_cross:
                        max_cross = j
    split_counts = Counter(x["split"] for x in recs.values())
    # independent groups per split (by group), independent records/memo
    indep = {}
    for sp in ("train", "dev", "blind", "quarantine"):
        sub = [x for x in recs.values() if x["split"] == sp]
        indep[sp] = {"n_records": len(sub), "n_groups": len({x["group"] for x in sub}),
                     "n_memo_or_question": len({x["id"].split("__")[0] for x in sub})}
    # purge / embargo 审计（v1.5，顾问复核）：按日期带与 horizon 计算边界间隔；显式 blind 单独说明
    def _dates_for(sp):
        return sorted(x["date"] for x in recs.values() if x["split"] == sp and x["date"] and str(x["split_reason"]).startswith("date_"))
    def _gap(a, b):
        return (_date.fromisoformat(b) - _date.fromisoformat(a)).days if a and b else None
    tr_d = _dates_for("train"); dv_d = _dates_for("dev"); bl_d = _dates_for("blind")
    horizons = {}
    for sp in ("train", "dev", "blind"):
        hs = [int(x.get("horizon") or 0) for x in recs.values() if x["split"] == sp]
        horizons[sp] = max(hs) if hs else 0
    gaps = {"train_dev": _gap(tr_d[-1] if tr_d else None, dv_d[0] if dv_d else None),
            "dev_blind": _gap(dv_d[-1] if dv_d else None, bl_d[0] if bl_d else None),
            "train_blind": _gap(tr_d[-1] if tr_d else None, bl_d[0] if bl_d else None)}
    purge_warnings = []
    if gaps.get("train_dev") is not None and gaps["train_dev"] < horizons["train"]:
        purge_warnings.append(f"train_dev_gap_{gaps['train_dev']}_lt_horizon_{horizons['train']}")
    if gaps.get("dev_blind") is not None and gaps["dev_blind"] < horizons["dev"]:
        purge_warnings.append(f"dev_blind_gap_{gaps['dev_blind']}_lt_horizon_{horizons['dev']}")
    # explicit blind 日期可能早于 dev（独立股票/日期组）；只报信息，不算组交叉
    explicit_blind_dates = sorted({x["date"] for x in recs.values() if x["split"] == "blind" and x["split_reason"] == "explicit_blind_id" and x["date"]})
    group_overlap = {"train_dev": bool({x["group"] for x in recs.values() if x["split"] == "train"} & {x["group"] for x in recs.values() if x["split"] == "dev"}),
                     "train_blind": bool({x["group"] for x in recs.values() if x["split"] == "train"} & {x["group"] for x in recs.values() if x["split"] == "blind"}),
                     "dev_blind": bool({x["group"] for x in recs.values() if x["split"] == "dev"} & {x["group"] for x in recs.values() if x["split"] == "blind"})}
    purge_embargo = {"date_band_ranges": {"train": [tr_d[0], tr_d[-1]] if tr_d else None,
                                          "dev": [dv_d[0], dv_d[-1]] if dv_d else None,
                                          "blind": [bl_d[0], bl_d[-1]] if bl_d else None},
                     "max_horizon_by_split": horizons, "gaps_calendar_days": gaps,
                     "warnings": purge_warnings, "group_overlap_any": any(group_overlap.values()),
                     "explicit_blind_dates": explicit_blind_dates,
                     "explicit_blind_dates_before_dev": bool(explicit_blind_dates and dv_d and explicit_blind_dates[0] < dv_d[0]),
                     "ok": (not any(group_overlap.values()))}
    summ = {
        "n": len(recs), "split_counts": dict(split_counts), "split_rule": {
            "train": f"date<={TRAIN_END}", "dev": f"{DEV_START}~{DEV_END}", "blind": f"date>={BLIND_START}",
            "quarantine": "unknown_date | iw_fast | context_dirty_workbuddy | explicit", "explicit_blind_ids": "blind_*, probe_*, ds_blind_*"},
        "split_reason_counts": dict(Counter(x["split_reason"] for x in recs.values())),
        "independent_counts": indep,
        "bad_groups": bad_groups, "bad_prompt_sha": bad_sha,
        "quarantine_groups_overlapping_clean": sorted(set(q_overlap))[:20],
        "max_cross_split_jaccard": round(max_cross, 3),
        "purge_embargo": purge_embargo,
        "assert_ok": (not bad_groups and not bad_sha and purge_embargo["ok"]),
    }
    return recs, summ


def selftest():
    recs, s = build_manifest({
        "good_train": {"date": "2023-03-15", "stock": "600519", "prompt": "日期：2023-03-15。贵州茅台（600519）", "teacher": "ds", "mode": "api", "kind": "memo"},
        "unknown_date": {"date": "", "prompt": "无日期题面", "teacher": "ds", "mode": "api", "kind": "memo"},
        "iw_fast": {"date": "2023-03-15", "stock": "600519", "prompt": "日期：2023-03-15。贵州茅台（600519）", "teacher": "iw", "mode": "fast", "kind": "memo"},
        "wb_dirty": {"date": "2024-04-26", "code": "600519", "stock": "600519", "id": "w2_600519_20240426", "source": "workbuddy", "context_dirty": 1},
        "blind_explicit": {"id": "ds_blind_pro_json_0", "date": "2024-07-15", "stock": "601899", "prompt": "盲题", "teacher": "ds", "mode": "api", "kind": "memo"},
        "dev_item": {"id": "x_dev", "date": "2025-03-17", "stock": "600519", "prompt": "日期：2025-03-17。贵州茅台（600519）", "teacher": "ds", "mode": "api", "kind": "memo"},
        "blind_date": {"id": "x_blind", "date": "2026-08-14", "stock": "600519", "prompt": "日期：2026-08-14。贵州茅台（600519）", "teacher": "ds", "mode": "api", "kind": "memo"},
    })
    # bad sample: force same group across two splits → assert_ok must be False
    bad_recs, bad_s = build_manifest({
        "a": {"date": "2023-03-15", "stock": "600519", "prompt": "P1", "teacher": "ds", "mode": "api", "kind": "memo"},
        "b": {"date": "2025-03-17", "stock": "600519", "prompt": "P1", "teacher": "ds", "mode": "api", "kind": "memo"},
    })
    # a,b different dates -> groups differ; need same prompt_sha across split to trigger bad_sha
    bad_recs2, bad_s2 = build_manifest({
        "a": {"date": "2023-03-15", "stock": "600519", "prompt": "同一题面", "teacher": "ds", "mode": "api", "kind": "memo"},
        "b": {"date": "2025-03-17", "stock": "600519", "prompt": "同一题面", "teacher": "ds", "mode": "api", "kind": "memo"},
    })
    checks = {
        "good_train_train": recs["good_train"]["split"] == "train",
        "unknown_quarantine": recs["unknown_date"]["split"] == "quarantine" and recs["unknown_date"]["split_reason"] == "unknown_or_missing_date",
        "iw_fast_quarantine": recs["iw_fast"]["split"] == "quarantine" and recs["iw_fast"]["split_reason"] == "iw_fast_future_leak_banned",
        "wb_quarantine_dirty": recs["wb_dirty"]["split"] == "quarantine" and recs["wb_dirty"]["context_dirty"] == 1,
        "explicit_blind": recs["blind_explicit"]["split"] == "blind",
        "dev_item_dev": recs["dev_item"]["split"] == "dev",
        "blind_date_blind": recs["blind_date"]["split"] == "blind",
        "good_assert": s["assert_ok"] is True,
        "bad_prompt_sha_red": bad_s2["assert_ok"] is False and bool(bad_s2["bad_prompt_sha"]),
    }
    ok = all(checks.values())
    print("SPLIT_V2_SELFTEST", "PASS" if ok else "FAIL", json.dumps({"checks": checks, "summary": s}, ensure_ascii=False))
    return 0 if ok else 1


def load_all():
    records = {}
    # i问财 raw
    p = TMP / "_rich_teacher_out_v2.jsonl"
    if p.exists():
        for l in p.read_text(encoding="utf-8").splitlines():
            if not l.strip(): continue
            r = json.loads(l)
            if not r.get("id"): continue
            if r.get("err") is not None or not r.get("ans"): continue
            r2 = dict(r); r2["source"] = "iw_raw"
            # keep latest seen id
            records[r["id"]] = r2
        # also include ids from raw even if err? skip failed for split; add records with missing ans? keep simple
    # DeepSeek raw
    p = TMP / "_rich_teacher_ds_v2.jsonl"
    if p.exists():
        for l in p.read_text(encoding="utf-8").splitlines():
            if not l.strip(): continue
            r = json.loads(l)
            if not r.get("id"): continue
            if r.get("err") is not None or not r.get("ans"): continue
            r2 = dict(r); r2["source"] = "ds_raw"; r2.setdefault("teacher", "ds")
            records[r["id"]] = r2
    # WorkBuddy results (unique last ok; include all ids even if error? include records with status ok / error)
    for fn, src in (("_wb_w2_items.jsonl", "workbuddy_w2"), ("_wb_recent_items.jsonl", "workbuddy_recent")):
        p = TMP / fn
        if not p.exists(): continue
        seen = {}
        for l in p.read_text(encoding="utf-8").splitlines():
            if not l.strip(): continue
            r = json.loads(l); seen[r.get("id")] = r
        for iid, r in seen.items():
            records[iid] = {"id": iid, "date": r.get("date"), "stock": r.get("code"), "code": r.get("code"),
                            "source": src, "context_dirty": 1, "teacher": "workbuddy", "mode": "ui",
                            "kind": "memo", "session_id": "2132847140041711616"}
    # blind prompt/probe entries (explicit blind_eval, not training records)
    for fn, role in (("_v2_blind_prompts.jsonl", "blind_eval"), ("_v2_blind_prompts_ob.jsonl", "blind_eval"), ("_v2_blind_probes.jsonl", "blind_eval"), ("_v2_blind_prompts_ob_v2.jsonl", "blind_eval")):
        p = TMP / fn
        if not p.exists(): continue
        for l in p.read_text(encoding="utf-8").splitlines():
            if not l.strip(): continue
            r = json.loads(l); iid = r.get("id")
            if not iid or iid in records: continue
            records[iid] = {"id": iid, "date": r.get("date"), "stock": r.get("stock") or stock_of_prompt(r.get("prompt")),
                            "prompt": r.get("prompt"), "source": fn, "role": role, "kind": "blind"}
    return records


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    records = load_all()
    recs, summ = build_manifest(records)
    man = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "version": "split_v2_20261216",
           "rules": {"train": f"date<={TRAIN_END}", "dev": f"{DEV_START}~{DEV_END}", "blind": f"date>={BLIND_START}",
                     "unknown_date": "quarantine", "iw_fast": "quarantine", "workbuddy": "quarantine(context_dirty=1; user single-window)"},
           "summary": summ, "records": recs}
    pathlib.Path(a.out).write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    print("SPLIT_V2_MANIFEST", json.dumps(summ, ensure_ascii=False))
    return 0 if summ["assert_ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
