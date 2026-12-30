#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""MC-4 全来源数据流水线状态盘点（只读；不修改数据）。

目的：把 i问财 deep / WorkBuddy desktop / DeepSeek content CoT / 负例·拒答·回放 /
PIT 盲测·校准·验证题集 / legacy 隔离 全部挂到同一张 raw→clean→audit→step_records→buckets
流水线状态板上，避免只处理 i问财、漏掉其它相关来源。

输出: logs/tmp/_mc4/_data_pipeline_status.json
自测: python scripts/_mc4_data_pipeline_status.py --selftest
"""
import argparse
import json
import pathlib
import sys
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
T = ROOT / "logs" / "tmp" / "_mc4"


def _count(p):
    if not p.exists():
        return None
    if p.suffix == ".jsonl":
        n = 0
        with p.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    n += 1
        return n
    return p.stat().st_size


def _load_json(p, default=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def _dist(p, key):
    if not p.exists():
        return {}
    d = {}
    with p.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                v = str(json.loads(line).get(key))
            except Exception:
                continue
            d[v] = d.get(v, 0) + 1
    return d


def build_status(base=T):
    base = pathlib.Path(base)
    entries = []

    def add(src, stage, files, status, note, scripts):
        entries.append({
            "source": src, "stage": stage,
            "files": {k: _count(base / k) for k in files},
            "status": status, "note": note, "scripts": scripts,
        })

    # 1) DeepSeek content CoT（非 PIT 辅助）
    add("deepseek_api_content_cot", "audit/step_records",
        ["_ds_teacher_clean.jsonl", "_v2_teacher_clean.jsonl", "_v3_step_records.jsonl"],
        "legacy_aux_candidate",
        "content only; 隐藏 reasoning 不入训; 只有 audit PASS 项可作补充; _v3_step_records 为旧快照全 train",
        ["_mc4_teacher_clean.py", "_mc4_cot_audit_v3.py", "_mc4_step_records.py", "_mc4_step_buckets.py"])

    # 2) i问财 deep 多 horizon
    add("iwencai_deep_multi_horizon", "clean/audit/adapted",
        ["_v3_horizon_iw_deep.jsonl", "_v3_horizon_iw_deep_clean.jsonl",
         "_v3_horizon_iw_deep_audit.jsonl", "v4_iw_deep_step_records.jsonl",
         "v4_iw_deep_steps_train.jsonl", "v4_iw_deep_steps_dev.jsonl",
         "v4_iw_deep_questions.jsonl", "v4_iw_deep_adapt_manifest.json"],
        "rule_audit_pass_candidate_only",
        "clean/audit 58/58 rule PASS; 665 step_records train470/dev195 (stock overlap0/date overlap8有缺陷D27); 人工抽检: 40 已完成(2不通过 h2pit_20_0/h2pit_1_2)、18 pending; fast 禁入训",
        ["_mc4_dirty_data_clean.py", "_mc4_adapt_iw_deep.py"])

    # 3) WorkBuddy 桌面（新）
    add("workbuddy_desktop", "resolved_or_flagged",
        ["_wb_desktop_raw.jsonl", "_wb_desktop_audit.jsonl",
         "_wb_desktop_clean_audit.jsonl", "v4_wb_desktop_cases.jsonl",
         "_wb_conflict_resolutions.jsonl", "_wb_conflict_evidence.json",
         "_wb_desktop_smoke_visible_trace.txt"],
        "10 CANDIDATE_FLAGGED(pending human/QC; all 20 conflict resolutions resolved-like incl 5 resolved_tool_excluded_official_unavailable)",
        "raw 10; structure audit 10 PASS; v2d real test: 6 tools, data_fund_flow discarded, 0 unresolved, funds scored from ledger %; visible traces v2c 66,830 / v2d 38,148; dirty clean 10/10 CANDIDATE_FLAGGED; no WorkBuddy step_records/training yet",
        ["_mc4_wb_desktop_audit.py", "_mc4_wb_conflict_resolve.py", "_mc4_dirty_data_clean.py"])

    # 4) WorkBuddy 旧 context_dirty
    add("workbuddy_old_context_dirty", "excluded",
        ["_wb_w2_items.jsonl", "_wb_recent_items.jsonl"],
        "context_dirty=1 excluded",
        "仅 D2/D3/red-team; 不进 D1/train/正式盲测",
        ["_mc4_pit_gate.py"])

    # 5) 负例/拒答/回放
    add("negative_refusal_replay_pools", "candidate_clean",
        ["_v2_teacher_negative.jsonl", "_v2_cot_negative_v2.jsonl", "_v3_refusal_pool.jsonl"],
        "candidate; same audit gates",
        "污染负例不进拒答训练; 负池/拒答双面; 12类负例; 未校准 judge 不单独生成",
        ["_mc4_cot_audit_v3.py", "_mc4_dirty_data_clean.py"])

    # 6) 盲测/校准/验证/多horizon池（题集/评测，不是训练）
    add("pit_eval_prompt_sets", "frozen_prompts_only",
        ["_v3_blind_prompts_ob_pit.jsonl", "_calib30_pit_prompts.jsonl",
         "_val30_pit_prompts.jsonl", "_v3_horizon_pool_pit_v2.jsonl"],
        "eval_or_collection_only",
        "不混训练; calib/val 输出与人工双标 pending; stock/date/pair/prompt_sha 零重叠",
        ["_mc4_blind_expand_v3_pit.py", "_mc4_calib_pack_pit.py", "_mc4_val_pack_pit.py", "_mc4_pit_gate.py"])

    # 7) 旧 legacy 隔离
    add("legacy_qfq_and_old_drafts", "quarantined_legacy",
        ["_calib30_prompts.jsonl", "_v2_blind_prompts_ob_v2.jsonl"],
        "superseded/legacy preserve",
        "旧冻结保留不删除; 不入主表; active PIT freeze 为 _v3_freeze_pit_20261217.json",
        ["_mc4_framework_audit.py"])

    summary = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "pipeline": "raw -> clean -> audit -> step_records -> buckets -> split",
        "scope": "all relevant sources (not iw-only)",
        "entries": entries,
        "dirty_summary": _load_json(base / "_dirty_data_summary.json"),
        "iw_adapt_manifest": _load_json(base / "v4_iw_deep_adapt_manifest.json"),
        "iw_step_splits": _dist(base / "v4_iw_deep_step_records.jsonl", "question_split"),
    }
    return summary


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        (td / "_v3_horizon_iw_deep.jsonl").write_text('{"a":1}\n{"a":2}\n', encoding="utf-8")
        (td / "v4_iw_deep_step_records.jsonl").write_text(
            '{"question_split":"train"}\n{"question_split":"dev"}\n', encoding="utf-8")
        s = build_status(td)
        assert s["entries"][1]["files"]["_v3_horizon_iw_deep.jsonl"] == 2
        assert s["iw_step_splits"] == {"train": 1, "dev": 1}
        # missing file must be None, not 0 (0 would hide missing data)
        assert s["entries"][0]["files"]["_v3_step_records.jsonl"] is None
    print("selftest PASS: counts/missing-none/splits")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--out", default=str(T / "_data_pipeline_status.json"))
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return
    s = build_status()
    outp = pathlib.Path(args.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"WROTE {outp}")
    for e in s["entries"]:
        print(f"[{e['source']}] {e['status']} | files={e['files']}")
    print("iw_step_splits", s["iw_step_splits"])


if __name__ == "__main__":
    main()
