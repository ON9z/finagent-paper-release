# -*- coding: utf-8 -*-
"""**老师 · 滑窗协议**（DeepSeek-Flash 三票，temp=0.7）—— 与 D0/D1 同一批窗、同一份题面。

为什么要跑：`老师 49/96 = 51.0%` 是**单次全文**口径，而 D0/D1 是**滑窗**口径。
两个数直接比 = 协议差被算进了能力差。要让「超越老师」这句话站得住，老师也必须在**同一协议**下量一次。

⛔ 本件**只采不判**：
  - 题面/窗逐字复用学生侧（`split_doc / windows_of / window_task` + `evals/run.py::build_prompt`）
  - 抽样逐字复用学生侧（`sorted(Random(seed).sample(range(len(plan)), n))` —— 实测与 D0 产物 **96 个 id 同序**）
  - 判决规则也不另造：**每一票 = 一次完整的滑窗作答**，跨窗聚合后用尺判；题级 = **3 票里 ≥2 票过**
    （= 老师全文基线 `--all` 的 `pass = n_ok >= 2`，同一把尺子，⛔ 不是新的集成规则）。
    ⚠ 我原本想「逐窗逐字段取多数票」，那会**同时改变两件事**（窗口 + 字段级集成）⇒ 已弃。

⚠ 静默时段（工作日 09–12 / 14–18）不跑；启动时同一条命令打 `date`。⚠ 只打印 key 长度，⛔ 不打印值。

用法：
  python -X utf8 scripts/_r2_window_teacher_20261028.py --limit 20 --workers 8   # 先量成本
  python -X utf8 scripts/_r2_window_teacher_20261028.py --all --workers 8
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

REPO = pathlib.Path(__file__).resolve().parents[1]
FACE = REPO / "logs/tmp/_mc4/extract_face_20261027"
TASKS = FACE / "tasks_extract_20261027.jsonl"
OUT = FACE / "window_teacher_geo120-280-220_20261028.jsonl"
VOTES = 3          # = `_extract_teacher_20261027.VOTES`（同一条老师基线）
TEMP = 0.7         # = 同上，⛔ 换温度 = 换老师


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只跑抽样后的前 N 题（量成本用；⛔ 不是按文件序）")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--sample", type=int, default=96)
    ap.add_argument("--seed", type=int, default=20261019)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--max-tokens", type=int, default=4000)
    a = ap.parse_args()
    if not a.limit and not a.all:
        print("用法：--limit N（试点）| --all（全量 96 题）")
        return 2

    print("date=%s  model=deepseek-flash  temp=%.1f  votes=%d  workers=%d"
          % (time.strftime("%Y-%m-%d %H:%M:%S"), TEMP, VOTES, a.workers), flush=True)

    T = _load("_teach", REPO / "scripts/_extract_teacher_20261027.py")
    W = _load("_win", REPO / "scripts/_r2_window_student_20261027.py")
    H = T.H                       # = evals/run.py（build_prompt / parse_json_reply / SYSTEM）

    env = T.load_env()
    key = env.get("DEEPSEEK_API_KEY", "")
    print("key_len=%d" % len(key), flush=True)
    if not key:
        print("⛔ 没有 DEEPSEEK_API_KEY")
        return 2

    tasks = [json.loads(l) for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()]
    plan = []
    for t in tasks:
        _, body = W.split_doc(t["input"])
        plan.append((t, W.windows_of(body)))
    if a.sample:
        # ⛔ 与 `_r2_window_student_20261027.main()` **同一表达式**（实测 = D0 产物 96 个 id 同序）
        idx = sorted(random.Random(a.seed).sample(range(len(plan)), a.sample))
        plan = [plan[i] for i in idx]
    if a.limit:
        plan = plan[:a.limit]
    n_win = sum(len(w) for _, w in plan)
    print("[计划] %d 题 ⇒ %d 窗 × %d 票 = %d 次调用（seed=%d）"
          % (len(plan), n_win, VOTES, n_win * VOTES, a.seed), flush=True)

    done = set()
    if OUT.exists():
        for line in OUT.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                done.add((r["id"], r["wi"], r["vote"]))
        print("[断点] 已有 %d 条（窗×票）" % len(done), flush=True)

    jobs = []
    for t, wins in plan:
        for wi, win in enumerate(wins):
            if all((t["id"], wi, v) in done for v in range(VOTES)):
                continue
            prompt = H.build_prompt(W.window_task(t, win))
            for v in range(VOTES):
                if (t["id"], wi, v) not in done:
                    jobs.append((t["id"], wi, v, len(wins), prompt))
    print("[要做] %d 次调用" % len(jobs), flush=True)

    lock = threading.Lock()
    k_done = [0]
    t0 = time.time()

    def one(job):
        tid, wi, v, nw, prompt = job
        rec = {"id": tid, "wi": wi, "vote": v, "n_win": nw, "fields": None,
               "finish": None, "reasoning_tokens": None, "completion_tokens": None, "err": None}
        try:
            r = T.ask(key, prompt, a.max_tokens)      # ⚠ temp/max_tokens 在 T 里定死
            raw = r["content"]
            rec["finish"] = r["finish"]
            rec["reasoning_tokens"] = r["reasoning_tokens"]
            rec["completion_tokens"] = r["completion_tokens"]
            cand = H.parse_json_reply(raw)
            if cand is not None:
                rec["fields"] = cand
            elif not raw.strip():
                rec["err"] = "空回答 finish=%s rt=%s" % (r["finish"], r["reasoning_tokens"])
            else:
                rec["err"] = "非 JSON"
        except Exception as e:
            rec["err"] = "%s: %s" % (type(e).__name__, e)
        with lock:
            k_done[0] += 1
            if k_done[0] % 100 == 0:
                el = time.time() - t0
                print("  %d/%d  %.0fs  (%.2f s/调用)" % (k_done[0], len(jobs), el, el / k_done[0]), flush=True)
        return rec

    fout = open(OUT, "a", encoding="utf-8")
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for rec in ex.map(one, jobs):
            fout.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fout.flush()
    fout.close()
    el = time.time() - t0
    print("✅ 落盘 %s · 本次 %d 次调用 · %.0fs（%.2f s/调用 · %.2f s/窗）"
          % (OUT.name, len(jobs), el, el / max(1, len(jobs)), el / max(1, len(jobs) / VOTES)), flush=True)
    print("⚠ 判分不在本件：`scripts/_r2_window_teacher_agg_20261028.py`（3 票各自成一次完整作答 ⇒ 跨窗聚合 ⇒ 尺 ⇒ ≥2/3）", flush=True)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
