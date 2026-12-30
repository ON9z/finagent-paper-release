# -*- coding: utf-8 -*-
"""问 DeepSeek（第十二轮）：**先认错 —— 我喂你的「17」是【错题条数】，不是【标签数】**。

这一轮与第十一轮同形状（[[work-style-facts-fed-to-outsider-need-selfcheck]] 的**第三次**）：
  第九轮我写「本地 39 个错按【失败面】拆 = 契约面 **17** + 语义面 22」—— 那是**错题的条数**。
  你在 §4.2 里把它转成了「先把本地错题聚类成 contract_failure_taxonomy_v1.yaml（**17 个标签**）」
  ⇒ ⛔ 我照单把它抄进了例外单 §4 的规则表（`docs/mc4-training-exception-sheet-20261008.md:622`）。
  ⚠ 而我现在**当场重跑了那 17 条**（旧回包没存原文，只能重跑），读了**原始回复**。

⛔ 本轮只裁 **§4 数据合成的落地形状**（判据集是否仍适用 / 分层标签集 / 训练 prompt 形状 /
   修复对是否要 / 抖动地板）。§2 判据行与 §3 训练栈**不重开**（除 Q1 若你判「判据不适用」）。

⛔ 只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第十二轮）：**先认错 —— 我喂你的「17」是【错题条数】，不是【标签数】**。

═══ 先认错（与第十轮、第十一轮同形状，第三次）═══
第九轮我逐字写给你的是：「本地 39 个错按【失败面】拆 = **契约面 17** + 语义面 22」。
⇒ 那 17 是**错题的条数**。
而你第九轮 Q4 的答案里写：「先把本地错题**聚类**成 `contract_failure_taxonomy_v1.yaml`（**17 个标签**）」，
⇒ ⚠ 我**没有再问一句**，直接把它抄进了例外单 §4 的规则表。
⇒ ⛔ 这是**我的**错：我把一个**计数**当成了**标签集**喂给你，再把它当成你的结论抄下去。

═══ 于是我去做了第九轮就该做的那件事：把这 17 条的【原始回复】读出来 ═══
⚠ 旧运行**没存回复原文**（`logs/tmp/_eval_frozen_calls.db` 只有元数据、`task` 列全 NULL）
⇒ 只能**当场重跑**同一份 prompt、同一个 `temperature=0`。三次探针落盘：
`logs/tmp/_probe_contract17.out.txt`（17 条全量）· `_probe_attribution_2x2.out.txt`（4 臂对照）
· `_probe_run_variance.out.txt`（同题重复 6 次）。审计件：`docs/audit-20261008/contract17-mechanism-probe-20261008.md`。

⭐ **按【原文】归类，17 条只有 6 种形状，其中两种是【题面自己的字符】**：

  ★A. 逐字吐出题面那句出口从句 —— **6 条**（tc02 tc03 tc09 tc26 tc28 tc49）
       原文一律是 `{"tool": null}`（14 字符）。
       来源：`evals/run.py` 的 `build_prompt` 对**每一条** tool_call 题追加：
       「若这条请求**不需要调用任何工具**，直接输出 {"tool": null}（不要编造工具名，也不要省略这个键）。」
       ⚠ 而实测 **53/53 条 tool_call 题都带 `no_tool_contract: true`**（`criteria.no_tool` 只有 5 条）
       ⇒ 这句在**全部 53 题**上都可见。
       ⚠ 且 `evals/run.py:244-253` 的注释逐字写着这是**有意**的，动机是**准则 21**
       （「否则 prompt 里的这句本身，就成了一条模型可见的提示」）。
       ⇒ ⭐ 为躲一个洞开的这个洞，现在在 53 题上**全可见**，而 6 条题**照着它答**。

  ★B. 把题面的 `*` 必填标记**抄进 JSON 键名** —— **5 条**（tc01 tc06 tc14 tc19 tc52）
       原文逐字：`{"tool": "query_market_data", "args": {"symbol*:": "600519", "days": 1}}`
       来源：`evals/run.py::tools_hint()` 把参数渲染成 `f"{k}{'*' if k in req else ''}"`，
       表头是「可用工具（`*` = 必填参数；**参数名必须与这里一致**）：」
       ⇒ ⭐ **展示出来的"参数名"就是 `symbol*`**。
       后果两种：3 条（tc01/tc14/tc52）键名错 ⇒ 判词 `缺必填参数 'symbol'`；
                 2 条（tc06/tc19）星号顶在引号上 ⇒ **JSON 语法坏掉** ⇒ 判词 `回复不是 JSON 对象`。

  C. 其余 6 条：fm05（`details` 写成了字符串 `"{}"`，期望 object）· fm19（键名错，且把
     `key=news:semi` 读成了键名 `news:semi`）· tc15（`沪深300` vs 期望 `000300`）·
     tc32（污染题）· tc34（`投资者关系 分红` vs 期望 `分红`）· tc41（本次通过）。

⭐⭐ **而 A、B 两件渲染，生产里都不存在**：
`src/agent/orchestrator.py:1181/1199` 调 `get_tool_registry().schemas(...)`，交给
`src/agent/llm_client.py` 的 `payload["tools"] = tools` + `tool_choice = "auto"`（原生 tool-calling）。
⇒ **生产里的模型从来看不到 `symbol*`，也看不到那句出口从句。**

⭐⭐ 且**同一个坑，`evals/run.py` 自己的注释里已经记过两次**：
  · `:201-204`（2026-09-21）逐字：「原来这里只给**工具名清单**，却按**参数名**判对错 …
    **⇒ 我让它们猜一个我从未展示过的契约，然后按猜不中扣分。那不是能力差异，是我的题错。**」
  · `:256-263`（2026-09-22，`direction` 映射）逐字：「**是我把它逼错的**，不是它能力不行」。
  ⇒ 这次是**第三次**，方向相反：上次**没展示**，这次**展示了错的**。

═══ 摘掉渲染件的对照（⚠ 单样本，只报方向，我不拿它做归因）═══
  臂 arm0 逐字原样（对照） · arm1 只摘 `*` · arm2 只摘出口从句 · arm3 两件都摘
  A 组（6 条）：arm0 0/6 · arm1 **2**/6 · arm2 **4**/6 · arm3 **6**/6
  B 组（5 条）：arm0 0/5 · arm1 **4**/5 · arm2 **3**/5 · arm3 4/5
  对照 5 条（tc04/tc05 应✅ · tc08/tc15/tc34 应❌）：**四臂逐条不变** ⇒ 摘法没打坏别的东西。
  ⚠⚠ **唯一变量法没被满足**：arm1（只摘 `*`）动了 2 条 A 组，arm2（只摘出口从句）动了 3 条 B 组。
  ⇒ ⛔ **单臂归因我不作结论**；可下的只有**聚合方向**：那 11 条从 **0/11 → 10/11**。
  ⭐ 副产品：tc19 摘掉 `*` 后**不再**是契约面错（JSON 合法了），变成**语义面错**
    （`search_news` vs 期望 `get_recent_news`）⇒ **它会在两个面之间迁移**。

═══ 抖动地板（同题重复 6 次，`temperature = 0.0`）═══
  16 题（tc01..tc52 + tc15/32/34 + tc04/05）× 6 轮 = 96 次调用：
  **稳定失败 13 条 · 稳定通过 2 条（tc04/tc05）· 抖动 1 条（tc06，1/6）**。
  ⚠ 另有一个**独立翻转**：tc41 在两次**逐字原样**的复跑里，一次吐 `{"tool": null}`、一次答对。
  ⚠ 我只测了 arm0 的抖动；arm1/arm2/arm3 的每格仍是**一次抽样**。

═══ 判据行（你的第九轮 Q1=(c)，逐字，我没改）═══
  `net >= 16`（单侧 exact McNemar `p < 0.05`，`net = b - c`，`p = P(Bin(b+c, 0.5) >= b)`）。
  域 `C0 = C \ {tc32}` = 202，`|S0| = 16`，`C` 里契约面 = 17。
  ⚠ 机械化后果（计划件 `docs/mc4-local-model-training-plan.md:670` 已逐字记）：`|S0| = 16` 上
  `net >= 16` ⟺ `b = 16 且 c = 0` ⇒ **近乎必然回滚**。

═══ 请你裁（⛔ 每个都选一个，不要「视情况」）═══
Q1. **判据集还适用吗？** `|S0| = 16` 里，**11 条的失败直接由【评测独有】的渲染件产生**
    （`*` 标记 5 条 + 出口从句 6 条），而生产走原生 tool-calling、没有这两件。
    在这条判据上训练，等于教模型**不要相信题面明写的东西**（题面写 `symbol*`，要它输出 `symbol`）。
    ⇒ (a) **判据集不动，照训**（理由：评测口径就是评测口径，模型跟着题面走是它自己的问题）
    ⇒ (b) **先改题面渲染再训** ⇒ ⚠ 请明说：`evals/run.py` 一改，`harness_sha256` 就不是基线那一份了
         （`tool_contract_v1/MANIFEST.json` 的 3a1ce114…），**基线 164/203 的同一性没了**。
         而你的第五轮 Q1=(a) 刚刚把 v1 定为**现行主判**、把 v2 降为归档。
         你要我**第三次**动这个 harness 吗？动了之后主判是谁？
    ⇒ (c) **换判据集**（在**生产口径**上重建一套 target set）⇒ ⚠ 那是新建一套尺子，
         要重新出基线、重新预注册，工作量与 §4 合成数据可比。
    ⇒ (d) 别的（写明）。
Q2. **分层用哪一套标签集？** 现有三个互不相同的候选：
    ① §4.2 你写的「17 个标签」—— ⚠ 它的来源是**我误喂的条数**；
    ② **6 种判词/原文形状**（A 出口从句 / B 星号 / 缺键 / 类型错 / 枚举值自然语言 / 工具选错）；
    ③ §4.3 你写的**7 个破坏算子**（缺 required / 类型错 / enum 越界 / 多余键 / JSON 围栏 / 包裹错 / 层级错）。
    ⇒ (a) ② 实测形状（⭐ 我倾向：它是**量出来的**，另外两个都不是）
    ⇒ (b) ③ 破坏算子（理由：它与「合成数据的构造方式」一一对应）
    ⇒ (c) ② × ③ 的笛卡尔积分层
    ⇒ (d) 别的（写明总数上限怎么算）。
Q3. **训练 prompt 用哪一种形状？**
    ⇒ (a) **逐字用 v1 题面**（含 `*` 标记与出口从句）—— ⚠ 训练分布 == 评测分布，
         但训练目标里就含「无视题面明写的字符」
    ⇒ (b) **干净题面**（去 `*`、去出口从句）—— ⚠ 训练分布 ≠ 评测分布，评测时仍会看到那两件
    ⇒ (c) **两半各半**（教它「两种题面都见过」）
    ⇒ (d) 别的（写明）。
Q4. **「修复对」要不要？** §4.3 你写「每标签正例 + 修复对（单点破坏 ⇒ target = 修复后的合法 JSON）约各半」。
    ⚠ 但**评测从不出示坏 JSON、也从不要求修**：`evals/run.py` 的四个 scorer 全是
    「给请求 ⇒ 要一份合法回复」。⇒ 修复对是在训一个**评测里不存在的技能**。
    ⇒ (a) 去掉修复对，全做「请求 ⇒ 合法回复」正例
    ⇒ (b) 保留（理由：作为正则则/去噪，哪怕评测不测）
    ⇒ (c) 别的（写明比例）。
Q5. **抖动地板：`net >= 16` 在噪声上可分辨吗？** 实测这台尺子 14/16 六次不动、tc06 抖、全集 tc41 翻过。
    ⇒ (a) 可分辨，判据行不动
    ⇒ (b) 该给判据加一条**重复性前置**（例如「同一模型连跑 2 次，翻转题数 <= 1」才计入判决）
         ⇒ 若选这条，请给出**具体数字**（几次、允许翻几条）
    ⇒ (c) 别的（写明）。

⛔ 别写「视情况」。⛔ 不知道的写「不知道」并说差什么。
⛔ 也请**明说**：上面 A/B 两件渲染件，**该不该算「模型能力不足」** —— 这是我的判断，我倾向「不该」，
   但我要你的独立判断，不要附和。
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
           / "deepseek-mc4-round12-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 第十二轮（§4 数据合成的落地形状 · 先认错：「17」是错题条数不是标签数）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round12_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 为什么要问：我当场重跑了契约面 17 条、读了**原始回复**（旧回包没存原文）⇒\n"
        "> **11 条失败直接由【评测独有】的题面渲染件产生**（6 条逐字吐出那句出口从句 `{\"tool\": null}`，\n"
        "> 5 条把 `tools_hint()` 的 `*` 必填标记抄进了 JSON 键名 `symbol*`），\n"
        "> 而生产走原生 tool-calling（`src/agent/orchestrator.py:1181/1199` + `payload[\"tools\"]`），\n"
        "> **看不到这两件**。同一类坑 `evals/run.py:201-204` 与 `:256-263` 的注释里已记过两次。\n"
        "> 一手证据：`docs/audit-20261008/contract17-mechanism-probe-20261008.md`\n"
        "> 探针输出：`logs/tmp/_probe_contract17.out.txt` · `_probe_attribution_2x2.out.txt` ·\n"
        "> `_probe_run_variance.out.txt`。\n"
        "> ⛔ 本轮只裁 §4 数据合成的落地形状；§2 判据行与 §3 训练栈不重开。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
