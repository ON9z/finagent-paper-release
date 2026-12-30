# -*- coding: utf-8 -*-
"""按顾问 3 条判据过滤散户原话，并标四类意图（批次调用 DeepSeek）。

输入 logs/tmp/_mc4/_real_retail_quotes.jsonl；输出 _retail_filtered.jsonl。
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import urllib.request

SRC = pathlib.Path("logs/tmp/_mc4/_real_retail_quotes.jsonl")
OUT = pathlib.Path("logs/tmp/_mc4/_retail_filtered.jsonl")
SYS = """判断每条文本的类型：
- 散户原话：第一人称 + 具体持仓/成本/亏损/买卖动作或直接求助（能不能买/被套怎么办/明天买什么），短句、口语、情绪化。
- 文章/投顾文本：研报/投教/免责声明/数据图表/结论式长文。
- 营销：荐股、引流微信/课程/指标、连续喊单。
对「散户原话」再标意图：①个股咨询 ②模糊选股 ③行情/事件判断 ④持仓/风控。
只输出 JSON 数组，每项 {"i":序号,"label":"散户|文章|营销","intent":"①|②|③|④|","why":"≤20字"}"""
BATCH = 10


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
                       "max_tokens": 3000, "temperature": 0.0}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key()})
    with urllib.request.urlopen(req, timeout=180) as r:
        j = json.loads(r.read().decode("utf-8", "replace"))
    return ((j.get("choices") or [{}])[0].get("message") or {}).get("content") or ""


def main() -> int:
    rows = [json.loads(l) for l in SRC.read_text(encoding="utf-8").splitlines() if l.strip()]
    done = set()
    if OUT.exists():
        for l in OUT.read_text(encoding="utf-8").splitlines():
            try:
                done.add(json.loads(l)["sentence"])
            except Exception:
                pass
    todo = [r for r in rows if r["sentence"] not in done]
    for s in range(0, len(todo), BATCH):
        batch = todo[s:s + BATCH]
        user = "\n".join(f"{i}. {r['sentence']}" for i, r in enumerate(batch))
        raw = call(user)
        m = re.search(r"\[.*\]", raw, re.S)
        labels = []
        if m:
            try:
                labels = json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
        by_i = {int(x.get("i", -1)): x for x in labels if isinstance(x, dict)}
        for i, r in enumerate(batch):
            lab = by_i.get(i, {})
            rec = {"sentence": r["sentence"], "url": r["url"], "src": r["src"],
                   "label": lab.get("label"), "intent": lab.get("intent"),
                   "why": lab.get("why")}
            with OUT.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(rec["label"], rec["intent"], r["sentence"][:50], flush=True)
    import collections
    allr = [json.loads(l) for l in OUT.read_text(encoding="utf-8").splitlines() if l.strip()]
    print("LABELS", collections.Counter(r["label"] for r in allr))
    print("INTENTS", collections.Counter(r["intent"] for r in allr if r["label"] == "散户"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
