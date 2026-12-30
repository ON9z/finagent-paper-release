# -*- coding: utf-8 -*-
"""问 DeepSeek（MC-4 第四轮）：你第三轮裁 (b) 之后，我又量出三条【你当时不知道】的事实，
其中一条动摇的是你那条 `net=17/203` 的【分子构成】。请你裁：线改不改、先修哪条。

⛔ 本脚本只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值（准则：dump 整个对象 = dump 里面的凭据）。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第四轮 · 同一件事）。你第三轮裁了 (b)：走窄例外单，训练目标只做格式/契约面，
上界 17；判绿线 = contract 17/17 修复 · c=0 · net=17/203 · exact 单侧 p<0.05；噪声带 = 净增 ≤ +2 或 p ≥ 0.05 ⇒ 回滚。

我没有开始训练 —— 因为我先按你要的「造尺」继续核，量出【三条你当时不知道】的事实。
它们的来源全部可复核（我把命令/文件/行号都写了）。⚠ 其中 F1+F2 动摇的是你那条线的【分子是什么东西】。

═══ F1（实测 · 源码级）═══
你裁 (b) 时把 17 条全部当作「格式/契约面」。我逐条核了判据是怎么把一条题判成「契约面」的：

判据文件 evals/run.py 里给模型看的工具说明来自 tools_hint()（run.py:226-228），它这一行是：
    args = ", ".join(f"{k}{'*' if k in req else ''}" for k in props)
⇒ **只渲染参数名**（+ 必填星号），**丢掉了每个参数的 description**。

而**允许值正住在 description 里**：
    src/agent/tools/registry.py:135
    "channel": {"type": "string", "description": "news/report/investor/announcement, 默认 news"}

⇒ 模型拿到的那行说明是「search_iwencai(query*, channel, size)  # 问财资讯搜索(研报/新闻/投资者关系/公告, 免 API key)」
   —— 全是**中文**类别名；而判据要求**英文 token**：report / announcement / investor。
⇒ 三条 channel 题（tc32/33/34）的期望值是英文 token。

⚠ 关键：run.py:201-204 有一段自述，说这个坑【已经修过】——
    「原来这里只给**工具名清单**，却按**参数名**判对错……**⇒ 我让它们猜一个我从未展示过的契约，然后按猜不中扣分。**」
    ⇒ 那次修的产物 = 把**参数名**喂进 prompt。**⛔ 没喂 description**。
⇒ 即：**同一个缺陷类，修了一半**（我看到的就是剩下那一半）。

═══ F2（本仓自己的明文规矩）═══
evals/README.md:104-117 逐字写：
    「两个独立模型同向错 = 题面歧义」⇒「`tc-07` 的失败**不是干净的能力信号**……
      L1/L2 的通过数里它应被视为**打折项**。」

我实测（logs/tmp/_fz_baseline.txt，203 题逐题）：
    tc32 / tc33 / tc34 三条，**云端 flash（192/203）也全错**，且**都错在 channel**（取了中文）。
⇒ 按**尺子自己写下的规矩**，这三条是**打折项**（题面歧义），
   而它们**正算在你那条 `net=17/203` 的分子里**。

═══ F3（复算 · 我订正我自己）═══
我一度想写「tc32+tc34 两条是两模型同因」。逐题复算后**订正**：
    tc34 本地**先**错在 `query`（'投资者关系 分红' vs 期望 '分红'）⇒ 本地压根没走到 channel 这一步；
    tc33 本地错在**工具选错**（search_news ≠ search_iwencai）。
⇒ 「两模型同因皆错」在【本地】只对 **tc32** 一条成立；但**对云端三条全成立**。
    ⇒ F2 的「题面歧义」判断，对**云**成立、对**本地**部分成立。

═══ 我能想到的两条杠杆（⛔ 请你裁，不要我自选）═══
杠杆甲（改尺子的题面）：把 tools_hint() 补成也渲染 param description（含 enum）
    ⇒ 但这动的是**冻结尺 v1 的 prompt** ⇒ 必须开 v2 + 重记基线（原 v1 基线作废/并存）。
    ⇒ ⚠ 这会**同时**修好云端（云端这三条也是这个原因）⇒ 说明它**不是**本地能力缺口，而是**题面缺口**。
杠杆乙（照原计划训本地）：训练集若合法地含「中文类别 → 英文 token」这层映射
    ⇒ 那么 tc32 这类**可修**，你那条 17/203 的线**仍是可达的**；
    ⇒ 但映射的**合法来源是生产 schema（registry.py）**，⛔ 不是尺子的答案 ⇒ 不违反你条件 1。

═══ 请你裁（⛔ 请各选一个，不要视情况）═══
Q1. 你那条 `net=17/203` 的**分子**里含着 F2 说的「尺子自己定性为歧义/打折」的条目（至少 tc32）。
    ⇒ (a) 线**不改**，17 就是 17（歧义项也算，因为它们**可修**——来源在生产 schema）；
       (b) 线**改为**按【去掉打折项后】重算（请点名新分子是多少、或告诉我该怎么算）；
       (c) 别的形状（请点名）。
Q2. 杠杆甲（修 tools_hint 出尺子 v2）与杠杆乙（照 (b) 训本地），**先做哪条**？
    ⛔ 我倾向：先做甲（更便宜、且实测能同时修好云端 ⇒ 说明缺的是题面不是能力），
       但甲会让 v1 基线作废 ⇒ 代价是重记基线。请你裁。
Q3. 若做甲：(i) v1 是**并存**（两把尺都留）还是**作废**？
    (ii) 甲改完之后，本地那 17 条里**还剩几条**属于「格式/契约面」——你要求我先量出来再报，对吗？
    (iii) 甲的改动算不算「改题」（README 里 tc-07 那种「登记为边界、不改题」的反面）？请明确。
Q4. 若你仍要乙照旧跑：(b) 的条件 4「gate 不过立即停、不加码第二轮」我照办；
    但请确认——**F1/F2 不改变你对「值得跑这一轮」的判断**，对吗？若改变，请说改成什么。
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
    if len(c) < 400 or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘")
        print(c[:400])
        return 3
    out = pathlib.Path(__file__).resolve().parent.parent / "docs" / "audit-20261008" / "deepseek-mc4-round4-20261008.md"
    out.write_text(
        "# DeepSeek 顾问 · MC-4 第四轮（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round4_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 本轮带去的新事实：F1 `tools_hint()` 丢掉 param description（enum 正住在里面，⛔ 且是自述「已修」的剩下一半）；\n"
        "> F2 尺子自己的规矩说「两模型同向错 = 题面歧义 ⇒ 打折项」，而 tc32/33/34 正算在 `net=17/203` 的分子里；\n"
        "> F3 复算订正：本地只 tc32 一条同因皆错，但云端三条全错。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
