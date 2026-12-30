# -*- coding: utf-8 -*-
"""散户输入意图语料：原话 → 四类意图 + 是否需要追问 + 动作路由。

四类：①个股咨询 ②模糊选股 ③行情/事件判断 ④持仓情绪/风控。
⛔ 不把判断类硬转成筛选条件；teacher=DeepSeek，只依据原话。
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, r"C:/Users/<USER>\finagent")

PHRASES = pathlib.Path("logs/tmp/_mc4/_real_user_phrases.jsonl")
OUT = pathlib.Path("logs/tmp/_mc4/_retail_intent_corpus.jsonl")
MANUAL = [
    "振幅太小没前途的,估摸还得继续跌,估计长时间都这个鸟样了",
    "A股：中东局势突变，明天低开已成定局，会大幅探底回升吗",
    "受益方向：油气产业链、黄金、军工；利空：航空、高估值科技",
    "明天如果大幅高开，切记不要盲目追高",
    "低估值、主力流入、均线多头",
    "i问财选股怎么样，怎么操作",
    "被套了20%还要拿吗",
    "今天有什么票能买",
]
SYS = """你把用户关于 A 股的请求分成四类：
①个股咨询（给定一只股票，问怎么样/能不能买/还能拿/被套）
②模糊选股（要推荐/选几只/某方向，但没有可执行条件）
③行情/事件判断（还会跌吗/战争影响/明天怎么走）
④持仓情绪/风控（亏了怎么办/要不要割/仓位）
其他（与选股无关）。
只依据原话，不补充条件。输出严格 JSON：
{"intent":"①|②|③|④|其他","need_clarify":true/false,
 "clarify_questions":["..."],"action":"screen|judge|ask|risk",
 "evidence_needed":["..."]}"""


def key() -> str:
    if os.environ.get("DEEPSEEK_API_KEY"):
        return os.environ["DEEPSEEK_API_KEY"]
    p = pathlib.Path(r"C:/Users/<USER>\finagent\.env")
    if p.exists():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("DEEPSEEK_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def call(user: str) -> str:
    body = json.dumps({"model": "deepseek-flash",
                       "messages": [{"role": "system", "content": SYS},
                                    {"role": "user", "content": user}],
                       "max_tokens": 2000, "temperature": 0.0}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key()})
    with urllib.request.urlopen(req, timeout=120) as r:
        j = json.loads(r.read().decode("utf-8", "replace"))
    return ((j.get("choices") or [{}])[0].get("message") or {}).get("content") or ""


def main() -> int:
    texts = list(MANUAL)
    if PHRASES.exists():
        for l in PHRASES.read_text(encoding="utf-8").splitlines():
            try:
                s = json.loads(l)["sentence"]
                if re.search(r"请问|能不能|怎么样|还能|被套|亏了|推荐|买什么|会涨|会跌|追不追|要不要", s):
                    texts.append(s)
            except Exception:
                pass
    seen, uniq = set(), []
    for t in texts:
        if t not in seen:
            seen.add(t)
            uniq.append(t)
    print("candidates", len(uniq), flush=True)
    done = set()
    if OUT.exists():
        for l in OUT.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(l)["text"])
            except Exception:
                pass
    for t in uniq:
        if t in done:
            continue
        raw = call(t)
        m = re.search(r"\{.*\}", raw, re.S)
        lab = None
        if m:
            try:
                lab = json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
        rec = {"text": t, "label": lab, "raw": raw[:1000]}
        with OUT.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(lab.get("intent") if lab else "BAD", t[:50], flush=True)
    import collections
    rows = [json.loads(l) for l in OUT.read_text(encoding="utf-8").splitlines() if l.strip()]
    print("DIST", collections.Counter((r["label"] or {}).get("intent") for r in rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
