# -*- coding: utf-8 -*-
"""老师代理（DeepSeek，temp=0）：确认集 150 题，同证据贴题，单次运行，原文全存。

判分：代理最后一行「答案：<数值>」→ 按 2 位四舍五入后与代码金标**严格相等**；
另记 0.5% 宽容档（仅诊断）。⛔ 不调参、不重跑同题。
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import time
import urllib.request

TMP = pathlib.Path("logs/tmp/_mc4")
BAT = TMP / "_battery_confirm.jsonl"
PRE = TMP / "_battery_prereg_v1.json"
OUT = TMP / "_battery_proxy.jsonl"


def key() -> str:
    if os.environ.get("DEEPSEEK_API_KEY"):
        return os.environ["DEEPSEEK_API_KEY"]
    for line in pathlib.Path(".env").read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("DEEPSEEK_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def render(sources):
    return "\n".join(f"{s.get('table')} | code={s.get('code')} | date={s.get('date','')} | "
                     f"field={s.get('field','')} | value={s.get('value','')}" for s in sources)


def parse_final(ans: str):
    m = re.findall(r"答案\s*[:：]\s*(-?\d+(?:\.\d+)?)", ans or "")
    if m:
        return float(m[-1]), "answer_line"
    nums = [x for x in re.findall(r"-?\d+(?:\.\d+)?", ans or "") if not re.fullmatch(r"\d{6}", x)]
    if nums:
        return float(nums[-1]), "last_number"
    return None, "none"


def call(prompt: str, max_tokens: int = 32000) -> str:
    body = json.dumps({"model": "deepseek-flash", "temperature": 0.0, "max_tokens": max_tokens,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key()})
    with urllib.request.urlopen(req, timeout=180) as r:
        j = json.loads(r.read().decode("utf-8", "replace"))
    return ((j.get("choices") or [{}])[0].get("message") or {}).get("content") or ""


def main() -> int:
    pre = json.loads(PRE.read_text(encoding="utf-8"))
    h = hashlib.sha256(BAT.read_bytes()).hexdigest()
    if h != pre["sha256"]:
        raise SystemExit("⛔ 题集 hash 与预注册不符 ⇒ 不许跑")
    items = [json.loads(l) for l in BAT.read_text(encoding="utf-8").splitlines() if l.strip()]
    done = set()
    if OUT.exists():
        for l in OUT.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(l)["id"])
            except Exception:
                pass
    for it in items:
        if it["id"] in done:
            continue
        prompt = (f"请只依据下面给出的数据回答，不要使用其他来源。\n\n数据：\n{render(it['sources'])}\n\n"
                  f"问题：{it['question']}\n\n最后一行只输出：答案：<数值>")
        t0 = time.time()
        raw = call(prompt)
        if not (raw or "").strip():
            # ⚠ 基础设施（实测）：deepseek-flash 是推理模型，vol 题单题推理 ~23.5k tokens；
            #   max_tokens<32k 时 content 为空（不是能力信号）。32000 实测可完成。
            raw = call(prompt, max_tokens=32000)
        pred, mode = parse_final(raw)
        try:
            g = float(it["gold"])
            ok = pred is not None and round(pred, 2) == round(g, 2)
            ok_loose = pred is not None and abs(pred - g) <= max(0.005, 0.005 * abs(g))
        except Exception:
            ok = ok_loose = False
        rec = {"id": it["id"], "kind": it["kind"], "gold": it["gold"], "answer": raw,
               "pred": pred, "parse": mode, "ok": ok, "ok_loose": ok_loose,
               "dt": round(time.time() - t0, 1), "model": "deepseek-flash", "temperature": 0.0,
               "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        with OUT.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(it["id"], it["kind"], "ok", ok, "pred", pred, "parse", mode, "dt", rec["dt"], flush=True)
    rows = [json.loads(l) for l in OUT.read_text(encoding="utf-8").splitlines()]
    import collections
    print("SUMMARY", json.dumps({
        "n": len(rows), "ok": sum(1 for r in rows if r["ok"]),
        "by_kind": {k: [sum(1 for r in rows if r["kind"] == k and r["ok"]),
                        sum(1 for r in rows if r["kind"] == k)]
                    for k in sorted({r["kind"] for r in rows})}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
