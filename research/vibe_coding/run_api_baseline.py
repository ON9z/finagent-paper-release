# -*- coding: utf-8 -*-
"""许愿式编程最小 API 基线（DeepSeek）：同一 specs 生成单页 index.html → 运行 eval_vibe 检查。

用法:
  python -X utf8 research/vibe_coding/run_api_baseline.py --limit 2 --tag deepseek_pilot
不打印 API key 值；输出到 research/vibe_coding/runs/<tag>/。
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
from eval_vibe import load_task, run_task  # noqa: E402


def _key() -> str:
    if os.environ.get("DEEPSEEK_API_KEY"):
        return os.environ["DEEPSEEK_API_KEY"]
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("DEEPSEEK_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def build_prompt(task: dict) -> str:
    reqs = "\n".join("- " + r for r in task.get("requirements", []))
    return f"""你是网页开发助手。请根据用户愿望实现一个可运行的单页 web 应用。
愿望：{task.get('wish')}
必须满足的用户可见要求：
{reqs}
交付：只输出一个完整、自包含的 index.html（内联 CSS 和 JavaScript；不要外部 CDN/网络请求；不要解释文字）。
输出必须是纯 HTML，以 <!doctype html> 或 <html 开头，以 </html> 结尾。"""


def call_api(prompt: str, key: str, model: str, max_tokens: int) -> tuple[str, dict]:
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}],
                       "temperature": 0.0, "max_tokens": max_tokens}).encode("utf-8")
    req = urllib.request.Request("https://api.deepseek.com/chat/completions", data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=300) as r:
        j = json.loads(r.read().decode("utf-8", "replace"))
    msg = (j.get("choices") or [{}])[0].get("message") or {}
    return (msg.get("content") or "").strip(), j.get("usage") or {}


def extract_html(text: str) -> str:
    m = re.search(r"```(?:html)?\s*(.*?)```", text, re.S | re.I)
    if m:
        text = m.group(1).strip()
    i = text.lower().find("<!doctype html")
    if i < 0:
        i = text.lower().find("<html")
    if i >= 0:
        text = text[i:]
    return text.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--task", default="")
    ap.add_argument("--tag", default="deepseek_pilot")
    ap.add_argument("--model", default="deepseek-v4-flash")
    ap.add_argument("--max-tokens", type=int, default=8000)
    a = ap.parse_args()
    key = _key()
    if not key:
        print("⛔ DEEPSEEK_API_KEY 未配置"); return 1
    tasks = [json.loads(l) for l in (HERE / "specs.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.task:
        tasks = [t for t in tasks if t["id"] == a.task]
    if a.limit:
        tasks = tasks[:a.limit]
    out_dir = HERE / "runs" / a.tag
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for t in tasks:
        t0 = time.time()
        d = out_dir / t["id"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "prompt.txt").write_text(build_prompt(t), encoding="utf-8")
        try:
            raw, usage = call_api(build_prompt(t), key, a.model, a.max_tokens)
        except Exception as e:  # noqa: BLE001
            rec = {"task_id": t["id"], "api_error": f"{type(e).__name__}: {str(e)[:200]}"}
            results.append(rec); print("API_ERR", rec, flush=True); continue
        html = extract_html(raw)
        (d / "raw.txt").write_text(raw, encoding="utf-8")
        (d / "index.html").write_text(html, encoding="utf-8")
        ev = run_task(d / "index.html", t)
        rec = {"task_id": t["id"], "pass": ev["pass"], "checks": ev["checks"],
               "console_errors": ev["console_errors"], "page_errors": ev["page_errors"],
               "elapsed_s": round(time.time() - t0, 2), "usage": usage}
        results.append(rec)
        print("TASK", json.dumps(rec, ensure_ascii=False), flush=True)
    summary = {"tag": a.tag, "model": a.model, "n": len(results),
               "pass_n": sum(1 for r in results if r.get("pass")),
               "results": results}
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("SUMMARY", json.dumps({"tag": a.tag, "n": len(results), "pass_n": summary["pass_n"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
