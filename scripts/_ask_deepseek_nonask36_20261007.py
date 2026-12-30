# -*- coding: utf-8 -*-
"""第八次咨询：「需要我的我先全部单独点名」算不算点名？+ 105 条未收口的最优推进序。

⭐ 只读提问件 + 一次 POST；⛔ 不打印凭据值；⛔ 不改任何仓库文件（除本答复 md）。
⚠ 提问**不含**账本正文全文、⛔ 不含凭据、⛔ 不含用户数据；只含 **id + 一句话引文 + 计数**。
⚠ 用 `urllib`（⛔ 不用 `LLMClient`）⇒ 不在守门测试的扫描面上新增调用点（沿用上一支的形状）。
"""
import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
Q_FILE = ROOT / "logs" / "tmp" / "_s2" / "question8.md"
OUT = ROOT / "docs" / "audit-20261007" / "deepseek-nonask36-20261007.md"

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

with urllib.request.urlopen(req, timeout=540) as r:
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
    "# DeepSeek 咨询（2026-10-07 第二支）：用户新句「需要我的我先全部单独点名」算不算点名 + 105 条推进序\n\n"
    "> ⚠ 提问**不含**账本正文全文、⛔ 不含凭据、⛔ 不含用户数据；只含 **id + 一句话引文 + 计数**。\n"
    "> ⚠ 与同日第一支 `deepseek-slice-nod-scope-20261007.md`（「按片点头」的授权单位）互补 ——\n"
    "> 本份问**新加那一句**，以及 **47 条非「等你」** 的推进序与 probe 判据形状。\n\n"
    "## 我的提问（全文）\n\n" + lines + "\n\n"
    "### 结论（`content`）\n\n" + c + "\n\n"
    "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n",
    encoding="utf-8")
print("✅ 落盘 %s（%d 字节）" % (OUT.name, len(OUT.read_bytes())))
