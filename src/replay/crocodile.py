"""鳄鱼(validator/portfolio_2)盘后决策重放 driver（阶段④）。

与猎豹 `driver.replay_day_intraday`（盘中逐帧）不同, 鳄鱼是**盘后单帧**管线:
对历史收盘快照重跑 observe(snapshot)→analyze(regime)→decide(信号→推荐) 的确定性核心,
LLM 与记忆/持仓均 stub 掉。对账基准 = `llm_call_log`(portfolio_2) 的 recommendations。

关键架构事实:
  - 鳄鱼决策是规则化的(_generate_signals_from_snapshot → strategist.recommend 打分),
    LLM 只产生顾问文本(不改变 BUY/SELL 名单) → 重放 = 重跑规则 + 回读 LLM 文本, 非重跑 LLM。
  - 残留(未复刻): _stage_decide 的 SignalEngine.filter/记忆(wisdom/outcomes)/持仓/
    MAB/拥挤/反退化调整——它们读「当前」记忆与持仓, 非 target_date 时点, 无法重建。
    等价于猎豹的 freq 硬编码近似, 属同一类「结构可对、非 bit-exact」简化。

用法:
    from src.replay.crocodile import replay_crocodile_day
    r = replay_crocodile_day(date(2026, 8, 25))
"""

from __future__ import annotations

from datetime import date

from src.replay.reconcile import reconcile_crocodile


def replay_crocodile_day(day: date) -> dict:
    """重放鳄鱼盘后决策一天 + 对账。返回 {replay, reconciliation}。"""
    from src.agent.orchestrator import AgentOrchestrator

    agent = AgentOrchestrator()
    replay = agent.replay_daily_cycle(day)
    recon = reconcile_crocodile(day, replay)
    return {"replay": replay, "reconciliation": recon}
