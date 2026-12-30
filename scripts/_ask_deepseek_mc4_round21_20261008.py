# -*- coding: utf-8 -*-
"""问 DeepSeek（第二十一轮）：MC-4 **训练语料生成器**的落地形状 —— ⛔ 动手写之前先问。

背景：用户 2026-10-08「继续推，然后完成LLM所有相关」；P3 harness 已 16/16 绿 + 喂靶 26/26 红 +
假模型冒烟 17/17 绿（本轮当场）。下一件 = §5 第 −1 步的**语料 + 探针**。
⚠ 记忆规矩：**凡我自己定的实现形状，动手前先问**；「判不需要问」也要写下理由。
⚠ 事实逐条标性质（本轮当场实测 / 转述），⛔ 不混。

⛔ 只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第二十一轮）：MC-4 **训练语料生成器**的落地形状。⛔ 别和稀泥，我某个判断错了就直接说错在哪。

═══ 0. 事实，**逐条标了性质**（⛔ 实测与转述不许混）═══

【本轮当场实测】(命令与输出都在我手上, 可复跑)
G1. 203 那把尺的 schema 实测 = `{id, type, input, criteria}`（部分行另有 `no_tool_contract` 53 行 /
    `expect_values` 50 行）。⚠⚠ **`template_id` 与 `slots` 两个键在本仓 203 里【都不存在】**（0/203、0/203）。
    ⇒ 你上一轮（round15 §6.2）写的 `fp(t) = sha256(template_id + canonical(slots) + good_of(t))`
      **按写法跑不了** —— 右边有两个键在数据上不存在（§6.2.1 已实测落盘）。
G2. 型别分布 = `tool_call 53 / extract 50 / classify 50 / format 50`。
G3. ⭐ 本仓**已有**一个「派生模板键」的先例并已落盘：`evals/_gen_mc4_shot_bank_v1.py:tkey()`
    （口径 = `extract` 取**字段名集**、`classify` 取**标签表**），冻结进
    `evals/frozen/mc4_shot_bank_v1.json` 的每条 shot（键名 `derived_template_key`），并在文件头**自称代理**。
G4. P3（能力门，已建）的 6 个模板键 = `{symbol,hold_pct}` · `{symbol,gap_pct}` · `{symbol,stage}` ·
    `[必减,观察,可加]` · `[免披露,需披露,需问询]` · `[可交易,禁交易]`。
G5. 老师（deepseek-flash）**只在 203 上**跑过：本轮实测 **193/202** —— ⚠ 203 里有 **1 条空回复**（`ex17`，
    空回复 ⇒ 分母 202，⛔ 不是 193/203）；**另有 9 条真失败**，逐题 `why` 已在手：
    · `tc17` 工具错（期望 `get_recent_news` 实得 `get_latest_policies`）· `tc53` 工具错（期望 `get_industry_stocks` 实得 `query_iwencai_stocks`）
    · `tc32/tc33/tc34` **参数值错 —— 全部是同一个形状：老师用了中文名而不是枚举**（`channel` 期望 `report`/`announcement`/`investor`，实得 `研报`/`公告`/`投资者关系`）
    · `ex42/ex44/ex45` 字段 `event_type` **过度具体**（期望 `财报披露`/`问询函`/`回购注销`，实得 `三季报披露`/`收到交易所问询函`/`股份回购注销`）
    · `cl33` 标签错（期望 `事件面` 实得 `基本面`）
    ⚠ 本地 3B（q4）基线同轮实测 = **164/203**。⚠⚠ 请特别注意：**9 条失败里 6 条是「映射/形状」错**（枚举名、
    过具体字面量），⛔ 只有 1 条是真语义错（`cl33`）—— 这与 G11 的配比问题**直接相关**。
G6. 语料生成器**尚不存在**（当场列名字：`evals/` 下无 `*corpus*`、无 `tr_*`；`evals/tasks.jsonl` 40 行且**不是 JSONL**，解析失败）。
G7. `good_of` 对**任意新实例** label-exact —— 本轮当场喂靶：4 条手写新实例全绿、同一批喂坏答案全红。
G8. §5 的执行顺序：`−1 语料+探针 → 0 三臂 → 1 零因 → 2 地板 → 3 臂 → 4 判决`。
    你 Q4/Q5 给的最小可跑 = 探针 **32 条（8 条每类）**、完整语料 **N=512 × 3 epoch**（墙钟 ≈ 51 min）。
G9. `scripts/mc4_qlora_smoke.py:106` 逐字 `bnb_4bit_compute_dtype=torch.float16`，`:140` 打印
    「记录本次选中的 compute_dtype = torch.float16（**若日后改 bf16 必须重跑本门**）」；而你 Q5 指定 **compute bf16**。

【转述】(⛔ 本轮未复现)
G10. 你 round15 Q1(c) 的**双源形状**：① 手写 N 条新实例（槽位值与 203 不重合）② 每条用 `good_of(task)` 出 `y_hard`
     ③ deepseek-flash **只在它自己过了 `_score_*` 的题上**贡献最终答案 ④ ⛔ 禁止把 deepseek 整段原始输出当目标。
G11. 你 round15 §6.7 的机械含义（我抄的）：`classify` 与「工具辨析」应占**显著权重**，
     ⛔ **不能**按 203 的 `50/50/50/53` 自然比例照搬，否则大量算力花在教模型抄字段。

═══ 1. 请你只答这五问，⛔ 别和稀泥 ═══

H1.（最重要）**「手写 N 条新实例」的诚实落法是什么？**
    逐条手打 512 条 + 32 条不现实。我提的候选形状 = **手写「题面骨架」（受控词表）× 槽位值池**
    （值池与 203 / P3 均不重合），并**逐条断言**「本实例的槽位不在 203 任何一条里」。
    ⚠ 我的顾虑（这正是要你裁的）：这样「模板」就是我写的**骨架字面量**，而 203 的骨架**也是手写的**
    ⇒ **骨架泄漏没有任何机器可查的键**（§6.2.1 已判「模板检查是近似」）。请裁：
    · 这个形状够不够？还是你会要求「骨架必须与 203 的骨架**在语义上**不相似」而给出一个**可执行的**判据？
    · 若我给不出可执行判据 ⇒ 请**明确说**「本仓拿不到骨架级不相交的证据」，⛔ 别让我编一个代理假装是它。

H2. **实例泄漏键 `fp` 的正确形状**（G1 实测原式不可执行）。我提的替代 =
    `fp(t) = sha256(canonical({"input": t["input"], "answer": good_of(t)}))`，`F_train ∩ F_eval = ∅`。
    请裁：对不对？⚠ 它比原式**更严还是更松**？还漏什么（例如「同 input 不同答案」要不要也算泄漏）？

H3. **配比**（G11）：请给一个**机械可写死**的配额（每类条数 + 依据），并给一条**会变红**的判据，
    证明这份配额**不是**照抄 203 的自然比例。⚠ 我给不出「显著权重」的操作定义 —— 请你给。

H4. **老师答案的接入形状**（G10 的 ③④）。⚠ 关键困难：**老师只在新实例之外的 203 上跑过**（G5）
    ⇒ 若我不再跑一次老师，`tr_*` 新实例上**根本没有老师的最终答案** ⇒ ③ 落成**空**。
    请裁：新实例要不要再跑一遍老师？
    · 若跑：请说清**风险**（会不会把老师在那 9 条失败上的错答案教进去 —— 尤其 `tc34`∈KEEP5，
      你上几轮自己判过「在 `tc34` 上蒸馏 = 教模型一份错的标签」）与**最小可接受的跑法**。
    · 若不跑：请说清 §6.1(c)③ 在这份语料里**落成什么**，以及这是否等于**降级**（若是，降级要写进哪里）。

H5. **bf16 冲突**（G9）：请裁「换与不换」各自的代价，以及「重跑那道 smoke 门」的**最小判据**
    （⚠ 我要能写成一条会红的检查，⛔ 不是「跑一遍看着没报错」）。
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
           / "deepseek-mc4-round21-corpus-shape-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 第二十一轮（训练语料生成器的落地形状）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round21_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 触发：用户 2026-10-08「继续推，然后完成LLM所有相关」；§5 第 −1 步（语料 + 探针）。\n"
        "> ⚠ 事实**逐条标了性质**（本轮当场实测 / 转述），⛔ 不混。\n"
        "> ⚠ 关键：上一轮顾问给的 `fp` 公式里有两个键在本仓**不存在**（G1）⇒ 本轮请它裁替代口径。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
