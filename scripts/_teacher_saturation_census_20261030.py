# -*- coding: utf-8 -*-
"""**老师饱和度普查** —— 按 §201.7 的新规则：任何候选面，先量老师在它上面落在哪个带，再决定建不建/训不训。

为什么需要这个件（今天的两个面各演示了一端）：
  · 旧抽取面：老师 52/96 = **54%**，但**被一个 30 行确定性函数支配** ⇒ 训练 = 在工具已有的地方重造工具
  · 财报数字面：老师 349/350 = **99.7%** ⇒ **饱和** ⇒ 天花板只剩 1 题，训练没有信号
⇒ 「超越老师」的瓶颈不是训练配方，是**找到老师没饱和、又不被工具支配的面**。
⇒ 本件把「先量老师」这一步变成一次命令，⛔ 不再是每次先建语料、先训练、再发现没信号。

## 它做什么
拿**任何** `tasks.jsonl`（有 `criteria.fields` 金标的），用 `evals/run.py::build_prompt` 生成**与训练同款**的题面，
问 `deepseek-flash`（T=0、1 次解码），用**确定性判据**（逐字段精确相等）算分，最后按 §201.7 给**处置建议**。

## 它⛔不做什么
- ⛔ 不改任何语料、⛔ 不训练、⛔ 不判「学生能不能学会」—— 只回答「老师在这个面上还有多少空间」。
- ⛔ 不把「老师低」当成「题目好」：老师低也可能是**我的题面契约没写清**（§201.7 的 <60% 那一行）。

用法：
  python -X utf8 scripts/_teacher_saturation_census_20261030.py --tasks <路径> --limit 24
  python -X utf8 scripts/_teacher_saturation_census_20261030.py --tasks <路径> --all --workers 8
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import pathlib
import re
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

REPO = pathlib.Path(__file__).resolve().parents[1]
MODEL = "deepseek-flash"
TEMP = 0.0
MAX_TOKENS = 4000          # ⚠ 推理模型：reasoning_tokens 计入 max_tokens（2026-10-27 实伤）
OUTDIR = REPO / "logs/tmp/_mc4/saturation_census_20261030"

sys.path.insert(0, str(REPO / "evals"))
import run as H          # noqa: E402


def load_env() -> dict:
    env = {}
    for line in (REPO / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)$", line)
        if m:
            env[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return env


def ask(key: str, prompt: str) -> dict:
    body = {"model": MODEL, "max_tokens": MAX_TOKENS, "temperature": TEMP,
            "messages": [{"role": "system", "content": H.SYSTEM},
                         {"role": "user", "content": prompt}]}
    req = urllib.request.Request(
        "https://api.deepseek.com/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.loads(r.read().decode())
    msg = (d.get("choices") or [{}])[0].get("message") or {}
    return {"content": msg.get("content") or "", "usage": d.get("usage") or {},
            "finish": (d.get("choices") or [{}])[0].get("finish_reason"), "dt": time.time() - t0}


def norm(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return round(float(v), 4)
    return re.sub(r"\s+", "", str(v))


def score(gold: dict, cand: dict) -> tuple[bool, dict]:
    why = {}
    for k, g in gold.items():
        c = (cand or {}).get(k)
        why[k] = "ok" if norm(c) == norm(g) else "≠(金标 %r 实得 %r)" % (g, c)
    return all(v == "ok" for v in why.values()), why


def verdict(pct: float) -> str:
    if pct >= 95:
        return "⛔ 关闭：老师饱和，天花板≈剩余 %d%%，无训练信号" % round(100 - pct)
    if pct >= 60:
        return "✅ 有信号：落在 60–85% 带 ⇒ 学生有可能超越"
    return "⚠ 先查**题面契约**（口径/枚举/格式写清没有）——⛔ 别先怪模型"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    tp = pathlib.Path(a.tasks)
    if not tp.is_absolute():
        tp = REPO / tp
    tasks = [json.loads(l) for l in tp.read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.limit:
        tasks = tasks[:a.limit]
    elif not a.all:
        print("用法：--limit N 或 --all"); return 2

    print("[时间] %s" % time.strftime("%Y-%m-%d %H:%M:%S"))
    print("[面] %s · %d 题 · type=%s" % (tp.name, len(tasks), tasks[0].get("type")))
    key = load_env().get("DEEPSEEK_API_KEY") or ""
    print("[key] len=%d（⛔ 不打印值）" % len(key))
    if not key:
        return 2

    OUTDIR.mkdir(parents=True, exist_ok=True)
    out = OUTDIR / ("%s_%s%s.jsonl" % (tp.parent.name, tp.name.replace(".jsonl", ""),
                                       "_limit%d" % a.limit if a.limit else "_all"))
    lock = threading.Lock()
    stats = {"ok": 0, "bad": 0, "err": 0, "in": 0, "out": 0}

    def work(t):
        try:
            r = ask(key, H.build_prompt(t))
        except Exception as e:
            with lock:
                stats["err"] += 1
            return {"id": t["id"], "error": str(e)[:200]}
        cand = H.parse_json_reply(r["content"])
        ok, why = score(t["criteria"]["fields"], (cand or {}).get("fields") or {})
        with lock:
            stats["ok" if ok else "bad"] += 1
            stats["in"] += r["usage"].get("prompt_tokens") or 0
            stats["out"] += r["usage"].get("completion_tokens") or 0
        return {"id": t["id"], "pass": ok, "why": why, "finish": r["finish"],
                "raw": r["content"][:1500], "dt": round(r["dt"], 2)}

    t0 = time.time()
    with out.open("w", encoding="utf-8") as fh, ThreadPoolExecutor(max_workers=a.workers) as ex:
        for i, res in enumerate(ex.map(work, tasks), 1):
            fh.write(json.dumps(res, ensure_ascii=False) + "\n")
            if i % 50 == 0:
                print("  %d/%d · ok %d · %.0fs" % (i, len(tasks), stats["ok"], time.time() - t0))

    n = len(tasks)
    pct = 100.0 * stats["ok"] / max(1, n)
    print("\n[结果] 对 %d · 错 %d · 异常 %d（⚠ 异常⛔算错）" % (stats["ok"], stats["bad"], stats["err"]))
    print("[成本] 输入 %d tok · 输出 %d tok · %.0fs · %.1f s/题"
          % (stats["in"], stats["out"], time.time() - t0, (time.time() - t0) / max(1, n)))
    print("[老师] %.1f%%（%d/%d）" % (pct, stats["ok"], n))
    print("[处置·§201.7] %s" % verdict(pct))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
