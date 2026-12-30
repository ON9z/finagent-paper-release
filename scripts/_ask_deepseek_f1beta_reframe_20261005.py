# -*- coding: utf-8 -*-
"""问 DeepSeek 顾问：语义解析段的「重试/校验/假成功」到底是不是真缺陷 + 最小形状 + 优先级。

⚠ 按本仓 `_ask_deepseek_*` 惯例：提问**抽象化**（⛔ 无内部路径 / 编号 / 凭据）。
⚠ 空响应 / 截断**不落盘**（本仓 #163）。
⚠ 触发：本件作者 2026-10-05 发现 F1-β 的「顾问判 P0」是**归因错**（见 land-A/verdict 同名订正）
   ⇒ β 行动面空出来 ⇒ 按长期授权「遇设计/裁决 ⇒ 先分析 → 问顾问 → 深想 → 执行」重问。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-20261005" / "deepseek-f1beta-reframe-20261005.md"
Q = (ROOT / "logs" / "tmp" / "_q_f1beta_reframe_20261005.txt").read_text(encoding="utf-8")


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
        "# DeepSeek 咨询（2026-10-05）：语义解析段「重试/校验/假成功」是不是真缺陷 + 最小形状 + 优先级\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 无内部路径 / 编号 / 凭据）。\n"
        "> ⚠ 触发：本件作者发现 F1-β 的「顾问判它 P0」是**归因错**（那条 P0 本指**课表层**，⛔ 不是本模块）\n"
        "> ⇒ β 行动面空出来了 ⇒ 按长期授权「遇设计/裁决 ⇒ 先分析 → 问顾问 → 深想 → 执行」重问。\n"
        "> ⚠ 输入 = 一手读码 + 2026-10-05 只读实测（含「今天是什么日子」的日历复核：本日为假期，下一个交易日 +3 天）。\n\n"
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
