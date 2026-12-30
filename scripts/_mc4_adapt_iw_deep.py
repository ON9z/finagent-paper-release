# -*- coding: utf-8 -*-
"""数据适配：把审计后的 i问财 deep 40 条多 horizon 摘要切成 S1–S11 step_records（候选，不先当最终训练合格）；
同时把 WorkBuddy smoke 的 final JSON / visible_trace / 冲突 quarantine 分存。
只读 clean/raw/pools；输出 v4_*；不改旧文件。
用法: python -X utf8 scripts/_mc4_adapt_iw_deep.py --selftest
      python -X utf8 scripts/_mc4_adapt_iw_deep.py --run
"""
from __future__ import annotations
import argparse, hashlib, json, pathlib, re, sys, time
from collections import Counter
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _mc4_step_records as SR
import _mc4_wb_desktop_audit as WA
TMP = HERE.parent / "logs/tmp/_mc4"
SNAP = r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
CLEAN = TMP / "_v3_horizon_iw_deep_clean.jsonl"
RAW = TMP / "_v3_horizon_iw_deep.jsonl"
POOLS = [TMP / "_v3_horizon_pool_pit.jsonl", TMP / "_v3_horizon_pool_pit_v2.jsonl"]
WB_RAW = TMP / "_wb_desktop_raw.jsonl"


def load_jsonl(p):
    if not pathlib.Path(p).exists(): return []
    return [json.loads(l) for l in pathlib.Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def group_split(stock: str, dev_mod: int = 5) -> str:
    h = int(hashlib.sha1(str(stock).encode()).hexdigest()[:8], 16)
    return "dev" if h % dev_mod == 0 else "train"


def normalize_text(txt: str) -> str:
    t = (txt or "").strip()
    t = re.sub(r"^ANSWER:\s*", "", t, flags=re.I)
    return t.strip()


def selftest():
    txt = "S1 目标\n内容A\nS2 大盘\n内容B\n" + "\n".join(f"S{i} 步{i}\n内容{i}" for i in range(3,12))
    n = normalize_text("ANSWER: " + txt)
    segs = SR.split_steps_v2(n)
    ok = set(segs.keys()) == set(range(1,12)) and segs[1].startswith("目标")
    print("ADAPT_IW_SELFTEST", "PASS" if ok else "FAIL", {"n_segs": len(segs)})
    return 0 if ok else 1


def run():
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(SNAP)
    def ntok(s): return len(tok(s or "", add_special_tokens=False).input_ids)
    pm = {}
    for p in POOLS:
        for r in load_jsonl(p): pm[r["id"]] = r
    rows = load_jsonl(CLEAN)
    raw_by_id = {r["id"]: r for r in load_jsonl(RAW)}
    out_steps = []; funnel = Counter(); bucket = Counter(); q_seen = set(); dup_hash = {}
    for r in rows:
        if r.get("audit_status") != "PASS": funnel["not_clean_pass"] += 1; continue
        iid = r["id"]; ans = normalize_text(r.get("clean_text") or raw_by_id.get(iid, {}).get("ans"))
        if not ans: funnel["empty"] += 1; continue
        h = hashlib.sha256(ans.encode()).hexdigest()
        if h in dup_hash:
            funnel["duplicate_question"] += 1; continue
        dup_hash[h] = iid
        pr = pm.get(iid, {})
        base_prompt = pr.get("prompt") or ""
        if not base_prompt:
            funnel["missing_prompt"] += 1; continue
        segs = SR.split_steps_v2(ans)
        missing = [i for i in range(1,12) if i not in segs]
        if missing:
            funnel["missing_section"] += 1; continue
        split = group_split(r.get("stock"))
        q_seen.add(iid); n_steps_for_q = 0
        for k in range(1,13):
            pass
        # S5 atom handling can split into multiple atoms; other steps may split exact chunks
        for k in range(1,12):
            seg = segs[k]
            if not seg.strip():
                bucket[f"S{k}_empty"] += 1; continue
            if k == 5:
                atoms, s5struct, meta = SR.parse_s5_atoms(seg, ntok, max_tokens=512)
            else:
                atoms = [(ch, "step_whole" if ntok(seg) <= 512 else "step_chunk") for ch in SR.split_exact_chunks(seg, ntok, 512)]
                s5struct = None; meta = {}
            prefix_full = "\n\n".join(f"S{j} {segs[j].strip()}" for j in range(1, k)) if k > 1 else ""
            suffix = f"\n\n【任务】请只输出第 S{k} 步的原文内容（不要输出其他步骤）。"
            for part, (target, atom_type) in enumerate(atoms):
                # slide prefix from the end until token budget fits
                prefix = prefix_full
                static_head = base_prompt + ("\n\n【前置原文（滑窗，不摘要）】\n" if prefix else "") + suffix
                while True:
                    prompt = base_prompt + ("\n\n【前置原文（滑窗，不摘要）】\n" + prefix if prefix else "") + suffix
                    pt = ntok(prompt); tt = ntok(target)
                    if pt + tt <= 3072 - 96: break
                    if not prefix:
                        break
                    # drop earliest line/chunk of prefix
                    parts = prefix.split("\n\n")
                    if len(parts) > 1:
                        prefix = "\n\n".join(parts[1:])
                    else:
                        prefix = ""
                pt = ntok(prompt); tt = ntok(target)
                if pt + tt > 3072 - 96:
                    bucket["oversize_drop"] += 1; continue
                if SR.assert_static_suffix(suffix, [f"S{j}" for j in range(k+1,12)]):
                    bucket["suffix_bad"] += 1; continue
                rec = {
                    "id": f"{iid}__stepS{k}" + (f"__p{part}" if len(atoms) > 1 else ""),
                    "question_id": iid, "record": iid, "step_num": k, "part_index": part,
                    "atom_type": atom_type, "s5_structure": s5struct,
                    "prompt": prompt, "target": target,
                    "prefix_steps": [j for j in range(1, k)], "prefix_chars": len(prefix),
                    "prompt_tokens": pt, "target_tokens": tt, "total_tokens": pt + tt,
                    "question_split": split, "split_group": str(r.get("stock")),
                    "source": "iw_deep_multi_horizon", "prompt_version": "iw_v56b_eid_v1",
                    "schema_version": "s1_s11_prose_eid", "pit_version": r.get("pit_version") or "raw_v1_ledger",
                    "ledger_hash": r.get("ledger_hash"), "horizon": r.get("horizon"), "stock": r.get("stock"), "date": r.get("date"),
                    "audit_status": "PASS_RULE_ONLY", "numeric_human_audit": "pending",
                    "quality_note": "rule audit pass; numeric/calibre/human spot-check pending",
                }
                out_steps.append(rec); n_steps_for_q += 1; funnel["step_records"] += 1
        funnel["questions"] += 1
    # write candidate files by split
    for sp in ("train", "dev"):
        recs = [x for x in out_steps if x["question_split"] == sp]
        (TMP / f"v4_iw_deep_steps_{sp}.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in recs) + "\n", encoding="utf-8")
    (TMP / "v4_iw_deep_step_records.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out_steps) + "\n", encoding="utf-8")
    # question-level clean manifest summary
    qrows = []
    for r in rows:
        if r.get("audit_status") == "PASS":
            qrows.append({"question_id": r["id"], "horizon": r.get("horizon"), "stock": r.get("stock"),
                          "date": r.get("date"), "question_split": group_split(r.get("stock")),
                          "ledger_hash": r.get("ledger_hash"), "chars": r.get("chars"),
                          "raw_ref": r.get("raw_ref")})
    (TMP / "v4_iw_deep_questions.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in qrows) + "\n", encoding="utf-8")
    # WorkBuddy case isolation: use dirty-clean + conflict resolution sidecar status
    wb_clean = []
    wb_clean_map = {x.get("id"): x for x in load_jsonl(TMP / "_wb_desktop_clean_audit.jsonl")}
    for r in load_jsonl(WB_RAW):
        j, repaired = WA.extract_json_meta(r.get("output") or "")
        ca = wb_clean_map.get(r.get("id"), {})
        status = ca.get("audit_status") or ("QUARANTINE_D1_UNRESOLVED_CONFLICT" if (j or {}).get("conflicts") else "PASS_CANDIDATE")
        wb_clean.append({
            "id": r.get("id"), "source": "workbuddy_desktop", "context_dirty": bool(r.get("context_dirty")),
            "json": j, "json_repaired": bool(repaired), "visible_trace_file": r.get("visible_trace_file"),
            "audit_status": status,
            "issues": ca.get("issues", []), "flags": ca.get("flags", []),
            "resolved_conflicts": ca.get("resolved_conflicts", []),
            "unresolved_conflicts": ca.get("unresolved_conflicts", []),
            "note": "final JSON + visible depth thought stored separately; candidate flagged requires human/QC review; unresolved conflict → not D1",
        })
    (TMP / "v4_wb_desktop_cases.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in wb_clean) + "\n", encoding="utf-8")
    man = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "version": "adapt_iw_deep_v1_20261217",
           "n_questions": len(qrows), "n_steps": len(out_steps), "splits": Counter(x["question_split"] for x in out_steps),
           "buckets": dict(bucket), "funnel": dict(funnel),
           "pools": [str(p) for p in POOLS],
           "note": "candidate corpus only; rule audit pass but numeric/calibre/human spot-check pending; stock-group split; S5 structured/prose atoms; max seq3072 safety96; no truncation."}
    man["splits"] = dict(man["splits"])
    (TMP / "v4_iw_deep_adapt_manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(man, ensure_ascii=False, indent=1))
    return 0


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--run", action="store_true")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if a.run: return run()
    ap.error("--selftest or --run required")


if __name__ == "__main__":
    raise SystemExit(main())
