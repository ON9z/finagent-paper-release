# -*- coding: utf-8 -*-
"""把「T+N 回填的 min() 夹逼会写出假 loss」发给顾问，落盘答复。

⭐ 只读提问件 + 一次 POST；⛔ 不打印凭据值；⛔ 不改任何仓库文件（除本答复 md）。
⚠ 提问已抽象化（⛔ 不含凭据、⛔ 不含用户数据、⛔ 不含真实路径/标识符）。
"""
import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
Q_FILE = ROOT / "logs" / "tmp" / "_tn_clamp_question.md"
OUT = ROOT / "docs" / "audit-20261004" / "deepseek-tn-clamp-20261005.md"

Q = Q_FILE.read_text(encoding="utf-8").strip()
assert Q, "⛔ 提问件为空"

env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                      (ROOT / ".env").read_text(encoding="utf-8"), re.M))
key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
if not key:
    raise SystemExit("no key（⛔ 不打印值）")

req = urllib.request.Request(
    "https://api.deepseek.com/chat/completions",
    data=json.dumps({"model": "deepseek-v4-flash",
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
    raise SystemExit("⛔ 空响应 / 截断 ⇒ 不落盘")

OUT.parent.mkdir(parents=True, exist_ok=True)
lines = "\n".join("> " + l for l in Q.splitlines())
OUT.write_text(
    "# DeepSeek 咨询（2026-10-05）：**T+N 回填的 `min()` 夹逼是否在写假标签**（今晚 20:00 到期）\n\n"
    "> ⚠ 提问**不含**凭据、⛔ 不含用户数据、⛔ 不含真实路径/标识符；只含**机制形状 + 计数**。\n"
    "> ⭐ 喂进去的实测**本笔已自核**：① 机制读自源码逐行；② 生产数据通路拿 2 条已回填行与独立复算逐位吻合；"
    "③ 「今晚只有 1 根 bar」是**当场调生产源**量到的（⛔ 非推断）。\n\n"
    "## 我的提问（全文）\n\n" + lines + "\n\n"
    "### 结论（`content`）\n\n" + c + "\n\n"
    "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n",
    encoding="utf-8")
print("✅ 落盘 %s（%d 字节）" % (OUT.name, len(OUT.read_bytes())))
