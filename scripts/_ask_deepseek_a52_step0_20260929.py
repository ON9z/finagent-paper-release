# -*- coding: utf-8 -*-
"""问 DeepSeek（第二十一轮）：**A52 的 Step 0（影子通道）该怎么做才最优。**

⚠ 提问已抽象化（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
⚠ **我喂它的现状全是本轮【当场核过】的** —— ⭐ 且**我纠正了账本里已漂的行号**。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-a52-step0-20260929.md"

Q = """⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。

【场景】单人-单机 A 股量化系统；一个 Agent 主循环 + 一个人类裁决者；**未上线，paper trading**。

════ 一、背景：一条【已裁待执行】的拆步计划 ════
⭐ **已裁**（2026-09-23，人类裁决，逐字在案）：把「LLM 直接出股票」改判为「**LLM 出因子表达式**」，
  但 ⭐ **保留「（LLM + 因子）共同选股」** —— 即 **B 线（因子表达式）为主 + A 线（LLM 直接选股）不废，两者合并** ✓
⭐ **拆步（每步自带双向判据）**：
  · **Step 0 影子通道**：LLM **同时**产 ①股票名单 ②**因子表达式**，两者都落**新表**；
    判据 = **新表有行** 且 **既有产物 `recommendations_json` 逐字节不变**
  · **Step 1**：把一个**事实核查器**接进 LLM 路径（⚠ 现在只接在旁白层）；
    判据 = **喂一个编造的代码必须变红**
  · **Step 2**：**干掉写死的 `0.5` 常量**；判据 = **不同 prompt 必须产出不同分数向量**
  · **Step 3**：因子表达式走**既有审判台**（六关 + 家族级错误率控制 + 过拟合检验 + IC/PBO）—— ⛔ 不新造
  · **Step 3.5**：合并口径 —— ⚠ **默认应是「LLM 名单作为一个信号进既有池」，⛔ 不是旁路加权**
    （因为既有池有闸门、旁路没有）
  · **Step 4** 🔴：**打开开关**（`AI_SELECT_ENABLED`）= **交易路径**
⭐ **评估口径的硬约束**：⭐ **全程不能用历史回测评估**（⚠ 回测期落在模型知识窗内 ⇒ 有 look-ahead）
  ⇒ 走**前向影子 + 预注册**；⚠ 连「闸门通过率」也只能当**结构诊断**

════ 二、我【当场核过】的现状（⚠ 我纠正了账本里已经漂掉的行号）════
  · ⚠ **账本里写「某文件 :1143/:1145 是写死的 0.5」—— 那两行现在是【别的代码】** ⇒ ⭐ **行号漂了**，
    真实现状是：⭐ **已有一个具名常量 `AI_SELECT_FALLBACK_SCORE = 0.5` +
    一个标签 `AI_SELECT_FALLBACK_TAG = "fallback_no_llm_score"`**，
    ⚠ 其上方注释逐字：「本次只做**最小改正**（不提分、不改排序、不动交易路径）：**具名 + 标源 + 落日志**」
    · 「**真正的『给 LLM 赋分』是另一步**（需先定义 LLM 输出的分数 schema），**不在本次**」
    · 危害那条写得很清楚：⭐ **「『LLM 赋了 0.5』与『我们兜底填了 0.5』在数据里完全同形 ⇒
      任何分数探针都会【恒绿】」** ✓
  · ⚠ **开关 `AI_SELECT_ENABLED = False`**（⚠ 故意不放 config，改要改代码）
  · ⚠ **那个事实核查器**目前只是一个 **lazy property**，⛔ 没接进 LLM 路径
  · ⭐ **一个「前向影子闸」模块已经存在**（⚠ 独立于本拆步）
  ⇒ ⭐ **所以：Step 2 做了一半（具名+标源 ✓）；「给 LLM 赋分」、Step 0、Step 1 都没做** ✓

════ 三、用户新给的授权（⚠ 这句改变了可用动作集）════
⭐ 人类逐字：「**遇到待裁决、设计等问题（注意是等！），你先分析思考，详细内容通过顾问，
最终结合你的深度思考，决策最优后执行。（我授权点头）**」
⚠ 即：⭐ **那些原本标着「等你点头」的条目，我可以走完这套流程后【自己执行】** ✓
⚠ 但 ⚠ 我**仍然**有一条自己的硬规矩：**交易路径的开关不自行打开** —— ⚠ **Step 4 我打算仍然留给他**，
  ⭐ 请裁决这个保守是否过度。

════ 问题 ════
【Q1】⭐⭐⭐ **Step 0 的最小正确形状是什么？** ⚠ 约束：
  · ⭐ 判据已经写死：**新表有行** 且 **既有产物逐字节不变** ⇒ ⭐ **请给一个能满足它的实现形状**
  · ⚠ 且它必须**同时**为 Step 2 的「分数 schema」**留好位置**（⚠ 因为「给 LLM 赋分」是它的下游）
  · ⚠ **纯增量可逆**（⛔ 不动决策路径）
【Q2】⭐⭐ **「分数 schema」该怎么定？** ⚠ 这是一个**设计**问题（⭐ 正是用户点名要我问的那类）——
  ⚠ 我要 LLM 为一个股票名单给出**可比**的分数，⚠ 而它**天然不可靠**（⚠ 本项目已实测过它的偏差）
  ⇒ ⭐ **是否应该根本不要求 LLM 出分数？**（🌰 改成**成对比较/排序**，⚠ 或**只用名单+因子打分**）
  ⚠ 请给判据，⛔ 不要「看情况」。
【Q3】⭐⭐ **Step 0 与 Step 1 的顺序** —— ⚠ 账本里写 0 → 1，⚠ 但 Step 1 的判据（喂编造代码必须红）
  **不依赖 Step 0** ⇒ ⭐ **是不是 Step 1 更该先做**（⚠ 它更小、判据更硬、且是**安全**方向）？
【Q4】⚠ **为假条件**：什么观察会证明「先做 Step 0」是错的选择？

════ 共同约束 ════
· ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级。
· ⚠ 我已付代价：「**一条存在但不在任何自动通路上的断言 = 不存在**」·
  「**判据的粒度不得粗于事实的粒度**」·「**完成不可判定，停止可判定**」·
  「**半个修复比没有修复更误导**」·「**找到真缺陷 ≠ 修它有收益**」。
"""


def main() -> int:
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key"); return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]; m = ch["message"]
    c = (m.get("content") or "").strip(); rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘"); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-09-29 · 第二十一轮）：**A52 Step 0（影子通道）的最小正确形状**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。\n"
        "> ⚠ 人类逐字：「**你是我授权点头**」⇒ ⭐ 原本「等你点头」的项现在可**走完流程后自执行** ✓\n"
        "> ⚠ **我喂它的现状全是本轮当场核过的**（⭐ 包括**纠正了账本里已漂的行号**）。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
