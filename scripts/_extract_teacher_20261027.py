# -*- coding: utf-8 -*-
"""第二能力面（抽取）· 老师基线：DeepSeek-Flash **三票多数**（Gate A2）。

⚠ prompt 由 `evals/run.py::build_prompt` **原样**生成 ⇒ 与学生臂用同一份题面（差异不来自 prompt）。
⚠ 评分由 `scripts/_extract_ruler_20261027.py::score` 执行（本面自己那把尺，理由见
  `logs/tmp/_mc4/extract_face_20261027/EXTRACT_SCORER_DECISION_20261027.md` §2）。
⚠ 只打印 key 长度，⛔ 不打印值。
⚠ 静默时段（工作日 09–12 / 14–18）不许跑；跑前在同一条命令里打 `date`。

用法：
  python -X utf8 scripts/_extract_teacher_20261027.py --pilot 5
  python -X utf8 scripts/_extract_teacher_20261027.py --all --workers 8
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import pathlib
import re
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

REPO = pathlib.Path(__file__).resolve().parents[1]
TASKS = REPO / "logs/tmp/_mc4/extract_face_20261027/tasks_extract_20261027.jsonl"
OUTDIR = REPO / "logs/tmp/_mc4/extract_face_20261027"
MODEL = "deepseek-flash"
TEMP = 0.7          # ⚠ 跑前定死，⛔ 不许看结果再调
VOTES = 3


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


sys.path.insert(0, str(REPO / "evals"))
import run as H          # noqa: E402  build_prompt / parse_json_reply / SYSTEM
R = _load("extract_ruler", REPO / "scripts/_extract_ruler_20261027.py")


def load_env():
    env = {}
    for line in (REPO / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
        if m:
            env[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return env


def ask(key: str, prompt: str, max_tokens: int = 4000) -> dict:
    """⚠ 2026-10-27 实伤：`deepseek-flash` **是推理模型** —— `reasoning_tokens` 计入 `max_tokens`。
    首轮 `max_tokens=1200` 时思维链吃掉全部预算、`content` 返回**空串**（实测 usage:
    completion_tokens=1200 / reasoning_tokens=1200 / content len=0），我却把 237 票判成「解析失败」
    ⇒ **那是量具缺陷，不是老师能力**（准则：FAILED ≠ 对象坏了）。4000 档实测 finish=stop。
    本函数返回**整个 message 现场**（⛔ 只回 content —— 那会把「空回答」与「答错」混成一类）。
    """
    body = {"model": MODEL, "max_tokens": max_tokens, "temperature": TEMP,
            "messages": [{"role": "system", "content": H.SYSTEM},
                         {"role": "user", "content": prompt}]}
    req = urllib.request.Request(
        "https://api.deepseek.com/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=600) as r:
        resp = json.loads(r.read().decode())
    ch = resp["choices"][0]
    u = resp.get("usage") or {}
    return {"content": ch["message"].get("content") or "",
            "reasoning_tokens": (u.get("completion_tokens_details") or {}).get("reasoning_tokens"),
            "finish": ch.get("finish_reason"), "completion_tokens": u.get("completion_tokens")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--max-tokens", type=int, default=4000)
    a = ap.parse_args()

    tasks = [json.loads(l) for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.pilot:
        tasks = tasks[:a.pilot]
    if not a.pilot and not a.all:
        print("用法：--pilot N | --all")
        return 2

    env = load_env()
    key = env.get("DEEPSEEK_API_KEY", "")
    print("date=%s  model=%s  temp=%.1f  votes=%d  n_tasks=%d  workers=%d  key_len=%d"
          % (time.strftime("%Y-%m-%d %H:%M:%S"), MODEL, TEMP, VOTES, len(tasks), a.workers, len(key)))
    if not key:
        print("⛔ 没有 DEEPSEEK_API_KEY")
        return 2

    lock = threading.Lock()
    done = [0]
    t0 = time.time()
    results = []

    def work(t):
        prompt = H.build_prompt(t)
        gold = t["criteria"]["fields"]
        # ⚠ 子串判据的对象是**模型看到的那份正文**（题面里的），⛔ 不是 build_prompt 拼出来的整串
        doc = t["input"].split("=== 公告正文 ===\n", 1)[-1]
        votes = []
        for _ in range(VOTES):
            try:
                r = ask(key, prompt, a.max_tokens)
            except Exception as e:
                votes.append({"ok": False, "why": {"_调用": "%s: %s" % (type(e).__name__, e)},
                              "cand": None, "raw": None, "finish": None})
                continue
            raw = r["content"]
            cand = H.parse_json_reply(raw)
            if cand is not None:
                ok, why = R.score(gold, cand, doc)
            elif not raw.strip():
                ok, why = False, {"_空回答": "finish=%s reasoning_tokens=%s（⛔ 不算「答错」，要单列）"
                                  % (r["finish"], r["reasoning_tokens"])}
            else:
                ok, why = False, {"_解析": "回复不是 JSON"}
            votes.append({"ok": ok, "why": why, "cand": cand, "raw": raw[:1500],
                          "finish": r["finish"], "reasoning_tokens": r["reasoning_tokens"]})
        n_ok = sum(v["ok"] for v in votes)
        with lock:
            done[0] += 1
            if done[0] % 25 == 0 or done[0] == len(tasks):
                el = time.time() - t0
                print("  %d/%d  %.0fs  (%.2f s/题)" % (done[0], len(tasks), el, el / done[0]), flush=True)
        return {"id": t["id"], "doc_symbol": t["doc"]["symbol"], "n_ok": n_ok,
                "pass": n_ok >= 2, "votes": votes}

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        results = list(ex.map(work, tasks))
    results.sort(key=lambda r: r["id"])

    el = time.time() - t0
    npass = sum(r["pass"] for r in results)
    unparsed = sum(1 for r in results for v in r["votes"]
                   if v["cand"] is None and (v.get("raw") or "").strip())
    empty = sum(1 for r in results for v in r["votes"]
                if v["cand"] is None and not (v.get("raw") or "").strip())
    print()
    print("★ 老师 3 票多数：%d/%d = %.1f%%  ·  用时 %.0fs  ·  解析失败 %d / 空回答 %d（分母 %d 票）"
          % (npass, len(results), 100 * npass / len(results), el, unparsed, empty, len(results) * VOTES))
    agree = collections.Counter(r["n_ok"] for r in results)
    print("  票型分布（3票里有几票判过）:", dict(sorted(agree.items())))

    if a.all:
        out = OUTDIR / "teacher_extract_votes_v2_20261027.json"
        payload = {"_what": "DeepSeek-Flash 三票（temp=0.7）在抽取面的逐票判决",
                   "_model": MODEL, "_temp": TEMP, "_votes": VOTES,
                   "_tasks_sha256": __import__("hashlib").sha256(TASKS.read_bytes()).hexdigest(),
                   "_prompt_builder": "evals/run.py::build_prompt（原样）",
                   "_scorer": "scripts/_extract_ruler_20261027.py::score",
                   "_generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                   "n_tasks": len(results), "n_pass_majority": npass, "elapsed_s": round(el, 1),
                   "per_task": results}
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print("落盘:", out.name, out.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
