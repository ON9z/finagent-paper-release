# -*- coding: utf-8 -*-
"""问 DeepSeek 顾问：设计文档审计该拆成哪些**可机械复跑**的面、按什么顺序。

⚠ 按本仓 `_ask_deepseek_*` 既有惯例：提问**抽象化**（⛔ 无项目内部路径 / id / 凭据 / 用户数据）。
⚠ max_tokens 给足；⚠ 空响应 / 截断**不落盘**（本仓 #163）。
⚠ 模型名用官方规范名 `deepseek-flash`。

⚠ 触发条件（逐字）：用户 2026-10-02「详细内容，分类、**依次通过 deepseek 顾问**，最终结合你的深度思考，
   决策最优后执行到底」⇒ 本轮 = 设计文档审计的**方法论 + 排序**，正是一次"设计"类问题 ⇒ 必问
   （记忆 `work-style-ask-deepseek-is-action-triggered`：凡我自己定的实现形状/口径边界 ⇒ 动手前先问）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-doc-audit-20261002.md"
Q = (ROOT / "logs" / "tmp" / "_r29_q.txt").read_text(encoding="utf-8")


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
        print(rc[-600:] if rc else "")
        return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-10-02）：设计文档审计拆成哪些可机械复跑的面、什么顺序\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 无内部路径 / id / 凭据）。\n"
        "> ⚠ 触发条件：用户 2026-10-02 「分类、**依次通过 deepseek 顾问**、决策最优后执行到底」。\n\n"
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
