# -*- coding: utf-8 -*-
"""⭐ 原始 HTTP 探测 DeepSeek（⚠ 绕过 LLMClient 看真实响应结构）。"""
from __future__ import annotations

import json
import pathlib
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")

k = ""
for line in (ROOT / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
    s = line.strip()
    if s.startswith("DEEPSEEK_API_KEY") and "=" in s:
        k = s.split("=", 1)[1].strip().strip('"').strip("'")
print("  ⭐ key 长度 = %d" % len(k))

Q = "中国商品期货主力合约换月时主连价格会有什么现象？对回测有什么风险？"
for model in ("deepseek-flash", "deepseek-chat", "deepseek-reasoner"):
    body = json.dumps({"model": model,
                       "messages": [{"role": "user", "content": Q}],
                       "max_tokens": 800, "temperature": 0.3}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.deepseek.com/v1/chat/completions", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + k})
    try:
        r = urllib.request.urlopen(req, timeout=120)
        j = json.loads(r.read().decode("utf-8", "replace"))
        ch = (j.get("choices") or [{}])[0]
        msg = ch.get("message") or {}
        print()
        print("  ══ model=%s ══ HTTP %s" % (model, r.status))
        print("     finish_reason = %s" % ch.get("finish_reason"))
        print("     message 键 = %s" % list(msg.keys()))
        print("     content 长度 = %d" % len(msg.get("content") or ""))
        print("     reasoning_content 长度 = %d" % len(msg.get("reasoning_content") or ""))
        print("     usage = %s" % j.get("usage"))
        print("     content[:300] = %r" % (msg.get("content") or "")[:300])
    except Exception as e:
        print("  ⛔ model=%s ⇒ %s: %s" % (model, type(e).__name__, str(e)[:200]))
