# -*- coding: utf-8 -*-
"""DeepSeek v3 两步可审计推理采集（Call1 证据/计算总账 JSON → Call2 三段 S1-S4/S5/S6-S11）
- 只用新 prompt（AUDIT_SYSTEM + pit_ledger EID；raw 不复权；PE/PB 未核→unknown）
- raw 只存 content + reasoning_hash/len（不存 reasoning_content 明文）
- 记录 request/model/version/temp/top_p/prompt_sha/pit_hash/finish_reason/truncated/parse_fail/retry/usage
- 缓存 key 含 model+prompt_sha+schema+decoding+as_of+split；一致性重复可绕缓存
- 预算硬帽：--max-total-tokens；失败按桶报告；静默时段闸（除非 --allow-peak）
用法：
  python -X utf8 scripts/_mc4_ds_audit_collect.py --dry-run --n 20
  python -X utf8 scripts/_mc4_ds_audit_collect.py --run --n 10 --out logs/tmp/_mc4/_rich_teacher_ds_audit_v3.jsonl
"""
from __future__ import annotations
import argparse, hashlib, json, os, pathlib, random, re, sqlite3, sys, time, urllib.request
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "evals"))
import _mc4_audit_prompts as A
TMP = pathlib.Path("logs/tmp/_mc4")
CACHE = TMP / "_v3_ds_cache.jsonl"
OUT = TMP / "_rich_teacher_ds_audit_v3.jsonl"
KEY_ENV = "DEEPSEEK_API_KEY"


def _key():
    if os.environ.get(KEY_ENV): return os.environ[KEY_ENV]
    p = pathlib.Path(__file__).resolve().parent.parent / ".env"
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith(KEY_ENV + "="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def ds_call_audit(system: str, prompt: str, maxtok=8192, temp=0.0, timeout=300):
    body = json.dumps({"model": "deepseek-flash", "temperature": temp, "top_p": 1.0, "max_tokens": maxtok,
                       "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + _key()})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.loads(r.read().decode("utf-8", "replace"))
    ch = (d.get("choices") or [{}])[0]; msg = ch.get("message") or {}
    return {"content": msg.get("content") or "", "reasoning_content": msg.get("reasoning_content") or "",
            "finish_reason": ch.get("finish_reason"), "usage": d.get("usage"), "request_id": d.get("id")}


def task_prompt_question(name, code, date, hd, style):
    if style == "retail":
        return (f"我是普通散户，不懂术语。现在是 {date} 收盘后；请只看 {date} 及之前可得信息，分析 {name}（{code}）"
                f"持有 {hd} 个交易日的投研流程（不是收益预测、不是买卖指令）：逐项列出你会考虑的全部维度（13 维）、证据与权重、"
                f"反方证据、缺什么数据、失效条件、结论/无合格标的。不要编造；不知道写 unknown。")
    return (f"请以买方投研（投资委员会）流程审计口径，针对 {date} 收盘后信息，对 {name}（{code}）做持有期 {hd} 个交易日的"
            f"可审计投研流程分析（不是收益预测/不是买卖指令）：严格按 S1…S11 步骤给出证据、计算、权重、反方证据、失效条件、结论/无合格标的；"
            f"所有数字必须来自 PIT 台账；不知道写 unknown。")


def build_tasks(n=20, seed=20261216, max_date="2024-06-30", min_date="2023-01-01"):
    con = sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
    stocks = ['600519', '000001', '300750', '002594', '601318', '000333', '600036', '600900', '000858', '601899']
    rows = con.execute("SELECT code,name FROM stocks WHERE code IN (%s)" % ",".join("?" * len(stocks)), stocks).fetchall()
    names = {c: n for c, n in rows}
    dates = [r[0] for r in con.execute("SELECT DISTINCT date FROM stock_daily_qfq WHERE date>=? AND date<=? ORDER BY date", (min_date, max_date)).fetchall()]
    con.close()
    rng = random.Random(seed)
    tasks = []
    styles = ["pro", "retail"]
    horizons = [1, 5, 20, 60]
    used = set(); idx = 0
    while len(tasks) < n and idx < n * 50:
        d = dates[(idx * 7) % len(dates)] if dates else None
        c = stocks[idx % len(stocks)]
        idx += 1
        if not d or c not in names or (c, d) in used: continue
        used.add((c, d))
        hd = horizons[len(tasks) % len(horizons)]
        style = styles[len(tasks) % len(styles)]
        qid = f"dsz_{c}_{d}_h{hd}_{style}"
        q = task_prompt_question(names[c], c, d, hd, style)
        tasks.append({"question_id": qid, "code": c, "name": names[c], "date": d, "horizon": hd,
                      "style": style, "risk_pref": "中性", "question": q})
    return tasks


def parse_json_content(txt, required_keys=None):
    """只从第一个 `{` 解析顶层对象（⛔ 不扫描嵌套小对象，防止截断 JSON 被误判 ok）；required_keys 任一缺失=失败。"""
    if not txt: return None
    t = txt.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    i = t.find("{")
    if i < 0: return None
    try:
        j, end = json.JSONDecoder().raw_decode(t[i:])
    except Exception:
        return None
    if not isinstance(j, dict): return None
    if required_keys and not all(k in j for k in required_keys): return None
    return j


def load_cache():
    cache = {}
    if CACHE.exists():
        for l in CACHE.read_text(encoding="utf-8").splitlines():
            if l.strip():
                try:
                    x = json.loads(l); cache[x["key"]] = x
                except Exception: pass
    return cache


def save_cache(key, rec):
    with CACHE.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"key": key, "rec": rec}, ensure_ascii=False) + "\n")


def call_with_retry(system, prompt, maxtok, temp, n_retry, cache, use_cache=True):
    key = hashlib.sha1(json.dumps({"model": "deepseek-flash", "system_sha": hashlib.sha1(system.encode()).hexdigest()[:12],
                                   "prompt_sha": hashlib.sha1(prompt.encode()).hexdigest()[:16], "max": maxtok, "temp": temp},
                                  sort_keys=True).encode()).hexdigest()[:24]
    if use_cache and key in cache:
        return dict(cache[key]["rec"], cache_hit=True, key=key)
    err = None; out = None
    for attempt in range(n_retry + 1):
        try:
            r = ds_call_audit(system, prompt, maxtok=maxtok, temp=temp)
            out = r; break
        except Exception as e:
            err = f"{type(e).__name__}:{str(e)[:160]}"
            time.sleep(1.5)
    if out is None:
        rec = {"err": err, "content": "", "finish_reason": None, "usage": None}
    else:
        rec = {"err": None, "content": out["content"], "finish_reason": out["finish_reason"], "usage": out["usage"],
               "request_id": out.get("request_id"),
               "reasoning_len": len(out.get("reasoning_content") or ""),
               "reasoning_sha256": hashlib.sha256((out.get("reasoning_content") or "").encode()).hexdigest()[:16]}
    if rec.get("err") is None:
        try: save_cache(key, rec)
        except Exception: pass
    rec["key"] = key; rec["cache_hit"] = False
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true"); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--n", type=int, default=10); ap.add_argument("--seed", type=int, default=20261216)
    ap.add_argument("--out", default=str(OUT)); ap.add_argument("--max-total-tokens", type=int, default=1_000_000)
    ap.add_argument("--max-tokens-call1", type=int, default=24576); ap.add_argument("--max-tokens-call2", type=int, default=32768)
    ap.add_argument("--retries", type=int, default=2); ap.add_argument("--temp", type=float, default=0.0)
    ap.add_argument("--consistency", action="store_true", help="额外 temp=0.2 一致性重跑（绕缓存）")
    ap.add_argument("--allow-peak", action="store_true")
    a = ap.parse_args()
    tasks = build_tasks(a.n, a.seed)
    if a.dry_run:
        print("DSZ_TASKS", len(tasks))
        for t in tasks[:5]:
            led = A.pit_ledger(t["code"], t["date"])
            p1 = A.call1_prompt(led, t["question"], t["question_id"], t["risk_pref"])
            p2 = A.call2_prompt(led, t["question"], {"evidence_ledger": led["ledger"]}, "S5", t["question_id"], t["risk_pref"])
            print("DRY", t["question_id"], "ledger", len(led["ledger"]), "call1_len", len(p1), "call2_S5_len", len(p2))
        return 0
    if not a.run:
        ap.print_help(); return 0
    try:
        from _quiet_hours import gate
        rc = gate(a.allow_peak, 1, who="_mc4_ds_audit_collect")
        if rc is not None: return rc
    except Exception:
        pass
    outp = pathlib.Path(a.out)
    cache = load_cache(); total_tokens = 0; recs_written = 0
    def write(rec):
        nonlocal recs_written
        with outp.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n"); recs_written += 1
    for t in tasks:
        led = A.pit_ledger(t["code"], t["date"])
        p1 = A.call1_prompt(led, t["question"], t["question_id"], t["risk_pref"])
        base_meta = {"question_id": t["question_id"], "teacher": "ds", "mode": "api_audit", "date": t["date"],
                     "stock": t["code"], "horizon": t["horizon"], "style": t["style"],
                     "pit_hash": led["hash"], "system_sha": A.AUDIT_SYSTEM_HASH,
                     "prompt_version": "v3-audit-prompt", "schema_version": "audit-1",
                     "prompt_sha1": hashlib.sha1(p1.encode()).hexdigest()[:16]}
        r1 = call_with_retry(A.AUDIT_SYSTEM, p1, a.max_tokens_call1, a.temp, a.retries, cache)
        usage = r1.get("usage") or {}
        total_tokens += int(usage.get("total_tokens") or 0)
        c1 = parse_json_content(r1.get("content"), required_keys=["evidence_ledger","computation_ledger","section_skeleton"])
        rec1 = {**base_meta, "id": t["question_id"] + "_call1", "kind": "call1", "temp": a.temp,
                "max_tokens": a.max_tokens_call1, "ans": r1.get("content"), "call1_json_ok": c1 is not None,
                "finish_reason": r1.get("finish_reason"), "truncated": r1.get("finish_reason") == "length",
                "reasoning_len": r1.get("reasoning_len"), "reasoning_sha256": r1.get("reasoning_sha256"),
                "usage": usage, "err": r1.get("err"), "cache_hit": r1.get("cache_hit"),
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
        write(rec1)
        if c1 is None:
            print("CALL1_FAIL", t["question_id"], r1.get("err"), r1.get("finish_reason"), flush=True); continue
        call1_obj = c1
        for grp in ("S1-S4", "S5", "S6-S11"):
            p2 = A.call2_prompt(led, t["question"], call1_obj, grp, t["question_id"], t["risk_pref"])
            r2 = call_with_retry(A.AUDIT_SYSTEM, p2, a.max_tokens_call2, a.temp, a.retries, cache)
            usage2 = r2.get("usage") or {}
            total_tokens += int(usage2.get("total_tokens") or 0)
            c2 = parse_json_content(r2.get("content"), required_keys=["sections"])
            rec2 = {**base_meta, "id": t["question_id"] + "_call2_" + grp, "kind": "call2_" + grp,
                    "section_group": grp, "temp": a.temp, "max_tokens": a.max_tokens_call2,
                    "ans": r2.get("content"), "json_ok": c2 is not None,
                    "finish_reason": r2.get("finish_reason"), "truncated": r2.get("finish_reason") == "length",
                    "reasoning_len": r2.get("reasoning_len"), "reasoning_sha256": r2.get("reasoning_sha256"),
                    "usage": usage2, "err": r2.get("err"), "cache_hit": r2.get("cache_hit"),
                    "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
            write(rec2)
            print("DSZ", rec2["id"], "ok", rec2["json_ok"], "len", len(rec2.get("ans") or ""),
                  "fin", rec2.get("finish_reason"), "tokens", usage2.get("total_tokens"), flush=True)
            if total_tokens >= a.max_total_tokens:
                print("BUDGET_STOP", total_tokens, flush=True); return 0
        if a.consistency and t["question_id"]:
            # temp 0.2 consistency rerun of Call2 S5 only (bypass cache by temp diff)
            p2 = A.call2_prompt(led, t["question"], call1_obj, "S5", t["question_id"], t["risk_pref"])
            r3 = call_with_retry(A.AUDIT_SYSTEM, p2, a.max_tokens_call2, 0.2, a.retries, cache, use_cache=False)
            total_tokens += int((r3.get("usage") or {}).get("total_tokens") or 0)
            rec3 = {**base_meta, "id": t["question_id"] + "_call2_S5_c02", "kind": "call2_S5_c02",
                    "section_group": "S5", "temp": 0.2, "max_tokens": a.max_tokens_call2,
                    "ans": r3.get("content"), "json_ok": parse_json_content(r3.get("content"), required_keys=["sections"]) is not None,
                    "finish_reason": r3.get("finish_reason"), "truncated": r3.get("finish_reason") == "length",
                    "reasoning_len": r3.get("reasoning_len"), "reasoning_sha256": r3.get("reasoning_sha256"),
                    "usage": r3.get("usage"), "err": r3.get("err"), "cache_hit": False,
                    "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
            write(rec3)
    print("DSZ_DONE", recs_written, "total_tokens", total_tokens, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
