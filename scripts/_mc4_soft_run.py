# -*- coding: utf-8 -*-
"""软层臂执行器：对每张候选表跑一个臂（rule / rand / deepseek 等），冻结提示。

- rule：按表内隐藏 `_score` 取前 10（代码基线）；
- rand：随机 10（安慰剂，seed=table_hash）；
- deepseek：同一 prompt、temperature=0、max_tokens=6000；无效 JSON 只重试 1 次（计入 T）。
输出 logs/tmp/_mc4/_soft_runs.jsonl（可续跑：已存在的 (date,set,arm) 跳过，--force 重跑；
评测端按 (date,set,arm) 保留最后一条）。
⛔ 不改答案、不人筛；契约失败照记。
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import pathlib
import random
import re
import sys
import threading
import time
import urllib.request

sys.path.insert(0, r"C:/Users/<USER>\finagent")

TABLES = pathlib.Path("logs/tmp/_mc4/_soft_tables")
OUT = pathlib.Path("logs/tmp/_mc4/_soft_runs.jsonl")
MODEL = "deepseek-flash"
SYSTEM = "你是严格的 JSON 输出器；只输出一个 JSON 对象，不解释。"
LOCK = threading.Lock()


def _key() -> str:
    if os.environ.get("DEEPSEEK_API_KEY"):
        return os.environ["DEEPSEEK_API_KEY"]
    p = pathlib.Path(r"C:/Users/<USER>\finagent\.env")
    if p.exists():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("DEEPSEEK_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def call_deepseek(prompt: str, key: str) -> tuple[str, dict]:
    body = json.dumps({"model": MODEL,
                       "messages": [{"role": "system", "content": SYSTEM},
                                    {"role": "user", "content": prompt}],
                       "max_tokens": 8192, "temperature": 0.0}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
                                 data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=300) as r:
        j = json.loads(r.read().decode("utf-8", "replace"))
    ch = (j.get("choices") or [{}])[0]
    return (ch.get("message") or {}).get("content") or "", (j.get("usage") or {})


def extract_json(text: str):
    if not text:
        return None
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def validate(obj, anons: set[str]) -> tuple[list[str], str]:
    if not isinstance(obj, dict):
        return [], "not_object"
    picks = obj.get("picks")
    if not isinstance(picks, list):
        return [], "no_picks"
    picks = [str(x).strip().upper() for x in picks]
    if len(picks) != 10:
        return [], f"n={len(picks)}"
    if len(set(picks)) != 10:
        return [], "dup"
    bad = [x for x in picks if x not in anons]
    if bad:
        return [], f"bad={bad[:3]}"
    return picks, "ok"


def run_task(rec: dict, arm: str, key: str) -> dict:
    d, s = rec["date"], rec["set"]
    anons = {r["anon"] for r in rec["rows"]}
    t0 = time.time()
    raw, valid, reason, picks, usage, retries = "", False, "", [], {}, 0
    if arm == "rule":
        rows = sorted(rec["rows"], key=lambda r: -(r.get("_score") or -9))
        picks = [r["anon"] for r in rows[:10]]
        valid, reason = True, "ok"
    elif arm == "rand":
        seed = int(hashlib.sha256((rec["table_hash"] + "rand").encode()
                                  ).hexdigest()[:8], 16)
        picks = random.Random(seed).sample(sorted(anons), 10)
        valid, reason = True, "ok"
    elif arm == "deepseek":
        if not key:
            reason = "no_key"
        else:
            for attempt in range(2):
                if attempt:
                    retries += 1
                try:
                    raw, usage = call_deepseek(rec["prompt"], key)
                except Exception as e:  # noqa: BLE001
                    reason = f"api:{type(e).__name__}"
                    continue
                picks, reason = validate(extract_json(raw), anons)
                if picks:
                    valid = True
                    break
    else:
        reason = "arm_not_implemented"
    return {"date": d, "set": s, "arm": arm, "picks": picks, "valid": valid,
            "reason": reason, "retries": retries,
            "prompt_hash": rec["prompt_hash"], "table_hash": rec["table_hash"],
            "raw": raw[:6000], "usage": usage,
            "latency_s": round(time.time() - t0, 2),
            "at": time.strftime("%Y-%m-%dT%H:%M:%S")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", default="rule,rand,deepseek")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--only-invalid", action="store_true")
    a = ap.parse_args()
    arms = [x.strip() for x in a.arms.split(",") if x.strip()]
    tables = (sorted(TABLES.glob("*_F.json")) + sorted(TABLES.glob("*_R.json"))
              + sorted(TABLES.glob("*_W.json")))
    if a.limit:
        tables = tables[:a.limit]
    done = set()
    if OUT.exists() and not a.force:
        for line in OUT.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                done.add((r["date"], r["set"], r["arm"]))
            except Exception:
                pass
    key = _key()
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in tables]
    print(f"tables={len(recs)} arms={arms} key_len={len(key)} done={len(done)} "
          f"workers={a.workers}", flush=True)

    def write(line: dict):
        with LOCK:
            with OUT.open("a", encoding="utf-8") as f:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
        print(f"{line['date']} {line['set']} {line['arm']:8s} valid={line['valid']} "
              f"reason={line['reason']} n={len(line['picks'])} "
              f"{line['latency_s']}s", flush=True)

    # 只重跑无效项（同 key 已有 valid 的跳过）
    for arm in arms:
        if a.only_invalid:
            inv = set()
            if OUT.exists():
                for line in OUT.read_text(encoding="utf-8").splitlines():
                    try:
                        r = json.loads(line)
                        if r.get("arm") == arm and not r.get("valid"):
                            inv.add((r["date"], r["set"]))
                    except Exception:
                        pass
            todo = [r for r in recs if (r["date"], r["set"]) in inv]
        else:
            todo = [r for r in recs if (r["date"], r["set"], arm) not in done]
        if not todo:
            continue
        if arm in ("rule", "rand"):
            for rec in todo:
                write(run_task(rec, arm, key))
        else:
            with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
                futs = {ex.submit(run_task, rec, arm, key): rec for rec in todo}
                for fu in cf.as_completed(futs):
                    try:
                        write(fu.result())
                    except Exception as e:  # noqa: BLE001
                        print("WORKER_ERR", type(e).__name__, e, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
