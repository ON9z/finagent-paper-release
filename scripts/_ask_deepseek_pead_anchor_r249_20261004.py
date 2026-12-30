# -*- coding: utf-8 -*-
"""问 DeepSeek（轮 249）：PEAD 入场锚 —— 本轮把「外生复核」从 n=103 扩到全窗 15,454，
   并且**证伪了原件里那张 hit/late 表**（它在 gap==1 子集上是恒真量）。
带「恒真证明 + 新的实测主量（gap 分布）」重问：锚到底错没错、以及三件待裁怎么落地。

⚠ 纪律（承本仓惯例）：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝落盘；
⚠ 提问已抽象化（⛔ 不含凭据 / 用户数据 / 项目内部路径 / id）。
⚠ 喂进去的事实本笔逐条自核，且**把对我有利与不利的都写进去**。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-pead-anchor-r249-20261004.md"

Q = """⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。请把「动手条件 / 停手条件」写清楚。

【背景】单人-单机 A 股量化研究项目，一个 Agent 维护。一个 PEAD（财报后漂移）事件研究已按 hash 冻结三个工件，
报告只许追加。研究的**入场锚**规则（实现版）逐字为：
`entry_date = (<= pub_date 的最后一个交易日) + 1 个交易日`，其中 `pub_date` = 事件表里的公告日期。
复审用一条【外生复核】去验锚对不对：把 `entry_date` 与 `first_td_after(display_date)` 比，
`display_date` 取自一个免费门户的公告列表 API 的 `display_time` 字段（称它「真实发布日」）。
原结论：**「pub_date 为交易日的事件，entry 锚比真实可交易首日【晚 1 个交易日】」**，样本 n=103（45 只票）。

【★ 本轮我做的两件事】

**（一）把样本从 n=103 扩到全窗 15,454 条**（该窗 = 全事件集 86,984 的前 17.9%；窗外无免费时刻源）。
按【分类节点只取定期报告】直接扫窗口，得到 15,454/15,540 连接成功（99.45%）。结果：
· `pub_date` 是交易日：n=11,970，命中 0 / 晚 1 交易日 11,970（100.00%）
· `pub_date` 非交易日：n=3,383，命中 3,383 / 晚 0（100.00%）
⇒ 数与 n=103 的结构完全一致，只是样本大 149 倍、且**干净到两边都是 100%。**

**（二）⭐ 我随后证明：这个 100% 是【恒真】的，不是证据。**
实测两格**零例外**：`(pub_date 是交易日, delta) → {(是, +1): 11970, (非, 0): 3383}`。
代数原因：外生复核**先筛了 `gap==1`**（gap = pub_date − display_date 自然日），于是
`display_date = pub_date−1`；相邻自然日之间没有交易日 ⇒ `first_td_after(pub_date−1) = pub_date`；
而 `entry = last_td_le(pub_date)+1td = pub_date+1td` ⇒ delta 被**唯一确定** = 交易日?+1:0。
⇒ 那张 hit/late 表**只重述了「entry 规则」∧「gap==1」**，⛔ 不含关于锚正确性的任何独立信息。
（喂靶确认它并非全废：把 entry 规则换成 +0 ⇒ 命中 0→11970；换成 +2 ⇒ 其它 0→11970。
 ⇒ 它是合格的**实现保真**检查，但⛔ **验不了锚**。）

**（三）⭐ 我把「含信息的那一半」单独量了出来**：`gap` 分布（这个是经验量，⛔ 非恒真）
· gap = 1 自然日：**15,353 / 15,454 = 99.346%**
· gap = 0：57（0.369%）· gap = −2：6 · 其它（含 42 条 display 晚于 pub_date 的重复挂网痕迹）：38
读法：事件表的 `pub_date` 与门户 `notice_date` 同值，而门户的 `notice_date` 比它自己的 `display_time` 晚**恰好一天**
⇒ 在 99.35% 的事件上，公告在 **`pub_date` 的前一晚**就已挂网。

【⚠ 四条对我结论【不利】的 caveat（请一并纳入，⛔ 别只顺着我）】
1. `display_time` 是**门户时刻**，与交易所官方披露时刻是否同一**未核**。若它只是门户入库时刻，
   则「前一晚已公开」这一条**可能不成立**，锚也就**没错**。（我实测：交易日的 display 小时分布集中
   在 15:00–19:00，与官方盘后窗 15:30–19:00 相符，但也有 20:00+ 的尾巴 —— 这只是**相符**，不是**同一**。）
2. 只有 17.9% 的事件在可测窗内；**窗外 82% 仍未核** ⇒ 任何「全量锚错」的断言都越界。
3. 15,540 里有 86 条（0.55%）连不上公告；其中 0 只是「整票无定期报告」⇒ 疑为连接键/标题口径差异，**未核**。
4. 我这条「恒真」判定**也可能有洞**：我只在 `gap==1` 子集上证明了被逼定；`gap∈{0,−2,其它}` 的
   少量样本（共 ~101 条）**没纳入恒真证明**。请判：这会不会让「恒真」结论过头？

【冻结/授权边界（⛔ 硬，不变）】
· 三个工件已按 hash 冻结；报告只许追加；**重跑需新运行编号**（开新编号 = 改冻结面）。
· 机制冻结：⛔ 不新增守卫 / 闸 / 待办条目。
· **授权只解「做事的许可」（补分析 / 修 / 同步已有裁决）；⛔ 不解「关记录」（关格 / 写库 / 解冻）。**
· 只许免费途径 · ⛔ 不写生产库 · ⛔ 不打印凭据。

【请逐条回答（短）】
1. ⭐ 承不承认「原件那张 hit/late 表是恒真、不能作为锚正确性的证据」？若承认，**原来那条结论
   （『交易日事件晚 1 交易日』）还剩多少效力**？它现在的**唯一合法支撑**是不是就只剩 gap 分布 + 那条前提？
2. ⭐ 在 caveat 1 未核的前提下，「锚晚 1 个交易日」这件事**该写成什么强度**？（我要的是一句话的措辞，不是态度。）
3. 承不承认我第（三）节的做法（把恒真的那半废掉、只留含信息的那半 gap 分布）是**对的方向**？
   ⛔ 若你认为我这次自己又犯了同类病（拿一个自造量当证据），**直说，并指出我漏了哪个对照**。
4. 三件待裁怎么落（⛔ 别把清单写成待办）：
   (a) 要不要**开新运行编号重跑**已冻结的主运行（换锚）？现在多了「恒真 + 99.35% gap」这两个新事实。
   (b) 一条只读闭审计脚本里有一句**断言**：「实测通路【全部】只到日」。实测已不成立（有一条带毫秒），
       而它**静默为真**（那条新通路被我刻意放在它读的键之外）。三种改法任选，请指出该选哪个、为什么：
       ① 把新通路写进它读的键（rc 0→1）② 改成「在它读的那组通路内」的限定语 ③ 保持不动、只在报告里披露。
   (c) 一条完成判据的最后一句是「若已落盘数据无公告时间戳 ⇒ 输出 not_computable」。
       本地数据**有** `pub_date`（只到**日**）。问题：**允不允许用「外部窗口规则」覆盖这句**？
       以及**「时间戳」含不含「只到日」**？
5. 在「机制冻结 + 关记录归用户 + 工件已冻结」下，**本轮该做什么、在哪一步停**？给清单。
"""


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^\s*DEEPSEEK_API_KEY\s*=\s*(.+?)\s*$", txt, re.M)
    k = (m.group(1).strip().strip('"').strip("'") if m else "")
    print("key len =", len(k))          # ⛔ 只打长度，⛔ 不打值
    return k


def main() -> int:
    key = _key()
    if not key:
        print("no key"); return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "temperature": 0.3, "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1800) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]; m = ch["message"]
    c = (m.get("content") or "").strip(); rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘"); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询 · 轮 249（2026-10-04）：**PEAD 入场锚 —— 恒真发现 + 全窗 gap 分布**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含用户数据、⛔ 不含项目内部路径/id）。\n"
        "> ⚠ 喂进去的事实**本笔逐条自核**，且**含四条对我结论不利的 caveat**（含「我的恒真判定自己也可能有洞」）。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
