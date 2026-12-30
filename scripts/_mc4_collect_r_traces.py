# -*- coding: utf-8 -*-
"""采集 R1–R4（可复算金融计算）的**全量老师推理轨迹**：reasoning_content + content。

源：logs/tmp/_mc4/_teacher_reasoning_20261022/targets_full.jsonl（2300 条，带 gold 与 prompt）。
分层抽样（默认每型 30 条），DeepSeek temperature=0，max_tokens=6000；
输出 logs/tmp/_mc4/_trace_r_20261212.jsonl（幂等：已有 id 跳过）。
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import pathlib
import threading
import time
import urllib.request

SRC = pathlib.Path("logs/tmp/_mc4/_teacher_reasoning_20261022/targets_full.jsonl")
OUT = pathlib.Path("logs/tmp/_mc4/_trace_r_20261212.jsonl")
MODEL = "deepseek-flash"
SYSTEM = "你是严谨的金融计算助手。只依据题面事实包计算，按题面要求输出 JSON，不解释。"
LOCK = threading.Lock()


def key() -> str:
    if os.environ.get("DEEPSEEK_API_KEY"):
        return os.environ["DEEPSEEK_API_KEY"]
    p = pathlib.Path(r"C:/Users/<USER>\finagent\.env")
    if p.exists():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("DEEPSEEK_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def call(prompt: str, k: str):
    body = json.dumps({"model": MODEL,
                       "messages": [{"role": "system", "content": SYSTEM},
                                    {"role": "user", "content": prompt}],
                       "max_tokens": 6000, "temperature": 0.0}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions",
                                 data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + k})
    with urllib.request.urlopen(req, timeout=300) as r:
        j = json.loads(r.read().decode("utf-8", "replace"))
    m = ((j.get("choices") or [{}])[0].get("message") or {})
    return (m.get("reasoning_content") or ""), (m.get("content") or ""), (j.get("usage") or {})


def run_one(rec: dict, k: str) -> dict:
    t0 = time.time()
    rz, ct, usage = "", "", {}
    for attempt in range(2):
        try:
            rz, ct, usage = call(rec["prompt"], k)
            break
        except Exception as e:  # noqa: BLE001
            if attempt:
                return {**rec, "reasoning": "", "content": "", "error": type(e).__name__,
                        "latency_s": round(time.time() - t0, 2)}
    return {"id": rec["id"], "type_r": rec["type_r"], "gold": rec["gold"],
            "prompt": rec["prompt"],
            "prompt_hash": hashlib.sha256(rec["prompt"].encode()).hexdigest()[:16],
            "reasoning": rz, "content": ct, "usage": usage,
            "latency_s": round(time.time() - t0, 2),
            "at": time.strftime("%Y-%m-%dT%H:%M:%S")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-type", type=int, default=30)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    rows = [json.loads(l) for l in SRC.read_text(encoding="utf-8").splitlines() if l.strip()]
    by = {}
    for r in rows:
        by.setdefault(r["type_r"], []).append(r)
    sample = []
    for t in sorted(by):
        sample.extend(by[t][:a.per_type])
    done = set()
    if OUT.exists():
        for l in OUT.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(l)["id"])
            except Exception:
                pass
    todo = [r for r in sample if r["id"] not in done]
    k = key()
    print(f"sample={len(sample)} todo={len(todo)} key_len={len(k)}", flush=True)
    with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
        for fu in cf.as_completed([ex.submit(run_one, r, k) for r in todo]):
            rec = fu.result()
            with LOCK:
                with OUT.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            nrz = len(rec.get("reasoning") or "")
            print(rec["id"], rec.get("type_r"), "reasoning_chars", nrz,
                  rec.get("error", ""), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
