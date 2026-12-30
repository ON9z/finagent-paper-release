# -*- coding: utf-8 -*-
"""把 oracle 用例 E（干净对照）的**判据口径边界**发给顾问，落盘答复。

⭐ 只读提问件 + 一次 POST；⛔ 不打印凭据值；⛔ 不改任何仓库文件（除本答复 md）。
⚠ 提问已**抽象化**：⛔ 无内部路径 / id / 因子名 / 凭据。
"""
import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
Q_FILE = ROOT / "logs" / "tmp" / "_oracle_caseE_question.md"
OUT = ROOT / "docs" / "audit-20261005" / "deepseek-oracle-caseE-20261005.md"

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
    "# DeepSeek 咨询（2026-10-05）：oracle 干净对照用例的**判据形状**\n\n"
    "> ⚠ 提问**已抽象化**：⛔ 不含内部路径 / id / 因子名 / 凭据 / 用户数据；\n"
    "> 只含**闸门链形状 + 用例形状 + 期望值**。\n\n"
    "## 我的提问（全文）\n\n" + lines + "\n\n"
    "### 结论（`content`）\n\n" + c + "\n\n"
    "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n",
    encoding="utf-8")
print("✅ 落盘 %s（%d 字节）" % (OUT.name, len(OUT.read_bytes())))
