# -*- coding: utf-8 -*-
"""问 DeepSeek 外部顾问。**默认**问的是：「授权『你自己裁决到底』」与「『外部否决』格一律不能自己动」的边界在哪。

⭐ 2026-10-04 参数化：`--q <提问文件>` / `--out <输出.md>`（⛔ 不另写第二个提问脚本 —— 全仓只用这一把）。
   缺省仍是内嵌的那份边界提问（保留为**已落盘证据**的一部分）。

⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝落盘；
⚠ 提问必须已抽象化（⛔ 不含凭据、⛔ 不含用户数据、⛔ 不含真实本地路径）。
⚠ 喂进去的实测**必须本笔先自核**（准则：问外部之前先复核我喂给它的事实）。
⚠ 触发点：用户 2026-10-04 授权「遇到本要由我裁的：裁决/设计类/冻结等问题 ⇒ 先分析 ⇒ 顾问 ⇒ 决策最优 ⇒ 执行到底」。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
DEF_OUT = (ROOT / "docs" / "audit-staleness-20260925"
           / "deepseek-veto-vs-mandate-20261004.md")
DEF_TITLE = "**授权「你自己裁决到底」 vs 「外部否决格不能自己动」的边界**"

Q = """⭐ 直接给结论与可执行判据，⛔ 不要长篇推理。我会照你的判据动手，所以请把「动手条件 / 停手条件」写清楚。

【场景】单人-单机 A 股**模拟盘**系统，一个 Agent 长期自主维护。有一份**待办账本**（500+ 行，行形状 = | id | 描述 | 处置 | 状态格 |），
其中 **134 条未收口**。系统自带一个**只读分类器**，把这 134 条分桶（我在本笔当场复跑，闭合：134 = 83 + 9 + 29 + 2 + 11）：
  · `外部否决` **83 条** —— 判据是该行状态格内**含**「归用户 / 待裁 / 待用户 / 等用户 / 须先点名 / 用户点名 / 用户点头 / 请你裁」
  · `其它(需人读)` 9 · `维持不闭` 29 · `到期核查` 2 · `已修/已实现` 11

【该分类器自己声明的规矩（我逐字读的，⛔ 非转述）】
  · 「本器只【报】，⛔ 不【关】」
  · 「**关闭是不可逆的记录动作**，且审计对它有 veto」
  · 「**批量关闭由人读之后再做**」
  · 「`外部否决`：格内含『归用户/待裁/待用户/等用户』→ ⛔ **不能自己动**」

【另一份内部文档里的一条判别式（同样逐字读自源文件）】
  · 「改『待裁』标记之前先问：**那条裁决，我在【别处】找得到吗？**」
  · 「找得到（代码注释/提交信息/决策页）⇒ 那句是**漏同步** ⇒ 同步它」
  · 「⛔ 找不到 ⇒ **用户授权的只是【做这件事】，⛔ 没说过【关掉这条】** ⇒ 那句是**真实状态** ⇒ **一个字都不要动**；动它 = 代做那个裁决」

【人刚刚（今天）给的指令，逐字】
  「遇到【本要由我裁】的：裁决、设计类、冻结等问题：请你**先分析思考**（利用一切手段，包括网络/文献/开源社区），
    **详细内容通过外部顾问**，最终结合你的深度思考，**决策最优后执行到底**。（我授权，我全部点头）。」
  —— ⚠ 同一个人**更早**说过：「以后都不必询问我」（但他明确把那次授权面限在「安排并行队员」，⛔ 不含改权限/写生产库）。
  —— ⚠ 更早还有一条（一份外部复核留下的）：「人类**点名问题 ≠ 解冻**，除非明确说『允许改机制』」。

【一个具体条目 X（真实裁决现场）】
  · 它的**缺陷本身已确证修好**：修复提交在主干上（祖先判定 rc=0）；现码里早退语句**确实排在**所有写操作之前；
    有一条**反向夹逼**测试（拿旧实现喂靶 ⇒ 2 failed / 7 passed，换回新实现 ⇒ 9 passed）；
    活路径上**实测对照**旧 vs 新（同参下，库状态 + 标准输出**逐字相同**）；活路径的调用点**不带**那个危险参数。
  · 外部顾问（同一模型）先前对它的判决逐字是「**条件性关**」，三个条件：A 另立一条「同类缺口」记录 · B 关闭记录里写死限定语 · C 关闭前做最小活路径验证。**C 已实测满足**。
  · ⚠ **而它的状态格里，过去 3 天由我追加了 5 段**，每段都写着不关的理由，逐字包括：
    「『已复核但仍开』⛔ ≠『已完成未关』」 · 「批量关闭由人读之后再做 ⇒ **判决归人**」 ·
    「请把**两件分别裁**（开/关是动作，属人；补测试是新增闸，属机制冻结面）」 · 「**本笔未翻首标记**」
  · 两个历史轮次都考虑过关它，都援引上面那些句子**拒绝了**。

【问题（请逐条答，⛔ 不要合并）】
 Q1 ⭐ **今天那句「本要由我裁的，你自己决策到底」，改变了什么、⛔ 没改变什么？** 请给**边界判据**。
    我的两个候选读法，请选一并说明：
     ㈠ 凡状态格含「待裁/判决归人」⇒ **整条都不能动**（分类器原文）
     ㈡ 区分「**活没干、在等许可**」⇒ 现在归我，可做；vs「**活已干完、只差记录判决**」⇒ 仍归人
 Q2 ⭐ 对上面那个具体条目 X：**现在关，还是仍不关？** 请给**一条可复跑的判别式**，⛔ 不要只给「看情况」。
 Q3 ⭐ 83/134 落在 `外部否决` 桶。在「⛔ 不翻记录」的约束下，**这个人今天这句授权，最高杠杆的用法是什么？**
    请给一个**可执行的形状**（⛔ 不要「多做分析」这种回答）。
 Q4 ⭐ 请给一条**通用判据**，让下一个接手者**不必每轮重审这件事** —— 要求：它能被判成**真/假**，
    且 ⛔ **不许**写成「凡是『待裁』都别动」这种**恒真**的句子（⚠ 恒真的守卫等于没有守卫）。
 Q5 ⚠ **反方**：请给一个**我会做错的方向**（我按你 Q1 的边界走，最可能在哪一步越界、或哪一步漏做？）
    以及**我该拿什么当场自查**。
"""


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^\s*DEEPSEEK_API_KEY\s*=\s*(.+?)\s*$", txt, re.M)
    k = (m.group(1).strip().strip('"').strip("'") if m else "")
    print("key len =", len(k))          # ⛔ 只打长度，⛔ 不打值
    return k


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="问 DeepSeek 顾问（唯一入口）")
    ap.add_argument("--q", help="提问文件（UTF-8）；缺省 = 内嵌的边界提问")
    ap.add_argument("--out", help="输出 .md 路径；缺省 = docs/audit-staleness-20260925/deepseek-veto-vs-mandate-20261004.md")
    ap.add_argument("--title", help="输出文件第一行标题；缺省沿用内嵌提问的标题")
    a = ap.parse_args(argv)

    q = pathlib.Path(a.q).read_text(encoding="utf-8").strip() if a.q else Q.strip()
    out = pathlib.Path(a.out) if a.out else DEF_OUT
    title = a.title or DEF_TITLE
    if not q:
        print("⛔ 提问为空 ⇒ 不发"); return 1
    print("提问字符数 =", len(q), "· 输出 =", out)

    key = _key()
    if not key:
        print("no key"); return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1800) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]; m = ch["message"]
    c = (m.get("content") or "").strip(); rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘"); return 2
    lines = "\n".join("> " + l for l in q.splitlines())
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "# DeepSeek 咨询（2026-10-04）：" + title + "\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含用户数据、⛔ 不含真实本地路径）。\n"
        "> ⚠ 喂进去的实测**本笔已自核**（准则：问外部之前先复核我喂给它的事实）。\n"
        "> ⚠ 触发点：用户 2026-10-04「遇到本要由我裁的：裁决/设计类/冻结等问题 ⇒ 决策最优后执行到底」。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % out); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
