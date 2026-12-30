# -*- coding: utf-8 -*-
"""问 DeepSeek 顾问：目标函数 J 里 CE 的【效用形式】该取哪一族 + 多窗口写法是否成立 + H>O>M 是否自洽。

⚠ 按本仓 `_ask_deepseek_*` 既有惯例：提问**抽象化**（⛔ 无内部路径 / id / 凭据）。
⚠ max_tokens 给足；⚠ 空响应 / 截断**不落盘**（本仓 #163）。
⚠ 模型名用官方规范名 `deepseek-flash`。
⚠ 触发条件（逐字）：用户长期授权「遇裁决/设计 ⇒ 先分析 → 问顾问 → 深想 → 决策最优后执行到底」。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-20261004" / "deepseek-goal-ce-form-20261005.md"
Q = (ROOT / "logs" / "tmp" / "_goal_q2_20261005.txt").read_text(encoding="utf-8")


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
        "# DeepSeek 咨询（2026-10-05）：目标函数 `J` 的【效用形式】/ 多窗口写法 / 三层优先级自洽性\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 无内部路径 / id / 凭据）。\n"
        "> ⚠ 触发条件：用户长期授权「遇裁决/设计 ⇒ 先分析 → 问顾问 → 深想 → 执行到底」。\n"
        "> ⚠ 承接本仓前一问：`deepseek-goal-function-20261005.md`（那是把用户那句改写成 H/O/M）。\n"
        "> ⚠ 本条问的是**上一问留下的、唯一未裁的口子**：§1 的 `CE` 与 log 效用/Kelly 同族，但**形式未定**。\n\n"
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
