# -*- coding: utf-8 -*-
"""生成 30 题校准 A/B 输出（默认 A=base 4bit，B=v3 schema pilot adapter），同系统/同解码/随机左右。
不调用任何 API；只读本地 adapter；不修复 JSON；记录截断/空/长度；输出私有 slot map + 填充模板 + preflight。
用法:
  python -X utf8 scripts/_mc4_gen_calib_outputs.py --selftest
  python -X utf8 scripts/_mc4_gen_calib_outputs.py --gen [--max-new-tokens 3000]
"""
from __future__ import annotations
import argparse, contextlib, hashlib, json, pathlib, random, sys, time
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
TMP = ROOT / "logs/tmp/_mc4"
SNAP = r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
SYSTEM = "你是金融分析助手。按用户要求输出。"
PROMPTS = TMP / "_calib30_pit_prompts.jsonl"
TEMPLATE = TMP / "_calib30_pit_template.jsonl"
OUT_RAW = TMP / "_calib30_pit_outputs_raw.jsonl"
OUT_TPL = TMP / "_calib30_pit_template_filled.jsonl"
OUT_MAP = TMP / "_calib30_pit_slot_map.json"
OUT_PRE = TMP / "_calib30_pit_output_preflight.json"


def _load_jsonl(p):
    return [json.loads(l) for l in pathlib.Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def make_slots(items, seed=20261216):
    rng = random.Random(seed)
    slots = {}
    for x in items:
        if rng.random() < 0.5:
            left, right = "base", "adapter_b"
        else:
            left, right = "adapter_b", "base"
        slots[x["id"]] = {"left_arm": left, "right_arm": right}
    return slots


def fill_template(tpl_rows, outputs_by_id_arm, slots):
    out = []
    for t in tpl_rows:
        iid = t["item_id"]
        o = outputs_by_id_arm.get(iid, {})
        s = slots.get(iid, {})
        row = dict(t)
        row["output_left"] = o.get(s.get("left_arm", ""), "")
        row["output_right"] = o.get(s.get("right_arm", ""), "")
        # do NOT write model identity into annotation template
        out.append(row)
    return out


def preflight(rows, outputs):
    stats = {}
    for arm in ("base", "adapter_b"):
        rs = [r for r in outputs if r["arm"] == arm]
        lens = [r["output_chars"] for r in rs]
        stats[arm] = {
            "n": len(rs),
            "empty": sum(1 for r in rs if not r["output"].strip()),
            "hit_max_new": sum(1 for r in rs if r.get("hit_max_new")),
            "json_parse_ok": sum(1 for r in rs if r.get("json_parse_ok")),
            "mean_chars": round(sum(lens) / len(lens), 1) if lens else 0,
            "min_chars": min(lens) if lens else 0,
            "max_chars": max(lens) if lens else 0,
        }
    by_pair = {}
    for r in rows:
        iid = r["id"]
        a = next((x for x in outputs if x["id"] == iid and x["arm"] == "base"), None)
        b = next((x for x in outputs if x["id"] == iid and x["arm"] == "adapter_b"), None)
        if not a or not b: continue
        if a["output"].strip() == b["output"].strip():
            by_pair[iid] = "identical"
        elif not a["output"].strip() and b["output"].strip():
            by_pair[iid] = "base_empty"
        elif not b["output"].strip() and a["output"].strip():
            by_pair[iid] = "adapter_empty"
        else:
            by_pair[iid] = "both_nonempty_different"
    from collections import Counter
    pair_counts = dict(Counter(by_pair.values()))
    return {"n_prompts": len(rows), "arms": stats, "pair_status": pair_counts,
            "note": "preflight only; does not judge quality; if saturated (identical/mostly one-sided/empty) treat as pilot and decide pre-registered fallback."}


def selftest():
    items = [{"id": "a"}, {"id": "b"}]
    slots = make_slots(items, seed=1)
    assert set(slots) == {"a", "b"} and all(s["left_arm"] in ("base", "adapter_b") for s in slots.values())
    tpl = [{"item_id": "a", "prompt": "p"}, {"item_id": "b", "prompt": "p"}]
    outs = {"a": {"base": "B0", "adapter_b": "B1"}, "b": {"base": "C0", "adapter_b": "C1"}}
    filled = fill_template(tpl, outs, slots)
    assert filled[0]["output_left"] in ("B0", "B1") and filled[0]["output_right"] in ("B0", "B1")
    assert filled[0]["output_left"] != filled[0]["output_right"]
    pf = preflight([{"id": "a", "output": "B0", "arm": "base"}, {"id": "a", "output": "B1", "arm": "adapter_b"}],
                   [{"id": "a", "arm": "base", "output": "B0", "output_chars": 2, "hit_max_new": False, "json_parse_ok": False},
                    {"id": "a", "arm": "adapter_b", "output": "B1", "output_chars": 2, "hit_max_new": False, "json_parse_ok": False}])
    assert pf["arms"]["base"]["n"] == 1
    print("GEN_CALIB_SELFTEST PASS", {"slots": slots})
    return 0


def generate(a):
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
    from peft import PeftModel
    # Windows/torch 2.6 无 flash SDPA；强制 GQA 不走 enable_gqa，避免 math fp32 回退（同 trainer --sdpa-no-gqa）
    try:
        import transformers.integrations.sdpa_attention as _sa
        _sa.use_gqa_in_sdpa = lambda attention_mask, key, value: False
        print("SDPA_NO_GQA_PATCH applied", flush=True)
    except Exception as _e:
        print("SDPA_NO_GQA_PATCH failed:", _e, flush=True)
    rows = _load_jsonl(a.prompts)
    tpl = _load_jsonl(a.template)
    if a.limit > 0: rows = rows[:a.limit]
    # ensure template subset matches
    ids = {r["id"] for r in rows}
    tpl_sub = [t for t in tpl if t["item_id"] in ids]
    slots = make_slots(rows, a.seed)
    adapter_b = str(pathlib.Path(a.adapter_b)) if a.adapter_b else ""
    if not adapter_b or not pathlib.Path(adapter_b).exists():
        raise SystemExit(f"adapter_b missing: {adapter_b}")
    # 断点续跑：仅使用 key 完全匹配的 partial（防不同题/适配器/参数混用）；每个 item 完成后落盘
    partial_path = pathlib.Path(str(a.out_raw) + ".partial.json")
    run_key = hashlib.sha256(json.dumps({
        "ids": [r["id"] for r in rows],
        "prompts_sha": [hashlib.sha1(r["prompt"].encode("utf-8")).hexdigest() for r in rows],
        "adapter_b": adapter_b, "system": a.system, "max_new_tokens": a.max_new_tokens, "seed": a.seed,
    }, sort_keys=True).encode("utf-8")).hexdigest()
    outputs = []; done_ids = set()
    if partial_path.exists():
        try:
            ck = json.loads(partial_path.read_text(encoding="utf-8"))
            if ck.get("key") == run_key and isinstance(ck.get("outputs"), list):
                outputs = ck["outputs"]
                done_ids = {(x.get("id"), x.get("arm")) for x in outputs if isinstance(x, dict)}
                print("RESUME_PARTIAL", len(outputs), "records", flush=True)
            else:
                print("PARTIAL_KEY_MISMATCH ignored", flush=True)
        except Exception as _e:
            print("PARTIAL_IGNORED", repr(_e), flush=True)
    tok = AutoTokenizer.from_pretrained(SNAP)
    if tok.pad_token_id is None: tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        SNAP, device_map={"": 0},
        quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                               bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True))
    model = PeftModel.from_pretrained(model, adapter_b)
    model.eval()
    t0 = time.time()
    def run_arm(iid, prompt, arm):
        with torch.no_grad():
            ctx = model.disable_adapter() if arm == "base" and hasattr(model, "disable_adapter") else contextlib.nullcontext()
            with ctx:
                msgs = [{"role": "system", "content": a.system}, {"role": "user", "content": prompt}]
                txt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
                enc = tok(txt, return_tensors="pt", add_special_tokens=False).to(model.device)
                out = model.generate(**enc, max_new_tokens=a.max_new_tokens, do_sample=False,
                                     pad_token_id=tok.eos_token_id)
                gen = out[0][enc["input_ids"].shape[1]:]
                ans = tok.decode(gen, skip_special_tokens=True)
                try:
                    json.loads(ans.strip()); jok = True
                except Exception:
                    jok = False
                rec = {"id": iid, "arm": arm, "output": ans, "output_chars": len(ans),
                       "prompt_tokens": int(enc["input_ids"].shape[1]), "gen_tokens": int(gen.nelement()),
                       "hit_max_new": bool(gen.nelement() >= a.max_new_tokens), "json_parse_ok": jok,
                       "system": a.system, "max_new_tokens": a.max_new_tokens, "adapter": adapter_b if arm == "adapter_b" else "",
                       "elapsed_s": round(time.time() - t0, 1)}
        return rec
    for i, r in enumerate(rows):
        for arm in ("base", "adapter_b"):
            if (r["id"], arm) in done_ids:
                continue
            rec = run_arm(r["id"], r["prompt"], arm)
            outputs.append(rec); done_ids.add((r["id"], arm))
        try:
            ptmp = pathlib.Path(str(partial_path) + ".tmp")
            ptmp.write_text(json.dumps({"key": run_key, "outputs": outputs}, ensure_ascii=False), encoding="utf-8")
            ptmp.replace(partial_path)
        except Exception as _e:
            print("PARTIAL_SAVE_ERR", repr(_e), flush=True)
        print("GEN", i + 1, "/", len(rows), r["id"], flush=True)
    # write raw outputs
    pathlib.Path(a.out_raw).write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in outputs) + "\n", encoding="utf-8")
    by = {}
    for x in outputs:
        by.setdefault(x["id"], {})[x["arm"]] = x["output"]
    filled = fill_template(tpl_sub, by, slots)
    pathlib.Path(a.out_template).write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in filled) + "\n", encoding="utf-8")
    slot_map = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "seed": a.seed, "pair": {"A": "base", "B": "adapter_b"},
                "adapter_b": adapter_b, "system": a.system, "max_new_tokens": a.max_new_tokens,
                "items": slots}
    pathlib.Path(a.out_map).write_text(json.dumps(slot_map, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    pf = preflight(rows, outputs)
    pf.update({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "adapter_b": adapter_b,
               "adapter_b_manifest_sha256": hashlib.sha256((pathlib.Path(adapter_b) / "TRAIN_MANIFEST.json").read_bytes()).hexdigest() if (pathlib.Path(adapter_b) / "TRAIN_MANIFEST.json").exists() else None,
               "seed": a.seed, "max_new_tokens": a.max_new_tokens})
    pathlib.Path(a.out_pre).write_text(json.dumps(pf, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    try:
        if partial_path.exists(): partial_path.unlink()
    except Exception:
        pass
    print("CALIB_GEN_DONE", json.dumps({"n": len(rows), "preflight": pf}, ensure_ascii=False)[:1500])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true"); ap.add_argument("--gen", action="store_true")
    ap.add_argument("--prompts", default=str(PROMPTS)); ap.add_argument("--template", default=str(TEMPLATE))
    ap.add_argument("--adapter-b", default=str(TMP / "_adapter_v3_schema_rawv1_pilot"))
    ap.add_argument("--system", default=SYSTEM); ap.add_argument("--max-new-tokens", type=int, default=3000)
    ap.add_argument("--seed", type=int, default=20261216); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out-raw", default=str(OUT_RAW)); ap.add_argument("--out-template", default=str(OUT_TPL))
    ap.add_argument("--out-map", default=str(OUT_MAP)); ap.add_argument("--out-pre", default=str(OUT_PRE))
    a = ap.parse_args()
    if a.selftest: return selftest()
    if not a.gen: ap.error("--gen or --selftest required")
    generate(a); return 0


if __name__ == "__main__":
    raise SystemExit(main())
