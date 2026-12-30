# -*- coding: utf-8 -*-
"""对生成输出做错误分桶（比 json_parse_ok 更细；仅格式/结构/截断，不是内容正确率）。
用法: python -X utf8 scripts/_mc4_preflight_error_buckets.py --selftest
      python -X utf8 scripts/_mc4_preflight_error_buckets.py --run
"""
from __future__ import annotations
import argparse, json, pathlib, re, collections, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
TMP = ROOT / "logs/tmp/_mc4"
DIMS = ["宏观政策与流动性","大盘环境","行业景气与供需","竞争格局与产业链","公司商业模式与治理","财务质量","估值","资金面","情绪与技术面","事件与催化剂","风险","交易约束与流动性","组合相关性与仓位"]
SETS = [
    ("calib30_schema", "_calib30_pit_outputs_raw.jsonl", "_calib30_pit_prompts.jsonl"),
    ("val30_schema", "_val30_pit_outputs_raw.jsonl", "_val30_pit_prompts.jsonl"),
    ("calib30_cot", "_calib30_pit_outputs_cot_raw.jsonl", "_calib30_pit_prompts.jsonl"),
    ("val30_cot", "_val30_pit_outputs_cot_raw.jsonl", "_val30_pit_prompts.jsonl"),
    ("blind135_schema", "_v3_blind135_pit_outputs_schema_raw.jsonl", "_v3_blind_prompts_ob_pit.jsonl"),
]
OUT = ROOT / "docs" / "mc4-preflight-error-buckets-20261217.md"


def _parse(ans):
    s = (ans or "").strip()
    if not s: return None, "empty", False
    direct = False
    try:
        return json.loads(s), "ok", True
    except Exception:
        pass
    # fence
    t = re.sub(r"^```(?:json)?\s*", "", s); t = re.sub(r"\s*```$", "", t)
    try:
        o = json.loads(t); return o, "fence_stripped_ok", True
    except Exception:
        pass
    # first balanced object
    i = s.find("{")
    if i < 0: return None, "no_brace", False
    depth = 0; inq = False; esc = False
    for j in range(i, len(s)):
        ch = s[j]
        if inq:
            if esc: esc = False
            elif ch == "\\": esc = True
            elif ch == '"': inq = False
        else:
            if ch == '"': inq = True
            elif ch == "{": depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try: return json.loads(s[i:j+1]), "balanced_obj_ok", True
                    except Exception: break
    return None, "parse_fail", False


def analyze(path, prompts_path=None):
    rows = [json.loads(l) for l in pathlib.Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
    dates = {}
    if prompts_path and pathlib.Path(prompts_path).exists():
        for l in pathlib.Path(prompts_path).read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l); dates[r.get("id")] = r.get("date")
    out = {}
    for arm in sorted(set(r.get("arm") for r in rows)):
        rs = [r for r in rows if r.get("arm") == arm]
        c = collections.Counter(); schema_dims = 0; wsum = 0; s111 = 0; json_ok = 0; strict_ok = 0; truncated = 0
        for r in rs:
            ans = r.get("output") or ""
            c["empty"] += (not ans.strip())
            c["hit_max_new"] += bool(r.get("hit_max_new"))
            j, why, ok = _parse(ans)
            c["parse:" + why] += 1
            if ok: json_ok += 1
            if why == "ok": strict_ok += 1
            if isinstance(j, dict):
                d = j.get("dims")
                if isinstance(d, dict) and set(DIMS).issubset(set(d.keys())): schema_dims += 1
                try:
                    w = j.get("weights"); p = j.get("prior_weight")
                    if isinstance(w, dict) and isinstance(p, dict) and len(w) == 13 and len(p) == 13 and abs(sum(float(v) for v in w.values()) - 100) < 1e-6 and abs(sum(float(v) for v in p.values()) - 100) < 1e-6:
                        wsum += 1
                except Exception: pass
            if all(re.search(r"(?<![A-Za-z0-9])S%d(?![0-9])" % i, str(ans)) for i in range(1, 12)):
                s111 += 1
            if r.get("hit_max_new"): truncated += 1
        out[arm] = {"n": len(rs), "empty": c["empty"] if "empty" in c else 0, "hit_max_new": truncated,
                    "json_ok_after_fence_or_balanced": json_ok, "strict_json_ok": strict_ok, "has_13_dims": schema_dims, "weights_prior_sum100": wsum,
                    "has_S1_S11": s111,
                    "parse_reasons": {k[6:]: v for k, v in c.items() if k.startswith("parse:")}}
    return out


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = pathlib.Path(td) / "r.jsonl"
        good = {"date":"2024-06-14","weights":{d:8 for d in DIMS[:-1]},"prior_weight":{d:8 for d in DIMS[:-1]},
                "dims":{d:{} for d in DIMS},"cot":" ".join(f"S{i}" for i in range(1,12))}
        good["weights"][DIMS[-1]] = 100 - 8*12; good["prior_weight"][DIMS[-1]] = 100 - 8*12
        rows = [{"id":"a","arm":"base","output":json.dumps(good,ensure_ascii=False),"hit_max_new":False},
                {"id":"b","arm":"base","output":"```json\n"+json.dumps(good,ensure_ascii=False)+"\n```","hit_max_new":False},
                {"id":"c","arm":"base","output":"not json","hit_max_new":True}]
        p.write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in rows)+"\n",encoding="utf-8")
        a = analyze(p)["base"]
        assert a["n"] == 3 and a["json_ok_after_fence_or_balanced"] == 2 and a["strict_json_ok"] == 1 and a["hit_max_new"] == 1 and a["has_13_dims"] == 2 and a["weights_prior_sum100"] == 2
        print("PREFLIGHT_BUCKETS_SELFTEST PASS", a)
        return 0


def run():
    lines = ["# 生成输出错误分桶（2026-12-17；口径：格式/结构/截断，不是内容正确率）\n"]
    lines.append("注意：`json.loads` 成功≠schema/语义正确；`hit_max_new`=截断/上限；`has_13_dims` 只查 dims 键齐，不查内容。\n")
    for name, raw, prompts in SETS:
        p = TMP / raw
        if not p.exists(): lines.append(f"\n## {name}: MISSING {p}\n"); continue
        res = analyze(p, TMP / prompts)
        lines.append(f"\n## {name} ({p.name})\n")
        for arm, v in res.items():
            lines.append(f"- **{arm}**: n={v['n']}, empty={v['empty']}, hit_max_new={v['hit_max_new']}, json_ok_after_fence_or_balanced={v['json_ok_after_fence_or_balanced']}, strict_json_ok={v['strict_json_ok']}, has_13_dims={v['has_13_dims']}, weights/prior_sum100={v['weights_prior_sum100']}, has_S1_S11={v['has_S1_S11']}, parse={v['parse_reasons']}\n")
        print(name, res)
    OUT.write_text("".join(lines), encoding="utf-8")
    print("WROTE", OUT)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--run", action="store_true")
    a = ap.parse_args()
    if a.selftest: raise SystemExit(selftest())
    if a.run:
        run(); raise SystemExit(0)
    ap.error("--selftest or --run required")
