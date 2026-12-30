# -*- coding: utf-8 -*-
"""问 DeepSeek 顾问：「否决的反事实基线 + 误拦计数」这个计量设计该长什么形状。

⚠ 按本仓 `_ask_deepseek_*` 惯例：提问**抽象化**（⛔ 无内部路径 / 编号 / 凭据）。
⚠ 空响应 / 截断**不落盘**（本仓 #163）。
⚠ 触发：长期授权「遇设计/裁决 ⇒ 先分析 → 问顾问 → 深想 → 执行」。本条是排期表 W2 D11–D12
   （F2/F5，先只搭**量**）⇒ 属**设计**类 ⇒ 动手前先问（[[work-style-ask-deepseek-is-action-triggered]]）。
⚠ 喂给顾问的**事实已先自核**（[[work-style-facts-fed-to-outsider-need-selfcheck]]）：11 条 / 存活 0 /
   stage 分布 / 7 个同族名里 6 个 dead / 仪表分母为空 —— 每一条都是 2026-10-05 只读实测（`mode=ro`）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-20261005" / "deepseek-f2f5-baseline-20261005.md"
Q = (ROOT / "logs" / "tmp" / "_q_f2f5_baseline_20261005.txt").read_text(encoding="utf-8")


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
        "# DeepSeek 咨询（2026-10-05）：否决的「反事实基线 + 误拦计数」该长什么形状\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 无内部路径 / 编号 / 凭据）。\n"
        "> ⚠ 触发：排期表 W2 D11–D12（F2/F5）属**设计**类 ⇒ 按长期授权「先分析 → 问顾问 → 深想 → 执行」，动手前先问。\n"
        "> ⚠ 喂给顾问的事实**已先自核**（[[work-style-facts-fed-to-outsider-need-selfcheck]]）：11 条 / 存活 0 /\n"
        ">   stage 分布 / 7 同族名里 6 个 dead / 仪表分母恒空 —— 每条都是 2026-10-05 只读实测（`mode=ro`）。\n\n"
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
