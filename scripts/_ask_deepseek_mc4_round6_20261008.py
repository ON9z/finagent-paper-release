# -*- coding: utf-8 -*-
"""问 DeepSeek（第六轮 · 只问一件）：判绿线到底是 17/203 还是 16/203。

为什么必须问：第三轮 Q2 裁「17/203」（本页 §5.7），第四轮 Q1=(b) 裁「剔 tc32 ⇒ 干净主判 16/203」，
而**第四轮那半是在「先做甲出 v2」这条序列下面写的**；第五轮 Q1=(a) 把甲回滚了 ⇒ 那条前提死了。
⇒ 「前提死掉之后 16 还站不站」**没有明文**，两半从未对账 ⇒ 属**必答题**（准则：判「不需要问」也要写明理由，
   而这条我判不了）。

⛔ 本脚本只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值（准则：dump 整个对象 = dump 里面的凭据）。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第六轮 · 只问一件：判绿线到底是 17/203 还是 16/203）。

═══ 为什么这轮只问这一件 ═══
你第三轮 Q2 裁「判绿线按 **17/203**」（理由：16/203=7.88pp 是降标）；
你第四轮 Q1=(b) 裁「**本地主判口径：剔 `tc32`** … **v1 归档口径下**，新的干净净增分子 = **16/203**」。
⇒ ⭐ **这两条从未对账**，而我第四轮那半是在**一条序列**下面写的：
   你同轮逐字「先修 `tools_hint()` 出 v2，重记基线，先量剩余真格式/契约缺口，再谈乙」
   +「那时的绿线改为按 **v2 基线**重算」。

而你第五轮 Q1=(a) 把**甲回滚**了（本地 −8、弄坏 11 条）⇒ **v2 作废主判，`tools_hint()` 回 v1，乙按 v1 基线跑**。
⇒ **那条「先做甲出 v2」的前提死了**。

═══ 我在 v1 尺上独立重数了一遍（⛔ 未新造尺子；脚本 logs/tmp/_mc4_recount_v1.py）═══
量具先校准（⛔ 三条不满足就拒绝出数）：
 ① 解析器复现已知基线 **164/203**、逐类 **34/43/39/48** ✓
 ② 分类器复现已知 **契约 17 / 语义 22**、未分类 **0** ✓
 ③ 回滚后重跑 vs 基线那次（同 v1 尺）**逐题翻转 = 0** ✓
读数（契约面 = 没给 tool 键 / 缺必填参数 / 参数值格式错 / 输出不是 JSON / format 缺键或类型错；
      口径逐字取自你第三轮那份提问脚本的 `:57-58`，⛔ 我不新造）：
 · 契约面 **17** 条 = fm05 fm19 tc01 tc02 tc03 tc06 tc09 tc14 tc15 tc19 tc26 tc28 tc32 tc34 tc41 tc49 tc52
 · 其中**云端也错 = 2**（`tc32` **同因** · `tc34` **异因**）；**本地独有（云端对）= 15**
 · 旁证：本地全部 39 错里云端也错的 = 8 条（cl33 ex16 ex42 ex45 tc17 tc32 tc33 tc34）
⇒ 按 F2（两模型**同向同因**错 = 题面歧义 = 打折项）⇒ **真·契约缺口 = 16**
⇒ 我复现出的分解 = 「**16 条干净 + 1 条 `tc32` 污染**」，与你第四轮 Q1=(b) **逐字一致**。

═══ 请你裁（⛔ 请选一个，不要视情况）═══
Q1. 你第四轮那条 **16/203** 在「甲已回滚、乙回到 v1」之后，**还站不站**？
    ⇒ (a) **站住** —— 它的理由（F3：本地与云端同因同向错的只有 `tc32`；按 F2 打折）**与甲无关**，
        甲死不死都不影响它 ⇒ **主判按 16/203、原始 17 另报、训练目标集仍 17（`tc32` 列污染）**；
    ⇒ (b) **站不住** —— 它是绑在「先做甲出 v2」那条序列上写的 ⇒ 回到第三轮 Q2 的 **17/203**；
    ⇒ (c) 别的（请**点名**新分子怎么算）。
Q2. 若 Q1=(a)：请把**通过线的逐字**给我，含两件细节 ——
    (i) `tc32` 真的被修好时（错→对），**McNemar 的 b 里要不要把它剔掉**，还是别的算法？
    (ii) **噪声带**那条「净增 ≤ +2」是加在 **16** 上还是 **17** 上？
    ⛔ 你这轮的答复我会**逐字**写进例外单的判据行 ⇒ 请写成**可以直接抄**的形式（一个公式/一行字），
        ⛔ 别写「视情况」。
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
           / "deepseek-mc4-round6-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 第六轮（判绿线 17 vs 16 的对账）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round6_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 争点：第三轮 Q2 裁 17/203；第四轮 Q1=(b) 裁「剔 tc32 ⇒ 16/203」，而它写在「先做甲出 v2」序列下；\n"
        "> 第五轮 Q1=(a) 回滚甲 ⇒ 该前提死 ⇒「16 还站不站」无明文。\n"
        "> 附：v1 尺上独立重数（校准①②③ 全绿）复现「16 干净 + 1 污染(tc32)」，与第四轮逐字一致。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
