# -*- coding: utf-8 -*-
"""问 DeepSeek（第八轮 · 只问一件）：你第七轮的判定规则 vs 你第三轮的判定规则，请给**唯一**一条。

⚠ 第七轮把「空满足」修好了（改成双向夹逼），但**同时**改掉了通过门槛、并去掉了第三轮逐字写的
`c=0` 与 `p<0.05`，而**全程未声明**这是在推翻第三轮。这条线是训练的判分门 ⇒ ⛔ 不能由我在两条
自相矛盾的版本里挑一条。

⚠ 我自己先自纠一处：上一轮我把第三轮 L1 的 `net=17/203` 当成「通过门槛」—— 那是读歪了（L1 是理想值，
判定规则在 L2）。本脚本按修正后的读法提问。

⛔ 本脚本只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值（准则：dump 整个对象 = dump 里面的凭据）。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第八轮 · 只问一件：你第七轮的判定规则 vs 你第三轮的判定规则，请给**唯一**一条）。

═══ ⚠ 先把第三轮的文本摆准（我上一轮读歪了一处，先自纠）═══
你第三轮写了两行（本页 §5.7，⛔ 我一字未改）：
  L1 `通过线 = contract 17/17 修复 · c=0 · net=17/203 · exact 单侧 p<0.05`
  L2 `噪声带 = 净增 ≤ +2 或 单侧 p ≥ 0.05 ⇒ 回滚`
⇒ ⭐ 我现在读作：L1 是**理想值/预期值**（训练完全成功时长什么样），
   **判定规则**其实在 L2（什么条件下回滚）。⚠ 我上一轮把 L1 里的 `net=17/203` 当成了「通过门槛」，那是读歪了。
⇒ ⚠ 但 L2 本身**有歧义**：`净增` 指「**错**的净增」还是「**修好**的净增」？
   · 读法 A：净增 = **错题净增** ⇒ `净增 ≤ +2 ⇒ 回滚` 读作「错没增加多少也回滚」= **方向反了**；
   · 读法 B：净增 = **修好净增** ⇒ `净增 ≤ +2 ⇒ 回滚` 读作「修好 ≤ 2 条就回滚」= 通过门槛 = **修好 ≥ 3**。

═══ 你第七轮给的（逐字）═══
  `通过门（下界）：net ≥ 1` · `噪声带回滚（上界）：net ≤ -3` · `④ c 不再硬性 = 0` · `p` 一字未提
  且你 ③ 说：「第三轮若写成「净增 ≤ +2 ⇒ 回滚」，**方向不对**，应改为「净增 ≥ +3 ⇒ 回滚」」
  ⇒ ⭐ 你把它读成了**读法 A**，并据此判第三轮方向写反。
     （⚠ 若按你 ③ 的订正反推，第三轮经订正后 = 「回滚 iff 错题净增 ≥ 3」= 通过 iff `net ≥ -2`。）

═══ 冲突（我算的，⛔ 请你判对不对）═══
 ① **通过门槛**：按你第七轮 ③ 反推，第三轮订正后通过 iff `net ≥ -2`；而你第七轮写 `net ≥ 1`
    ⇒ 差 3 条，且**第七轮更严**。若第三轮 L2 是读法 B，则第三轮通过 iff `net ≥ 3` ⇒ 又比你严 2 条。
 ② **`p < 0.05`**：第三轮 L1/L2 逐字都有它；你第七轮**一字未提**。
 ③ **`c = 0`**：第三轮 L1 列了它；你第七轮**逐字去掉**。

═══ 请你裁（⛔ 各选一个，不要视情况）═══
Q1. 第三轮 L2 的 `净增` 是**读法 A（错题净增）**还是**读法 B（修好净增）**？
    ⇒ (a) A ⇒ 你 ③ 的订正成立（第三轮方向写反）；
    ⇒ (b) B ⇒ 第三轮**没**写反 ⇒ 通过门槛 = 修好 ≥ 3（`net ≥ 3`），与你第七轮的 `net ≥ 1` 冲突，请给唯一值。
Q2. **最终通过门槛 = ？（请给一个数）**
    ⇒ (a) `net ≥ 1`（你第七轮）· (b) `net ≥ 3`（第三轮 L2 读法 B）· (c) `net = 16`（第三轮 L1 的理想值当门槛）· (d) 别的（给数）。
Q3. **`exact 单侧 p < 0.05`** 还算不算？
    ⇒ (a) 算（在哪个量上算？`net` 的 exact McNemar？请写明）· (b) 不算（请说明：为什么第三轮写了它、第七轮可以去掉）。
Q4. **`c = 0`** 还算不算？⇒ (a) 算（通过侧硬条件）· (b) 不算（= 你第七轮）。
Q5. 请给**唯一**一条可直接抄的判定规则，含全部四项：`通过门（下界）` / `噪声带回滚（上界）` / `显著性` / `c 的去留`，
    并在末尾**逐字列出**它取代了你**第三轮 L1/L2** 的哪几个字。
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
           / "deepseek-mc4-round8-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 第八轮（第七轮判定规则 vs 第三轮判定规则：请给唯一一条）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round8_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 争点：第七轮把通过门槛从第三轮的 `net ≥ -2`（③ 订正后反推）改成 `net ≥ 1`，\n"
        "> 并去掉 `c=0`、一字未提 `p<0.05`，而**未声明**是在推翻第三轮；③ 还指第三轮「方向写反」。\n"
        "> ⚠ 我自纠：上一轮把第三轮 L1 的 `net=17/203`（理想值）误当通过门槛。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
