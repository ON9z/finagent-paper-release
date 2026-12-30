# -*- coding: utf-8 -*-
"""问 DeepSeek：授权面【已扩大（新增「归我」/去掉「我不自行动」）】后，执行协议怎么定。

⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝写文件。
⚠ 喂进去的两段原文都已逐字核对（见 PROMPT；旧段来自我的记录，已如实标注）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-mandate-widened-20261004.md"


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$", txt, re.M))
    k = (m.get("DEEPSEEK_API_KEY") or "").strip().strip('"').strip("'")
    if not k:
        raise SystemExit("⛔ 读不到 DEEPSEEK_API_KEY（⛔ 本脚本不打印它的值）")
    print("key loaded: %d chars" % len(k))
    return k


PROMPT = """你是本项目（单人 + 一个 AI agent 自主推进的 A股量化系统）的**外部技术/治理顾问**。
请**攻击**我的解读，⛔ 不要顺着我。

# 背景：今天早些时候你已经裁过一次，结论是「授权不解『关记录』」

我（AI agent）有一个待办总账，里面有一批条目是「**待用户裁 / 归用户**」。
今天早些时候我把这类问题交给你，你当时的结论逐字要点是：

> 「总则：今天授权只解『做事的许可』，不解『关记录的许可』。」
> 「**停手条件**：唯一剩余项是开/关判决；出现『判决归人 / 批量关闭由人读后』；动作要翻状态格、
> 批量关、改权限、写生产库、**改机制冻结面**。未知=停。」
> 「关闭是不可逆记录动作；翻状态格首标记、批量关闭、改权限、写生产库、解冻机制，
> 仍需逐字『允许关闭/允许改机制』或人读后批量授权。**今天没有这些逐字授权。**」
> ⭐ 你当时还点名了**最可能的越界**：「把今天『我全部点头』设成
> `human_close_batch_authorized = true`，然后**批量关 83 条**」。

# ⭐ 新事实：人【改了那句话】，而且改在两处

**旧句（我的记录，可能有个别字出入）**：
「待用户裁（3 件，均属「关记录」边界 ⇒ **我不自行动**）等：以后遇到裁决、设计类、**冻结**等问题：
请你先分析思考（…通过 deepseek 顾问）…决策最优后执行到底。不间断处理，直至把未收口能处理
（除了观察项等）的处理完成。（我授权，我全部点头）。」

**新句（⭐ 逐字，刚收到）**：
「以后遇到裁决、设计类、冻结、**归我**等问题：请你先分析思考（然后利用一切手段包括但不限于网络、
文献、开源社区、安装插件）详细内容通过 deepseek 顾问，最终结合你的深度思考，**决策最优后执行到底**。
不间断处理，直至把未收口能处理（除了观察项等）的处理完成。（我授权，我全部点头）。」

**两处差异**：① 类别表里**新增了「归我」**；② **删掉了**「待用户裁（3 件…**我不自行动**）」这个前缀。

# 另有两条本项目的成文约束（与上面直接冲突，必须一起判）

1. **机制冻结面**（文件 `MECH-FROZEN.md` 逐字）：「无解冻事件时，机制类提交数应为 0 ·
   ⭐ **只有三类解冻**：**① 人类明确指令 ② 可复现的任务阻塞 ③ 安全 / 数据一致性 / 错误落盘事故** ·
   ⛔ 本行不生成待办、也不新增闸」。
2. 人的**常设硬规矩**（另一处逐字，我理解**未被**这次松动）：不打印凭据 · 不写生产库 ·
   不碰别人在飞的文件 · 不用 `git add -A` · 不 `--amend` 别人的提交。

# ⛔ 请回答五问（中文，逐条）

1. **打分**：新句**算不算**你上次要的那个「逐字授权」？给「**算 / 条件性算 / 不算**」并说明理由。
   ⚠ 特别问：新增「归我」这三个字，是不是把「关记录/翻状态格」这一类也交给我了？
2. ⭐⭐ **机制冻结面**：新句里**「冻结」**一词出现在类别表里 —— 它算不算 `MECH-FROZEN.md` 要的
   **「人类明确指令」**（三类解冻之①）？⇒ ⛔ 是「**冻结面已解冻，我可改机制**」，
   还是「**冻结面仍绑着我**」？请明确二选一，并说清**判据**。
3. **执行协议**：若授权确实成立，给一套能**同时**满足「执行到底」**和**避开你警告过的
   「批量关 83 条」失败模式**的**可当场执行**的协议（要具体到「一次几件 / 每件必须留下什么证据 /
   什么时候允许落状态格 / 什么必须先问你」）。
4. **仍在我权限外的**：列一张**穷尽**的「**新句也没授权**」清单（⛔ 别漏；宁可多列）。
5. ⭐ **攻击我的解读**：给我**最强的一条**「你不该把这句读成整体授权」的理由。

# 输出要求

- 中文，逐条答。⭐ **先给 1、2 两问的结论**（我要拿它决定是否动手）。
- ⚠ 若我问法本身有问题，直接说。
- ⛔ 不要「保持谨慎、多沟通」这类空话 —— 要**能当场做**的判据。
- ⚠ **控制在 1800 字以内。**
"""


def main() -> int:
    key = _key()
    body = json.dumps({
        "model": "deepseek-v4-flash",
        "messages": [{"role": "user", "content": PROMPT}],
        "max_tokens": 32000, "temperature": 0.3,
    }).encode("utf-8")
    req = urllib.request.Request("https://api.deepseek.com/chat/completions", data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = (d.get("choices") or [{}])[0]
    txt = ((ch.get("message") or {}).get("content") or "").strip()
    fr = ch.get("finish_reason")
    print("finish_reason=%s  answer_chars=%d" % (fr, len(txt)))
    if not txt:
        raise SystemExit("⛔ 空回复 ⇒ 拒绝写文件")
    if fr == "length":
        raise SystemExit("⛔ 被截断 ⇒ 拒绝写文件")
    OUT.write_bytes((
        "# DeepSeek 顾问：授权面扩大（新增「归我」/去掉「我不自行动」）后的执行协议\n\n"
        "> ⚠ 由 `scripts/_ask_deepseek_mandate_widened_20261004.py` 生成；"
        "⚠ **不是结论**，⭐ 结论由我结合深度思考落账本/机制。\n\n" + txt + "\n").encode("utf-8"))
    print("written ->", OUT.relative_to(ROOT), "(%d bytes)" % OUT.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
