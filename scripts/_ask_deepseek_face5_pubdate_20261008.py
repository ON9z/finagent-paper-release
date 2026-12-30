# -*- coding: utf-8 -*-
"""问 DeepSeek（面 ⑤ · `pub_date` 约定）：口径边界**动手前**必须问。

[[work-style-ask-deepseek-is-action-triggered]]：凡我自己定的**口径边界/实现形状**，动手前先问；
判「不需要问」也要写下理由 —— 这里判不了（这是「统一规定一个约定」的**内容**，
⚠ 用户只批了**位置与形状**，⛔ 内容未裁）。

⛔ 本脚本只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第十七轮 · 面 ⑤「pub_date 约定」：五问，⛔ 各选一个，不要视情况）。

═══ 背景（都是本仓已实测 / 已核到原文，⛔ 非我编）═══
【冻面】用户 2026-10-08 逐字：「关于『本地数据有 pub_date（只到日）』的歧义，建议尽早决断。
        我的方案：在**数据加载层**统一规定一个约定」
  ⇒ 用户批的是【位置】(数据加载层) 与【形状】(统一规定**一个**约定)，⛔ **内容未裁**。

【数据加载层现状 `src/agent/factor_backtester.py` —— ⛔ 四条通路各写各的】
  · ths 年报块 `:611-631`      : avail_date = pub_date + 1 Timedelta(days=1)；pub_date 为 NULL 即弃
  · 基本面块   `:637-660`      : pub_date + 1 自然日，否则回退 _report_avail(report_date)
  · _available_date(..., PIT_MODE_EVENT) `:452-470` : 事件日**严格之后**的第一个交易日
  · 内部人/分析师/评级变动/股东数 : mode=PIT_MODE_EVENT
  ⇒ 「统一规定一个约定」这件事**本身就是缺口**：现无单一约定，而四通路各一套。

【决定性事实（已核到 memo 原文）】
  · pub_date = **刊出日** = **真实发布日的次一自然日**；显示时刻**全在盘后 15:00–22:00**。
  · 样例 002973：display=2026-08-18 20:xx · pub_date=2026-08-19 · entry_date=08-20（晚 1 交易日）。
  · pub_date 是交易日 79.6%(69,214)（已核 84 条：0 命中 / 84 晚）；非交易日 20.4%(17,770)（已核 19 条：19 命中 / 0 晚）。
  · 后果检验（n=11,936，事件 = pub_date 为交易日）：|gap| 在 D = 1.5173% vs D+1 = 0.8182%，
    配对差 +0.6991%，**t = +34.19**，胜率 65.9%；安慰剂 (D−5) t=+0.98；稳健(未复权) t=+34.22。
    D 开盘 +0.7950% vs D+1 +0.1072% ⇒ **7.4×**。
  · ⚠ 换锚经济收益（用户附加条件点名的那个数）：「早一天进场」到 D+1 开盘 =
    **+0.0205%，t = +0.58，胜率 46.4%** ⇒ **≈ 0**。
  · 用户明文：**P1 = 维持**（不重跑已冻结的 PEAD 主运行），并附条件「**检查是否什么因素没有考虑**」。
  · ⚠ 外生验证只在覆盖窗 2025-07 起可做（已核 n=103）；79.6/20.4 拆分是**推断**（⛔ 非实测）。

【我做的因素检查（⛔ 请你判对不对）—— 五个候选】
  C1 ⭐⭐⭐ 披露的**日内分布**：因「pub_date = 次一自然日 + 盘后披露」⇒
     **信息到达窗 = 收盘后 → 次日开盘前** ⇒ **在「已公开」与「D 开盘跳空」之间不存在可交易时刻**
     ⇒ **换锚 ≈0 是【时间结构】决定的**（这同时解释 7.4× 与 t=+0.58 为何并存）。
     ⭐ 可证伪预测：**盘中披露**的子集上换锚应 > 0。
     ⚠ 该子集非空：memo §2.4 已**证伪**「首发定期报告一律盘后」（105 样本里 2 条盘中：301289 / 000628）
     ⇒ 可测。⛔ 但 n=2 ⇒ 只提假设、⛔ 不定类。
  C2 未按策略**自身的选择条件**量：§8.4 的 +0.0205% 是**全部事件的无条件均值**，
     而 PEAD 只交易其信号选中的子集 ⇒ 子集上未测。
  C3 「**同出场日**」是反事实构造：若出场 = 入场 + K 个交易日，则早一天入场 ⇒ 出场也早一天
     ⇒ 持有窗**平移**，⛔ 不是「多拿一天」⇒ 那个构造未必是策略会做的事。
  C4 **可交易性**（涨停/一字板）：若 7.4× 的跳空以**涨停开盘**实现 ⇒ 根本买不到
     ⇒ ≈0 可能是**对的数、错的机制**（不是「抢不回来」，是「买不进去」）。
  C5 **样本窗**：C1–C4 在内生段（84.6% 的样本）**都未验**。

【我新查的外部材料（⚠ 仅 WebSearch 综合，⛔ 数字未一手核，只作机制方向）】
  E1 应按**实际公开披露/提交时刻**（System Time）取数，⛔ 不是报告期（Valid Time）。
  E2 固定 lag（2M/3M、45/75/90 天）「**常常不代表当时真实可知的市场信息**」（S&P Capital IQ）。
  E3 双时间维：Valid Time（报告期）+ System Time（披露受理时刻）；查询须 knowledge_date <= query_date。
  E4 ⭐ **两条独立失败模式**：**TIMING**（读早了）· **VINTAGE**（读到的是**后来改写**的值，如追溯重述）。
  E5 重述**不得覆盖**历史行，否则「日期对、数字被重写」。

═══ 请你裁（⛔ 各选一个，不要视情况）═══
Q1. **用哪个约定**（写进数据加载层的那一个）？
    ⇒ (a) `avail_date = pub_date`（+0）
    ⇒ (b) `pub_date + 1 自然日`（**现状**，ths/基本面块口径）
    ⇒ (c) `pub_date − 1 自然日`，再取「≥ 该日的第一个交易日」—— 理由：pub_date 是**刊出日**，
        真实公开日是它的前一自然日，且披露在盘后 ⇒ 首个可交易时刻 = 该日前一自然日之后的第一个交易日
    ⇒ (d) 别的（写明式子，含 NULL / 非交易日怎么办）。
    ⚠ 若你选 (c)，请回答：它会不会把 entry 提前到**信息尚未公开**的时刻（= 引入 look-ahead）？
Q2. **是否真的「统一」**？四条通路**语义不同**（定期报告的 pub_date = 刊出日；而事件类
    （内部人/评级/股东数）的日期可能是**真实发生日**，不是刊出日）。
    ⇒ (a) 一律用同一个函数（接受对事件类可能错）
    ⇒ (b) 按【日期语义】分两类：`PUBLICATION_DATE` 类与 `EVENT_DATE` 类，各一个约定，但**每类只有一处实现**
    ⇒ (c) 别的（写明）。
Q3. **VINTAGE（E4）要不要管**？
    ⇒ (a) 不管（超出本单；只处理 TIMING）· (b) 管，但**另立**一单（本单只登记）
    ⇒ (c) 必须现在就管（⚠ 请说明它会不会导致「已冻结的 PEAD 主运行」必须重跑 ——
        ⚠ 用户已裁 **P1=维持**）。
Q4. **我的 C1**（盘后披露 ⇒ 结构上无窗口可抢）**站不站得住**？
    ⇒ (a) 站得住 ⇒ 那么「换锚 ≈0」的理由应从「抢不回来的经验事实」改写成
        「**披露落在非交易时段 ⇒ 结构上不存在可抢窗口**」，⛔ 判决不变；
    ⇒ (b) 站不住（说明哪一步错了）；⇒ (c) 部分
        —— ⚠ 若是 (a)，请给**判别检验**：盘中披露子集（n 很小）要怎么测才有意义？
Q5. **本单会不会动到 P1**？用户已裁 P1=维持（⛔ 不重跑已冻结的 PEAD 主运行）。
    改数据加载层的约定 ⇒ ⚠ 会不会**必然**要求重跑？
    ⇒ (a) 会 ⇒ 请说明：那本单**不能**落地，只能写成「待重跑时一并改」；
    ⇒ (b) 不会 ⇒ 说明为什么（哪些消费者会被改、哪些不会）。

⛔ 别写「视情况」。⛔ 不知道的写「不知道」并说差什么。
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
           / "deepseek-face5-pubdate-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 面 ⑤ `pub_date` 约定（口径边界：五问）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_face5_pubdate_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 设计件：`docs/pub_date-convention-face5-20261008.md`（§1 我的思考 / §2 外部材料）。\n"
        "> 为什么要问：用户只批了**位置与形状**，⛔ **内容未裁** ⇒ 这是「按推荐动手前必须先问」的那一类。\n"
        "> ⚠ 外部材料仅 WebSearch 综合（⛔ 未一手核）；⚠ wigolo `search` 本轮 `pool_collapsed`（第三例）。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
