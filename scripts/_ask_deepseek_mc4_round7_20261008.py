# -*- coding: utf-8 -*-
"""问 DeepSeek（第七轮 · 只问一件）：你第六轮给的判据行**可被空满足**，请改成双向夹逼。

为什么必须再问：第六轮 Q2 那行自称「可直接抄」，我**代入最坏情况**（乙什么都不做）算了一遍 ——
它**仍然为真** ⇒ 一支不训练的模型也算「通过」 ⇒ ⛔ 这行不能写进例外单（准则 5/6：单向断言对放松方向失明；
判据必须在「什么都别做」这个输入下**【不】成立**才不是恒真）。

⛔ 本脚本只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值（准则：dump 整个对象 = dump 里面的凭据）。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第七轮 · 只问一件：你第六轮给的那行判据**可被空满足**，请改成双向夹逼）。

═══ 为什么再问一轮 ═══
你第六轮 **Q1=(a)** 我照收（主判 16/203、原始 17 另报、训练目标集仍 17、`tc32` 标污染）。
但你 **Q2** 给的那行「可直接抄」的判据，我**代入算了** ⇒ **它不训练也算「通过」** ⇒ ⛔ 不能就这么写进门。

═══ 具体缺陷（⛔ 请你裁，不是我判）═══
你写：
   `令 E 为乙后契约面错题集合；主判分子 = |E \ {tc32}|；通过条件 = |E \ {tc32}| ≤ 16 + 2 = 18`
代入**最坏情况——乙什么都不做**（⛔ 未训练、⛔ 一条题也没修）：
   · 乙后契约面错题 `E` = 基线那 17 条（一条没修）⇒ `|E \ {tc32}|` = **16**
   · 你那条「通过条件」= `16 ≤ 18` ⇒ **为真**
⇒ ⭐ **它不训练就「通过」。** 这正是要防的形状：**判据在【放松】方向上是哑的**。
   判据自检（准则 6）：**「它在什么输入下会为假？」** —— 照字面，**只有比基线更差**（多出 ≥3 条新错）才会假。
   ⇒ 它测的是「别变坏」，⛔ 不是「变好了」。

═══ 我需要的是**双向夹逼**的两个不等式（准则 5）═══
请把「通过门」与「噪声带回滚」写成**两个方向相反**的式子，并给 `E` 一个**无歧义定义**：
 ① `E` 到底是「乙后**剩余**的契约面错题」（你第六轮那句的字面），还是「乙**修好**的契约面条目」？
    （⚠ 你说前者，但你的数字 `16` 读起来像后者 —— 这正是歧义所在。）
 ② **下界 = 通过门**：用 `b`（错→对）/ `c`（对→错）/ `net = b − c` 表达 —— **修好多少条才算通过**？
 ③ **上界 = 噪声带回滚**：用**同一个量**表达 —— **到哪就回滚**？（第三轮你写的是「净增 ≤ +2 ⇒ 回滚」）
 ④ `c` 要不要仍然**硬性 = 0**？（第三轮你逐字加了这条；请确认它是否仍在。）
 ⑤ `tc32` 既然「不计主判、不计 McNemar、不计噪声带」，那它在**训练目标集**里到底**要不要被修**？
    （你第六轮说「训练目标集仍列 17 条，`tc32` 标污染」⇒ 我理解 = 训完 `tc32` 修好我**不报喜**、
     没修好我**也不罚** —— 对吗？若对，请把这一句也写成可抄的形式。）

⛔ 请给 **两个不等式 + `E` 的定义**（可直接抄），我逐字写进例外单的判据行。
⛔ 别写「视情况」。⛔ 别只给上界（那正是这次的病）。
"""


def _key() -> str:
    env = pathlib.Path(__file__).resolve().parent.parent / ".env"
    for ln in env.read_text(encoding="utf-8", errors="replace").splitlines():
        ln = ln.strip()
        if ln.startswith("DEEPSEEK_API_KEY"):
            k = ln.split("=", 1)[1].strip().strip('"').strip("'")
            print("key len =", len(k))          # ⛔ 只打长度，⛔ 不打值
            return k
    return ""


def main() -> int:
    key = _key()
    if not key:
        print("no key")
        return 2
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({
            "model": "deepseek-v4-flash",
            "messages": [{"role": "user", "content": Q}],
            "temperature": 0,
        }).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1800) as r:
        body = json.loads(r.read().decode("utf-8"))
    ch = body["choices"][0]["message"]
    c = ch.get("content") or ""
    rc = ch.get("reasoning_content") or ""
    fin = body["choices"][0].get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if len(c) < 300 or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘")
        print(c[:400])
        return 3
    out = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "audit-20261008"
           / "deepseek-mc4-round7-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 第七轮（第六轮判据行可被空满足 ⇒ 改双向夹逼）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round7_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 争点：第六轮 Q2 的判据行「通过条件 = |E \\ {tc32}| ≤ 18」，代入「乙什么都不做」得 16 ≤ 18 ⇒ **为真**\n"
        "> ⇒ 不训练也算通过（空满足 / 单向断言）。请给两个方向相反的不等式 + E 的定义。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
