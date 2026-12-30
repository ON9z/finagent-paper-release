# -*- coding: utf-8 -*-
"""问 DeepSeek 顾问：LLM / 本地小模型 / 蒸馏 / LLM 因子 / agent 断边 —— 该收缩还是该投入，怎么排两周。

⚠ 按本仓 `_ask_deepseek_*` 惯例：提问**抽象化**（⛔ 无内部路径 / 编号 / 凭据）。
⚠ 空响应 / 截断**不落盘**（本仓 #163）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-20261005" / "deepseek-llm-agenda-20261005.md"
Q = (ROOT / "logs" / "tmp" / "_q_llm_agenda_20261005.txt").read_text(encoding="utf-8")


def main() -> int:
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key")
        return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘（本仓 #163）")
        print(rc[-800:] if rc else "")
        return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-10-05）：LLM / 本地小模型 / 蒸馏 / LLM 因子 / agent 断边 —— 收缩还是投入、怎么排两周\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 无内部路径 / 编号 / 凭据）。\n"
        "> ⚠ 触发：用户 2026-10-05 点名「详细内容通过 deepseek 顾问」+ 长期授权「遇裁决/设计 ⇒ 先分析 → 问顾问 → 深想 → 执行到底」。\n"
        "> ⚠ 输入 = 6 片只读落地审计（`land-A..F`）的实测结论；外部证据来自 arXiv/S2/GitHub 三条通路。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
