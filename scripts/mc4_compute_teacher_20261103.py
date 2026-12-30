# -*- coding: utf-8 -*-
"""老师在 `mc4_compute_v1` 上的读数（只报余量，⛔ 不出判决词）。

预注册：`docs/research/marathon-20261103/PREREG-DOSE-COMPUTE-20261103.md` §6
⛔ 本件不改任何冻结件；只读题面、只调 API（谷时、过 `_quiet_hours.gate`）。

    python -X utf8 scripts/mc4_compute_teacher_20261103.py --workers 8
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "evals"))

from _quiet_hours import gate, peak_now                    # noqa: E402
from run import SYSTEM, build_prompt, parse_json_reply, SCORERS   # noqa: E402

MODEL = "deepseek-flash"
MAXTOK = 8192
TASKS = REPO / "evals/frozen/mc4_compute_v1/tasks.jsonl"


def _key() -> str:
    env = {}
    for line in (REPO / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
        if m:
            env[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return env.get("DEEPSEEK_API_KEY", "")


def ask(key: str, prompt: str, timeout: int = 600) -> dict:
    body = {"model": MODEL, "max_tokens": MAXTOK, "temperature": 0.0,
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": prompt}]}
    req = urllib.request.Request(
        "https://api.deepseek.com/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def one(task: dict, key: str) -> dict:
    rec = {"id": task["id"], "agg": task["slots"]["agg"], "code": task["slots"]["code"]}
    try:
        j = ask(key, build_prompt(task))
        raw = j["choices"][0]["message"].get("content") or ""
        u = j.get("usage") or {}
    except Exception as e:                                    # noqa: BLE001
        rec.update({"ok": False, "why": "调用异常 %s" % type(e).__name__,
                    "finish_reason": None, "stage": "api_err"})
        return rec
    rec.update({"raw": raw, "finish_reason": j["choices"][0].get("finish_reason") or "",
                "prompt_tokens": u.get("prompt_tokens"),
                "completion_tokens": u.get("completion_tokens"),
                "reasoning_tokens": (u.get("completion_tokens_details") or {}).get("reasoning_tokens")})
    resp = parse_json_reply(raw)
    if resp is None:
        rec.update({"ok": False, "why": "不是 JSON 对象", "stage": "parse_err"})
        return rec
    ok, why = SCORERS["extract"](resp, task["criteria"])       # ⭐ 官方判分器
    rec.update({"ok": bool(ok), "why": why, "answer": (resp.get("fields") or {}).get("answer"),
                "stage": "ok"})
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", default=str(REPO / "logs/tmp/_mc4/mc4_compute_v1_teacher.json"))
    a = ap.parse_args()

    key = _key()
    print("key_len =", len(key), " (⛔ 不打印值)")
    if not key:
        print("⛔ 没有 key")
        return 2
    tasks = [json.loads(x) for x in TASKS.read_text(encoding="utf-8").splitlines() if x.strip()]
    if a.limit:
        tasks = tasks[:a.limit]
    pk = peak_now()
    print("peak_now =", pk, "| 题数 =", len(tasks))
    if gate(allow_peak=False, calls=len(tasks), who="mc4_compute_v1_teacher") is not None:
        print("⛔ 静默时段闸拒绝 —— 不跑")
        return 2

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        recs = list(ex.map(lambda t: one(t, key), tasks))

    n = len(recs)
    okn = sum(1 for r in recs if r.get("ok") is True)
    fr = Counter(r.get("finish_reason") or "None" for r in recs)
    print("总分 %d/%d = %.2f%%" % (okn, n, 100 * okn / max(n, 1)))
    print("finish:", dict(fr))
    by = {}
    for r in recs:
        d = by.setdefault(r["agg"], [0, 0])
        d[0] += 1
        d[1] += 1 if r.get("ok") is True else 0
    for k in sorted(by):
        c, o = by[k]
        print("  %-10s %3d/%3d = %5.1f%%" % (k, o, c, 100 * o / c))
    tok = [r.get("completion_tokens") or 0 for r in recs]
    ptok = [r.get("prompt_tokens") or 0 for r in recs]
    print("prompt_tokens 均值 %.0f · completion 均值 %.0f · 每答对 completion %.1f"
          % (sum(ptok) / n, sum(tok) / n, sum(tok) / max(okn, 1)))

    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "meta": {"ruler": "mc4_compute_v1", "side": "teacher", "model": MODEL,
                 "max_tokens": MAXTOK, "temperature": 0.0, "n": n, "peak_now": pk,
                 "gated": True, "acc": okn / max(n, 1), "finish_reasons": dict(fr),
                 "prereg": "docs/research/marathon-20261103/PREREG-DOSE-COMPUTE-20261103.md §6"},
        "recs": recs}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("→", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
