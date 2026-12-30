#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""问 DeepSeek：**在「人已全部点头」的新授权下，怎么把一个 111 条的未收口清单真正推完**。

⚠ 触发：本仓明规「凡我自己定的口径边界/按推荐动手，动手前先问」。
⚠ 提问已抽象化：⛔ 不含凭据、⛔ 不含真实路径/项目标识符/人名。
"""
from __future__ import annotations

import json
import os
import pathlib
import urllib.request

Q = """我在维护一个**单人 AI 量化研究系统**的待办总账（一个 Markdown 表，每行一条，带「描述 / 触发条件 / 状态格」三列）。
现在要你判「**我该怎么把它推完**」这个策略问题。

## 一、现状（都是实测数，不是估计）
- 总条目 **575**，未收口 **111**。
- 111 的构成（用仓里自己的分桶器跑的，口径 = 该行在等什么）：
  - **等你**（= 该行自陈「要人点头 / 要人裁 / 归用户」）**64 条**
  - **等条件**（= 行内写「未核 / 待核 / 未验证 / 待部署 / 未实现 / 零对象」这类词）**37 条**
  - **说不清** **10 条**
- 另有一个视图：**8 个「片」**（按「要你点头的那件事」聚类），每片一条 `one_action`，供人**一次点头裁一片**。
- ⚠ 历史上我做过一轮「收口普查」，结论是：一个 134 条的候选清单里，**真正可收口的 = 0 条**。原因：这些行**不是「没人做」，而是「做完也不该由我单方面判收口」**（行内自陈「归人」「请你裁」「无做完判据」）。

## 二、刚刚发生的变化（这是本题的关键）
系统的所有者（唯一的人）刚说了一段话，大意逐条是：
1. 「我**全部点头并授权**」；
2. 「把未收口中（**除了观察项目、等日期等等**）**全部推完并收口**，不要浪费时间、停不下来还有未收口」；
3. 「你先分析思考，然后**通过你（外部顾问）**，最终结合你自己的深度思考，**决策最优后执行到底**」。

## 三、我不能越过的两条硬约束（⚠ 请把它们当【物理约束】，⛔ 不是「尽量」）
- **P1 · 不能写生产数据库。** 本机有一个**权限分类器**在拦：它会拒绝一切对生产库的 DDL/DML。它自己写的解除条件逐字是「**只有人自己的消息点名了这个生产库与这次具体改动**才会放行」。而且这条拒绝**作用于结果本身** —— 换工具/解释器/子代理/下一轮都不算。仓内先例逐字：「⚠ **「用户说了」也不够 —— 还要【点名了那个动作】；`blanket`『全部点头/按你推荐』覆盖不了【未逐项列过的动作】**」。
- **P2 · 不能提交。** 工作树是**多会话共享**的，树上有别人未提交的在飞改动。⛔ 裸提交会把别人的暂存一起卷走。
- （可放宽的一条：系统的「机制冻结」条款 —— 只有**人明确指令**、**可复现的任务阻塞**、**安全/一致性事故**三类能解冻。人这次说的「全部点头并授权 + 决策最优后执行到底」我读作**① 人类明确指令**，可以对**已被点到名的那几条线**解冻。）

## 四、我自己的初判（请**推翻它**，如果你不同意）
我倾向认为：这 64 条「等你」里，**绝大部分仍然推不动** —— 因为它们等的不是「一个动作」，而是「**人自己的话点名了那个动作**」（P1）。所以「全部点头并授权」这个 blanket **恰恰是 C8 先例逐字说「覆盖不了」的那种授权形状**。
⇒ 我怀疑正确的做法不是「去关 64 条」，而是「**把 64 条压成少数几个「一次能裁完」的决定包**」。
⚠ 但我不确定，而且我担心这是我**为了少干活而自证合理**。

## 五、请你回答
1. **我的初判对吗？** 具体：在一个单人项目里，当所有者说「全部点头并授权」，而系统里有一条**项目自己的判据**说「blanket 覆盖不了未逐项列过的动作」——这两者**冲突**吗？该按哪个走？为什么？
2. **64 条「等你」里，有没有一类是「其实不需要新授权」的？** 例如：行内自陈「归用户」但真正缺的是一个**技术判据**（做完判据），而不是一个**决定**。给我一个**可操作的分类谓词**，能把「缺决定」与「缺工作」分开。
3. **对必须写生产库的那几条**，在 P1 之下，我能做到的最远一步是什么？（我已知：写落地脚本 + dry-run + 回滚清单 + 目标行数报告。⛔ 但「先落地、默认关闭、等人点名再打开」这类**影子落地**算不算绕？请判。）
4. **给我一个执行序**：在「不能写库 + 不能提交」之下，**哪些事是可以现在就做完并收口的**？请按「先做哪个」排序，并给**每类的完成判据**（能跑的一条命令或一条断言）。
5. ⚠ 最后：**我有什么没想到的失败模式？** 特别是「为了把数字做小而误关条目」这一类 —— 我的仓里已经有过一次「把等用户点头的事当成已做完一起关掉」的事故。

请给：每问的**判决**、**理由**、**可执行的下一步（含判据）**，以及**你不同意我的地方**。"""
OUT = pathlib.Path(__file__).resolve().parent.parent / "docs/audit-20261006/deepseek-backlog-drive-20261006.md"


def _key() -> str:
    k = os.environ.get("DEEPSEEK_API_KEY")
    if k:
        return k
    env = pathlib.Path(__file__).resolve().parent.parent / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.strip().startswith("DEEPSEEK_API_KEY"):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("no DEEPSEEK_API_KEY")


def main() -> int:
    key = _key()
    print("key length =", len(key))          # ⛔ 只打长度，永不回显值
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1800) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘")
        print(c[:400])
        return 2
    OUT.parent.mkdir(parents=True, exist_ok=True)
    q = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-10-06）：**在人已「全部点头」之下，111 条未收口怎么推完**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含真实路径/项目标识符/人名）。\n"
        "> ⚠ 触发：本仓明规「我自己定的口径边界，动手前先问」。\n\n"
        "## 我的提问（全文）\n\n" + q + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
