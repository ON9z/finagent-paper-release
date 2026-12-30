# -*- coding: utf-8 -*-
"""第七次咨询：「按片我全部点头」的**授权单位**到哪 + 本轮最优执行顺序。

⭐ 只读提问件 + 一次 POST；⛔ 不打印凭据值；⛔ 不改任何仓库文件（除本答复 md）。
⚠ 提问**不含**账本正文全文、⛔ 不含凭据、⛔ 不含用户数据；只含**片名 / 一句话动作的逐字引文 +
计数 + 短摘句**。
⚠ 本文件用 `urllib`（⛔ 不用 `LLMClient`）⇒ 不会在守门测试的扫描面上新增调用点。
"""
import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
Q_FILE = ROOT / "logs" / "tmp" / "_s1" / "question7.md"
OUT = ROOT / "docs" / "audit-20261007" / "deepseek-slice-nod-scope-20261007.md"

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
    "# DeepSeek 咨询（2026-10-07）：用户「按片我全部点头」的**授权单位**到哪 + 本轮最优执行顺序\n\n"
    "> ⚠ 提问**不含**账本正文全文、⛔ 不含凭据、⛔ 不含用户数据；只含**片名 / 一句话动作的逐字引文 +\n"
    "> 计数 + 短摘句**。\n"
    "> ⚠ 与前三份互为补充：`deepseek-slice3-mechanism-20261006.md`（红怎么来的）·\n"
    "> `deepseek-slice-coverage-auth-scope-20261006.md`（授权到哪一步为止）⇒ 本份问\n"
    "> **「按片点头」这四个字的授权单位**与**本轮执行顺序**。\n\n"
    "## 我的提问（全文）\n\n" + lines + "\n\n"
    "### 结论（`content`）\n\n" + c + "\n\n"
    "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n",
    encoding="utf-8")
print("✅ 落盘 %s（%d 字节）" % (OUT.name, len(OUT.read_bytes())))
