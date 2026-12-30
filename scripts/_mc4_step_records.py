# -*- coding: utf-8 -*-
"""D1-CoT step_records 构建 + CoT 审计（v1.5，2026-12-16）
- 输入：clean 后的 DeepSeek/i问财 CoT 记录（kind=cot）；按 split v2 只取 split=train 且 date<=2024-06-30，排除 blind/未分配
- 修正 v1.4 检查器假阳性：
  1) 只认行首步骤标题 S1..S11（不把开头 “按 S1…S11 标注” 当步骤）
  2) 未来日期语境过滤：公告覆盖说明 “公告表覆盖从 2026-05-18 起” 不是未来数据引用
  3) 绝对词忽略否定语境（“不构成必然上涨/不设必然反弹/未使用必然”）
- 逐 step 生成 step_record：
  input = 原题面(含 PIT 包) + 前驱步骤原文（滑窗：从最近前一步向前回溯，直到 token 预算，⛔摘要/压缩）+ 当前 step 指示
  target = 原 S{k} 步骤原文（只对 target 计 loss；前缀在 prompt 中自然 mask）
  记录 prefix_steps / prefix_trimmed / token 数 / 长度桶；超 seq 丢弃计数
- 输出：`_v2_step_records.jsonl`、`_v2_cot_status_v2.jsonl`、`_v2_cot_negative_v2.jsonl`
用法（需 venv python 有 transformers）：
  C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 scripts/_mc4_step_records.py --seq 3072
"""
from __future__ import annotations
import argparse, json, pathlib, re, sys, time
from collections import Counter
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from _mc4_select_teacher_rich import DIMS, audit as R_audit
TMP = pathlib.Path("logs/tmp/_mc4")
SNAP = r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
HEAD_RE = re.compile(r"(?m)^[ \t>#*\-]*S(1[01]|[1-9])(?![0-9])")
DATE_RE = re.compile(r"20\d{2}-\d{2}-\d{2}")
ABS_WORDS = ("必然", "一定会", "肯定会", "保证涨", "稳赚", "必涨")
NEG_PREFIX = ("不", "未", "无", "非", "免", "禁", "别", "莫", "没有", "不存在", "不构成", "不设", "不承诺", "不保证", "不能", "并非")


def split_steps_v2(txt):
    """按行首 S1..S11 标题切段；同一编号只取第一次行首出现。保留原文，不摘要。"""
    marks = list(HEAD_RE.finditer(txt or ""))
    # 去重：若同一编号重复出现（如目录），保留第一次；按出现位置切段
    segs = {}
    used = set()
    for i, m in enumerate(marks):
        k = int(m.group(1))
        if k in used:
            continue
        used.add(k)
        start = m.end()
        # find next distinct un-used heading after m
        end = len(txt)
        for m2 in marks:
            if m2.start() > m.start() and int(m2.group(1)) not in used:
                end = m2.start(); break
        segs[k] = txt[start:end].strip()
    return segs


def context_of(txt, a, b, pad=28):
    return txt[max(0, a - pad):min(len(txt), b + pad)]


def late_dates_filtered(txt, qdate):
    """返回 [(date, context)]：忽略公告覆盖说明/非数据引用语境；其余 date>qdate 保留。"""
    bad = []
    for m in DATE_RE.finditer(txt or ""):
        d = m.group(0)
        if not qdate or d <= qdate:
            continue
        ctx = context_of(txt, m.start(), m.end())
        # 公告表覆盖说明（PIT pack 说明），不是引用未来数据
        if ("覆盖" in ctx and ("公告" in ctx or "表" in ctx or "起" in ctx)):
            continue
        # 形如 “不得使用 2024-01-15 之后信息” 的规则/边界描述，且日期不等于本次引用日期?
        if any(k in ctx for k in ("不得", "不能引用", "不使用", "之前", "之后发布", "仅使用", "只使用")) and d == qdate:
            continue
        bad.append((d, ctx.replace("\n", " ")))
    return bad


def abs_word_violations(txt):
    out = []
    for w in ABS_WORDS:
        for m in re.finditer(re.escape(w), txt or ""):
            pre = (txt[max(0, m.start() - 8):m.start()]).replace("\n", " ")
            if any(neg in pre for neg in NEG_PREFIX) or any(neg in pre[-4:] for neg in NEG_PREFIX):
                continue
            out.append((w, pre + w))
    return out


def check_cot_v2(txt, qdate, paired_clean=None, meta=None):
    segs = split_steps_v2(txt)
    issues = []; flags = []
    missing = [i for i in range(1, 12) if i not in segs or len(segs[i]) < 5]
    if missing: issues.append("steps_missing:" + ",".join(map(str, missing)))
    if len(segs) > 11: issues.append("steps_extra")
    ks = sorted(segs)
    for a, b in zip(ks, ks[1:]):
        if segs[a] and segs[b] and segs[a][:80] == segs[b][:80]:
            issues.append(f"dup_step:{a},{b}")
    late = late_dates_filtered(txt, qdate or "")
    if late: flags.append("late_dates:" + ",".join(sorted({x[0] for x in late})[:5]))
    absv = abs_word_violations(txt)
    if absv: flags.append("abs_word:" + ",".join(sorted({x[0] for x in absv})[:4]))
    # step evidence coverage
    ev_steps = [k for k in ks if ("data_date" in segs[k] or "来源" in segs[k] or "PIT" in segs[k] or "数据" in segs[k])]
    unk_steps = [k for k in ks if "unknown" in segs[k].lower() or "不知道" in segs[k]]
    dim_hit = sum(1 for d in DIMS if d in (txt or ""))
    fields = {"data_date": "data_date" in (txt or "") or "日期" in (txt or ""),
              "counter_evidence": ("反证" in (txt or "") or "counter" in (txt or "").lower() or "反例" in (txt or "")),
              "unknown": ("unknown" in (txt or "").lower() or "不知道" in (txt or "")),
              "weights": ("weight" in (txt or "").lower() or "权重" in (txt or ""))}
    nchar = max(1, len(txt or "")); uniq = len(set(txt or "")) / nchar
    term_overlap = dim_hit / len(DIMS)
    steps_ok = 1.0 if len(segs) >= 3 and not missing else 0.0
    internal = 1.0 if (5 in segs and 6 in segs and 7 in segs) else 0.0
    logic = 1.0 if not flags else 0.6
    domain = min(1.0, sum(1 for w in ("估值", "盈利", "现金流", "资金", "行业", "宏观", "风险", "流动性", "催化") if w in (txt or "")) / 6)
    instr = sum(1 for v in fields.values() if v) / len(fields)
    r2 = round(100 * (0.25 * steps_ok + 0.20 * internal + 0.15 * term_overlap + 0.15 * logic + 0.10 * domain + 0.15 * instr), 1)
    r1 = None; paired_audit = None
    if paired_clean is not None:
        aj = json.dumps(paired_clean, ensure_ascii=False)
        paired_audit = R_audit(aj, qdate or "", "memo")
        ok = bool(paired_audit.get("json_ok")) and (paired_audit.get("weights_ok") in (True, None)) and not paired_audit.get("late_dates")
        r1 = "pass" if ok else "fail"
        if not ok: flags.append("paired_json_audit_failed")
    verdict = "REJECT" if (issues or any(f.startswith(("late_dates", "abs_word")) for f in flags) or r2 < 50 or r1 == "fail") else ("WARN" if flags else "PASS")
    return {"verdict": verdict, "issues": issues, "flags": flags, "n_steps": len(segs), "missing": missing,
            "dims_mentioned": dim_hit, "fields": fields, "r2_reasoning_score": r2, "r1_answer": r1,
            "paired_audit": paired_audit, "segments": {str(k): v for k, v in sorted(segs.items())},
            "len": len(txt or ""), "uniq_ratio": round(uniq, 3),
            "steps_with_evidence": ev_steps, "steps_with_unknown": unk_steps,
            "late_dates_detail": late[:5], "abs_words_detail": absv[:5]}


def split_exact_chunks(txt: str, ntok, max_tokens: int):
    """把超长目标文本按原文精确切块（不摘要/不改写；''.join(chunks)==txt），每块 <= max_tokens。"""
    if ntok(txt) <= max_tokens:
        return [txt]
    chunks = []; pos = 0; n = len(txt)
    while pos < n:
        # binary search longest prefix with tokens <= max_tokens
        lo, hi = pos + 1, n
        best = pos + 1
        while lo <= hi:
            mid = (lo + hi) // 2
            if ntok(txt[pos:mid]) <= max_tokens:
                best = mid; lo = mid + 1
            else:
                hi = mid - 1
        # prefer break boundary in (pos, best]: last of newline / sentence punct
        cut = best
        if best < n:
            seg = txt[pos:best]
            for sep in ("\n\n", "\n", "。", "；", "！", "？"):
                idx = seg.rfind(sep)
                if idx >= max(1, len(seg) // 2):
                    cut = pos + idx + len(sep)
                    break
        chunks.append(txt[pos:cut]); pos = cut
    return chunks


S5_DIM_RE = re.compile(r"(?m)^\s*(?:[-*•#]+\s*)?维度[：:]\s*([^\n。]{1,30})")


def parse_s5_atoms(seg: str, ntok, max_tokens: int = 512):
    """S5 切分：只认显式「维度：X」行（可审）→ atom；否则散文整段标记 prose（不称维度原子）。
    返回 (atoms, structure, meta)"""
    marks = list(S5_DIM_RE.finditer(seg or ""))
    if len(marks) >= 3:
        atoms = []; bounds = []
        # include any preamble before first mark as its own atom? attach to first mark to preserve context
        start0 = marks[0].start()
        for i, m in enumerate(marks):
            a = marks[i].start(); b = marks[i + 1].start() if i + 1 < len(marks) else len(seg)
            txt = seg[a:b].strip()
            if txt:
                bounds.append(txt)
        if bounds:
            # if a dimension atom > max tokens, split by exact chunks and mark split
            for txt in bounds:
                if ntok(txt) <= max_tokens:
                    atoms.append((txt, "s5_dimension_block"))
                else:
                    for j, ch in enumerate(split_exact_chunks(txt, ntok, max_tokens)):
                        atoms.append((ch, "s5_dimension_block_split"))
            return atoms, "dimension_blocks", {"n_s5_blocks": len(bounds)}
    # prose fallback: whole seg if fits else exact sentence chunks; never call it dimension atom
    if ntok(seg) <= max_tokens:
        return [(seg.strip(), "s5_prose_whole")], "prose", {"n_s5_blocks": 0}
    return [(ch, "s5_prose_chunk") for ch in split_exact_chunks(seg, ntok, max_tokens)], "prose_chunked", {"n_s5_blocks": 0}


def assert_static_suffix(suffix: str, future_markers):
    """static suffix 不得包含未来步骤原文/标记/EID/结论（自证用）。"""
    bad = []
    if not isinstance(suffix, str) or not suffix:
        bad.append("empty_suffix")
    for mk in future_markers or []:
        if mk and mk in suffix and mk != "S":
            bad.append(f"future_marker_in_suffix:{mk}")
    if re.search(r"E\d{3}@20\d{2}-\d{2}-\d{2}", suffix or ""):
        bad.append("eid_in_suffix")
    return bad


def stock_of(prompt):
    m = re.search(r"[（(]\s*(\d{6})\s*[）)]", str(prompt or ""))
    return m.group(1) if m else "MARKET"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--srcs", default=str(TMP / "_ds_teacher_clean.jsonl") + "," + str(TMP / "_v2_teacher_clean.jsonl"))
    ap.add_argument("--split-manifest", default=str(TMP / "_v2_split_manifest_v2.json"))
    ap.add_argument("--max-date", default="2024-06-30")
    ap.add_argument("--seq", type=int, default=3072)
    ap.add_argument("--safety", type=int, default=96)
    ap.add_argument("--out-status", default=str(TMP / "_v2_cot_status_v2.jsonl"))
    ap.add_argument("--out-steps", default=str(TMP / "_v2_step_records.jsonl"))
    ap.add_argument("--out-neg", default=str(TMP / "_v2_cot_negative_v2.jsonl"))
    ap.add_argument("--tokenizer", default="1", help="1=用本地 Qwen tokenizer 量 token；0=只量字符")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        bad1 = assert_static_suffix("请输出 S2 的原文 [E001@2024-04-26]", ["S2", "[E001@2024-04-26]"])
        bad2 = assert_static_suffix("", [])
        good = assert_static_suffix("【任务】请只输出第 S1 步的原文内容（不要输出其他步骤）。", ["S2", "S3"])
        s5_txt = "维度：宏观政策与流动性。指标 x；分数：3。\n\n维度：大盘环境。指标 y；分数：2。\n\n维度：估值。PE 20；分数：4。"
        atoms, struct, meta = parse_s5_atoms(s5_txt, lambda s: len(s) // 2, 512)
        ok = bool(bad1) and bool(bad2) and not good and struct == "dimension_blocks" and len(atoms) >= 3
        print("STEP_RECORDS_SELFTEST", "PASS" if ok else "FAIL", {"bad_suffix": bad1, "good_suffix": good, "s5_struct": struct, "atoms": len(atoms)})
        return 0 if ok else 1
    tok = None
    if a.tokenizer == "1":
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(SNAP)
    def ntok(s):
        if tok is None: return len(s or "") // 2   # fallback rough; not used when tokenizer=1
        return len(tok(s or "", add_special_tokens=False).input_ids)

    split_map = {}
    sp = pathlib.Path(a.split_manifest)
    if sp.exists():
        m = json.loads(sp.read_text(encoding="utf-8")).get("records", {})
        split_map = {i: x.get("split") for i, x in m.items()}
    rows_all = []
    for src in a.srcs.split(","):
        p = pathlib.Path(src)
        if p.exists():
            for l in p.read_text(encoding="utf-8").splitlines():
                if l.strip():
                    r = json.loads(l); r["_src"] = str(p); rows_all.append(r)
    byid = {r["id"]: r for r in rows_all if r.get("id")}
    statuses = []; negs = []; steps_out = []
    funnel = Counter(); flags_all = Counter(); issues_all = Counter()
    tok_buckets = Counter(); skip_buckets = Counter()
    src_seen = Counter()
    for r in rows_all:
        if r.get("kind") != "cot": continue
        iid = str(r.get("id") or "")
        txt = r.get("clean") if isinstance(r.get("clean"), str) else r.get("ans")
        if not txt: continue
        date = r.get("date") or ""
        # paired json id: ds_v2_pro_cot_N <-> ds_v2_pro_json_N; v2_pro_cot_N <-> v2_pro_json_N
        paired = None
        if "pro_cot_" in iid or iid.endswith("_cot"):
            _pjid = iid.replace("pro_cot_", "pro_json_") if "pro_cot_" in iid else (iid[:-4] + "_json")
            pj = byid.get(_pjid)
            if pj:
                paired = pj.get("clean") if isinstance(pj.get("clean"), dict) else None
                if not isinstance(paired, dict):
                    try: paired = json.loads(pj.get("clean")) if isinstance(pj.get("clean"), str) else None
                    except Exception: paired = None
        chk = check_cot_v2(txt, date, paired)
        sp_split = split_map.get(iid)
        rec_status = {"id": iid, "teacher": r.get("teacher"), "date": date, "horizon": r.get("horizon"),
                      "stock": stock_of(r.get("prompt")), "pool": r.get("pool"), "status": r.get("status"),
                      "clean_src": r.get("_src"), "split_v2": sp_split, "src": r.get("_src"),
                      **{k: chk[k] for k in ("verdict", "issues", "flags", "n_steps", "missing", "dims_mentioned",
                                              "fields", "r2_reasoning_score", "r1_answer", "paired_audit", "len",
                                              "uniq_ratio", "steps_with_evidence", "steps_with_unknown",
                                              "late_dates_detail", "abs_words_detail")},
                      "segments": chk["segments"]}
        statuses.append(rec_status)
        funnel[chk["verdict"]] += 1
        for f in chk["flags"]: flags_all[f.split(":")[0]] += 1
        for i in chk["issues"]: issues_all[i.split(":")[0]] += 1
        if chk["verdict"] == "REJECT":
            negs.append({"id": iid, "reason": chk["issues"] + chk["flags"], "text": txt[:4000]})
        # build step_records only for CLEAN + split==train + date<=max + verdict in (PASS,WARN)
        if r.get("status") != "CLEAN":
            skip_buckets["status_not_clean"] += 1; continue
        if "blind" in iid:
            skip_buckets["blind_id"] += 1; continue
        if sp_split != "train":
            skip_buckets["split_" + str(sp_split)] += 1; continue
        if date > a.max_date:
            skip_buckets["post_cutoff"] += 1; continue
        if chk["verdict"] == "REJECT":
            skip_buckets["cot_reject"] += 1; continue
        base_prompt = r.get("prompt") or ""
        if not base_prompt:
            skip_buckets["no_prompt"] += 1; continue
        segs = {int(k): v for k, v in chk["segments"].items()}
        for k in range(1, 12):
            if k not in segs or len(segs[k]) < 5:
                continue
            if k == 5:
                atom_pairs, s5_structure, s5_meta = parse_s5_atoms(segs[k], ntok, 512)
            else:
                atom_pairs = [(ch, "step_full" if ntok(segs[k]) <= 512 else "step_chunk") for ch in split_exact_chunks(segs[k], ntok, 512)]
                s5_structure = None; s5_meta = {}
            parts = [x[0] for x in atom_pairs]
            for pi, target in enumerate(parts):
                atom_type = atom_pairs[pi][1] if pi < len(atom_pairs) else "atom"
                suffix = (f"\n\n【任务】请只输出第 S{k} 步的原文内容（不要输出其他步骤）。"
                          if len(parts) == 1 else
                          f"\n\n【任务】请只输出第 S{k} 步第 {pi+1}/{len(parts)} 段的原文内容（只输出本段，不要输出其他部分）。")
                target_t = ntok(target); suffix_t = ntok(suffix); base_t = ntok(base_prompt)
                budget = a.seq - a.safety - base_t - suffix_t - target_t
                if budget <= 0:
                    skip_buckets["over_seq"] += 1; continue
                # prefix candidates newest-first: earlier parts of same step (latest first), then prior steps desc
                cand = []
                for pp in range(pi - 1, -1, -1):
                    cand.append((f"P{k}.{pp+1}", f"\n\n## S{k}（第 {pp+1}/{len(parts)} 段）\n{parts[pp]}"))
                for j in range(k - 1, 0, -1):
                    seg = segs.get(j)
                    if seg:
                        cand.append((f"S{j}", f"\n\n## S{j}\n{seg}"))
                incl = []; prefix_text = ""; prefix_t = 0
                for lbl, blk in cand:
                    bt = ntok(blk)
                    if prefix_t + bt <= budget:
                        incl.append(lbl); prefix_t += bt
                        prefix_text = blk + prefix_text
                    else:
                        break
                prefix_text = prefix_text.strip("\n")
                if prefix_text:
                    prompt = base_prompt + "\n\n【前置原文（滑窗，不摘要）】\n" + prefix_text + suffix
                else:
                    prompt = base_prompt + suffix
                total_t = ntok(prompt) + target_t
                if total_t > a.seq:
                    skip_buckets["over_seq"] += 1; continue
                tok_buckets["target_le512" if target_t <= 512 else "target_gt512"] += 1
                n_prefix_chars = sum(len(segs.get(j, "")) for j in range(1, k))
                steps_out.append({
                    "id": (f"{iid}__stepS{k}" if len(parts) == 1 else f"{iid}__stepS{k}__p{pi+1}of{len(parts)}"),
                    "task_type": "step_cot", "record": iid, "teacher": r.get("teacher"),
                    "date": date, "horizon": r.get("horizon"), "stock": stock_of(base_prompt),
                    "source": "ds" if iid.startswith("ds_") else "iw",
                    "prompt": prompt, "target": target,
                    "step_num": k, "step_id": f"S{k}", "part_index": pi + 1, "n_parts": len(parts),
                    "prefix_items_included": incl, "prefix_steps_included": [int(x[1:]) for x in incl if x.startswith("S")],
                    "prefix_trimmed": bool((k - 1) > sum(1 for x in incl if x.startswith("S")) or pi > sum(1 for x in incl if x.startswith("P"))),
                    "prompt_tokens": ntok(prompt), "target_tokens": target_t, "total_tokens": total_t,
                    "loss_mask_note": "only assistant target (target_step) tokens; prompt contains original prior steps/previous-part text window (no summary) -> masked",
                    "cot_verdict": chk["verdict"], "cot_flags": chk["flags"], "cot_issues": chk["issues"],
                    "question_id": iid, "question_split": sp_split,
                    "prompt_version": ("legacy_v0_oldprompt" if "完整思维链" in base_prompt else "v3_or_other"),
                    "schema_version": ("legacy-v2-cot" if "完整思维链" in base_prompt else "audit-1"),
                    "pit_version": ("legacy_qfq" if ("前复权" in base_prompt and "不复权 raw" not in base_prompt) else "raw_v1"),
                    "s5_structure": s5_structure, "atom_type": atom_type,
                    "key_step_weight": 1.0, "quality_score": None,
                    "audit_status": ("pass" if chk["verdict"] == "PASS" else "warn"),
                })
                src_seen[iid] += 1
    pstatus = pathlib.Path(a.out_status); psteps = pathlib.Path(a.out_steps); pneg = pathlib.Path(a.out_neg)
    pstatus.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in statuses) + "\n", encoding="utf-8")
    psteps.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in steps_out) + "\n", encoding="utf-8")
    pneg.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in negs) + "\n", encoding="utf-8")
    summary = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "n_cot": len(statuses), "verdict": dict(funnel),
               "flags": dict(flags_all), "issues": dict(issues_all),
               "n_step_records": len(steps_out), "source_records_used": dict(src_seen),
               "skip_buckets": dict(skip_buckets), "target_token_buckets": dict(tok_buckets),
               "seq": a.seq, "max_date": a.max_date,
               "target_tokens_min_med_max": (lambda xs: (min(xs), sorted(xs)[len(xs)//2], max(xs)) if xs else None)([x["target_tokens"] for x in steps_out]),
               "total_tokens_min_med_max": (lambda xs: (min(xs), sorted(xs)[len(xs)//2], max(xs)) if xs else None)([x["total_tokens"] for x in steps_out]),
               "rule_version": "step_records_v1.0_20261216"}
    (TMP / "_v2_step_records_manifest.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("STEP_RECORDS", json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
