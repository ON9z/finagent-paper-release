# -*- coding: utf-8 -*-
"""问 DeepSeek 顾问：【两问】①阻断型闸门的否定式排除形状 ②一条断言的接线形状。

⚠ 按本仓 `_ask_deepseek_*` 既有惯例：提问**抽象化**（⛔ 无内部路径 / id / 凭据）。
⚠ max_tokens 给足；⚠ 空响应 / 截断**不落盘**（本仓 #163）。
⚠ 触发条件（逐字）：用户长期授权「遇裁决/设计 ⇒ 先分析 → 问顾问 → 深想 → 决策最优后执行到底」，
   且本轮用户**点名**了这两条机制项。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-20261004" / "deepseek-b1b3-shapes-20261005.md"
Q = (ROOT / "logs" / "tmp" / "_b1b3_q_20261005.txt").read_text(encoding="utf-8")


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
        "# DeepSeek 咨询（2026-10-05）：B-1（否定式排除的形状） + B-3（断言的接线形状）\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 无内部路径 / id / 凭据）。\n"
        "> ⚠ 触发条件：用户长期授权「遇裁决/设计 ⇒ 先分析 → 问顾问 → 深想 → 执行到底」；\n"
        ">   且本轮用户**点名**了这两条机制项（`mechanism-audit.md` 的 B-1 / B-3）。\n"
        "> ⚠ 提问里带的数是**当轮实测**（`scripts/_probe_b4_negation_blast.py`，549 条真实判定记录 / 55 条阻断）。\n\n"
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
