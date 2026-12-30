# -*- coding: utf-8 -*-
"""问 DeepSeek：**「审计基线快照」与「提交闸门」之间的死循环该怎么解**（⚠ 抽象化）。

⚠ 提问**已抽象化**：⛔ 不含项目内部文件名/id、⛔ 不含任何凭据。
⭐ 按本仓 `_ask_deepseek_*` 惯例：带**我的倾向 + 全部一手实测**，并明确请它**直接说缺陷**。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent

Q = """你是资深的**工程治理 / 构建系统**架构师。请**深度思考**，
**只给结论，不超过 1200 字**，⛔ 不展示推理过程。
⚠ **如果我给的推荐有缺陷，请直接说**；⛔ 不要顺着我。

## 背景（已抽象化）

单人维护的系统里有一个**提交前钩子**：它会跑一个**写面审计脚本**，
把「代码里所有会写数据/下订单的调用点」扫成一个**基线快照**；
提交时把**当前工作区的扫描结果**与**上一次提交里的快照**比，
**不一致就拦**（要求你先把快照更新并**单独提交**，再提交代码）。

⚠ **它自己声明的三条**（逐字）：
1. 「读上次快照（**优先 HEAD 提交版本**，保证 diff 基准 = HEAD 而非被本地落盘污染的工作区文件）」
2. 「⚠ **绝不回退工作区文件**：否则 HEAD 无快照时**自己比自己，diff 恒空 = 自欺（假阴性）**」
3. 「**退出码 3 = 无 HEAD 基准，diff 无法计算** ⇒ 钩子判『**无法判定**』并**拦截**」

⚠⚠ **现在的症状是一个【非终止循环】**（⚠ 而我只实测到它的**一半**）：
- ⭐ **情形 P**（这次的改动**含** `.py`）：钩子打印「三步」（更新快照 → 单独提交快照 → 再提交代码），
  而其中有一跳**自带旁路**（不走钩子）⇒ ⭐ **有出路，只是多一跳** ✓
- ⛔ **情形 L**（这次的改动**不含** `.py`，但含 `json`/`yaml`/`config`）：
  ⚠ 那个自带旁路的分支**根本不会触发**（它的判据是「有 `.py` 吗」）
  ⇒ ⚠ **于是同一段提示被原样再打印一次** ⇒ ⭐ **这才是真非终止循环** ✓

⚠ **旁证（实测）**：那个快照文件的**单文件提交历史上共 45 次**，
⚠ 而最近三次的 `--stat` 都是 `1 file changed` ⇒ ⭐ **说明那 45 次全都是靠「绕过钩子」通过的** ✓

## 请只给结论，回答：

**(1)** ⭐ **该不该修**？⚠ 还是说「**绕过钩子是设计内的**（它就是给人一个『我知道我在干什么』的出口）」？
⭐ **请给一条判据**（什么条件下必须修、什么条件下「人工绕过」是可接受的）。

**(2)** ⭐ **若修，改哪一处**？我想到的候选（⭐ 请评估，⛔ 不必限于）：
- (a) **放宽那个自带旁路分支的判据**（⛔ 不再只看「有没有 `.py`」）
- (b) **让 `_load_prev` 在 HEAD 无快照时回退到工作区文件**
  —— ⚠ **但那正是它有意避免的**（它自己写着「否则 diff 恒空 = 自欺」）
- (c) **把「快照的提交」与「代码的提交」彻底解耦**（⚠ 例如快照不进 git，改成别的基准载体）
- (d) **让钩子在「无法判定」时【放行并告警】**，而不是拦
⚠ **我倾向 (a)**：理由是「⭐ 那条旁路已经存在、只是**判据太窄**；
把它放宽**不改变任何判定语义**，只是让【同一条出路】对两种情形都可用」。
⚠ **这个推荐成立吗？** ⚠ 特别是：**(a) 会不会把旁路放宽到【该拦的也不拦了】**？

**(3)** ⚠⚠ **一个我拿不准的点**：⭐ 「**diff 基准必须是 HEAD**」（它有意这么设计）
⇒ ⚠ 那么「**更新快照并单独提交**」这一步**永远是不可省的一跳** ⇒
⭐ **这算不算「闸门把自己的基准变成了一个需要人工维护的产物」？**
⚠ **请给一条判据**：什么时候该让基准**自动跟随**（⚠ 哪怕有「自欺」的风险），什么时候必须**钉在 HEAD**。

**(4)** ⚠ 一个副作用：⚠ 若改成「无法判定时放行 + 告警」，
⭐ **那条告警该落在哪里才能被【真的看见】**（⚠ 而不是又变成一条没人读的日志）？
⚠ 一句话，⛔ 不要展开。

**(5)** 一个我**没想到**的维度（一句话）。
"""


def main() -> int:
    env = dict(re.findall(r"^\s*([A-Z_]+)\s*=\s*(.*)\s*$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key")
        return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 16000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=420) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), ch.get("finish_reason")))

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-snapshot-gate-deadlock-20260928.md"
    p.write_text(
        "# DeepSeek 咨询（2026-09-28）：**「审计基线快照」与「提交闸门」之间的非终止循环该怎么解**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部名/id、⛔ 不含凭据）。\n"
        "> ⭐ 用户 2026-09-27 逐字：「有什么要**设计、裁决等（注意是等）**问题，把详细内容问 deep seek，\n"
        "> 之后结合你的深度思考得到最优并处理（我授权）」\n"
        "> ⚠ 带了**我的倾向 + 全部一手实测**，并明确请它**直接说缺陷**。\n\n"
        "## 我的提问\n\n```\n" + Q + "\n```\n\n"
        "### 结论（`content`）\n\n" + (c or "（空）") + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + rc + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % p.name)
    print()
    print(c if c else "(content empty; tail of reasoning below)")
    if not c and rc:
        print(rc[-2500:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
