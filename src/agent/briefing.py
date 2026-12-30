"""Daily market briefing generator using LLM.

Assembles market data, news, and signals into a structured prompt,
then uses LLM to generate a comprehensive daily briefing.
"""

from datetime import date, datetime
from typing import Optional
import hashlib
import json
import os

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


def today_leader_analysis(signals: list = None) -> str:
    """Build leader analysis from actual signal data, not fiction."""
    if not signals:
        return "无今日信号数据，无法生成龙头分析。\n"
    gainers = [s for s in signals if s.get("actual_change", 0) > 0]
    if gainers:
        best = max(gainers, key=lambda s: s.get("actual_change", 0))
        names = ", ".join(f"{s.get('name', s.get('symbol','?'))}" for s in gainers[:3])
        return f"今日走强: {names} → 如果持有相关标的可继续观察\n"
    return "今日无显著领涨信号。\n"


def today_laggard_analysis(signals: list = None) -> str:
    """Build laggard analysis from actual signal data."""
    if not signals:
        return "无今日信号数据。\n"
    losers = [s for s in signals if s.get("actual_change", 0) < 0]
    if losers:
        worst = min(losers, key=lambda s: s.get("actual_change", 0))
        names = ", ".join(f"{s.get('name', s.get('symbol','?'))}" for s in losers[:3])
        return f"今日走弱: {names} → 关注止损信号\n"
    return "今日无显著领跌信号。\n"


def today_improvement_direction(trades: list = None, signals: list = None) -> str:
    """Generate data-driven improvement suggestions based on today's actual patterns."""
    parts = []
    if trades:
        buys = {t.get("symbol", "") for t in trades if t.get("direction") == "BUY"}
        sells = {t.get("symbol", "") for t in trades if t.get("direction") == "SELL"}
        roundtrips = len(buys & sells)
        if roundtrips > 0:
            parts.append(f"减少同日往返交易({roundtrips}只)")
        buy_count = sum(1 for t in trades if t.get("direction") == "BUY")
        sell_count = len(trades) - buy_count
        if buy_count > sell_count:
            parts.append("今日偏多，注意追高风险")
        elif sell_count > buy_count and buy_count == 0:
            parts.append("今日纯卖出，评估是否恐慌性减仓")

    if signals:
        correct_signals = sum(1 for s in signals if
            (s.get("direction") == "BUY" and s.get("actual_change", 0) > 0) or
            (s.get("direction") == "SELL" and s.get("actual_change", 0) < 0))
        if signals and correct_signals / len(signals) < 0.4:
            parts.append("信号准确率偏低，检查策略参数")

    if not parts:
        parts.append("按策略执行，持续跟踪市场轮动")
    return "改进方向: " + "；".join(parts) + "。"

BRIEFING_SYSTEM_PROMPT = """你是一位专业的中国A股市场分析师。请根据提供的市场数据生成一份全面的每日市场简报。

要求：
1. 使用中文撰写
2. 客观、专业、数据驱动
3. 包含具体的数字和百分比
4. 指出关键驱动因素和风险点
5. 给出明日展望和关注要点

【严格约束 — 违反将导致报告无效】
- 只能引用以上输入数据中明确提供的信息
- 不得编造任何具体数字（包括北向资金、成交量、涨跌幅等）
- 如果某部分数据缺失，请明确注明"数据未获取"而非编造
- 北向资金数据当前未接入，严禁提及任何北向相关数字

输出格式（Markdown）：
## 市场概况
## 指数表现
## 板块分析（领涨/领跌）
## 资金面（北向资金/融资融券）
## 重要新闻与政策
## 风险提示
## 明日关注
"""

BRIEFING_USER_PROMPT_TEMPLATE = """请根据以下数据生成{date}的A股市场每日简报：

### 指数表现
{index_data}

### 板块表现
{sector_data}

### 资金面
- 北向资金：{northbound_data}
- 融资融券：{margin_data}

### 市场状态
- 当前状态：{regime}
- 综合情绪：{sentiment}

### 重要新闻
{news_data}

### 政策动态
{policy_data}

### 技术信号
{technical_signals}

请生成完整的市场简报。"""


def _announcements_section() -> str:
    """关注池公告（**系统固化，非 LLM 生成**；与上面的配置引擎风险段同一机制）。

    ⚠ **为什么必须同时建这个消费者（2026-09-22 用户点破）**：
      采集器（`src/data/market/announcements_apocdata.py`）若只采不消费，就是「**买菜不做饭**」
      —— 而更深一层是：**没有消费者的产出没有理由被记住**，必然滑出视野。
      天启那件事「做着做着不做了、还忘了」，下游原因正在此。
    ⚠ 读不到就**在简报里显式写出来**（不静默省略）——「没看到」有两种读法，必须可区分。
    """
    try:
        from src.data.market.announcements_apocdata import digest
        rows = digest(days_back=3, limit=12)      # 3 天：跨周末也不会漏
    except Exception as e:
        return ("\n\n## 关注池公告（系统固化，非 LLM 生成）\n"
                "（⚠ 读取失败: %s — 不是「没有公告」）\n" % type(e).__name__)
    if not rows:
        return ""
    out = ["", "", "## 关注池公告（系统固化，非 LLM 生成）",
           "> 池 = 当日 `pre_gate_signals` ∪ `limitup_pool_daily`；"
           "按 **AI 重要性** 排序（★=重要性，摘要为 DeepSeek 生成）",
           "> 来源：天启至数 `/announcements`（元数据）+ 巨潮 PDF（正文自取）", ""]
    for r in rows:
        imp = r.get("importance")
        star = "★" * int(imp) if imp else ""
        senti = r.get("sentiment_ai") or ""
        out.append("- `%s` **%s** %s%s" % (r["symbol"], r["ann_date"],
                                          ("[%s] " % senti) if senti else "", star))
        if r.get("summary"):
            # ⚠ 截断的**必须标出来** —— 「读完全文的摘要」与「只读前 6000 字的」不能长得一样
            tail = "（⚠ 正文超长，摘要仅依据前 6000 字）" if r.get("truncated") else ""
            out.append("    %s%s" % (r["summary"], tail))
        else:
            out.append("    %s" % r["title"][:70])
    return "\n".join(out) + "\n"


ALLOCATION_FORWARD_RISK = (
    "\n\n## 配置引擎前向风险提示（系统固化，非 LLM 生成）\n"
    "配置引擎（红利低波底仓 80% + 打新 + 逆回购 20%）回测 +11.1%/年、回撤 9.1% 是幸存者偏差，"
    "前向是区间而非点估计；经多资产/择时全量回测后收口如下：\n"
    "- 打新（唯一摆动因子）：归零 → 约 5-6%/年；维持 4-5% → 约 9-10%/年；保守中枢 6-8%/年。\n"
    "- 红利低波「回撤砍 4/5」是价值 regime 顺风（2021-24）；2018 满仓红利真实回撤约 30%，非 9%。\n"
    "- 择时全证伪：均线/恐慌/估值股息率都防不住外生宏观崩盘（2018 去杠杆、2020 COVID）。\n"
    "- 多资产全证伪：唯一真分散器是国债，但砍回撤到 <15% 需 50-80% 国债 → 收益锁 5-7%；"
    "黄金/海外是 regime 顺风非结构对冲（去黄金泡沫后无一组合同时达「回撤<15% 且年化≥8%」）。\n"
    "- 结论：纯 beta 无法「高收益 + 低回撤」。合理前向 = 年化 8-10% / 最大回撤 15-25%，"
    "配置定位 = 增强型指数 + 打新彩票，重点在执行与成本。\n"
)

# ── ★ #159（2026-09-26）：上面那段**不再每天原样重发** ──────────────────────
#
# 用户 2026-09-18 原话（账本逐字）：「**这些不用每天发，并且都一样**」
# ⇒ ⭐ **判据 = 内容【变了】才发**（不是按固定周期发）。
# ⚠ 另配一条**安全网**：内容长期不变也至少每 N 天提醒一次 ——
#   ⛔ 防「只发一次就永久闭嘴」（那正是「单向守卫」：挡住了你见过的那一脚，对另一半失明）。
# ⚠ 本修法**只动「什么时候拼」**，⛔ **不动那段文字本身**（用户没要求改字）。
#
# ⚠ `FORWARD_RISK_STAMP` 是**模块级常量**（⛔ 不写进函数体）——
#   这样测试可以 monkeypatch 它指向临时文件；⭐ 而这正是我 2026-09-26 那次
#   「硬编码路径 ⇒ monkeypatch 静默失效 ⇒ 误写生产库」事故的直接对策。
# ⚠ 落点在**数据目录**（gitignored）而不是 `docs/`：⛔ 否则运行时戳会脏 `git status`。
FORWARD_RISK_STAMP = os.path.join(
    os.environ.get("FINAGENT_DATA_DIR", r"<EXCLUDED_DATA_ROOT>"),
    "briefing-forward-risk.json")
FORWARD_RISK_MAX_SILENT_DAYS = 7        # 安全网：不变也至少每 7 天提醒一次


def _forward_risk_section(today: Optional[date] = None) -> str:
    """本段要不要进今天的简报？⭐ 要 ⇒ 返回那段文字；⛔ 不要 ⇒ 返回空串。

    ⚠ **fail-open**：戳读不到/坏了 ⇒ **发**（⛔ 不静默压掉 —— 安静正是本类缺陷的坏处）。
    """
    today = today or date.today()
    try:
        cur = hashlib.sha256(ALLOCATION_FORWARD_RISK.encode("utf-8")).hexdigest()
    except Exception:
        return ALLOCATION_FORWARD_RISK
    if not _should_send_forward_risk(today, cur):
        return ""
    _mark_forward_risk_sent(today, cur)
    return ALLOCATION_FORWARD_RISK


def _should_send_forward_risk(today: date, cur_sha: str) -> bool:
    try:
        with open(FORWARD_RISK_STAMP, encoding="utf-8") as f:
            st = json.load(f)
        prev_sha = st.get("sha")
        last_sent = date.fromisoformat(st.get("last_sent", ""))
    except Exception:
        return True                      # ⚠ 读不到 ⇒ 发（fail-open）
    if prev_sha != cur_sha:
        return True                      # ⭐ 内容变了 ⇒ 发
    if (today - last_sent).days >= FORWARD_RISK_MAX_SILENT_DAYS:
        return True                      # ⭐ 安全网：别永久闭嘴
    return False


def _mark_forward_risk_sent(today: date, cur_sha: str) -> None:
    """记「今天发过」。⚠ 写失败也**不影响**简报生成（只 log）。"""
    try:
        os.makedirs(os.path.dirname(FORWARD_RISK_STAMP), exist_ok=True)
        with open(FORWARD_RISK_STAMP, "w", encoding="utf-8") as f:
            json.dump({"sha": cur_sha, "last_sent": today.isoformat()}, f)
    except Exception as e:
        logger.warning("前向风险戳写入失败（不影响简报）：%s", e)


class BriefingGenerator:
    """Generates daily market briefings using LLM."""

    def __init__(self, llm_client=None):
        """Initialize with optional LLM client.

        Args:
            llm_client: LLMClient instance. If None, generates a data-only briefing.
        """
        self._llm = llm_client

    def generate(
        self,
        target_date: Optional[date] = None,
        index_data: Optional[str] = None,
        sector_data: Optional[str] = None,
        northbound_data: Optional[str] = None,
        margin_data: Optional[str] = None,
        regime: str = "RANGING",
        sentiment: str = "neutral",
        news_data: Optional[str] = None,
        policy_data: Optional[str] = None,
        technical_signals: Optional[str] = None,
    ) -> str:
        """Generate a daily market briefing.

        Args:
            target_date: Briefing date.
            All other args: Pre-formatted data strings.

        Returns:
            Markdown briefing text.
        """
        if target_date is None:
            target_date = date.today()

        # ⚠ #206（2026-10-14，运行期失败片）：模板里**不能**写内联条件表达式的 `!=` ——
        #   `str.format` 会把 `!=` 的 `!` 判成「转换说明符」⇒ 抛
        #   `ValueError: expected ':' after conversion specifier`。而这一句在 `try` **之前**
        #   ⇒ `generate()` **每次必炸**（⭐ 2026-10-14 实测：`BRIEFING_USER_PROMPT_TEMPLATE.format(...)`
        #   直接 raise；旧模板逐字见 `git show HEAD:src/agent/briefing.py:103`）。
        #   ⇒ 条件在 Python 侧算好，模板只留干净字段。语义与原模板一致（缺/占位 ⇒ 「数据未获取」）。
        _nb = (northbound_data if northbound_data and northbound_data != "暂无数据"
               else "数据未获取（禁止编造具体数字）")
        _mg = (margin_data if margin_data and margin_data != "暂无数据"
               else "数据未获取")

        # Build prompt
        user_prompt = BRIEFING_USER_PROMPT_TEMPLATE.format(
            date=target_date.strftime("%Y年%m月%d日"),
            index_data=index_data or "暂无数据",
            sector_data=sector_data or "暂无数据",
            northbound_data=_nb,
            margin_data=_mg,
            regime=regime,
            sentiment=sentiment,
            news_data=news_data or "暂无重要新闻",
            policy_data=policy_data or "暂无政策动态",
            technical_signals=technical_signals or "暂无信号",
        )

        if self._llm:
            try:
                briefing = self._llm.chat(
                    prompt=user_prompt,
                    system=BRIEFING_SYSTEM_PROMPT,
                    temperature=0.3,
                    max_tokens=2048,
                    task="briefing",   # 账本 A131：落 llm_calls.task（⛔ 不改路由/模型/成本）
                )
                # ★ #206（2026-10-14，静默失败片）:`chat()` 可能**合法地**返回空串
                #   (`llm_client._completion` ⛔ 不对空内容重试 —— 见 `llm_client.py:238`
                #    逐字「内容为空串 ⇒ 调用方必炸」)。原实现 `return briefing` 会把**空简报**
                #   当合格品返回(晨报每天推飞书 ⇒ 用户直接看到空白) ⇒ 与下面 `except` 同路。
                if (briefing or "").strip():
                    return briefing
                logger.warning("LLM 简报返回空/空白 ⇒ 落到 data-only 兜底 (#206)")
            except Exception as e:
                logger.error("LLM briefing generation failed", error=str(e))
                # Fall back to data-only

        # Data-only fallback
        return self._generate_data_only(
            target_date, index_data, sector_data, northbound_data,
            margin_data, regime, sentiment, news_data, policy_data,
        )

    def _generate_data_only(self, target_date, index_data, sector_data,
                            northbound_data, margin_data, regime, sentiment,
                            news_data, policy_data) -> str:
        """Generate a data-only briefing without LLM."""
        lines = [
            f"# A股市场日报 — {target_date}",
            "",
            "> 注意：此为数据汇总，非LLM生成。设置DEEPSEEK_API_KEY以启用AI简报。",
            "",
            "## 指数表现",
            index_data or "暂无数据",
            "",
            "## 板块表现",
            sector_data or "暂无数据",
            "",
            "## 资金面",
            f"- 北向资金：{northbound_data or '暂无数据'}",
            f"- 融资融券：{margin_data or '暂无数据'}",
            "",
            f"## 市场状态",
            f"- 当前状态：**{regime}**",
            f"- 综合情绪：**{sentiment}**",
            "",
            "## 重要新闻",
            news_data or "暂无重要新闻",
            "",
            "## 政策动态",
            policy_data or "暂无政策动态",
        ]
        return "\n".join(lines)

    # ⛔ 2026-10-15：`generate_quick_briefing` 已删（用户裁定「动作是删不是修」）。
    #   依据 `docs/audit-20261014/chat-empty-audit-20261014.md` §3「死代码」条 +
    #   当日复核：全仓**零调用者**（仅定义处 + 一条**过期 dump** + 一条**守卫白名单**，
    #   两者都不是消费者）⇒ 它是 (C) 类「空串与合法空结果不区分」里唯一**不修只删**的一条
    #   （其余 4 处「建议改」已由 `#206` 修好）。
    #   ⚠ 删除的反向守卫 = `tests/test_llm_chat_call_sites_pass_task.py`
    #   `test_the_fixed_call_sites_really_do_pass_task` 的 `assert key in sites`
    #   （同批删掉了它在该白名单里的那一行，否则该测试会红）。

    def generate_daily_report(
        self,
        target_date: Optional[date] = None,
        market_summary: str = "",
        portfolio_data: Optional[dict] = None,
        portfolio2_data: Optional[dict] = None,
        today_trades: Optional[list] = None,
        today_signals: Optional[list] = None,
        reflections: Optional[list] = None,
    ) -> str:
        """Generate comprehensive daily report covering BOTH portfolios."""
        if target_date is None:
            target_date = date.today()

        # Trade summary (not full list — dashboard shows details)
        trade_summary = ""
        if today_trades:
            buys = len([t for t in today_trades if t.get('direction') == 'BUY'])
            sells = len([t for t in today_trades if t.get('direction') == 'SELL'])
            total_amount = sum(t.get('amount', 0) or 0 for t in today_trades)
            total_fee = sum((t.get('commission',0) or 0) + (t.get('stamp_tax',0) or 0) + (t.get('transfer_fee',0) or 0) for t in today_trades)
            trade_summary = f"今日成交{len(today_trades)}笔(买{buys}卖{sells}) 成交额{total_amount/10000:.0f}万 费用{total_fee:.0f}元\n\n"

        # Build portfolio section (both accounts)
        portfolio_section = trade_summary + "持仓复盘:\n"
        for label, data in [("小账户(5万)", portfolio_data), ("大账户(50万)", portfolio2_data)]:
            if not data:
                continue
            positions = data.get("positions", [])
            total = data.get("total_value", 0)
            ret = data.get("return_pct", 0)
            portfolio_section += f"{label} (总{total:,.0f} 收益{ret:+.2f}%)\n"
            if positions:
                for p in positions:
                    pnl = p.get("pnl_pct", 0)
                    action = "持有" if pnl > -3 else "关注"
                    if pnl > 5: action = "止盈"
                    elif pnl < -5: action = "止损"
                    portfolio_section += f"  {p.get('symbol','')} {p.get('cost',0)}→{p.get('price',0)} {pnl:+.1f}% {action}\n"
            else:
                portfolio_section += "  空仓\n"
            portfolio_section += "\n"

        # Signal review section
        sim_section = "## 🎯 今日信号回顾\n\n"
        if today_signals:
            for s in today_signals[:5]:
                direction = s.get("direction", "?")
                symbol = s.get("symbol", "?")
                name = s.get("name", symbol)
                reason = s.get("reason", "")
                conf = s.get("confidence", 0)
                chg = s.get("actual_change", 0)
                sim_section += (
                    f"- {'✅' if chg * (1 if direction == 'BUY' else -1) > 0 else '❌'} "
                    f"{direction} {name}({symbol}): {reason} "
                    f"(置信度{conf:.0%}, 实际{chg:+.2f}%)\n"
                )
        else:
            sim_section += "今日无独立信号生成，交易由止损/止盈/智能卖出规则触发。\n"

        sim_section += "\n### 如果买入龙头...\n"
        sim_section += today_leader_analysis(today_signals)
        sim_section += "\n### 如果卖出弱势...\n"
        sim_section += today_laggard_analysis(today_signals)

        # Deep trade analysis
        report = f"每日投资报告 {target_date}\n\n"
        report += "市场: " + str(market_summary) + "\n\n"
        report += portfolio_section + "\n"
        # 信号回顾(✅/❌ 实际涨跌 + 龙头/弱势假设)——此前构建后从未拼进报告(静默丢失)
        report += sim_section + "\n"

        if today_trades:
            buy_list = [t for t in today_trades if t.get('direction') == 'BUY']
            sell_list = [t for t in today_trades if t.get('direction') == 'SELL']
            total_amount = sum(t.get('amount', 0) or 0 for t in today_trades)
            total_fee = sum((t.get('commission',0) or 0) + (t.get('stamp_tax',0) or 0) + (t.get('transfer_fee',0) or 0) for t in today_trades)

            report += f"今日反思: {len(today_trades)}笔(买{len(buy_list)}卖{len(sell_list)}) 成交{total_amount/10000:.0f}万 费{total_fee:.0f}元\n\n"

            # Find problematic patterns
            # 往返 = 同日对同一 symbol 既买又卖(buy_list ∩ sell_list)。
            # 旧逻辑用 Counter(全部成交)>=2 把「同股多次加仓」(000576×3/002905×2)误报成往返
            # —— 今日「买7卖0」却冒出「3只既买又卖」的自相矛盾。加仓不是往返。
            roundtrips = sorted({t.get('symbol','') for t in buy_list} & {t.get('symbol','') for t in sell_list})
            if roundtrips:
                report += f"⚠ 同日往返交易: {len(roundtrips)}只股票当天既买又卖，产生不必要的摩擦成本。\n"

            # Analyze buy-sell pairs
            buy_prices = {t.get('symbol', ''): t.get('price',0) for t in buy_list}
            sell_prices = {t.get('symbol', ''): t.get('price',0) for t in sell_list}
            breakeven = [s for s in set(buy_prices) & set(sell_prices)
                        if abs(buy_prices.get(s,0) - sell_prices.get(s,0)) < 0.02]
            n_buys = len(buy_list)
            n_sells = len(sell_list)
            if breakeven:
                report += f"⚠ 平价买卖: {len(breakeven)}笔买入后以接近成本价卖出(仅付手续费)。\n"

            if sell_list:
                # 数据化反思: 按订单类型区分止损 vs 主动卖出, 而非「若…若…」空泛猜测
                n_stop = sum(1 for t in sell_list if t.get('order_type') == 'STOP_LOSS')
                n_active = len(sell_list) - n_stop
                _reasons = [t.get('reason', '') for t in sell_list if t.get('reason')]
                line = f"今日以卖出为主({len(sell_list)}笔): 止损{n_stop}笔、主动{n_active}笔"
                if _reasons:
                    line += f"，理由: {'；'.join(_reasons[:3])}"
                report += line + "。\n"

        if reflections:
            report += "\n本周教训:\n"
            for r in reflections[:2]:
                report += f"- {r.get('content','')[:200]}\n"

        report += "\n" + today_improvement_direction(today_trades, today_signals)
        return report

    def save_briefing(self, briefing_text: str, target_date: Optional[date] = None,
                      briefing_type: str = "evening"):
        """Save briefing. Auto-demotes based on time of day."""
        from datetime import datetime, time as dt_time
        now = datetime.now().time()
        if briefing_type == "evening":
            if now < dt_time(11, 30):
                briefing_type = "morning_session"  # Before morning close
            elif now < dt_time(15, 0):
                briefing_type = "afternoon_session"  # Afternoon but before close
            # else: keep "evening" after 15:00
        from src.data.storage.models import DailyBriefing
        from src.data.storage.database import get_session
        from datetime import date as dt

        if target_date is None:
            target_date = dt.today()

        model_tag = f"{briefing_type}_{self._llm.model}" if self._llm else briefing_type

        try:
            s = get_session()
            try:
                # Delete OLD briefings of same type today (keep only latest)
                old = s.query(DailyBriefing).filter(
                    DailyBriefing.date == target_date,
                    DailyBriefing.llm_model.like(f"{briefing_type}%")
                ).all()
                for o in old:
                    s.delete(o)
                # Insert fresh
                s.add(DailyBriefing(
                    date=target_date, market_summary=briefing_text,
                    llm_model=model_tag, generated_at=datetime.now(),
                ))
                s.commit()
                logger.info("Briefing saved", date=str(target_date), type=briefing_type)
            finally:
                s.close()
        except Exception as e:
            logger.error("Failed to save briefing", error=str(e))

    def generate_morning_briefing(self, news_headlines: str = "", index_data: str = "") -> str:
        """Generate pre-market briefing with news impact — data-driven only.

        09-05 起附加「今日执行清单」(研究轨/执行轨分离后执行轨的每日派单):
        打新 + 逆回购/货基 + 红利底仓调仓。数据-only, 不进 LLM, 不编造;
        fact_checker 只需对前半段市场预判负责, 清单是系统自产数据不受核查。
        """
        today = date.today()
        news_available = bool(news_headlines and len(news_headlines) > 20
                              and "error" not in news_headlines.lower())
        index_available = bool(index_data and len(index_data) > 5)

        body = None
        if self._llm:
            try:
                news_section = f"今日要闻: {news_headlines[:500]}\n" if news_available else ""
                prompt = (
                    f"日期: {today}\n"
                    f"当前指数: {index_data if index_available else '盘前无实时数据'}\n"
                    f"{news_section}"
                    f"请生成一份简短的盘前简报(200字以内)，包含：今日市场预判、关注要点。\n"
                    f"严格要求：只基于以上提供的今日实际新闻撰写，"
                    f"如果没有新闻则明确说「今晨暂无重大新闻」，"
                    f"不要提及任何你没有在输入数据中看到的具体公司、事件或数字。"
                )
                body = self._llm.chat(
                    prompt=prompt,
                    system="你是A股盘前分析师。只基于给定的实际信息，不得编造任何具体名称/数字/事件。简洁专业。",
                    # ⚠ 2026-09-22 实测：原 `max_tokens=400` ⇒ `finish_reason='length'`
                    #   （v4 是推理模型，token 先被推理吃）。给足，否则**正文被截在半句**
                    #   而 HTTP 200、内容非空 ⇒ 兜底判据 `len>=20` 拦不住 ⇒ 残缺简报被当合格品。
                    #   ⚠ 晨报**每天推飞书**，这类残缺是用户直接看得到的。
                    temperature=0.2, max_tokens=2000,
                    task="briefing",   # 账本 A131：落 llm_calls.task（⛔ 不改路由/模型/成本）
                )
            except Exception:
                body = None

        # ★ #158（2026-09-26）：**把上面那条注释【描述过、但代码里不存在】的判据补上。**
        #   ⚠ 上面 `:472` 逐字写着「…而 HTTP 200、内容非空 ⇒ **兜底判据 `len>=20` 拦不住**
        #     ⇒ 残缺简报被当合格品」—— ⭐ 而**那个 `len>=20` 判据在代码里从来没有过**：
        #     原来只有 `if body is None:`，⚠ 于是 **空串 / 被截成两个字的 `"【盘"` / 纯空白**
        #     这三类都会**通过**，而晨报**每天推飞书** ⇒ 用户直接看到残缺品。
        #   ⇒ 这里**兑现注释的意图**：不达长度的一律当「没有正文」⇒ 走下面的数据兜底。
        #   ⚠ 用 `.strip()`：`"   "` 这种「看着非空、其实没内容」也要拦住。
        if len((body or "").strip()) < 20:
            body = None

        # Data-only fallback
        if body is None:
            parts = [f"盘前简报 {today}"]
            if index_available:
                parts.append(f"\n指数: {index_data}")
            if news_available:
                parts.append(f"\n要闻: {news_headlines[:300]}")
            else:
                parts.append("\n今晨暂无重大新闻数据")
            body = "".join(parts)

        # 执行清单(打新/逆回购/红利底仓)已退役(09-06 G4): 原 execution_checklist 与
        # execution_pipeline 两代冗余, 且月末口径错(自然月)、现金读错账户(paper 非 execution_track)。
        # 现由执行轨单独派发: 盘前打新(render_premarket_instructions) + 盘后真金指令(run_daily)。
        # 盘前风险段: 配置引擎前向预期(系统固化, 非 LLM, 不进 fact_checker 核查)。
        # ★ #159：⛔ 不再无条件拼 —— 只在【内容变了】或【超过安全网间隔】时拼（见上面那段注释）。
        return body + _forward_risk_section(today) + _announcements_section()

    def generate_midday_briefing(self, market_data: str = "") -> str:
        """Generate midday market check with actual session data."""
        today = date.today()
        data_available = bool(market_data and len(market_data) > 10)

        if self._llm:
            try:
                prompt = (
                    f"日期: {today}\n"
                    f"上午市场数据: {market_data if data_available else '暂无实时数据'}\n\n"
                    f"请生成一份简短的午间简报(150字以内)，总结上午走势、预判下午方向。\n"
                    f"严格要求：只基于提供的实际数据，没有数据就如实说「上午数据暂缺」。"
                )
                body = self._llm.chat(
                    prompt=prompt,
                    system="你是A股盘中分析师。只基于给定数据，不编造。简洁专业。",
                    # ⚠ 2026-09-22 实测：原 `max_tokens=300` 被推理吃光 ⇒ 正文只挤出 59 字
                    #   就 `finish_reason='length'`（截在「…量能较」这种半句上）。
                    #   ⇒ 与 #163 记录的「midday 4/8 为空」是同一个根因的两个面孔。
                    temperature=0.2, max_tokens=2000,
                    task="briefing",   # 账本 A131：落 llm_calls.task（⛔ 不改路由/模型/成本）
                )
                # #167b 修(09-18): 原实现是 `return self._llm.chat(...)` —— **一行空值兜底都没有**。
                # 实测 `daily_briefings` 有 4 条 `length(market_summary)=0`（**全是 midday**：
                # 09-11/14/15/18，均 11:35 落库），stdout 只有一行静默的 `Midday briefing: 0 chars`，
                # **无告警、无降级、无 fallback**。
                # ⚠ 兄弟方法 `generate_morning_briefing`(:440) 有 `if body is None` 兜底，**但那是
                #   另一个函数** —— `#158` 的 1 行修法**修不到这里**（两函数并列、无调用关系）。
                #   且 morning 的 `is None` 本身也**兜不住空串**（那也是 #158 的洞，另行处理）。
                # 修法：空串/极短串同样当作「没拿到」⇒ 落到下面的 data-only 兜底，并**告警**。
                if body and len(body.strip()) >= 20:
                    return body
                logger.warning(
                    "午间简报 LLM 返回空/极短(len=%s) ⇒ 落到 data-only 兜底 (#167b)",
                    len(body) if body else 0)
            except Exception:
                pass

        if data_available:
            return f"午间简报 {today}\n\n{market_data[:300]}"
        return f"午间简报 {today}\n\n上午数据暂缺，请等待数据更新。"
