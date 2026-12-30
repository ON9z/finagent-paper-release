# -*- coding: utf-8 -*-
"""问 DeepSeek：在「不买数据 + 不绕验证码/付费墙」双约束下，卖方研报语料的免费获取【设计】。

⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝写文件；
⚠ 喂进去的实测结论**本笔已自核**（PROMPT 的「已实测」段逐条可复跑）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-free-route-20261003.md"


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$", txt, re.M))
    k = (m.get("DEEPSEEK_API_KEY") or "").strip().strip('"').strip("'")
    if not k:
        raise SystemExit("⛔ 读不到 DEEPSEEK_API_KEY（⛔ 本脚本不打印它的值）")
    print("key loaded: %d chars" % len(k))
    return k


PROMPT = """你是本项目（单人 + 一个 AI agent 自主推进的 A股量化 / 纸面交易系统）的外部技术顾问。
请**攻击**我下面的判断，⛔ 不要顺着我。

# 背景（已抽象，⛔ 不含任何内部文件名）

系统要建一个「**卖方金工研究语料库**」：把某家券商金工团队**公开发布**的研报 / 公众号文章，
做**全文留存**，供后续因子设计时当**外部对照**（例如它的滞后期规则、它的因子表现口径）。

约束（都是硬边界）：
- ⛔ **不购买**任何数据 / 数据库 / 会员（用户明令：只允许免费获取方式）
- ⛔ **不破解**验证码页 / 安全验证页 / 付费墙
- 需要**可复现**（能重跑）且**可复核**（能证明抓到的两次是同一篇）

# 已实测的事实（每一条我都自己跑过、可复跑）

1. 该团队通过**微信公众号**发文；某聚合搜索站**能索引到**它们 —— 我实测该站返回 **10 条**
   标题 + 摘要，其中一条正是目标系列的最新一期（摘要里带「本文数据截止日期为 2026/01/30」）。
2. 但该聚合站的**链接跳转端点**会把请求 302 到一个**验证码页**（`antispider`）。按上面的边界，
   我**没有**去绕过它 ⇒ 因此**拿不到原文 URL**。
3. 另一家财经门户的页面上有该主题内容，但该页面**自称**「**报告摘要如下：**」⇒ 只有摘要，⛔ 不是全文。
4. 主流搜索引擎的**精确短语**检索，对中文标题返回**完全无关**的结果（实测：它把「广发」匹配成了
   一家同名银行）。
5. 该聚合站与那家门户的**搜索页**本身可被直接抓取（HTTP 200、无 JS、无验证）——
   即**正文页大概率也能抓**，瓶颈**只在【拿到 URL】那一步**。

# 我的设计判断（请攻击）

「跳转端点被验证码挡住 ⇒ 这条通路判为**不可用** ⇒ 按判据记为『**拿不到**』并写明原因。」

# 请逐条回答

1. 这个判断**漏掉了哪些【正当】通路**？（⛔ 不要建议绕验证码 / 付费墙 —— 那不在候选里。）
   特别地：**摘要**与**全文**在这类语料需求里边界该怎么划？拿到**摘要**算不算「拿到了」？
2. 在「不买数据 + 不绕门」双约束下，一个**可复现**的语料获取设计应该长什么样？
   （方向提示：URL 的**稳定性**与**来源可信度**怎么排；**镜像 / 转载源**该不该用、用什么判据筛；
   **同一性**怎么证明 —— 我已实测整页哈希会变，因为页面里含随请求变的动态片段。）
3. ⚠ 我上面那 5 条「已实测」里，**哪一条其实是【代理量】**（即：它在某个方向上会骗我）？
   这是我最想知道的一问。
4. ⭐ 最后：**如果我只能再花 2 小时**，你会让我先做哪一件事？

# 输出要求

- 中文，逐条答。⭐ 给我的判断**打分：对 / 条件性对 / 错**，并说明。
- ⚠ 若我的前提有错、或问法本身有问题，**直接说**，⛔ 不要顺着我。
- ⛔ 不要「保持专注」这类空话 —— 要**能当场做的东西**。
- ⚠ **结论控制在 1800 字以内。**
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
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = (d.get("choices") or [{}])[0]
    txt = ((ch.get("message") or {}).get("content") or "").strip()
    fr = ch.get("finish_reason")
    print("finish_reason=%s  answer_chars=%d" % (fr, len(txt)))
    if not txt:
        raise SystemExit("⛔ 空回复 ⇒ 拒绝写文件")
    if fr == "length":
        raise SystemExit("⛔ 被截断 ⇒ 拒绝写文件")
    OUT.write_bytes(("# DeepSeek 顾问：「卖方研报语料的免费获取设计」（不买数据 + 不绕门）\n\n"
                     "> ⚠ 由 `scripts/_ask_deepseek_free_route_20261003.py` 生成；"
                     "⚠ **不是结论**，⭐ 结论由我结合深度思考落账本 / 机制。\n\n" + txt + "\n").encode("utf-8"))
    print("written ->", OUT.relative_to(ROOT), "(%d bytes)" % OUT.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
