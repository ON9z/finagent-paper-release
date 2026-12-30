# -*- coding: utf-8 -*-
"""问 DeepSeek（第十九轮）：P3 语义集**已造好**，裁它的【落地形状】。

背景：用户 2026-10-08「继续推，然后完成LLM所有相关」。
本轮我在**动手写跑批 harness 之前**先把形状问清（⭐ 记忆：形状类错**测试抓不到**，外部视角是唯一探针）。
⚠ 本轮我先把「我喂出去的事实」逐条标了性质（本轮当场实测 / 转述），⛔ 不混。

⛔ 只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第十九轮）：P3 语义可判别集**已经造好并落盘**，请裁它的【落地形状】—— ⛔ 别和稀泥。

═══ 0. 我喂给你的事实，**逐条标了性质**（⛔ 实测与转述不许混）═══

【本轮当场实测】(命令与输出都在我手上, 可复跑)
F1. 我造了 `evals/frozen/p3_semantic_v1/`：`tasks.jsonl`(60) · `negatives.jsonl`(60) · `labeling_worksheet.md` · `MANIFEST.json`。
    形状 **60 = 30 extract + 30 classify**，**6 个模板 × 10**。生成器 `evals/_gen_p3_semantic_v1.py`。
F2. ⭐ 生成器**自证**跑过：`good_of` 喂 `evals/run.py` 的**真** `_score_extract`/`_score_classify` ⇒ **60/60 绿**；
    每条的「schema 合法但语义错」负例 ⇒ **60/60 红**；
    **schema 不合法**的答案（extract 加一个多余键 / classify 给表外标签）⇒ **60/60 红**。
F3. 6 个模板：extract = `p3ex_t1_hold_pct`(持股占比,由「持有X万股/总股本Y亿股」算) ·
    `p3ex_t2_gap_pct`(跳空缺口%,带符号) · `p3ex_t3_stage`(事件进度,受控词表**写在题面里**)；
    classify = `p3cl_t1_rebalance`(双条件规则) · `p3cl_t2_disclosure`(三档阈值阶梯) · `p3cl_t3_window`(日期规则)。
F4. ⚠⚠ **203 那把尺【没有】 `template_id` 字段（实测 0/203）** ⇒「模板不相交」**只能**用派生代理：
    我实测 203 的派生模板键 = tool_call 23 / extract 45 / classify 6 / format 50 ⇒ **合计 124（≥124）**。
    ⚠ 而转述说「共用 8 模板」——**这两个数对不上**。⚠ 派生键是**代理量**（准则16），只能说「≥124」。
F5. 我用派生口径做了三项机器检查，P3 与 203 **零交集**：字段名集(203 有 45 个) / 标签集(6 个) / 标签词(18 个)。
    ⭐ 并且**喂了靶**：把 P3 形状的一行放进「参考集」⇒ 三条支路**各当场变红**（准则10）。
    ⚠ 但**第一版喂靶是错的**：我喂 203 的一条真 extract 期望它红，它**没红、也不该红**
    （P3 与 203 的 45 个字段集本就全不相交 ⇒「和其中1个不相交」是**恒真**）。
F6. 我造了 shot bank `evals/frozen/mc4_shot_bank_v1.json`：10 条 = extract 5 + classify 5，**取自已冻结的 203**
    （`shots 不从 P3 取`）。选取规则 = 「按**派生**模板键分组，(组内条数降序,键升序) 排，每组取 id 最小者，两类各取前5组」。
    ⇒ 得到 extract = `ex04,ex01,ex08,ex31,ex23` · classify = `cl01,cl26,cl16,cl46,cl41`。
    ⚠ 这条**排序口径原文没规定**（`p3_fewshot_v1.json` 只写「不随机抽」）⇒ 我标成了**补写**。
F7. 作业单 `labeling_worksheet.md`(25062 B) 我**机械核过**：⛔ 不含 `criteria` 整块、⛔ 不含 `expect`、
    ⛔ 不含任何负例答案。它只含 `evals/run.py:build_prompt(task)` 的**逐字输出**（= 模型将看到的同一份 prompt）。
    ⚠ 进一步量：extract 的**数值型**模板（20 条）里，本题块内能原样读到期望值的 = **0/20**。
F8. `p3_fewshot_v1.json` 的 `prompt` 块有三个槽 `system_sha256 / template_sha256 / schema_sha256`，
    ⚠ **全仓找不到它们各自的定义**（我读了 `docs/audit-20261008/p3-fewshot-freeze-optimal-20261008.md` 全文，
    它只写 `<冻结前填>`，⛔ 没写哈希**作用在什么上**）。文件现在 `is_frozen: false`。
F9. 本机跑批环境：ollama 0.34.2 · `qwen2.5-3b-instruct:latest` @ digest `26db174627ab…`(Q4_K_M) · RTX 4060 Laptop 8GB。
    已有 203 那把尺的基线 = `164/203`（tool_call 34/53 · extract 43/50 · classify 39/50 · format 48/50）。

【转述】(来自设计件/顾问, ⛔ 本轮未复现)
F10. 设计件 §6.4.3 逐字要求：类型只造 extract/classify · **锁 N=60** · 配比 30/30 · **6 新模板 × 10** ·
     ⭐负例 = 「每条至少配一个『schema 合法但语义错』的负例，且 `good_of` 必须判错它」 ·
     金标**人给**，`good_of` 只当冻结后的打分器 · P3 模板与训练语料/203/few-shot shots **都不相交** ·
     **P3 必须【先冻结】再让任何模型见它** · `semantic18` 不能进 P3。
F11. 设计件 §6.8 逐字：203 的 ex42/ex44/ex45 那类失败**根因**是「**期望值不由题面决定** ⇒ 不可判」；
    它把 tc15/tc34 归为「期望值不由题面决定」类，落在 KEEP5。
F12. 用户裁决：金标 = **主标注单人 + ≥30 条子集第二人盲标审计**；分歧率 = 分歧条数/子集条数（**分母不剔**）；
    分歧率 > 0.20 ⇒ 按预注册件 `:256` 停。

═══ 1. 我自己的判 + 我认为的疑点（请判对错，⛔ 方向很重要）═══

C1. ⭐ **三个 sha256 该如何定义？** 我**拒绝自己发明**（怕把凭空形状冻进协议件）。
    我的候选：`system_sha256` = 发给模型的 system 消息文本的 sha256；
    `template_sha256` = **prompt 拼装模板**（shots 渲染 + `build_prompt` 的包装串）的 sha256；
    `schema_sha256` = `evals/run.py` 里 `CONTRACTS` 那张输出契约表的 sha256（内容寻址 ⇒ 一改就变）。
    ⚠ 但 harness 还不存在 ⇒ 现在填 = **冻一个我编的形状**。请你判：
    (i) 现在按上定义填（标补写）？(ii) 先建 harness 再填？(iii) 别的定义？⛔ 请点名一个。
    ⚠ 并请说：`same_prompt_required` 这道红条件，**一个 sha256 就够**，还是要三个分工？

C2. ⭐⭐ **P3 的答案「由题面唯一决定」我在几个模板上做过头了吗？**
    F11 说「期望值不由题面决定 ⇒ 不可判」。我按**它的反面**设计：
    `p3ex_t3_stage` 把受控词表**写在题面里**（「进度只能取：计划中/进行中/已完成」），
    classify 三个模板也都把**规则写全**。
    ⚠⚠ **副作用**：`build_prompt` 对 classify 会打印「label 只能取以下之一：A / B / C」
    ⇒ 我实测：**答案一定在题面里**（当然，因为它是选项之一）。
    ⇒ 我判这条泄漏检查在 classify 上是**恒真**的（准则06）。⚠ 但**难度**是不是被削平了？
    请你判：**「规则写全」与「考语义理解」是否冲突**？若冲突，正确形状是什么？

C3. ⭐⭐ **要不要在冻结前量一次基线？** 我知道门⑤ 要在 P3 上算 `net = sum(arm−base) ≥ 6`。
    ⚠ 若基线已在 60 上接近满分（天花板）⇒ 门**退化**、`net≥6` 结构上不可能。
    ⚠ 但 F10 逐字要求「**先冻结再让任何模型见它**」，而 §5 又裁过「**不扫后冻**」
    （理由：一旦在某个集上选了数，那个集就**进过选择通路**，不能再干净地用）。
    ⇒ 我的判：**⛔ 不量**，冻结后第一次跑就是正式基线，⛔ 不因分数难看去改集。
    请你判这个「不量」对不对；⚠ 若你认为该量，请说**怎么量才不算选择污染**（要可执行的判据）。

C4. ⭐ **负例的坏法够不够「语义」？** 我的 60 条负例由**每模板固定的扰动**生成：
    `unit_error`(量级错一位)·`sign_error`(翻符号)·`vocab_swap`(换词表里另一个词)·`wrong_label`(换另一个标签)。
    请你判：这算不算 F10 要的「schema 合法但**语义错**」？⛔ 若不算，请给**每类该配什么坏法**的具体形状。

C5. ⭐ **跑批 harness 的落点**：`evals/run.py` 已经消费 203（`load_tasks`/`build_prompt`/`SCORERS`）。
    新 harness 我倾向**另立** `evals/run_p3.py`（⛔ 不原地改 `run.py`，免得动到 203 那把已在用的尺）。
    请你判落点对不对，以及 **P3 的 prompt 拼装该复用 `build_prompt` 还是另写**。
    ⚠ 关键约束：`same_prompt_required`（base 与 arm 必须喂**同一份** prompt）。

C6. ⭐ 请你**穷举**我还没问到的、会**静默偏掉门⑤**的自由度，每条给一个**会变红**的机械判据
    （⛔ 不要「注意一下」这种不可执行的建议）。

═══ 2. 请你只答这六问 ═══
Q1 = C1（三个 sha256 的定义与分工）
Q2 = C2（规则写全 vs 考语义，是否冲突）
Q3 = C3（冻结前要不要量基线）
Q4 = C4（负例坏法够不够）
Q5 = C5（harness 落点 + prompt 复用）
Q6 = C6（穷举剩余自由度 + 每条判据）
⛔ 别和稀泥：**若你认为我上面某个判断是错的，直接说错在哪、正确形状是什么。**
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
           / "deepseek-mc4-round19-p3-landing-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 第十九轮（P3 语义集的落地形状）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round19_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 触发：用户 2026-10-08「继续推，然后完成LLM所有相关」。\n"
        "> ⚠ 本轮喂出去的事实**逐条标了性质**（本轮当场实测 / 转述），⛔ 不混。\n"
        "> ⚠ 关键新事实：P3 的 60 条**已造好并自证**（good_of 60/60 绿 · 负例 60/60 红 · schema 不合法 60/60 红）；\n"
        "> 而 `p3_fewshot_v1.json` 的三个 sha256 **全仓无定义** ⇒ 我拒绝自己发明。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
