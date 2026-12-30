# -*- coding: utf-8 -*-
"""Shared, presentation-only UI kit for the FinAgent research beta.

The kit is deliberately boring: stdlib, server-rendered HTML, no JavaScript,
no external CSS/fonts/images, and no data access. Callers pass already
sanitized values. Static builders must run their path/field sanitizer before
calling these helpers.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Iterable, Sequence
from urllib.parse import quote

LANGS = ("zh", "en")
DEFAULT_LANG = "zh"
_LANG_ATTR = {"zh": "zh-CN", "en": "en"}
_ACCEPT_RE = re.compile(r"^\s*([A-Za-z]{2,3})(?:-[A-Za-z0-9]+)*\s*(?:;\s*q=([0-9.]+))?\s*$")


def _m(zh: str, en: str) -> dict:
    return {"zh": zh, "en": en}


STRINGS = {
    "brand": _m("FinAgent 研究台", "FinAgent Research"),
    "brand_note": _m("只读 · 纸面研究", "Read-only · paper research"),
    "brand_tag": _m("研究公测", "Research beta"),
    "nav.chat": _m("对话", "Chat"),
    "nav.overview": _m("总览", "Overview"),
    "nav.agents": _m("智能体", "Agents"),
    "nav.workflow": _m("工作流", "Workflow"),
    "nav.factors": _m("因子", "Factors"),
    "nav.strategies": _m("策略", "Strategies"),
    "nav.realtime": _m("实时", "Realtime"),
    "nav.forecast": _m("预测", "Forecast"),
    "nav.backtests": _m("回测", "Backtests"),
    "nav.selection": _m("选股", "Selection"),
    "nav.builder": _m("生成", "Builder"),
    "nav.experiments": _m("实验", "Experiments"),
    "nav.paper": _m("纸面", "Paper"),
    "nav.notebooks": _m("本地研究", "Notebooks"),
    "nav.status": _m("状态", "Status"),
    "nav.about": _m("关于", "About"),
    "nav.group_work": _m("工作台", "Workspace"),
    "nav.group_research": _m("研究", "Research"),
    "nav.group_trading": _m("交易", "Trading"),
    "nav.group_system": _m("系统", "System"),
    "nav.settings": _m("设置", "Settings"),
    "method.title": _m("计算口径", "Methodology"),
    "method.subtitle": _m("选股怎么选、预测怎么算；参数与限制原样公开。",
                           "How selection and forecasts are computed; parameters and limits in the open."),
    "method.selection": _m("智能选股口径", "Selection methodology"),
    "method.forecast": _m("多维预测口径", "Forecast methodology"),
    "method.limits": _m("已知限制", "Known limitations"),
    "nav.logout": _m("退出", "Log out"),
    "lang.zh": _m("中文", "中文"),
    "lang.en": _m("English", "English"),
    "lang.label": _m("语言", "Language"),
    "status.ok": _m("正常", "OK"),
    "status.warn": _m("注意", "Warn"),
    "status.fail": _m("失败", "Fail"),
    "status.pending": _m("待运行", "Pending"),
    "status.skipped": _m("已跳过", "Skipped"),
    "status.unknown": _m("未知", "Unknown"),
    "status.missing": _m("缺失", "Missing"),
    "status.deferred": _m("DEFERRED", "Deferred"),
    "status.done": _m("已完成", "Done"),
    "status.failed": _m("失败", "Failed"),
    "status.candidate": _m("候选", "Candidate"),
    "status.active": _m("生效", "Active"),
    "status.retired": _m("退役", "Retired"),
    "status.submitted": _m("已提交", "Submitted"),
    "status.filled": _m("已成交", "Filled"),
    "status.cancelled": _m("已取消", "Cancelled"),
    "status.running": _m("运行中", "Running"),
    "status.stalled": _m("停更", "Stalled"),
    "status.no_minute_data": _m("无分钟数据", "No minute data"),
    "status.alert": _m("告警", "Alert"),
    "status.stale": _m("偏旧", "Stale"),
    "data.validated": _m("已验证", "Validated"),
    "data.rejected": _m("已拒绝", "Rejected"),
    "data.unvalidated": _m("未验证", "Unvalidated"),
    "data.orphan": _m("孤立", "Orphan"),
    "data.pass": _m("通过", "Pass"),
    "data.weak_pass": _m("弱通过", "Weak pass"),
    "data.fail": _m("失败", "Fail"),
    "data.invalid": _m("无效", "Invalid"),
    "data.live": _m("在线", "Live"),
    "data.observing": _m("观察", "Observing"),
    "data.wired": _m("已接线", "Wired"),
    "data.dead": _m("已证伪", "Dead"),
    "data.filter": _m("过滤器", "Filter"),
    "data.untested": _m("未测", "Untested"),
    "common.as_of": _m("数据截至", "As of"),
    "common.generated_at": _m("生成时间", "Generated"),
    "common.status": _m("状态", "Status"),
    "common.detail": _m("说明", "Detail"),
    "common.value": _m("值", "Value"),
    "common.name": _m("名称", "Name"),
    "common.count": _m("数量", "Count"),
    "common.rows": _m("行", "Rows"),
    "common.no_data": _m("暂无数据", "No data"),
    "common.unknown": _m("未知", "Unknown"),
    "common.back": _m("返回", "Back"),
    "common.all": _m("全部", "All"),
    "common.search": _m("搜索", "Search"),
    "common.filter": _m("筛选", "Filter"),
    "common.reset": _m("重置", "Reset"),
    "common.open": _m("展开", "Open"),
    "common.close": _m("收起", "Close"),
    "common.none": _m("无", "None"),
    "common.yes": _m("是", "Yes"),
    "common.no": _m("否", "No"),
    "common.source_note": _m("数据描述保留原文（中文）。", "Source text is kept in its original language (zh)."),
    "common.skip": _m("跳到主要内容", "Skip to content"),
    "common.summary": _m("摘要", "Summary"),
    "common.note": _m("注意", "Note"),
    "common.account": _m("账户", "Account"),
    "chat.title": _m("对话工作台", "Chat workspace"),
    "chat.subtitle": _m(
        "问答与草稿生成：生成只出草稿，不回测、不入库。",
        "Q&A and draft generation: drafts only, no backtest, nothing stored."),
    "chat.placeholder": _m("问点什么，例如：观察2 的 DSR 是多少？",
                            "Ask something, e.g. What is observing2's DSR?"),
    "chat.send": _m("发送", "Send"),
    "chat.snapshot": _m(
        "catalog 快照问答：数据截至各面板 as_of；不是问财/妙想式实时行情。",
        "Catalog snapshot Q&A: data is as of each panel's as_of; not live quotes like iwencai/Miaoxiang."),
    "chat.empty": _m("从一个问题开始。", "Start with a question."),
    "chat.suggestions": _m("可以这样问", "Try asking"),
    "chat.artifacts": _m("产物", "Artifacts"),
    "chat.sessions": _m("会话", "Sessions"),
    "chat.delete_hint": _m("删除会话", "Delete chat"),
    "chat.more": _m("更多操作", "More"),
    "chat.pin": _m("置顶", "Pin"),
    "chat.unpin": _m("取消置顶", "Unpin"),
    "chat.rename": _m("重命名", "Rename"),
    "chat.delete": _m("删除", "Delete"),
    "chat.delete_confirm": _m("删除这个会话？", "Delete this chat?"),
    "chat.cancel": _m("取消", "Cancel"),
    "chat.new_session": _m("新对话", "New chat"),
    "chat.model_my": _m("模型：我的 key（本标签页）", "Model: my key (this tab)"),
    "chat.model_operator": _m("模型：运营者 key", "Model: operator key"),
    "chat.model_none": _m("模型：未配置", "Model: not configured"),
    "chat.settings_link": _m("去设置", "Settings"),
    "chat.copy": _m("复制", "Copy"),
    "chat.copy_done": _m("已复制", "Copied"),
    "chat.artifacts_toggle": _m("产物", "Artifacts"),
    "chat.provenance": _m("仅范围检查 · 未回测", "range-checked only · not backtested"),
    "chat.route_terms": _m("识别为：生成策略草稿", "Routed to: strategy draft"),
    "chat.route_factor": _m("识别为：新因子假设", "Routed to: new factor hypothesis"),
    "chat.route_strategy": _m("识别为：新策略假设", "Routed to: new strategy hypothesis"),
    "chat.ask_again": _m("按问答重答", "Answer as Q&A instead"),
    "chat.model_missing": _m(
        "模型未配置：请到设置填写自己的 key，或让运营者配置。",
        "Model not configured: add your key in Settings, or ask the operator to configure one."),
    "chat.download": _m("下载 JSON", "Download JSON"),
    "chat.open_manual": _m("在手动工坊打开", "Open in manual builder"),
    "chat.artifact_spec": _m("策略草稿", "Strategy draft"),
    "chat.artifact_hyp": _m("假设草稿", "Hypothesis draft"),
    "chat.artifact_empty": _m("引用与生成草稿会出现在这里。",
                               "Citations and generated drafts appear here."),
    "chat.error": _m("请求失败，请稍后重试。", "Request failed; try again."),
    "chat.thinking": _m("查询中…", "Looking up…"),
    "chat.new": _m("新对话", "New chat"),
    "overview.title": _m("研究总览", "Research overview"),
    "overview.subtitle": _m("纸面研究、因子、策略与预测的单页视图。",
                            "One-page view of paper research, factors, strategies and forecasts."),
    "overview.status": _m("系统状态", "System status"),
    "overview.paper_accounts": _m("纸面账户", "Paper accounts"),
    "overview.positions": _m("持仓", "Positions"),
    "overview.strategies": _m("策略版本", "Strategy versions"),
    "overview.paper_ready": _m("可纸面运行", "Paper-ready"),
    "overview.factors": _m("因子", "Factors"),
    "overview.live": _m("在线", "Live"),
    "overview.forecast_bss": _m("5 日布里尔技能分数（BSS）", "5-day BSS"),
    "overview.score_as_of": _m("记分卡截至", "Scorecard as of"),
    "overview.selection": _m("选股 Top 10", "Selection top 10"),
    "overview.selection_sub": _m("默认研究盘；不是投资建议。",
                                  "Default research rail; not investment advice."),
    "overview.forecast": _m("预测 Top 10", "Forecast top 10"),
    "overview.forecast_sub": _m("固定符号基线；负技能如实显示。",
                                 "Fixed-sign baseline; negative skill is shown."),
    "overview.digest": _m("数据健康检查", "Data health checks"),
    "overview.digest_sub": _m("alert 不是故障，先读失败/警告原因。",
                               "Alert is not a failure; read the failed/warned reasons."),
    "overview.strategy_summary": _m("策略库", "Strategy library"),
    "overview.paper_summary": _m("纸面账户", "Paper accounts"),
    "overview.catalogs": _m("数据目录", "Catalogs"),
    "overview.catalog": _m("目录", "Catalog"),
    "overview.catalog_count": _m("数量", "Count"),
    "digest.task_success": _m("任务成功", "Task success"),
    "digest.data_freshness": _m("数据新鲜度", "Data freshness"),
    "digest.exposure_p95": _m("暴露 P95", "Exposure P95"),
    "digest.drawdown_7d": _m("7 日回撤", "7-day drawdown"),
    "digest.signal_frequency": _m("信号频率", "Signal frequency"),
    "digest.error_logs_24h": _m("24h 错误日志", "24h error logs"),
    "digest.missing_runs": _m("缺失运行", "Missing runs"),
    "digest.market_structure": _m("市场结构", "Market structure"),
    "digest.concept_membership_freshness": _m("概念成员新鲜度", "Concept membership"),
    "digest.announcement_freshness": _m("公告新鲜度", "Announcement freshness"),
    "digest.execution_quality": _m("执行质量", "Execution quality"),
    "digest.forecast_scorecard": _m("预测记分卡", "Forecast scorecard"),
    "digest.portfolio_audit_freshness": _m("组合审计", "Portfolio audit"),
    "digest.risk_gate_artifact": _m("风险闸产物", "Risk-gate artifact"),
    "digest.attribution_artifact": _m("归因产物", "Attribution artifact"),
    "digest.strategy_allocation": _m("策略分配", "Strategy allocation"),
    "factors.title": _m("因子目录", "Factor catalog"),
    "factors.subtitle": _m("原子因子与登记状态；live=0 如实显示。",
                            "Atomic factors and registry states; live=0 is shown as-is."),
    "factors.search_placeholder": _m("按名称/描述搜索", "Search name or description"),
    "factors.all_states": _m("全部状态", "All states"),
    "factors.filter": _m("筛选", "Filter"),
    "factors.reset": _m("重置", "Reset"),
    "factors.no_usage": _m("暂无策略使用该因子。", "No strategy uses this factor yet."),
    "factors.used_by": _m("被这些策略使用", "Used by these strategies"),
    "factors.summary": _m("因子状态", "Factor states"),
    "th.rank": _m("排名", "Rank"),
    "th.symbol": _m("代码", "Symbol"),
    "th.score": _m("分数", "Score"),
    "th.close": _m("收盘", "Close"),
    "th.industry": _m("行业", "Industry"),
    "th.direction": _m("方向", "Direction"),
    "th.p_up": _m("上涨概率", "P(up)"),
    "th.q50": _m("中位预测", "Q50"),
    "th.name": _m("名称", "Name"),
    "th.state": _m("状态", "State"),
    "th.unit": _m("单位", "Unit"),
    "th.since": _m("起始", "Since"),
    "th.in_library": _m("原子库", "Library"),
    "th.in_registry": _m("登记簿", "Registry"),
    "th.description": _m("描述", "Description"),
    "th.version": _m("版本", "Version"),
    "th.verdict": _m("判决", "Verdict"),
    "th.dsr": _m("紧缩夏普比率（DSR）", "DSR"),
    "th.pbo": _m("回测过拟合概率（PBO）", "PBO"),
    "th.rank_ic": _m("秩信息系数（Rank IC）", "Rank IC"),
    "th.paper_ready": _m("可纸面", "Paper-ready"),
    "th.block": _m("阻塞原因", "Block reason"),
    "th.account": _m("账户", "Account"),
    "th.as_of": _m("截至", "As of"),
    "th.nav": _m("净值", "NAV"),
    "th.cash": _m("现金", "Cash"),
    "th.positions": _m("持仓", "Positions"),
    "th.gross": _m("总暴露", "Gross"),
    "th.hhi": _m("赫芬达尔指数（HHI）", "HHI"),
    "th.top5": _m("前五大权重（Top5）", "Top5"),
    "th.var95": _m("风险价值（VaR95）", "VaR95"),
    "th.flags": _m("标记", "Flags"),
    "th.check": _m("检查", "Check"),
    "th.status": _m("状态", "Status"),
    "th.detail": _m("说明", "Detail"),
    "th.summary": _m("摘要", "Summary"),
    "th.metric": _m("指标", "Metric"),
    "th.value": _m("值", "Value"),
    "th.gate": _m("闸门", "Gate"),
    "th.threshold": _m("阈值", "Threshold"),
    "th.passed": _m("是否通过", "Passed"),
    "th.date": _m("日期", "Date"),
    "th.total_value": _m("总价值", "Total value"),
    "th.daily_pnl": _m("日盈亏", "Daily PnL"),
    "th.cumulative_pnl": _m("累计盈亏", "Cumulative PnL"),
    "th.qty": _m("数量", "Qty"),
    "th.available": _m("可用", "Available"),
    "th.avg_cost": _m("均价", "Avg cost"),
    "th.price": _m("价格", "Price"),
    "th.market_value": _m("市值", "Market value"),
    "th.unrealized": _m("浮盈", "Unrealized"),
    "th.realized": _m("已实现", "Realized"),
    "th.holding_days": _m("持有天数", "Holding days"),
    "th.executed_at": _m("成交时间", "Executed"),
    "th.amount": _m("金额", "Amount"),
    "th.total_cost": _m("总成本", "Total cost"),
    "strategies.title": _m("策略库", "Strategy library"),
    "strategies.subtitle": _m("命名版本、判决与纸面可运行性。",
                               "Named versions, verdicts and paper readiness."),
    "strategies.detail": _m("查看版本", "View version"),
    "strategies.not_funded": _m("WEAK_PASS 不是强策略；不会自动分配资金。",
                                 "WEAK_PASS is not a strong strategy; no automatic funding."),
    "strategies.no_curve": _m("净值曲线未存储，只展示台账指标。",
                               "Equity curve is not stored; only ledger metrics are shown."),
    "strategies.metrics": _m("指标", "Metrics"),
    "strategies.compare": _m("版本对比", "Compare versions"),
    "strategies.compare_single": _m("仅一个版本，暂无可对比。",
                                     "Only one version; nothing to compare yet."),
    "strategies.gates": _m("闸门边际", "Gate margins"),
    "strategies.spec": _m("策略 spec", "Strategy spec"),
    "th.field": _m("字段", "Field"),
    "th.old": _m("旧版本", "Old"),
    "th.new": _m("新版本", "New"),
    "strategies.spec_unavailable": _m("spec 不可用", "Spec unavailable"),
    "strategies.back": _m("返回策略库", "Back to strategies"),
    "paper.title": _m("纸面账户", "Paper accounts"),
    "paper.subtitle": _m("纸面模拟；不是实盘，不是投资建议。",
                          "Paper simulation; not live trading, not advice."),
    "paper.status": _m("纸面状态", "Paper status"),
    "paper.prices_as_of": _m("价格截至", "Prices as of"),
    "paper.risk": _m("组合风险", "Portfolio risk"),
    "paper.tca": _m("交易成本分析（TCA）", "TCA"),
    "paper.attribution": _m("收益归因", "Attribution"),
    "paper.positions_title": _m("当前持仓", "Current positions"),
    "paper.trades_title": _m("最近成交", "Recent trades"),
    "paper.no_positions": _m("无持仓", "No positions"),
    "paper.no_trades": _m("无成交", "No trades"),
    "paper.pending_banner": _m("paper_pending：最新纸面运行没有确认成交，不是业绩。",
                                "paper_pending: the latest paper run has no accepted fill; this is not a track record."),
    "paper.tca_note": _m("TCA 是模型记账，不是真实撮合。",
                          "TCA is model accounting, not real broker fills."),
    "paper.fills": _m("成交", "Fills"),
    "paper.orders": _m("订单", "Orders"),
    "paper.fill_rate": _m("成交率", "Fill rate"),
    "paper.participation": _m("参与率", "Participation"),
    "paper.slippage": _m("滑点建模", "Slippage modeled"),
    "paper.limit_eq": _m("成交价=限价", "Fill equals limit"),
    "paper.total_return": _m("总收益", "Total return"),
    "paper.benchmark": _m("基准收益", "Benchmark"),
    "paper.excess": _m("超额收益", "Excess"),
    "paper.total_pnl": _m("总盈亏", "Total PnL"),
    "paper.residual": _m("残差", "Residual"),
    "paper.method": _m("方法", "Method"),
    "paper.snapshots": _m("快照", "Snapshots"),
    "realtime.title": _m("实时监控", "Realtime watch"),
    "realtime.subtitle": _m(
        "只读轮询产物；无分钟数据不等于安静市场。收盘后显示最后扫描快照。",
        "Read-only polling artifacts; no minute data is not a quiet market. After the close it shows the last scan."),
    "realtime.status": _m("监控状态", "Watch status"),
    "realtime.emitted": _m("新告警", "Emitted"),
    "realtime.folded": _m("折叠", "Folded"),
    "realtime.suppressed": _m("抑制", "Suppressed"),
    "realtime.age": _m("距今", "Age"),
    "realtime.no_alerts": _m("本轮没有新告警；先看状态与 age，不要读成市场安静。",
                              "No new alerts this run; read status and age first, not as a quiet market."),
    "realtime.unavailable": _m(
        "实时数据文件缺失（轮询未运行或尚未写出）；这不等于市场安静。",
        "Realtime file missing (polling not run or not written yet); this is not a quiet market."),
    "realtime.recent": _m("最近告警", "Recent alerts"),
    "realtime.breadth": _m("市场宽度", "Market breadth"),
    "realtime.up": _m("上涨家数", "Advancers"),
    "realtime.down": _m("下跌家数", "Decliners"),
    "realtime.ratio": _m("涨跌比", "Up/down"),
    "realtime.median": _m("中位涨跌幅", "Median move"),
    "realtime.limit_up": _m("涨停", "Limit-up"),
    "realtime.limit_down": _m("跌停", "Limit-down"),
    "realtime.no_breadth": _m("本次扫描无宽度数据。", "No breadth data in this scan."),
    "realtime.gainers": _m("领涨", "Top gainers"),
    "realtime.losers": _m("领跌", "Top losers"),
    "realtime.trading": _m("交易中", "Trading"),
    "realtime.paused": _m("午间休市", "Lunch break"),
    "realtime.closed": _m("已收盘", "Closed"),
    "realtime.not_trading": _m("非交易时段", "Outside session"),
    "realtime.stalled": _m("停更", "Stalled"),
    "realtime.auto": _m("交易时段每 60 秒自动刷新。",
                         "Auto-refreshes every 60s during the session."),
    "realtime.snapshot": _m(
        "当前状态：{state}；页面显示最后扫描快照（{as_of}），不会自动刷新。",
        "Status: {state}; showing the last scan ({as_of}); no auto-refresh."),
    "th.rule": _m("规则", "Rule"),
    "th.severity": _m("级别", "Severity"),
    "th.time": _m("时间", "Time"),
    "th.change_pct": _m("涨跌", "Change"),
    "th.confidence": _m("置信度", "Confidence"),
    "th.reason": _m("说明", "Reason"),
    "builder.title": _m("策略草稿工坊", "Strategy draft builder"),
    "builder.subtitle": _m(
        "选因子、配参数，生成 spec v2 草稿；只做范围检查，不回测、不给分数。",
        "Pick factors, set parameters, get a spec-v2 draft; range checks only, no backtest, no scores."),
    "builder.caveat": _m(
        "草稿：未校验（仅范围检查）、未回测、不是 alpha 主张。",
        "Draft: not validated (range checks only), not backtested, not an alpha claim."),
    "builder.factors": _m("因子", "Factors"),
    "builder.weight": _m("权重", "Weight"),
    "builder.generate": _m("生成草稿", "Generate draft"),
    "builder.preview": _m("草稿 JSON", "Draft JSON"),
    "builder.copy": _m("复制", "Copy"),
    "builder.download": _m("下载 JSON", "Download JSON"),
    "builder.params": _m("参数", "Parameters"),
    "builder.top_k": _m("持仓数（top_k）", "top_k"),
    "builder.rebalance": _m("调仓天数（rebalance_days）", "rebalance_days"),
    "builder.weighting": _m("权重方式（weighting）", "weighting"),
    "builder.universe": _m("股票池（universe）", "universe"),
    "builder.wf_factors": _m("因子", "Factors"),
    "builder.wf_score": _m("打分", "Score"),
    "builder.wf_portfolio": _m("组合", "Portfolio"),
    "builder.wf_execute": _m("执行", "Execute"),
    "builder.wf_benchmark": _m("基准", "Benchmark"),
    "builder.workflow": _m("只读工作流", "Read-only workflow"),
    "builder.w_score": _m("评分加权（score）", "Score (score)"),
    "builder.w_equal": _m("等权（equal）", "Equal (equal)"),
    "builder.w_vol_inv": _m("波动倒数（vol_inv）", "Inverse vol (vol_inv)"),
    "builder.w_risk_parity": _m("风险平价（risk_parity）",
                                "Risk parity (risk_parity)"),
    "builder.u_main": _m("主板（main）", "Main board (main)"),
    "builder.u_all": _m("全市场（all）", "All (all)"),
    "builder.start": _m("起始日（start）", "start"),
    "builder.end": _m("结束日（end）", "end"),
    "builder.empty": _m("先在左侧选择因子。", "Pick factors on the left first."),
    "builder.ai_title": _m("用一句话生成（模型）", "Generate from one sentence (model)"),
    "builder.ai_placeholder": _m(
        "例如：低波动 + 小市值，20 只，5 天调仓",
        "e.g. low vol + small cap, 20 names, rebalance every 5 days"),
    "builder.ai_generate": _m("AI 生成草稿", "Generate with AI"),
    "builder.ai_privacy": _m(
        "文本会发送到模型服务商用于生成草稿；不要输入个人信息。",
        "Your text is sent to the model provider to draft the spec; do not enter personal data."),
    "builder.ai_unavailable": _m(
        "模型未配置，请用手动选择。", "Model not configured; use manual selection."),
    "builder.llm_caveat": _m(
        "草稿：模型生成、未回测、不是 alpha 主张。",
        "Draft: model-generated, not backtested, not an alpha claim."),
    "builder.byok_title": _m(
        "用自己的模型 key（不经过本服务）",
        "Use your own model key (never sent to this server)"),
    "builder.byok_note": _m(
        "key 只留在本页内存，直接发往你填的模型端点；本服务只接收并校验生成结果，看不到 key。",
        "The key stays in this page and goes straight to the endpoint you enter; this server only validates the result."),
    "builder.byok_kind": _m("生成类型", "Kind"),
    "builder.kind_terms": _m("组合已有因子", "Compose catalog factors"),
    "builder.kind_factor": _m("新因子假设", "New factor hypothesis"),
    "builder.kind_strategy": _m("新策略假设", "New strategy hypothesis"),
    "builder.byok_base": _m("模型端点（base URL）", "Model base URL"),
    "builder.byok_model": _m("模型名", "Model"),
    "builder.byok_key": _m("模型 key", "Model key"),
    "builder.byok_generate": _m("用我的 key 生成", "Generate with my key"),
    "builder.byok_unsupported": _m(
        "该端点拒绝跨域请求；请改用运营者 key 的生成按钮。",
        "This endpoint refused the cross-origin call; use the operator-key button instead."),
    "builder.byok_bad_response": _m(
        "模型返回无法解析。", "The model returned unparseable output."),
    "builder.hyp_title": _m("库外假设（运营者 key）", "Library-external hypothesis (operator key)"),
    "builder.hyp_generate": _m("生成假设", "Generate hypothesis"),
    "builder.hyp_caveat": _m(
        "假设草稿：未实现、未回测、不是 alpha 主张。",
        "Hypothesis draft: not implemented, not backtested, not an alpha claim."),
    "settings.title": _m("设置", "Settings"),
    "settings.subtitle": _m(
        "访客自带模型 key（BYOK）；key 只存在你的浏览器，不发送到本服务。",
        "Bring your own model key (BYOK). It stays in your browser and is never sent to this server."),
    "settings.byok": _m("我的模型 key", "My model key"),
    "settings.byok_short": _m("BYOK", "BYOK"),
    "settings.status_title": _m("状态", "Status"),
    "settings.base": _m("模型端点（base URL）", "Model base URL"),
    "settings.model": _m("模型名", "Model"),
    "settings.key": _m("模型 key", "Model key"),
    "settings.save": _m("保存到本标签页", "Save to this tab"),
    "settings.clear": _m("清除 key", "Clear key"),
    "settings.saved": _m(
        "已保存到本标签页（关闭标签页即失效）。",
        "Saved to this tab (cleared when the tab closes)."),
    "settings.cleared": _m("已清除。", "Cleared."),
    "settings.note": _m(
        "key 只保存在浏览器并直接发往你填的端点；本服务只接收并校验模型输出。",
        "The key stays in your browser and goes straight to the endpoint you enter; this server only validates the model output."),
    "settings.operator": _m("运营者 key", "Operator key"),
    "settings.operator_on": _m("可用", "available"),
    "settings.operator_off": _m("未配置", "not configured"),
    "settings.tab": _m("本标签页 key", "This tab's key"),
    "settings.tab_on": _m("已保存", "saved"),
    "settings.tab_off": _m("未保存", "not saved"),
    "settings.test": _m("测试连接", "Test connection"),
    "settings.test_ok": _m("连接成功。", "Connection OK."),
    "settings.test_bad": _m("连接失败。", "Connection failed."),
    "agents.title": _m("智能体团队", "Agent team"),
    "agents.subtitle": _m(
        "只读展示影子/纸面多智能体组织：角色、同步、决策链、产物与教训；不下单。",
        "Read-only view of the shadow/paper agent org: roles, syncs, decision trail, artifacts and lessons; no orders."),
    "agents.team": _m("团队与权限", "Team & authority"),
    "agents.sync": _m("同步点", "Sync points"),
    "agents.trail": _m("最新决策链", "Latest decision trail"),
    "agents.decisions": _m("最近决策", "Recent decisions"),
    "agents.artifacts": _m("产物", "Artifacts"),
    "agents.lessons": _m("教训", "Lessons"),
    "agents.orders": _m("订单投影", "Order projection"),
    "agents.shadow": _m(
        "组织运行在影子/纸面模式；已拒绝不是成交。公网只读，不下单、不触发智能体。",
        "The org runs in shadow/paper; REJECTED is not a fill. Public view is read-only and never triggers agents."),
    "agents.roles": _m("角色", "Roles"),
    "agents.wave": _m("波次", "Wave"),
    "agents.authority": _m("权限", "Authority"),
    "agents.critical": _m("关键角色", "Critical"),
    "agents.llm": _m("大模型", "LLM"),
    "agents.step": _m("步", "Step"),
    "agents.agent": _m("智能体", "Agent"),
    "agents.type": _m("产物类型", "Artifact"),
    "agents.date": _m("日期", "Date"),
    "status.job_agents": _m("智能体同步", "Agent sync"),
    "status.schedule": _m("调度时刻表（只读）", "Scheduler timetable (read-only)"),
    "workflow.title": _m("工作流与约束审计", "Workflow & constraint audit"),
    "workflow.subtitle": _m(
        "只读展示议程、角色、工件与 A 股硬约束；不下单。",
        "Read-only view of agenda, roles, artifacts and A-share hard gates; no orders."),
    "workflow.gates": _m("A 股硬约束", "A-share hard gates"),
    "workflow.fsm": _m("状态机", "State machine"),
    "th.event": _m("事件", "Event"),
    "status.title": _m("运行状态", "Run status"),
    "status.subtitle": _m(
        "任务是否跑过、数据截至哪一天、是否被 DEFERRED；缺失不显示为 0。",
        "Whether jobs ran, what data date they used, and whether they were deferred; missing is never shown as 0."),
    "status.job": _m("任务", "Job"),
    "status.last_run": _m("最近产物时间", "Last artifact"),
    "status.data_as_of": _m("数据截至", "Data as of"),
    "status.state": _m("状态", "State"),
    "status.note": _m("说明", "Note"),
    "status.missing": _m("缺失", "Missing"),
    "status.deferred": _m("DEFERRED", "Deferred"),
    "status.stale": _m("偏旧", "Stale"),
    "status.job_premarket": _m("选股·盘前", "Selection · pre-market"),
    "status.job_intraday": _m("选股·盘中", "Selection · intraday"),
    "status.job_close": _m("选股·收盘", "Selection · close"),
    "status.job_paper": _m("纸面账户", "Paper account"),
    "status.job_digest": _m("数据健康", "Data digest"),
    "status.job_forecast": _m("预测记分卡", "Forecast scorecard"),
    "status.job_realtime": _m("实时监控", "Realtime watch"),
    "status.job_backtests": _m("回测展示", "Backtest showcase"),
    "backtests.title": _m("回测展示", "Backtest showcase"),
    "backtests.subtitle": _m(
        "只读；展示性回测（T+1/整手/涨跌停/费用/滑点），判决以预注册 DSR/PBO 为准。",
        "Read-only showcase (T+1, lots, limits, fees, slippage); verdicts come from pre-registered DSR/PBO."),
    "backtests.total": _m("总收益", "Total return"),
    "backtests.annual": _m("年化", "Annualized"),
    "backtests.sharpe": _m("夏普比率", "Sharpe"),
    "backtests.maxdd": _m("最大回撤", "Max drawdown"),
    "backtests.vol": _m("年化波动", "Volatility"),
    "backtests.trade_count": _m("交易笔数", "Trades"),
    "backtests.win": _m("卖出胜率", "Sell win rate"),
    "backtests.turnover": _m("日均换手", "Daily turnover"),
    "backtests.equity": _m("净值曲线", "Equity curve"),
    "backtests.monthly": _m("月度收益", "Monthly returns"),
    "backtests.costs": _m("成本假设", "Cost assumptions"),
    "backtests.method": _m("方法学", "Method"),
    "backtests.caveats": _m("边界与声明", "Caveats"),
    "backtests.unavailable": _m("暂无可展示的回测。", "No backtest showcase yet."),
    "backtests.strategy": _m("策略", "Strategy"),
    "backtests.period": _m("区间", "Period"),
    "backtests.open": _m("查看详情 →", "Open detail →"),
    "backtests.benchmark": _m("等权基准", "Equal-weight benchmark"),
    "backtests.month": _m("月份", "Month"),
    "backtests.return": _m("收益", "Return"),
    "backtests.methodology": _m(
        "前一交易日收盘后按分数取 top_k，等权，按 rebalance_days 调仓；"
        "成交按当日收盘 + 0.2% 滑点，T+1 与整手由 constraints 执行。",
        "Top-k by the previous close's score, equal weight, rebalance every N "
        "days; fills at that day's close + 0.2% slippage, T+1 and board lots "
        "enforced by constraints."),
    "selection.title": _m("智能选股", "Selection"),
    "selection.mode_premarket": _m("盘前名单", "Pre-market"),
    "selection.mode_intraday": _m("盘中重算", "Intraday"),
    "selection.mode_close": _m("收盘名单", "Close"),
    "selection.mode_empty": _m(
        "该窗口尚未生成，或本次运行被内存地板 DEFERRED。",
        "This window has not been generated yet, or the run was deferred by the memory floor."),
    "selection.last_price": _m("最新价", "Last price"),
    "selection.quote_time": _m("行情时间", "Quote time"),
    "selection.partial": _m("盘中部分日", "Partial day"),
    "selection.explain": _m("为什么选它（前 3 名）", "Why these names (top 3)"),
    "selection.no_explain": _m("该产物未带因子分解。", "This artifact has no factor breakdown."),
    "forecast.method_block": _m("计算口径（预测）", "How this forecast is computed"),
    "selection.intraday_note": _m(
        "盘中重算=用当日分钟线拼临时日线，属盘中估计；收盘后以收盘名单为准。",
        "Intraday recalculation uses today's minute bars as a partial day; it is an estimate and the close list prevails."),
    "selection.subtitle": _m(
        "只读榜单；以 as_of 为准，任务 DEFERRED 时不改用更晚日期。",
        "Read-only list; trust as_of. A DEFERRED run is never relabelled to a later date."),
    "selection.latest": _m("最新", "Latest"),
    "selection.rows": _m("选股明细", "Selection rows"),
    "selection.no_date": _m("这个日期没有选股产物。", "No selection artifact for this date."),
    "selection.open": _m("查看历史 →", "Open history →"),
    "forecast.title": _m("多维预测", "Multi-horizon forecast"),
    "forecast.subtitle": _m(
        "固定符号基线；未成熟的 horizon 只显示状态，不给数值。",
        "Fixed-sign baseline; immature horizons report status only, never numbers."),
    "forecast.realtime_note": _m(
        "预测为每日收盘后 21:25 生成；盘中不重算。盘中请用 /realtime 与 /selection?mode=intraday。",
        "Forecasts are generated after the close (21:25 daily), not intraday. Use /realtime and /selection?mode=intraday during the session."),
    "forecast.saturated": _m(
        "概率校准饱和：方向概率不可读作确定性；该基线 BSS 为负，没有技能。",
        "Probability calibration is saturated: do not read these as certainty; this baseline has negative BSS and no skill."),
    "forecast.pending": _m("未成熟（pending）", "Not matured (pending)"),
    "forecast.reason": _m("原因", "Reason"),
    "forecast.open": _m("查看 h1 / h5 / h20 →", "Open h1 / h5 / h20 →"),
    "forecast.rows": _m("预测明细", "Forecast rows"),
    "experiments.title": _m("实验台账", "Experiment ledger"),
    "experiments.subtitle": _m(
        "只登记已跑过的实验与判决；FAIL 也是结果。",
        "Every run experiment and verdict; FAIL is a result too."),
    "experiments.empty": _m("没有符合条件的实验。", "No experiments match."),
    "th.experiment": _m("实验 ID", "Experiment"),
    "th.family": _m("机制族", "Mechanism family"),
    "th.period": _m("区间", "Period"),
    "th.created": _m("创建时间", "Created"),
    "th.horizon": _m("预测期", "Horizon"),
    "th.coverage": _m("覆盖", "Coverage"),
    "th.samples": _m("样本", "Samples"),
    "notebooks.title": _m("本地研究", "Local research"),
    "notebooks.subtitle": _m("Notebook 是本机模板，不是公测服务。",
                              "The notebook is a local template, not a hosted service."),
    "notebooks.local_only": _m("只在本机运行；不代理、不启动 kernel。",
                                "Local only; never proxied and no kernel is started."),
    "notebooks.run": _m("无 Jupyter 时运行", "Run without Jupyter"),
    "notebooks.template": _m("模板文件", "Template file"),
    "notebooks.security": _m("安全边界", "Security boundary"),
    "notebooks.boundary": _m("不要把 notebook server 绑到公网，不要把 kernel 暴露给公测用户。",
                              "Do not bind a notebook server publicly or expose a kernel to beta users."),
    "about.title": _m("关于", "About"),
    "about.subtitle": _m("单租户、只读、纸面研究。",
                          "Single-tenant, read-only paper research."),
    "about.scope": _m("范围", "Scope"),
    "about.scope_body": _m("研究产物展示、因子目录、策略台账、纸面账户与预测记分卡；不下单、不写库。",
                            "Research artifacts, factor catalog, strategy ledger, paper accounts and forecast scores; no orders, no writes."),
    "about.sources": _m("数据源", "Data sources"),
    "about.sources_body": _m("Sina、Tencent、Baostock、akshare、Tushare 等本地数据源；各自条款适用。",
                              "Local feeds such as Sina, Tencent, Baostock, akshare and Tushare; their terms apply."),
    "about.disclaimer": _m("免责声明", "Disclaimer"),
    "about.disclaimer_body": _m("仅供研究，不构成投资建议。纸面/模拟结果不代表未来收益。",
                                 "Research only; not investment advice. Paper/simulated results do not predict future returns."),
    "about.static_title": _m("接入方式", "Access"),
    "about.static": _m(
        "邀请码登录；只读 API；盘中实时轮询；纸面研究，不接实盘。",
        "Invite login; read-only API; intraday polling; paper research only, no live broker."),
    "login.title": _m("研究公测", "Research beta"),
    "login.subtitle": _m("输入邀请码进入只读研究台。",
                          "Enter an invite code to open the read-only research desk."),
    "login.invite": _m("邀请码", "Invite code"),
    "login.submit": _m("进入", "Enter"),
    "login.error": _m("邀请码无效或已过期。", "Invalid or expired invite code."),
    "login.hint": _m("只读 · 纸面 · 不构成投资建议。",
                      "Read-only · paper · not investment advice."),
    "error.title": _m("页面不可用", "Page unavailable"),
    "error.not_found": _m("没有找到这个页面。", "This page was not found."),
    "error.bad_request": _m("请求参数不合法。", "Invalid request."),
    "error.home": _m("返回总览", "Back to overview"),
    "footer.disclaimer": _m("仅供研究，不构成投资建议。纸面/模拟结果不代表未来收益。",
                             "Research only. Not investment advice. Paper/simulated results do not predict future returns."),
    "footer.paper": _m("单租户 · 只读 · 纸面研究", "Single-tenant · read-only · paper research"),
}

STATUS_KIND = {
    "ok": "ok", "validated": "ok", "pass": "ok", "live": "ok", "wired": "ok",
    "done": "ok", "filled": "ok", "active": "ok",
    "warn": "warn", "pending": "warn", "skipped": "warn",
    "weak_pass": "warn", "unvalidated": "warn", "orphan": "warn",
    "observing": "warn", "untested": "warn", "filter": "warn",
    "candidate": "warn", "retired": "warn", "submitted": "warn",
    "running": "warn", "missing": "warn", "stalled": "warn",
    "deferred": "warn", "stale": "warn", "alert": "bad",
    "fail": "bad", "failed": "bad", "rejected": "bad",
    "invalid": "bad", "dead": "bad", "cancelled": "bad",
    "unknown": "neutral",
}


@dataclass(frozen=True)
class Html:
    """A fragment produced by a trusted ui_kit component."""
    value: str

    def __str__(self) -> str:
        return self.value


def _esc(value: object) -> str:
    if value is None:
        return "—"
    return html.escape(str(value), quote=True)


def _lang(lang: str | None) -> str:
    return lang if lang in LANGS else DEFAULT_LANG


def lang_attr(lang: str | None) -> str:
    return _LANG_ATTR[_lang(lang)]


def pick_lang(query_lang: str | None = None,
              cookie_lang: str | None = None,
              accept_language: str | None = None) -> str:
    if query_lang in LANGS:
        return query_lang
    if cookie_lang in LANGS:
        return cookie_lang
    candidates = []
    for order, part in enumerate((accept_language or "").split(",")):
        match = _ACCEPT_RE.match(part)
        if not match:
            continue
        tag = match.group(1).lower()
        if tag == "*":
            continue
        try:
            quality = float(match.group(2) or "1")
        except ValueError:
            quality = 1.0
        if quality <= 0:
            continue
        candidates.append((quality, -order, tag))
    for _, _, tag in sorted(candidates, reverse=True):
        if tag == "zh":
            return "zh"
        if tag == "en":
            return "en"
    return DEFAULT_LANG


def tr(lang: str | None, key: str, **fmt) -> str:
    lang = _lang(lang)
    item = STRINGS.get(key)
    if not item:
        return key
    text = item.get(lang) or item.get(DEFAULT_LANG) or key
    try:
        return text.format(**fmt)
    except (KeyError, ValueError):
        return text


TERM_ZH = {
    # units
    "percent": "百分比", "ratio": "比率", "multiple": "倍数", "mixed": "混合",
    "score": "分值", "zscore": "标准分", "days": "天", "count": "个",
    # direction / side
    "high": "高", "low": "低", "up": "上涨", "down": "下跌", "flat": "平",
    "long": "多", "short": "空", "BUY": "买入", "SELL": "卖出",
    # reason / flag tokens
    "not_latest_version": "非最新版本",
    "protocol_hash_mismatch": "协议哈希不一致",
    "no_positions": "无持仓",
    "insufficient_history": "历史不足",
    "gap_returns_excluded": "已剔除跳空收益",
    "participation_unmeasurable": "参与率不可测",
    "trade_on_rejected_order": "在拒单上成交",
    "realized_unrealized_by_industry": "已实现+未实现（按行业）",
    "coverage": "覆盖率", "survivorship_bias": "幸存者偏差",
    "True": "是", "False": "否",
    # account / risk labels
    "NAV": "净值", "gross": "总暴露", "top5": "前五大权重",
    "VaR95": "风险价值", "positions": "持仓", "cash": "现金",
    # paper status
    "filled": "已成交", "ran": "已运行",
    "ok": "正常", "warn": "注意", "fail": "失败", "alert": "告警",
    "skipped": "已跳过", "pending": "待运行", "unknown": "未知",
    "future_dates_missing": "未来交易日未到",
    # realtime rules
    "volume_spike": "量能异动", "move_5m": "5分钟异动",
    "limit_seal": "涨停封板", "limit_open": "涨停打开",
    "industry_move": "行业异动", "event": "公告事件",
    # yes/no words
    "none": "无", "yes": "是", "no": "否",
}


def term(lang: str | None, value: object) -> object:
    """`中文（原文）` in zh; raw value in en; unknown values stay raw."""
    if value is None:
        return None
    if _lang(lang) != "zh":
        return value
    raw = str(value)
    zh = TERM_ZH.get(raw)
    return f"{zh}（{raw}）" if zh else value


def _agent_bucket(group: str) -> dict:
    return AGENT_TERMS.get(group) or {}


AGENT_TERMS = {
    "wave": {
        "wave1": _m("第一波", "Wave 1"),
        "wave2": _m("第二波", "Wave 2"),
        "wave3": _m("第三波", "Wave 3"),
    },
    "role": {
        "data_steward": _m("数据管家", "Data steward"),
        "portfolio_manager": _m("组合经理", "Portfolio manager"),
        "challenger": _m("质疑官", "Challenger"),
        "risk_officer": _m("风控官", "Risk officer"),
        "compliance_officer": _m("合规官", "Compliance officer"),
        "execution_trader": _m("执行交易员", "Execution trader"),
        "settlement_officer": _m("结算官", "Settlement officer"),
        "ops_governor": _m("运维治理官", "Ops governor"),
        "macro_analyst": _m("宏观分析师", "Macro analyst"),
        "event_analyst": _m("事件分析师", "Event analyst"),
        "learning_officer": _m("学习官", "Learning officer"),
        "quant_researcher": _m("量化研究员", "Quant researcher"),
        "scenario_stress": _m("情景压力测试官", "Scenario stress"),
        "meta_auditor": _m("元审计官", "Meta auditor"),
        "strategy_evolver": _m("策略进化官", "Strategy evolver"),
    },
    "sync": {
        "preopen": _m("盘前", "Pre-open"),
        "midday": _m("盘中", "Midday"),
        "decision": _m("决策", "Decision"),
        "close": _m("收盘", "Close"),
        "night": _m("夜间", "Night"),
    },
    "authority": {
        "halt_request": _m("熔断请求", "Halt request"),
        "decision_final": _m("最终决策", "Final decision"),
        "critique": _m("质询", "Critique"),
        "risk_veto": _m("风控否决", "Risk veto"),
        "compliance_veto": _m("合规否决", "Compliance veto"),
        "order_submit": _m("提交订单", "Submit order"),
        "report": _m("报告", "Report"),
        "alert": _m("告警", "Alert"),
        "approval_request": _m("审批请求", "Approval request"),
        "proposal": _m("提案", "Proposal"),
        "lesson_proposal": _m("教训提案", "Lesson proposal"),
        "audit": _m("审计", "Audit"),
        "candidate": _m("候选", "Candidate"),
    },
    "artifact": {
        "DecisionProposal": _m("决策提案", "Decision proposal"),
        "Critique": _m("质询", "Critique"),
        "RiskVerdict": _m("风控裁定", "Risk verdict"),
        "ComplianceVerdict": _m("合规裁定", "Compliance verdict"),
        "ExecutionReport": _m("执行报告", "Execution report"),
        "DataHealthReport": _m("数据健康报告", "Data health report"),
        "BasketPlan": _m("篮子计划", "Basket plan"),
        "BasketReport": _m("篮子报告", "Basket report"),
        "DailyReport": _m("日报", "Daily report"),
        "ResearchBrief": _m("研究简报", "Research brief"),
        "EventDigest": _m("事件摘要", "Event digest"),
        "LearningReport": _m("学习报告", "Learning report"),
        "MacroBrief": _m("宏观简报", "Macro brief"),
        "MetaAuditReport": _m("元审计报告", "Meta-audit report"),
        "Reconciliation": _m("对账", "Reconciliation"),
        "RegimeState": _m("市场状态", "Regime state"),
        "StrategyCandidate": _m("策略候选", "Strategy candidate"),
        "StressReport": _m("压力报告", "Stress report"),
    },
    "stage": {
        "decide": _m("决策", "Decide"),
        "decision": _m("决策", "Decision"),
        "exit": _m("退出", "Exit"),
        "postmarket": _m("盘后", "Post-market"),
        "postmarket_review": _m("盘后复盘", "Post-market review"),
        "premarket": _m("盘前", "Pre-market"),
        "normal": _m("正常", "Normal"),
        "basket": _m("篮子", "Basket"),
        "allocation": _m("配置", "Allocation"),
        "preopen": _m("盘前", "Pre-open"),
        "midday": _m("盘中", "Midday"),
        "close": _m("收盘", "Close"),
        "night": _m("夜间", "Night"),
        "call_auction": _m("集合竞价", "Call auction"),
        "opening_volatile": _m("开盘波动", "Opening volatile"),
        "morning_close": _m("上午收盘", "Morning close"),
        "lunch_break": _m("午间休市", "Lunch break"),
        "afternoon_open": _m("午后开盘", "Afternoon open"),
        "closing_rush": _m("尾盘冲刺", "Closing rush"),
        "normal_trading": _m("正常交易", "Normal trading"),
        "closed": _m("已收盘", "Closed"),
    },
    "intent": {
        "BUY": _m("买入", "Buy"),
        "SELL": _m("卖出", "Sell"),
        "HOLD": _m("持有", "Hold"),
    },
    "verdict": {
        "approve": _m("通过", "Approve"),
        "deny": _m("否决", "Deny"),
        "reject": _m("否决", "Reject"),
        "veto": _m("否决", "Veto"),
    },
    "reason": {
        "risk_veto": _m("风控否决", "Risk veto"),
        "compliance_veto": _m("合规否决", "Compliance veto"),
        "missing_risk_verdict": _m("缺少风控裁定", "Missing risk verdict"),
        "missing_compliance_verdict": _m("缺少合规裁定", "Missing compliance verdict"),
        "missing_portfolio_plan": _m("缺少组合计划", "Missing portfolio plan"),
        "incomplete_portfolio_plan": _m("组合计划不完整", "Incomplete portfolio plan"),
        "zero_size": _m("零规模", "Zero size"),
        "pretrade": _m("盘前检查", "Pre-trade check"),
    },
    "kind": {
        "candidate": _m("候选", "Candidate"),
        "rebalance": _m("调仓", "Rebalance"),
        "exit": _m("退出", "Exit"),
    },
    "account": {
        "agent_paper": _m("智能体纸面账户", "Agent paper"),
        "portfolio_2": _m("组合二", "Portfolio 2"),
        "main_paper": _m("主纸面账户", "Main paper"),
        "basket_paper": _m("篮子纸面账户", "Basket paper"),
    },
}


def agent_term(lang: str | None, group: str, value: object) -> str:
    """Agent enum label; unknown values stay raw. En returns readable English."""
    raw = "" if value is None else str(value)
    if not raw:
        return raw
    if group == "status":
        return status_label(lang, raw)
    bucket = _agent_bucket(group)
    for key in (raw, raw.lower(), raw.upper()):
        item = bucket.get(key)
        if isinstance(item, dict):
            return str(item.get(_lang(lang), raw))
    if group == "reason":
        base = raw.split(":", 1)[0]
        item = bucket.get(base)
        if isinstance(item, dict):
            return str(item.get(_lang(lang), raw))
    return raw


def agent_name(lang: str | None, group: str, value: object) -> str:
    """Label only, for prose and decision chains."""
    return agent_term(lang, group, value)


def agent_label(lang: str | None, group: str, value: object) -> str:
    """`中文（原值）` in zh; readable English in en; unknown stays raw."""
    raw = "" if value is None else str(value)
    name = agent_term(lang, group, raw)
    if _lang(lang) != "zh" or not raw or name == raw:
        return name
    return f"{name}（{raw}）"


def agent_cell(lang: str | None, group: str, value: object) -> Html:
    """Visible label only; raw enum stays in the title tooltip."""
    if value is None:
        return Html('<span class="muted">—</span>')
    raw = str(value)
    if not raw:
        return Html("")
    label = agent_term(lang, group, raw)
    return Html(f'<span title="{_esc(raw)}">{_esc(label)}</span>')


def agent_join(lang: str | None, group: str, values: Iterable[object],
               sep: str = "、") -> Html:
    parts = [agent_cell(lang, group, value).value for value in values]
    return Html(_esc(sep).join(parts))


def agent_summary(lang: str | None, parts: object,
                  fallback: object = "") -> str:
    """Localized one-line summary for a trail step.

    Non-zh and unknown ``parts`` return ``fallback`` unchanged, so an older
    panel still renders instead of raising.
    """
    if _lang(lang) != "zh" or not isinstance(parts, dict):
        return str(fallback or "")
    kind = parts.get("kind")
    yes = lambda value: tr(lang, "common.unknown" if value is None else
                           ("common.yes" if value else "common.no"))
    if kind == "decision":
        side = agent_name(lang, "intent", parts.get("side"))
        symbol = str(parts.get("symbol") or "—")
        qty = parts.get("quantity")
        size = f" ×{qty}" if qty not in (None, "") else ""
        return f"{side} {symbol}{size} 股"
    if kind == "critique":
        count = int(parts.get("objections") or 0)
        if count:
            return f"异议 {count} 项"
        return "有异议" if parts.get("objection") else "无异议"
    if kind == "verdict":
        verdict = agent_name(lang, "verdict", parts.get("verdict"))
        checks = int(parts.get("checks") or 0)
        failed = int(parts.get("failed") or 0)
        return f"{verdict}（{checks} 项检查，{failed} 项失败）"
    if kind == "execution":
        reason = parts.get("reason")
        why = agent_name(lang, "reason", reason) if reason else "无"
        return f"成功：{yes(parts.get('success'))}；原因：{why}"
    if kind == "report":
        note = str(parts.get("note") or "").strip() or "无"
        state = "正常" if parts.get("ok") else "异常"
        return f"{state}；备注：{note}"
    if kind == "strategy":
        active = yes(parts.get("active"))
        name = agent_name(lang, "kind", parts.get("strategy_kind"))
        return f"已启用：{active}；类型：{name or '—'}"
    return str(fallback or "")


METRIC_ZH = {
    "DSR": "紧缩夏普比率", "PBO": "回测过拟合概率", "Rank IC": "秩信息系数",
    "BSS": "布里尔技能分数", "HHI": "赫芬达尔指数",
    "ICIR": "信息比率", "Sharpe": "夏普比率", "q5-q1": "五分位多空",
}


GATE_ZH = {
    "capacity": "容量", "ci95_lower": "95% 置信下界", "degradation": "退化",
    "dsr": "紧缩夏普比率", "icir": "信息比率", "ls_sharpe_net": "多空净夏普",
    "mechanism": "机制检验", "pbo": "回测过拟合概率",
    "q5_q1_net_annual": "五分位多空年化", "rank_ic": "秩信息系数",
    "turnover_daily": "日换手",
}


def gate_label(lang: str | None, key: object) -> str:
    raw = str(key)
    if _lang(lang) != "zh":
        return raw
    if raw.startswith("term_coverage:"):
        return f"项覆盖率（term_coverage）：{raw.split(':', 1)[1]}"
    zh = GATE_ZH.get(raw)
    return f"{zh}（{raw}）" if zh else raw


def metric(lang: str | None, name: str) -> str:
    """`中文（ABBR）` in zh; abbreviation only in en / when unknown."""
    zh = METRIC_ZH.get(name)
    if zh and _lang(lang) == "zh":
        return f"{zh}（{name}）"
    return name


def line_chart(series: list[tuple[str, list]], *, width: int = 760,
               height: int = 260) -> Html:
    """Inline SVG line chart; series = [(name, [[label, value], ...]), ...]."""
    pad = 28
    values = [float(v) for _, points in series for _, v in points
              if v is not None]
    if not values:
        return Html("")
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0
    colors = ("#2563EB", "#94A3B8", "#0F766E", "#B45309")
    parts = [f'<svg class="chart" viewBox="0 0 {width} {height}" role="img" '
             f'aria-label="equity curve">']
    for step in range(5):
        y = pad + step * (height - 2 * pad) / 4
        parts.append(f'<line x1="{pad}" y1="{y:.1f}" x2="{width - pad}" '
                     f'y2="{y:.1f}" stroke="#E5E7EB" stroke-width="1"/>')
    for idx, (name, points) in enumerate(series):
        if not points:
            continue
        n = len(points)
        coords = []
        for i, (_, value) in enumerate(points):
            if value is None:
                continue
            x = pad + i * (width - 2 * pad) / max(1, n - 1)
            y = pad + (1 - (float(value) - lo) / span) * (height - 2 * pad)
            coords.append(f"{x:.1f},{y:.1f}")
        colour = colors[idx % len(colors)]
        parts.append(f'<polyline fill="none" stroke="{colour}" '
                     f'stroke-width="2" points="{" ".join(coords)}"/>')
        parts.append(f'<text x="{pad}" y="{pad - 8 + idx * 14}" '
                     f'font-size="11" fill="{colour}">{_esc(name)}</text>')
    parts.append(f'<text x="{pad}" y="{height - 6}" font-size="10" '
                 f'fill="#6B7280">{_esc(str(lo))} – {_esc(str(hi))}</text>')
    parts.append("</svg>")
    return Html("".join(parts))


def status_label(lang: str | None, value: object) -> str:
    if value is None:
        return tr(lang, "status.unknown")
    raw = str(value)
    key = raw.lower()
    for prefix in ("status.", "data."):
        if f"{prefix}{key}" in STRINGS:
            return tr(lang, f"{prefix}{key}")
    if key == "weak_pass":
        return tr(lang, "data.weak_pass")
    if key == "fail":
        return tr(lang, "status.fail")
    return raw


def status_kind(value: object) -> str:
    return STATUS_KIND.get(str(value or "").lower(), "neutral")


def badge(lang: str | None, value: object, text: str | None = None,
          *, show_raw: bool = True) -> Html:
    raw = "" if value is None else str(value)
    label = text or status_label(lang, raw)
    kind = status_kind(raw)
    extra = ""
    if show_raw and raw and raw.lower() != label.lower():
        extra = f"<code>{_esc(raw)}</code>"
    return Html(
        f'<span class="badge badge-{kind}" title="{_esc(raw or label)}">'
        f'<span class="badge-dot" aria-hidden="true"></span>'
        f'<span>{_esc(label)}</span>{extra}</span>')


def bool_badge(lang: str | None, value: object) -> Html:
    if value is True:
        kind, label = "ok", tr(lang, "common.yes")
    elif value is False:
        kind, label = "warn", tr(lang, "common.no")
    else:
        kind, label = "neutral", tr(lang, "common.unknown")
    return Html(f'<span class="badge badge-{kind}">'
                f'<span class="badge-dot" aria-hidden="true"></span>'
                f'<span>{_esc(label)}</span></span>')


def _cell(value: object, lang: str) -> str:
    if isinstance(value, Html):
        return value.value
    if value is None:
        return '<span class="muted">—</span>'
    if isinstance(value, bool):
        return tr(lang, "common.yes" if value else "common.no")
    if isinstance(value, float):
        return f"{value:.4f}".rstrip("0").rstrip(".")
    return _esc(value)


def table(lang: str | None, headers: Sequence[str],
          rows: Iterable[Sequence[object]], *, caption: str | None = None,
          numeric: Iterable[int] = ()) -> Html:
    lang = _lang(lang)
    numeric_set = set(numeric)
    def _th(idx: int, label: str) -> str:
        cls = ' class="num"' if idx in numeric_set else ""
        return f'<th scope="col"{cls}>{_esc(label)}</th>'
    head = "".join(_th(idx, h) for idx, h in enumerate(headers))
    body = []
    for row in rows:
        cells = []
        for idx, value in enumerate(row):
            cls = ' class="num"' if idx in numeric_set else ""
            cells.append(f"<td{cls}>{_cell(value, lang)}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")
    cap = f"<caption>{_esc(caption)}</caption>" if caption else ""
    cls = "data data-wide" if len(headers) > 6 else "data data-compact"
    return Html(
        f'<div class="table-wrap"><table class="{cls}">' + cap +
        f"<thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table></div>")


def card(title: str, body: str | Html, *, sub: str | None = None,
         cls: str = "") -> Html:
    sub_html = f'<p class="card-sub">{_esc(sub)}</p>' if sub else ""
    content = body.value if isinstance(body, Html) else body
    return Html(
        f'<section class="card {cls}"><header class="card-head">'
        f'<h2 class="card-title">{_esc(title)}</h2>{sub_html}</header>'
        f'<div class="card-body">{content}</div></section>')


def kpi(lang: str | None, label: str, value: object, *,
        hint: str | None = None, tone: str = "default") -> Html:
    hint_html = f'<span class="kpi-hint">{_esc(hint)}</span>' if hint else ""
    return Html(
        f'<div class="kpi kpi-{_esc(tone)}"><span class="kpi-label">'
        f'{_esc(label)}</span><strong class="kpi-value">{_cell(value, _lang(lang))}'
        f'</strong>{hint_html}</div>')


def chips(pairs: Iterable[Sequence[object]]) -> Html:
    parts = []
    for label, value in pairs:
        parts.append(f'<span class="chip">{_esc(label)} <strong>{_esc(value)}</strong></span>')
    return Html('<div class="chip-row">' + "".join(parts) + "</div>")


def metric_grid(lang: str | None, items: Iterable[Sequence[object]],
                *, cols: int = 3) -> Html:
    lang = _lang(lang)
    cells = []
    for item in items:
        label, value = item[0], item[1]
        hint = item[2] if len(item) > 2 else None
        hint_html = f'<span class="metric-hint">{_esc(hint)}</span>' if hint else ""
        cells.append(
            f'<div class="metric"><span class="metric-label">{_esc(label)}</span>'
            f'<strong class="metric-value">{_cell(value, lang)}</strong>{hint_html}</div>')
    return Html(f'<div class="metric-grid metric-cols-{int(cols)}">'
                f"{''.join(cells)}</div>")


def callout(lang: str | None, tone: str, title: str, body: str) -> Html:
    return Html(
        f'<aside class="callout callout-{_esc(tone)}" role="note">'
        f'<strong>{_esc(title)}</strong><p>{_esc(body)}</p></aside>')


def details(summary: str, body: str | Html, *, open_: bool = False) -> Html:
    content = body.value if isinstance(body, Html) else body
    flag = " open" if open_ else ""
    return Html(f'<details class="fold"{flag}><summary>{_esc(summary)}</summary>'
                f'<div class="fold-body">{content}</div></details>')


def code_block(text: str) -> Html:
    return Html(f"<pre class=\"code-block\">{_esc(text)}</pre>")


def empty(lang: str | None, key: str = "common.no_data") -> Html:
    return Html(f'<p class="empty">{_esc(tr(lang, key))}</p>')


def _icon(name: str) -> str:
    paths = {
        "chat": '<path d="M4 5h16v11H9l-5 4z"/><path d="M8 9h8M8 12h5"/>',
        "overview": '<path d="M3 3h7v7H3zM14 3h7v4h-7zM14 10h7v11h-7zM3 13h7v8H3z"/>',
        "factors": '<path d="M4 19V5m0 14h16M8 16V9m4 7V6m4 10v-4m4 4V8"/>',
        "strategies": '<path d="M4 18 9 13l3 3 8-9"/><path d="M16 7h4v4"/>',
        "paper": '<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 13h7M9 17h7"/>',
        "realtime": '<path d="M3 12h4l2.5-6 4 12 2.5-6h5"/>',
        "notebooks": '<path d="M5 4h14v16H5z"/><path d="M9 8h6M9 12h6M9 16h3"/>',
        "about": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
    }
    return ('<svg class="nav-icon" viewBox="0 0 24 24" width="18" height="18" '
            'fill="none" stroke="currentColor" stroke-width="1.8" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
            f'focusable="false">{paths.get(name, "")}</svg>')


NAV = (
    ("chat", "nav.chat", "chat"),
    ("overview", "nav.overview", "overview"),
    ("agents", "nav.agents", "overview"),
    ("workflow", "nav.workflow", "agents"),
    ("factors", "nav.factors", "factors"),
    ("strategies", "nav.strategies", "strategies"),
    ("builder", "nav.builder", "strategies"),
    ("experiments", "nav.experiments", "factors"),
    ("backtests", "nav.backtests", "strategies"),
    ("paper", "nav.paper", "paper"),
    ("selection", "nav.selection", "factors"),
    ("realtime", "nav.realtime", "realtime"),
    ("forecast", "nav.forecast", "strategies"),
    ("notebooks", "nav.notebooks", "notebooks"),
    ("status", "nav.status", "overview"),
    ("method", "method.title", "about"),
    ("about", "nav.about", "about"),
)

_NAV_GROUPS = {
    "chat": "work", "overview": "work", "agents": "work",
    "workflow": "work",
    "factors": "research", "strategies": "research",
    "builder": "research", "experiments": "research",
    "backtests": "research",
    "paper": "trading", "selection": "trading",
    "realtime": "trading", "forecast": "trading",
    "notebooks": "system", "status": "system", "method": "system",
    "about": "system",
}

_GW_HREF = {
    "chat": "/", "overview": "/overview", "agents": "/agents",
    "workflow": "/workflow",
    "factors": "/factors",
    "strategies": "/strategies",
    "paper": "/paper", "realtime": "/realtime",
    "forecast": "/forecast", "backtests": "/backtests", "status": "/status",
    "selection": "/selection", "builder": "/builder",
    "method": "/method", "experiments": "/experiments",
    "notebooks": "/notebooks",
    "about": "/about",
}
_STATIC_HREF = {
    "overview": "index.html", "factors": "factors.html",
    "strategies": "strategies.html", "paper": "paper.html",
    "notebooks": "notebooks.html", "about": "about.html",
}


def nav_href(key: str, *, static: bool = False, lang: str = DEFAULT_LANG) -> str:
    href = (_STATIC_HREF if static else _GW_HREF).get(key, "#")
    if static and lang == "en" and href.endswith(".html"):
        return href[:-5] + ".en.html"
    return href


def lang_switch(lang: str | None, *, current: str = "/", static: bool = False,
                lang_alt: str | None = None) -> Html:
    lang = _lang(lang)
    target = "en" if lang == "zh" else "zh"
    if static:
        target_href = lang_alt or nav_href("overview", static=True, lang=target)
        current_html = f'<span class="lang-current" aria-current="true">{_esc(tr(lang, f"lang.{lang}"))}</span>'
        other = f'<a href="{_esc(target_href)}">{_esc(tr(lang, f"lang.{target}"))}</a>'
    else:
        target_href = f"/lang/{target}?next={quote(current, safe='')}"
        current_html = f'<span class="lang-current" aria-current="true">{_esc(tr(lang, f"lang.{lang}"))}</span>'
        other = f'<a href="{_esc(target_href)}">{_esc(tr(lang, f"lang.{target}"))}</a>'
    return Html(f'<div class="lang-switch" aria-label="{_esc(tr(lang, "lang.label"))}">'
                f"{current_html}{other}</div>")


def sidebar(lang: str | None, current: str, *, static: bool = False,
            lang_alt: str | None = None,
            next_path: str | None = None) -> Html:
    lang = _lang(lang)
    links = []
    last_group = None
    for key, label_key, icon in NAV:
        if static and key in ("chat", "agents", "workflow", "realtime", "forecast",
                              "backtests", "selection", "builder",
                              "experiments", "status", "method"):
            continue
        group = _NAV_GROUPS.get(key, "system")
        if group != last_group:
            links.append(
                f'<span class="nav-group-label">'
                f'{_esc(tr(lang, "nav.group_" + group))}</span>')
            last_group = group
        href = nav_href(key, static=static, lang=lang)
        aria = ' aria-current="page"' if current == key else ""
        links.append(f'<a href="{_esc(href)}"{aria}>{_icon(icon)}'
                     f"<span>{_esc(tr(lang, label_key))}</span></a>")
        if key == "chat" and not static and current == "chat":
            links.append('<div class="session-list" id="chat-sessions"></div>')
    foot = []
    if not static:
        foot.append(f'<a class="nav-settings" href="/settings">'
                    f'{_esc(tr(lang, "nav.settings"))}</a>')
        foot.append(f'<a class="nav-logout" href="/logout">{_esc(tr(lang, "nav.logout"))}</a>')
    foot.append(str(lang_switch(lang, current=next_path or current,
                                static=static, lang_alt=lang_alt)))
    return Html(
        '<aside class="sidebar"><div class="brand">'
        '<span class="brand-mark" aria-hidden="true">'
        '<svg viewBox="0 0 24 24" width="28" height="28" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round">'
        '<path d="M4 20V9m5 11V4m5 16v-7m5 7V7"/></svg></span>'
        f'<span><strong>{_esc(tr(lang, "brand"))}</strong>'
        f'<small>{_esc(tr(lang, "brand_note"))}</small></span></div>'
        f'<nav class="nav" aria-label="{_esc(tr(lang, "brand_tag"))}">'
        f'{"".join(links)}</nav>'
        f'<div class="sidebar-foot">{"".join(foot)}</div></aside>')


def topbar(lang: str | None, title: str, subtitle: str | None = None,
           meta: Iterable[str] = ()) -> Html:
    lang = _lang(lang)
    sub = f'<p class="page-subtitle">{_esc(subtitle)}</p>' if subtitle else ""
    chips = "".join(f'<span class="meta-chip">{_esc(m)}</span>' for m in meta)
    return Html(f'<header class="topbar"><div><h1 class="page-title">{_esc(title)}</h1>'
                f'{sub}</div><div class="topbar-meta">{chips}</div></header>')


def page(lang: str | None, title: str, body: str | Html, *, current: str = "overview",
         static: bool = False, css_href: str = "/static/app.css",
         lang_alt: str | None = None, subtitle: str | None = None,
         meta: Iterable[str] = (), next_path: str | None = None,
         scripts: Iterable[str] = ()) -> str:
    lang = _lang(lang)
    content = body.value if isinstance(body, Html) else body
    shell = (f'<a class="skip-link" href="#main">{_esc(tr(lang, "common.skip"))}</a>'
             f'<div class="app">{sidebar(lang, current, static=static, lang_alt=lang_alt, next_path=next_path)}'
             f'<div class="main-shell">{topbar(lang, title, subtitle, meta)}'
             f'<main id="main" class="page-body">{content}</main>'
             f'<footer class="footer"><span>{_esc(tr(lang, "footer.disclaimer"))}</span>'
             f'<span>{_esc(tr(lang, "footer.paper"))}</span></footer></div></div>')
    return (f'<!doctype html><html lang="{lang_attr(lang)}"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta name="robots" content="noindex">'
            f'<title>{_esc(title)} · {_esc(tr(lang, "brand"))}</title>'
            f'<link rel="stylesheet" href="{_esc(css_href)}">'
            + "".join(f'<script src="{_esc(src)}" defer></script>' for src in scripts)
            + f'</head><body>{shell}</body></html>')


def chat_page(lang: str | None, *, next_path: str = "/") -> str:
    lang = _lang(lang)
    prompts = [
        "观察2 的 DSR/PBO",
        "size 因子状态",
        "纸面账户 NAV/风险",
        "5 日预测 BSS",
        "今日选股 top10",
        "帮我设计一个低波动小市值策略，10 只，5 天调仓",
        "设计一个新因子：60日收益波动取负",
        "给我一个规则策略：20日突破买入，跌破10日卖出",
    ]
    chips = "".join(
        f'<button type="button" class="suggestion" data-prompt="{_esc(p)}">'
        f"{_esc(p)}</button>" for p in prompts)
    body = (
        '<div class="chat-shell" data-artifact="closed">'
        '<section class="chat-main">'
        '<div class="chat-toolbar">'
        f'<button type="button" class="ghost-button" id="chat-artifacts-toggle" '
        f'aria-expanded="false">{_esc(tr(lang, "chat.artifacts_toggle"))}</button>'
        f'<button type="button" class="ghost-button" id="chat-new">'
        f'{_esc(tr(lang, "chat.new"))}</button></div>'
        f'<div class="chat-empty" id="chat-empty"><h2>{_esc(tr(lang, "chat.empty"))}</h2>'
        f'<p class="muted">{_esc(tr(lang, "chat.suggestions"))}</p>'
        f'<div class="suggestion-row">{chips}</div></div>'
        f'<p class="source-note">{_esc(tr(lang, "chat.snapshot"))}</p>'
        '<div class="chat-thread" id="chat-thread" aria-live="polite"></div>'
        f'<form class="composer" id="chat-form" data-thinking="{_esc(tr(lang, "chat.thinking"))}" '
        f'data-error="{_esc(tr(lang, "chat.error"))}" '
        f'data-store="finagent_byok_v1" '
        f'data-route-terms="{_esc(tr(lang, "chat.route_terms"))}" '
        f'data-route-factor="{_esc(tr(lang, "chat.route_factor"))}" '
        f'data-route-strategy="{_esc(tr(lang, "chat.route_strategy"))}" '
        f'data-ask-again="{_esc(tr(lang, "chat.ask_again"))}" '
        f'data-model-missing="{_esc(tr(lang, "chat.model_missing"))}" '
        f'data-download="{_esc(tr(lang, "chat.download"))}" '
        f'data-manual="{_esc(tr(lang, "chat.open_manual"))}" '
        f'data-artifact-spec="{_esc(tr(lang, "chat.artifact_spec"))}" '
        f'data-artifact-hyp="{_esc(tr(lang, "chat.artifact_hyp"))}" '
        f'data-model-my="{_esc(tr(lang, "chat.model_my"))}" '
        f'data-model-operator="{_esc(tr(lang, "chat.model_operator"))}" '
        f'data-model-none="{_esc(tr(lang, "chat.model_none"))}" '
        f'data-settings="{_esc(tr(lang, "chat.settings_link"))}" '
        f'data-copy="{_esc(tr(lang, "chat.copy"))}" '
        f'data-copy-done="{_esc(tr(lang, "chat.copy_done"))}" '
        f'data-provenance="{_esc(tr(lang, "chat.provenance"))}" '
        f'data-sessions="{_esc(tr(lang, "chat.sessions"))}" '
        f'data-new-session="{_esc(tr(lang, "chat.new_session"))}" '
        f'data-delete-hint="{_esc(tr(lang, "chat.delete_hint"))}" '
        f'data-more="{_esc(tr(lang, "chat.more"))}" '
        f'data-pin="{_esc(tr(lang, "chat.pin"))}" '
        f'data-unpin="{_esc(tr(lang, "chat.unpin"))}" '
        f'data-rename="{_esc(tr(lang, "chat.rename"))}" '
        f'data-delete="{_esc(tr(lang, "chat.delete"))}" '
        f'data-delete-confirm="{_esc(tr(lang, "chat.delete_confirm"))}" '
        f'data-cancel="{_esc(tr(lang, "chat.cancel"))}">'
        f'<label class="sr-only" for="chat-input">{_esc(tr(lang, "chat.placeholder"))}</label>'
        f'<textarea id="chat-input" rows="2" maxlength="200" '
        f'placeholder="{_esc(tr(lang, "chat.placeholder"))}"></textarea>'
        f'<button type="submit" id="chat-send">{_esc(tr(lang, "chat.send"))}</button>'
        '</form>'
        '<p class="chat-status" id="chat-status" role="status"></p>'
        '<p class="chat-status" id="model-status"></p>'
        '<div class="slash-menu" id="slash-menu" role="listbox" hidden></div>'
        '</section>'
        f'<aside class="artifact-panel" id="artifact-panel" aria-label="{_esc(tr(lang, "chat.artifacts"))}">'
        f'<h3>{_esc(tr(lang, "chat.artifacts"))}</h3>'
        f'<p class="muted" id="artifact-empty">{_esc(tr(lang, "chat.artifact_empty"))}</p>'
        '<div id="artifact-list"></div></aside>'
        '</div>'
    )
    return page(lang, tr(lang, "chat.title"), body, current="chat",
                next_path=next_path, subtitle=tr(lang, "chat.subtitle"),
                scripts=("/static/app.js",))


def login_page(lang: str | None, *, next_path: str = "/", error: str | None = None,
               static: bool = False) -> str:
    lang = _lang(lang)
    err = f'<p class="form-error" role="alert">{_esc(error)}</p>' if error else ""
    switch = str(lang_switch(lang, current="/login", static=static))
    card_html = (
        f'<div class="login-card"><div class="login-brand">'
        f'<span class="brand-mark" aria-hidden="true">'
        '<svg viewBox="0 0 24 24" width="36" height="36" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round">'
        '<path d="M4 20V9m5 11V4m5 16v-7m5 7V7"/></svg></span>'
        f'<h1>{_esc(tr(lang, "login.title"))}</h1>'
        f'<p>{_esc(tr(lang, "login.subtitle"))}</p></div>'
        f'<form method="post" action="/login" class="login-form">'
        f'<label for="invite">{_esc(tr(lang, "login.invite"))}</label>'
        '<input id="invite" name="invite" type="password" autocomplete="one-time-code" '
        f'required autofocus placeholder="{_esc(tr(lang, "login.invite"))}">'
        f'{err}<button type="submit">{_esc(tr(lang, "login.submit"))}</button>'
        '</form><div class="login-foot">'
        f'{switch}<p>{_esc(tr(lang, "login.hint"))}</p></div></div>')
    return (f'<!doctype html><html lang="{lang_attr(lang)}"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta name="robots" content="noindex">'
            f'<title>{_esc(tr(lang, "login.title"))} · {_esc(tr(lang, "brand"))}</title>'
            '<link rel="stylesheet" href="/static/app.css"></head>'
            f'<body class="login-body"><main class="login-wrap">{card_html}</main>'
            f'<footer class="login-footer">{_esc(tr(lang, "footer.disclaimer"))}</footer>'
            '</body></html>')


def error_page(lang: str | None, *, title: str, message: str,
               home_href: str = "/", static: bool = False) -> str:
    lang = _lang(lang)
    body = (f'<div class="card error-card"><h2>{_esc(title)}</h2>'
            f'<p>{_esc(message)}</p><a class="button" href="{_esc(home_href)}">'
            f'{_esc(tr(lang, "error.home"))}</a></div>')
    return page(lang, tr(lang, "error.title"), body, current="overview",
                static=static, css_href=("style.css" if static else "/static/app.css"))


CSS = """
:root{
  --bg:#F4F7FB;--surface:#FFFFFF;--surface-2:#F8FAFC;--ink:#0F172A;
  --ink-2:#334155;--muted:#64748B;--line:#E2E8F0;--line-strong:#CBD5E1;
  --primary:#1E40AF;--primary-2:#3B82F6;--primary-soft:#DBEAFE;
  --accent:#D97706;--ok:#047857;--ok-bg:#ECFDF5;--warn:#B45309;
  --warn-bg:#FFFBEB;--bad:#B91C1C;--bad-bg:#FEF2F2;--info:#0369A1;
  --info-bg:#F0F9FF;--radius:12px;--radius-sm:8px;
  --shadow:0 1px 2px rgba(15,23,42,.06),0 8px 24px rgba(15,23,42,.04);
  --font-sans:Inter,"Segoe UI","PingFang SC","Microsoft YaHei",system-ui,sans-serif;
  --font-mono:"JetBrains Mono","Cascadia Code",Consolas,monospace;
  color-scheme:light
}
*,*::before,*::after{box-sizing:border-box}
html{background:var(--bg);color:var(--ink);font-family:var(--font-sans);font-size:15px}
body{margin:0;min-height:100vh;line-height:1.5;background:var(--bg)}
a{color:var(--primary);text-decoration:none}
a:hover{text-decoration:underline}
a:focus-visible,button:focus-visible,input:focus-visible,summary:focus-visible{outline:3px solid var(--primary-2);outline-offset:2px}
.skip-link{position:absolute;left:-9999px;top:0;background:var(--surface);padding:.6rem 1rem;z-index:50}
.skip-link:focus{left:1rem;top:1rem}
.app{display:grid;grid-template-columns:248px minmax(0,1fr);min-height:100vh;position:relative}
.app::before{content:"";position:absolute;left:0;top:0;bottom:0;width:248px;background:var(--surface);border-right:1px solid var(--line);pointer-events:none;z-index:0}
.sidebar{background:transparent;border-right:0;padding:16px 14px;display:flex;flex-direction:column;gap:14px;position:sticky;top:0;height:100vh;overflow:hidden;z-index:1}
.brand{display:flex;flex:0 0 auto;gap:10px;align-items:center;padding:0 8px}
.brand-mark{display:grid;place-items:center;width:40px;height:40px;border-radius:11px;background:var(--primary);color:#fff;flex:0 0 auto}
.brand strong{display:block;font-size:15px;letter-spacing:.01em}
.brand small{display:block;color:var(--muted);font-size:12px;margin-top:2px}
.nav{display:flex;flex-direction:column;gap:4px;flex:1;min-height:0;overflow-y:auto;padding-right:2px;scrollbar-width:thin}
.nav a{display:flex;align-items:center;gap:10px;min-height:38px;padding:0 10px;border-radius:var(--radius-sm);color:var(--ink-2);font-weight:500}
.nav a:hover{background:var(--surface-2);text-decoration:none;color:var(--ink)}
.nav a[aria-current="page"]{background:var(--primary-soft);color:var(--primary);font-weight:650}
.nav-icon{flex:0 0 auto;opacity:.85}
.sidebar .nav a,.sidebar .nav-group-label,.session-list{flex:0 0 auto}
.sidebar-foot{margin-top:auto;flex:0 0 auto;display:flex;flex-direction:column;gap:8px;padding:0 8px}
.nav-logout{color:var(--muted);font-size:13px}
.lang-switch{display:inline-flex;align-items:center;gap:6px;font-size:13px;color:var(--muted);flex-wrap:wrap}
.lang-switch a,.lang-current{padding:3px 7px;border-radius:6px}
.lang-current{background:var(--surface-2);color:var(--ink);font-weight:600}
.main-shell{min-width:0;display:flex;flex-direction:column}
.topbar{display:flex;justify-content:space-between;gap:24px;align-items:flex-start;padding:28px 28px 10px;max-width:1440px;width:100%;margin:0 auto}
.page-title{font-size:26px;line-height:1.2;margin:0;letter-spacing:-.02em}
.page-subtitle{color:var(--muted);margin:6px 0 0;max-width:70ch}
.topbar-meta{display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end}
.meta-chip{background:var(--surface);border:1px solid var(--line);border-radius:999px;padding:5px 10px;color:var(--muted);font-size:12px;white-space:nowrap}
.page-body{width:100%;max-width:1440px;margin:0 auto;padding:10px 28px 36px;flex:1}
.footer{max-width:1440px;width:100%;margin:0 auto;padding:18px 28px 28px;color:var(--muted);font-size:12px;display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;border-top:1px solid var(--line)}
.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow);padding:16px;margin:14px 0;min-width:0}
.card-head{display:flex;justify-content:space-between;gap:12px;align-items:baseline;margin-bottom:10px}
.card-title{font-size:15px;margin:0;letter-spacing:-.01em}
.card-sub{color:var(--muted);font-size:12px;margin:0}
.card-body{min-width:0}
.grid-2{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,.85fr);gap:14px;align-items:start}
.grid-3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;align-items:start}
.kpi-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:14px 0}
.kpi{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:14px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:4px;min-width:0}
.kpi-label{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.06em}
.kpi-value{font-family:var(--font-mono);font-size:24px;line-height:1.1;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.kpi-hint{color:var(--muted);font-size:11px}
.kpi-warn .kpi-value{color:var(--warn)}
.kpi-bad .kpi-value{color:var(--bad)}
.metric-grid{display:grid;gap:10px}
.metric-cols-2{grid-template-columns:repeat(2,minmax(0,1fr))}
.metric-cols-3{grid-template-columns:repeat(3,minmax(0,1fr))}
.metric-cols-4{grid-template-columns:repeat(4,minmax(0,1fr))}
.metric{background:var(--surface-2);border:1px solid var(--line);border-radius:var(--radius-sm);padding:10px;min-width:0}
.metric-label{display:block;color:var(--muted);font-size:11px}
.metric-value{display:block;font-family:var(--font-mono);font-size:16px;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.metric-hint{display:block;color:var(--muted);font-size:11px}
.table-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:var(--radius-sm);background:var(--surface);max-width:100%}
table.data{width:100%;border-collapse:collapse}
table.data.data-compact{min-width:0}
table.data.data-wide{min-width:640px}
table.data.data-wide th{font-size:12px}
table.data.data-wide th,table.data.data-wide td{padding:7px 8px}
table.data caption{text-align:left;color:var(--muted);font-size:12px;padding:8px 10px}
table.data th,table.data td{padding:9px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top;font-size:13px}
table.data th{position:sticky;top:0;background:var(--surface-2);color:var(--ink-2);font-weight:650;z-index:1;white-space:normal;line-height:1.3}
table.data tr:last-child td{border-bottom:0}
table.data tbody tr:hover{background:var(--surface-2)}
table.data .num{text-align:right;font-family:inherit;font-variant-numeric:tabular-nums;white-space:nowrap}
table.data td:first-child,table.data th:first-child{padding-left:12px}
.badge{display:inline-flex;align-items:center;gap:5px;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:650;white-space:nowrap;border:1px solid transparent}
.badge code{font-size:10px;font-family:var(--font-mono);font-weight:500;opacity:.75;background:transparent;padding:0}
.badge-dot{width:6px;height:6px;border-radius:50%;background:currentColor;flex:0 0 auto}
.badge-ok{background:var(--ok-bg);color:var(--ok);border-color:#A7F3D0}
.badge-warn{background:var(--warn-bg);color:var(--warn);border-color:#FDE68A}
.badge-bad{background:var(--bad-bg);color:var(--bad);border-color:#FECACA}
.badge-neutral{background:var(--surface-2);color:var(--muted);border-color:var(--line)}
.muted{color:var(--muted)}
.small{font-size:12px}
.empty{color:var(--muted);padding:18px;text-align:center;border:1px dashed var(--line-strong);border-radius:var(--radius-sm);margin:0}
.callout{border:1px solid var(--line);border-left:4px solid var(--info);background:var(--info-bg);border-radius:var(--radius-sm);padding:11px 13px;margin:12px 0}
.callout strong{display:block;font-size:13px;margin-bottom:2px}
.callout p{margin:0;color:var(--ink-2);font-size:13px}
.callout-warn{border-left-color:var(--warn);background:var(--warn-bg)}
.callout-bad{border-left-color:var(--bad);background:var(--bad-bg)}
.callout-ok{border-left-color:var(--ok);background:var(--ok-bg)}
.fold{border:1px solid var(--line);border-radius:var(--radius-sm);background:var(--surface);margin:12px 0}
.fold summary{cursor:pointer;padding:10px 12px;font-weight:650;color:var(--ink-2)}
.fold-body{padding:0 12px 12px}
.code-block{background:#0F172A;color:#E2E8F0;border-radius:var(--radius-sm);padding:12px;overflow-x:auto;font-family:var(--font-mono);font-size:12px;line-height:1.55}
.filters{display:flex;gap:10px;flex-wrap:wrap;align-items:end;margin:12px 0}
.filters label{display:flex;flex-direction:column;gap:4px;color:var(--muted);font-size:12px}
.filters input,.filters select,.filters button{font:inherit;border:1px solid var(--line-strong);border-radius:var(--radius-sm);padding:8px 10px;background:var(--surface);color:var(--ink);min-height:40px}
.filters input{min-width:220px}
.filters button{background:var(--primary);border-color:var(--primary);color:#fff;cursor:pointer;font-weight:650}
.filters button:hover{filter:brightness(1.08)}
.button{display:inline-block;background:var(--primary);color:#fff;border-radius:var(--radius-sm);padding:8px 12px;font-weight:650}
.button:hover{text-decoration:none;filter:brightness(1.08)}
.chip-row{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}
.chip{background:var(--surface);border:1px solid var(--line);border-radius:999px;padding:4px 9px;font-size:12px;color:var(--muted)}
.tabs{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 14px}
.tabs a{border:1px solid var(--line);border-radius:999px;padding:7px 14px;background:var(--surface);font-size:13px}
.tabs a[aria-current="page"]{background:var(--primary);border-color:var(--primary);color:#fff}
.workflow-steps{display:flex;gap:8px;list-style:none;padding:0;margin:0;flex-wrap:wrap}
.workflow-steps li{position:relative;flex:1 1 120px;padding:10px 12px;border:1px solid var(--line);border-radius:8px;background:var(--surface-2);font-size:12px;text-align:center}
.workflow-steps li:not(:last-child)::after{content:"→";position:absolute;right:-12px;top:50%;transform:translateY(-50%);color:var(--muted)}
@media (max-width:640px){.workflow-steps li::after{display:none}}
.builder{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px;align-items:start}
.factor-pick{max-height:420px;overflow:auto;border:1px solid var(--line);border-radius:var(--radius-sm);background:var(--surface-2)}
.factor-pick label{display:flex;gap:8px;align-items:center;padding:6px 10px;border-bottom:1px solid var(--line);font-size:13px}
.factor-pick input[type=number]{width:64px}
.factor-pick .muted{margin-left:auto;font-size:11px;color:var(--muted)}
.builder-params{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:10px}
.builder-params label{display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--muted)}
.builder-params input,.builder-params select{font:inherit;padding:7px 9px;border:1px solid var(--line-strong);border-radius:8px;background:var(--surface);color:var(--ink)}
.builder-actions{display:flex;gap:8px;margin-top:12px;flex-wrap:wrap}
.builder textarea{width:100%;font:inherit;border:1px solid var(--line-strong);border-radius:10px;padding:10px 12px;min-height:64px;resize:vertical;background:var(--surface);color:var(--ink)}
#draft-json{max-height:420px;overflow:auto;background:var(--surface-2);border:1px solid var(--line);border-radius:10px;padding:12px;font-size:12px}
@media (max-width:1100px){.builder{grid-template-columns:1fr}}
.chip strong{color:var(--ink);font-family:var(--font-mono)}
.back-link{display:inline-block;margin:2px 0 8px;color:var(--muted);font-size:13px}
.source-note{color:var(--muted);font-size:11px;margin:6px 0 0}
.error-card{max-width:620px;margin:40px auto}
.login-body{display:flex;flex-direction:column;min-height:100vh;background:linear-gradient(180deg,#EEF4FF 0%,var(--bg) 55%)}
.login-wrap{flex:1;display:grid;place-items:center;padding:32px 16px}
.login-card{background:var(--surface);border:1px solid var(--line);border-radius:16px;box-shadow:var(--shadow);padding:28px;width:min(440px,100%)}
.login-brand{text-align:center;margin-bottom:20px}
.login-brand .brand-mark{margin:0 auto 12px}
.login-brand h1{font-size:22px;margin:0}
.login-brand p{color:var(--muted);margin:6px 0 0;font-size:13px}
.login-form{display:flex;flex-direction:column;gap:8px}
.login-form label{font-size:12px;color:var(--muted)}
.login-form input{font:inherit;border:1px solid var(--line-strong);border-radius:var(--radius-sm);padding:10px 12px;min-height:44px}
.login-form button{font:inherit;background:var(--primary);color:#fff;border:0;border-radius:var(--radius-sm);padding:10px 12px;min-height:44px;font-weight:650;cursor:pointer}
.form-error{color:var(--bad);background:var(--bad-bg);border:1px solid #FECACA;border-radius:var(--radius-sm);padding:8px 10px;font-size:13px;margin:2px 0}
.login-foot{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:18px;color:var(--muted);font-size:11px;flex-wrap:wrap}
.login-footer{padding:16px;text-align:center;color:var(--muted);font-size:11px}
@media (max-width:1100px){.kpi-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.grid-2{grid-template-columns:1fr}.metric-cols-4{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:960px){
  .app{display:block}.app::before{display:none}
  .sidebar{position:static;height:auto;overflow:visible;background:var(--surface);border-right:0;border-bottom:1px solid var(--line);padding:12px 14px;gap:12px}
  .sidebar .nav{flex:none;min-height:auto;overflow-x:auto;overflow-y:visible;padding-right:0}
  .brand{padding:0}.nav{flex-direction:row;overflow-x:auto;gap:2px;padding-bottom:2px}.nav a{min-height:40px;white-space:nowrap;padding:0 9px}
  .sidebar-foot{margin-top:0;flex-direction:row;align-items:center;justify-content:space-between;padding:4px 0 0}
  .sidebar .session-list,.sidebar .nav-group-label{display:none}
  .topbar{padding:18px 16px 8px;flex-direction:column;gap:8px}.page-body{padding:8px 16px 24px}.footer{padding:14px 16px 20px}
  .page-title{font-size:22px}
}
@media (max-width:640px){
  .kpi-grid{grid-template-columns:1fr 1fr;gap:8px}.kpi{padding:10px}.kpi-value{font-size:19px}
  .metric-cols-2,.metric-cols-3,.metric-cols-4{grid-template-columns:1fr 1fr}
  .filters input{min-width:0;width:100%}.filters label{flex:1 1 100%}
  table.data.data-wide{min-width:560px}.card{padding:12px}.card-head{flex-direction:column;gap:2px}
  .login-card{padding:20px}
}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;transition:none!important;animation:none!important}}
@media print{.sidebar,.lang-switch,.filters,.footer{display:none}.app{display:block}.card{box-shadow:none;break-inside:avoid}table.data{min-width:0}}
"""

CSS += """
.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
.chat-shell{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:18px;align-items:start}
.chat-main{position:relative;background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:16px;min-height:calc(100vh - 230px);display:flex;flex-direction:column;box-shadow:var(--shadow)}
.chat-empty{margin:auto;text-align:center;max-width:640px;padding:30px 10px}
.chat-empty h2{font-size:20px;margin:0 0 4px}
.suggestion-row{display:flex;flex-wrap:wrap;gap:8px;justify-content:center;margin-top:14px}
.suggestion{font:inherit;border:1px solid var(--line);background:var(--surface-2);color:var(--ink-2);border-radius:999px;padding:8px 11px;cursor:pointer;font-size:12px}
.suggestion:hover{border-color:var(--primary-2);color:var(--primary)}
.chat-toolbar{display:flex;justify-content:flex-end;padding:0 0 4px}
.ghost-button{font:inherit;border:1px solid var(--line);background:var(--surface);color:var(--muted);border-radius:8px;padding:5px 9px;font-size:12px;cursor:pointer}
.ghost-button:hover{color:var(--primary);border-color:var(--primary-2)}
.chat-thread{display:flex;flex-direction:column;gap:14px;flex:1;overflow-y:auto;padding:10px 2px;min-height:180px}
.message{display:flex;max-width:88%;gap:8px;align-items:flex-end}
.message.user{align-self:flex-end;flex-direction:row-reverse}
.message.assistant{align-self:flex-start}
.bubble{border:1px solid var(--line);background:var(--surface-2);border-radius:14px;padding:10px 13px;white-space:pre-wrap;overflow-wrap:anywhere;font-size:14px}
.message.user .bubble{background:var(--primary);border-color:var(--primary);color:#fff}
.message.assistant .bubble{background:var(--surface)}
.chart{width:100%;height:auto;display:block}
.slash-menu{position:absolute;left:16px;right:16px;bottom:96px;z-index:50;background:var(--surface);border:1px solid var(--line);border-radius:12px;box-shadow:0 12px 30px rgba(15,23,42,.16);padding:6px;max-height:260px;overflow:auto}
.slash-menu button{display:flex;width:100%;justify-content:space-between;gap:12px;border:0;background:transparent;text-align:left;font:inherit;font-size:13px;padding:8px 10px;border-radius:8px;cursor:pointer;color:var(--ink)}
.slash-menu button:hover,.slash-menu button[aria-selected="true"]{background:var(--surface-2)}
.slash-menu small{color:var(--muted);font-size:11px}
.chat-status{color:var(--muted);font-size:12px;min-height:18px;margin:6px 0 0}
.chat-shell[data-artifact="closed"]{grid-template-columns:minmax(0,1fr)}
.chat-shell[data-artifact="closed"] .artifact-panel{display:none}
.chat-toolbar{justify-content:space-between}
.nav-group-label{display:block;font-size:10px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);padding:8px 10px 2px}
.session-list{border-top:1px solid var(--line);margin:4px 8px 10px;padding-top:8px;max-height:180px;overflow:auto}
.session-list h3{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin:0 4px 6px}
.session-row{display:flex;align-items:center;gap:2px;position:relative;min-height:28px}
.session-title{flex:1;display:block;padding:6px 8px;border-radius:8px;font-size:12px;color:var(--ink-2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.session-title:hover{background:var(--surface-2)}
.session-title[aria-current="page"]{background:var(--primary-soft);color:var(--primary);font-weight:650}
.session-more{border:0;background:transparent;color:var(--muted);font-size:14px;line-height:1;width:22px;height:22px;padding:0;border-radius:6px;cursor:pointer;opacity:0;flex:0 0 22px;margin-left:auto;position:relative;z-index:2}
.session-row:hover .session-more,.session-more:focus-visible{opacity:1}
.session-more:hover{background:var(--surface-2);color:var(--ink)}
.session-pin{font-size:9px;color:var(--primary);margin-right:2px;flex:0 0 auto}
.session-menu{position:fixed;z-index:80;min-width:132px;background:var(--surface);border:1px solid var(--line);border-radius:8px;box-shadow:0 10px 24px rgba(15,23,42,.14);padding:4px;display:flex;flex-direction:column}
.session-menu button{border:0;background:transparent;text-align:left;font:inherit;font-size:12px;padding:7px 10px;border-radius:6px;cursor:pointer;color:var(--ink)}
.session-menu button:hover{background:var(--surface-2)}
.session-menu button.danger{color:var(--bad)}
.session-rename{flex:1;min-width:0;font:inherit;font-size:12px;padding:4px 6px;border:1px solid var(--line-strong);border-radius:6px;background:var(--surface);color:var(--ink)}
.modal-backdrop{position:fixed;inset:0;z-index:90;background:rgba(15,23,42,.38);display:flex;align-items:center;justify-content:center}
.modal{background:var(--surface);border-radius:12px;padding:18px;width:min(280px,calc(100vw - 32px));box-shadow:0 20px 40px rgba(0,0,0,.18)}
.modal p{margin:0 0 14px;font-size:14px;color:var(--ink)}
.modal-actions{display:flex;gap:8px;justify-content:flex-end}
.session-list a:hover{background:var(--surface-2)}
.session-list a[aria-current="page"]{background:var(--primary-soft);color:var(--primary);font-weight:650}
.session-new{font:inherit;font-size:12px;border:1px dashed var(--line-strong);background:transparent;color:var(--muted);border-radius:8px;padding:5px 8px;width:100%;margin-bottom:6px;cursor:pointer}
.copy-button{font:inherit;font-size:11px;border:1px solid var(--line);background:var(--surface);color:var(--muted);border-radius:6px;padding:2px 6px;margin-left:8px;cursor:pointer;opacity:0}
.message:hover .copy-button,.message:focus-within .copy-button{opacity:1}
.provenance{display:block;font-size:11px;color:var(--muted);margin-top:6px;line-height:1.4}
.artifact-card button{margin-right:6px}
.artifact-card a{display:inline-block;margin-top:4px}
@media (max-width:640px){.copy-button{opacity:1}}
.composer{display:flex;gap:8px;align-items:flex-end;border-top:1px solid var(--line);padding-top:12px}
.composer textarea{flex:1;font:inherit;border:1px solid var(--line-strong);border-radius:12px;padding:10px 12px;min-height:48px;max-height:140px;resize:vertical;background:var(--surface);color:var(--ink)}
.composer button{font:inherit;background:var(--primary);color:#fff;border:0;border-radius:10px;padding:0 18px;min-height:48px;font-weight:650;cursor:pointer}
.composer button:disabled{opacity:.55;cursor:wait}
.artifact-panel{background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:16px;box-shadow:var(--shadow);position:sticky;top:16px}
.artifact-panel h3{font-size:14px;margin:0 0 10px}
.artifact-card{border:1px solid var(--line);border-radius:10px;padding:10px;margin:8px 0;background:var(--surface-2)}
.artifact-card a{font-weight:650;display:block}
.artifact-card small{color:var(--muted)}
@media (max-width:1100px){.chat-shell{grid-template-columns:1fr}.artifact-panel{position:static}}
@media (max-width:640px){.chat-main{min-height:calc(100vh - 260px);padding:12px}.message{max-width:95%}.composer button{padding:0 12px}}
"""

APP_JS = r"""
(function () {
  "use strict";
  var form = document.getElementById("chat-form");
  var input = document.getElementById("chat-input");
  var thread = document.getElementById("chat-thread");
  var status = document.getElementById("chat-status");
  var empty = document.getElementById("chat-empty");
  var artifacts = document.getElementById("artifact-list");
  var artifactEmpty = document.getElementById("artifact-empty");
  var shell = document.querySelector(".chat-shell");
  var send = document.getElementById("chat-send");
  var sessionBox = document.getElementById("chat-sessions");
  if (!form || !input || !thread) return;
  var lang = (document.documentElement.lang || "zh").toLowerCase().indexOf("en") === 0 ? "en" : "zh";
  var store = form.getAttribute("data-store") || "finagent_byok_v1";
  var SESS = "finagent_sessions_v1";
  var OLD = "finagent_chat_v1";
  var sessions = [];
  var activeId = null;
  function text(name, fallback) {
    return form.getAttribute("data-" + name) || fallback;
  }
  function uid() {
    return "s" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  }
  function sessionById(id) {
    for (var i = 0; i < sessions.length; i += 1) {
      if (sessions[i].id === id) return sessions[i];
    }
    return null;
  }
  function current() { return sessionById(activeId); }
  function isEmpty(item) { return !item || !item.messages.length; }
  function titleFrom(items) {
    for (var i = 0; i < items.length; i += 1) {
      if (items[i].role === "user" && items[i].text) {
        return String(items[i].text).slice(0, 24);
      }
    }
    return text("new-session", "New chat");
  }
  function newSession() {
    return {id: uid(), title: text("new-session", "New chat"),
            updated: Date.now(), messages: [], titleAuto: true,
            autoTitle: "", pinned: false};
  }
  function byok() {
    try {
      var saved = JSON.parse(sessionStorage.getItem(store) || "null");
      return saved && saved.key ? saved : null;
    } catch (e) { return null; }
  }
  function openArtifacts() {
    if (shell) shell.setAttribute("data-artifact", "open");
    var toggle = document.getElementById("chat-artifacts-toggle");
    if (toggle) toggle.setAttribute("aria-expanded", "true");
  }
  function closeArtifacts() {
    if (shell) shell.setAttribute("data-artifact", "closed");
    var toggle = document.getElementById("chat-artifacts-toggle");
    if (toggle) toggle.setAttribute("aria-expanded", "false");
  }
  function sortSessions() {
    sessions.sort(function (a, b) {
      var pa = a.pinned ? 1 : 0, pb = b.pinned ? 1 : 0;
      if (pa !== pb) return pb - pa;
      return b.updated - a.updated;
    });
  }
  function persist() {
    var s = current();
    if (s) {
      s.messages = s.messages.slice(-20);
      if (s.titleAuto) {
        s.title = String(s.autoTitle || titleFrom(s.messages)).slice(0, 24);
      }
      s.updated = Date.now();
    }
    sortSessions();
    while (sessions.length > 12) {
      var idx = -1;
      for (var i = sessions.length - 1; i >= 0; i -= 1) {
        if (sessions[i].id !== activeId && !sessions[i].pinned) {
          idx = i; break;
        }
      }
      if (idx < 0) {
        for (var j = sessions.length - 1; j >= 0; j -= 1) {
          if (sessions[j].id !== activeId) { idx = j; break; }
        }
      }
      if (idx < 0) break;
      sessions.splice(idx, 1);
    }
    try { localStorage.setItem(SESS, JSON.stringify(sessions)); } catch (e) {}
    renderSessions();
  }
  var openMenuEl = null;
  var openMenuAnchor = null;
  var openModalEl = null;
  function closeMenu() {
    if (openMenuEl) { openMenuEl.remove(); openMenuEl = null; }
    document.removeEventListener("click", onDocClick);
    window.removeEventListener("resize", closeMenu);
    window.removeEventListener("scroll", closeMenu, true);
    if (openMenuAnchor && openMenuAnchor.focus) openMenuAnchor.focus();
    openMenuAnchor = null;
  }
  function onDocClick(e) {
    if (openMenuEl && !openMenuEl.contains(e.target)) closeMenu();
  }
  function closeModal() {
    if (openModalEl) { openModalEl.remove(); openModalEl = null; }
  }
  function menuEntry(menu, label, fn, danger) {
    var b = document.createElement("button");
    b.type = "button";
    b.setAttribute("role", "menuitem");
    b.textContent = label;
    if (danger) b.className = "danger";
    b.addEventListener("click", function (e) {
      e.preventDefault();
      e.stopPropagation();
      closeMenu();
      fn();
    });
    menu.appendChild(b);
  }
  function toggleMenu(item, row, anchor) {
    if (openMenuEl) { closeMenu(); return; }
    var menu = document.createElement("div");
    menu.className = "session-menu";
    menu.setAttribute("role", "menu");
    menuEntry(menu, item.pinned ? text("unpin", "Unpin")
      : text("pin", "Pin"), function () {
      item.pinned = !item.pinned;
      item.updated = Date.now();
      sortSessions();
      renderSessions();
      persist();
    });
    menuEntry(menu, text("rename", "Rename"), function () {
      startRename(item, row);
    });
    menuEntry(menu, text("delete", "Delete"), function () {
      confirmDelete(item);
    }, true);
    document.body.appendChild(menu);
    var rect = anchor.getBoundingClientRect();
    var menuHeight = 3 * 30 + 8;
    var left = Math.max(8, Math.min(rect.left, window.innerWidth - 148));
    var top = rect.bottom + 4;
    if (top + menuHeight > window.innerHeight - 8) {
      top = Math.max(8, rect.top - menuHeight - 4);
    }
    menu.style.position = "fixed";
    menu.style.left = left + "px";
    menu.style.top = top + "px";
    menu.style.width = "132px";
    openMenuEl = menu;
    openMenuAnchor = anchor;
    setTimeout(function () {
      document.addEventListener("click", onDocClick);
      window.addEventListener("resize", closeMenu);
      window.addEventListener("scroll", closeMenu, true);
    }, 0);
  }
  function startRename(item, row) {
    var link = row.querySelector("a.session-title");
    if (!link) return;
    var input = document.createElement("input");
    input.className = "session-rename";
    input.maxLength = 40;
    input.value = item.title || "";
    link.replaceWith(input);
    input.focus();
    input.select();
    var done = false;
    function finish(save) {
      if (done) return;
      done = true;
      var value = input.value.trim();
      if (save && value) {
        item.title = value.slice(0, 40);
        item.titleAuto = false;
      }
      renderSessions();
      persist();
    }
    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { e.preventDefault(); finish(true); }
      else if (e.key === "Escape") { e.preventDefault(); finish(false); }
    });
    input.addEventListener("blur", function () { finish(true); });
  }
  function confirmDelete(item) {
    closeMenu();
    var back = document.createElement("div");
    back.className = "modal-backdrop";
    var box = document.createElement("div");
    box.className = "modal";
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    var message = document.createElement("p");
    message.textContent = text("delete-confirm", "Delete this chat?");
    var actions = document.createElement("div");
    actions.className = "modal-actions";
    var cancel = document.createElement("button");
    cancel.type = "button";
    cancel.className = "ghost-button";
    cancel.textContent = text("cancel", "Cancel");
    var remove = document.createElement("button");
    remove.type = "button";
    remove.className = "button";
    remove.textContent = text("delete", "Delete");
    actions.appendChild(cancel);
    actions.appendChild(remove);
    box.appendChild(message);
    box.appendChild(actions);
    back.appendChild(box);
    document.body.appendChild(back);
    openModalEl = back;
    cancel.focus();
    function close() { closeModal(); }
    cancel.addEventListener("click", close);
    remove.addEventListener("click", function () {
      close();
      removeSession(item.id);
    });
    back.addEventListener("click", function (e) {
      if (e.target === back) close();
    });
  }
  function removeSession(id) {
    sessions = sessions.filter(function (s) { return s.id !== id; });
    if (!sessions.length) {
      var created = newSession();
      sessions.push(created);
      activeId = created.id;
    } else if (activeId === id) {
      activeId = sessions[0].id;
    }
    renderThread();
    persist();
    input.focus();
  }
  function renderSessions() {
    if (!sessionBox) return;
    sessionBox.hidden = false;
    sessionBox.textContent = "";
    var title = document.createElement("h3");
    title.textContent = text("sessions", "Sessions");
    sessionBox.appendChild(title);
    var create = document.createElement("button");
    create.type = "button";
    create.className = "session-new";
    create.textContent = text("new-session", "New chat");
    create.addEventListener("click", startNew);
    sessionBox.appendChild(create);
    sessions.slice(0, 8).forEach(function (item) {
      var row = document.createElement("div");
      row.className = "session-row";
      if (item.pinned) {
        var pin = document.createElement("span");
        pin.className = "session-pin";
        pin.textContent = "◆";
        pin.setAttribute("aria-hidden", "true");
        row.appendChild(pin);
      }
      var link = document.createElement("a");
      link.className = "session-title";
      link.href = "#";
      link.textContent = item.title || text("new-session", "New chat");
      if (item.id === activeId) link.setAttribute("aria-current", "page");
      link.addEventListener("click", function (e) {
        e.preventDefault();
        activeId = item.id;
        item.updated = Date.now();
        renderThread();
        persist();
      });
      var more = document.createElement("button");
      more.type = "button";
      more.className = "session-more";
      more.textContent = "⋯";
      more.setAttribute("aria-label", text("more", "More"));
      more.setAttribute("aria-haspopup", "menu");
      more.addEventListener("click", function (e) {
        e.preventDefault();
        e.stopPropagation();
        toggleMenu(item, row, more);
      });
      row.appendChild(link);
      row.appendChild(more);
      sessionBox.appendChild(row);
    });
  }
  function loadSessions() {
    try {
      var raw = JSON.parse(localStorage.getItem(SESS) || "[]");
      if (Array.isArray(raw)) {
        sessions = raw.filter(function (s) {
          return s && s.id && Array.isArray(s.messages);
        });
      }
    } catch (e) { sessions = []; }
    if (!sessions.length) {
      var old = [];
      try { old = JSON.parse(localStorage.getItem(OLD) || "[]") || []; }
      catch (e) { old = []; }
      if (Array.isArray(old) && old.length) {
        sessions = [{id: uid(), title: titleFrom(old), updated: Date.now(),
                     messages: old.slice(-20)}];
        try { localStorage.removeItem(OLD); } catch (e) {}
      }
    }
    if (!sessions.length) sessions = [newSession()];
    sessions = sessions.map(function (s) {
      if (s.titleAuto === undefined) s.titleAuto = true;
      if (s.pinned === undefined) s.pinned = false;
      if (s.autoTitle === undefined) s.autoTitle = "";
      return s;
    });
    sortSessions();
    activeId = sessions[0].id;
  }
  function addBubble(role, value) {
    var row = document.createElement("div");
    row.className = "message " + role;
    var bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = value;
    if (role === "assistant") {
      var copy = document.createElement("button");
      copy.type = "button";
      copy.className = "copy-button";
      copy.textContent = text("copy", "Copy");
      copy.addEventListener("click", function () {
        if (navigator.clipboard) navigator.clipboard.writeText(value);
        copy.textContent = text("copy-done", "Copied");
      });
      bubble.appendChild(copy);
    }
    row.appendChild(bubble);
    thread.appendChild(row);
    thread.scrollTop = thread.scrollHeight;
    return row;
  }
  function addCitations(items) {
    if (!artifacts) return;
    items = items || [];
    if (!items.length) return;
    items.forEach(function (c) {
      var card = document.createElement("div");
      card.className = "artifact-card";
      var a = document.createElement("a");
      var href = String(c.href || "/");
      if (href.charAt(0) !== "/") href = "/";
      a.href = href;
      a.textContent = String(c.label || c.type || "artifact");
      var small = document.createElement("small");
      var citeZh = {builder: "策略草稿", backtest: "回测",
        method: "计算口径", agents: "智能体", factor: "因子",
        strategy: "策略", paper: "纸面", forecast: "预测",
        selection: "选股", terms: "策略草稿"};
      var citeEn = {builder: "draft", backtest: "backtest",
        method: "method", agents: "agents", factor: "factor",
        strategy: "strategy", paper: "paper", forecast: "forecast",
        selection: "selection", terms: "draft"};
      small.textContent = String((lang === "en" ? citeEn : citeZh)[c.type]
        || c.type || "");
      card.appendChild(a);
      card.appendChild(small);
      artifacts.appendChild(card);
    });
    openArtifacts();
  }
  function addArtifact(artifact) {
    if (!artifacts || !artifact) return;
    var card = document.createElement("div");
    card.className = "artifact-card";
    var title = document.createElement("strong");
    title.textContent = String(artifact.label || artifact.type || "draft");
    var kind = document.createElement("small");
    kind.textContent = String(artifact.type || "");
    card.appendChild(title);
    card.appendChild(kind);
    if (artifact.meta) {
      var meta = document.createElement("span");
      meta.className = "provenance";
      meta.textContent = String(artifact.meta);
      card.appendChild(meta);
    }
    var value = artifact.value;
    if (value) {
      var download = document.createElement("button");
      download.type = "button";
      download.className = "ghost-button";
      download.textContent = text("download", "Download JSON");
      download.addEventListener("click", function () {
        var blob = new Blob([JSON.stringify(value, null, 2)],
                            {type: "application/json"});
        var a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = "finagent_draft.json";
        a.click();
        URL.revokeObjectURL(a.href);
      });
      card.appendChild(download);
    }
    if (artifact.type === "terms") {
      var link = document.createElement("a");
      link.href = "/builder";
      link.textContent = text("manual", "Open in manual builder");
      card.appendChild(link);
      var cmd = document.createElement("pre");
      cmd.className = "provenance";
      cmd.textContent = "py -3.11 -m scripts.adopt_draft --spec draft.json "
        + "--name my_strategy --hypothesis \"<why>\" --confirm";
      card.appendChild(cmd);
    }
    artifacts.appendChild(card);
    openArtifacts();
  }
  function renderThread() {
    thread.textContent = "";
    if (artifacts) artifacts.textContent = "";
    var s = current();
    var items = s ? s.messages : [];
    if (empty) empty.hidden = items.length > 0;
    var hasArtifact = false;
    items.forEach(function (m) {
      addBubble(m.role, m.text);
      if (m.citations && m.citations.length) addCitations(m.citations);
      if (m.artifact) { addArtifact(m.artifact); hasArtifact = true; }
    });
    if (artifactEmpty) artifactEmpty.hidden = hasArtifact;
    if (hasArtifact) openArtifacts(); else closeArtifacts();
  }
  function routeNote(q, route, sid) {
    if (sid && sid !== activeId) return;
    var label = route === "terms" ? text("route-terms", "strategy draft")
      : route === "factor" ? text("route-factor", "new factor")
      : text("route-strategy", "new strategy");
    var row = document.createElement("div");
    row.className = "message assistant";
    var bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = label + " · ";
    var retry = document.createElement("button");
    retry.type = "button";
    retry.className = "ghost-button";
    retry.textContent = text("ask-again", "Answer as Q&A");
    retry.addEventListener("click", function () {
      row.remove();
      askCatalog(q, true, sid);
    });
    bubble.appendChild(retry);
    row.appendChild(bubble);
    thread.appendChild(row);
  }
  function remember(entry, sid) {
    var s = sessionById(sid || activeId);
    if (!s) return null;
    s.messages.push(entry);
    s.updated = Date.now();
    persist();
    return s;
  }
  function addAssistant(value, extra, sid) {
    var entry = {role: "assistant", text: value};
    if (extra && extra.citations) entry.citations = extra.citations;
    if (extra && extra.artifact) entry.artifact = extra.artifact;
    if (!remember(entry, sid)) return;
    if (sid && sid !== activeId) return;
    addBubble("assistant", value);
    if (entry.citations) addCitations(entry.citations);
    if (entry.artifact) addArtifact(entry.artifact);
  }
  function extractJson(raw) {
    var t = String(raw || "").replace(/^```(?:json)?/m, "").replace(/```$/m, "").trim();
    var start = t.indexOf("{"), end = t.lastIndexOf("}");
    if (start < 0 || end <= start) throw new Error("no_json");
    return JSON.parse(t.slice(start, end + 1));
  }
  function askCatalog(q, quiet, sid) {
    sid = sid || activeId;
    if (!quiet) {
      remember({role: "user", text: q}, sid);
      if (sid === activeId) addBubble("user", q);
    }
    if (sid === activeId) status.textContent = form.getAttribute("data-thinking") || "…";
    fetch("/api/v1/ask", {
      method: "POST",
      credentials: "same-origin",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({q: q, lang: lang})
    }).then(function (r) {
      return r.json().then(function (j) { return {ok: r.ok, j: j}; });
    }).then(function (res) {
      if (!res.ok || !res.j || !res.j.ok) {
        throw new Error((res.j && res.j.error) || "ask_failed");
      }
      addAssistant(String(res.j.answer || ""), {
        citations: Array.isArray(res.j.citations) ? res.j.citations : []}, sid);
      if (sid === activeId) status.textContent = "";
    }).catch(function () {
      var message = form.getAttribute("data-error") || "Request failed.";
      if (sid === activeId) status.textContent = message;
      addAssistant(message, {}, sid);
    }).finally(function () {
      send.disabled = false;
      if (sid === activeId) input.focus();
    });
  }
  function renderGeneration(res, route, model, sid) {
    var value = res.spec || res.hypothesis;
    var label = route === "terms"
      ? text("artifact-spec", "Strategy draft")
      : text("artifact-hyp", "Hypothesis draft");
    var note = res.note ? " · " + res.note : "";
    var summary = (res.caveat || "") + note;
    var d = new Date();
    function pad(n) { return (n < 10 ? "0" : "") + n; }
    var stamp = d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" +
      pad(d.getDate()) + " " + pad(d.getHours()) + ":" + pad(d.getMinutes());
    var meta = (model || (res.model || "model")) + " · " + route + " · "
      + text("provenance", "range-checked · not backtested") + " · " + stamp;
    addAssistant(summary, {
      artifact: {type: route, label: label, value: value, meta: meta}}, sid);
    var owner = sessionById(sid || activeId);
    if (owner && owner.titleAuto) {
      var auto = "";
      if (route === "factor" || route === "strategy") {
        auto = String(value.title || value.name || "");
      } else if (route === "terms") {
        var terms = ((value.score || {}).terms) || [];
        var names = terms.map(function (t) { return t.factor; });
        if (names.length) {
          var rest = terms.length - 1;
          auto = "策略：" + names[0] + (rest > 0 ? " +" + rest : "");
          if (auto.length > 24) auto = auto.slice(0, 23) + "…";
        }
      }
      if (auto) { owner.autoTitle = auto.slice(0, 24); persist(); }
    }
    if (!sid || sid === activeId) status.textContent = "";
  }
  function generateServer(q, route, sid) {
    var url = route === "terms" ? "/api/v1/builder/llm"
      : "/api/v1/builder/hypothesis";
    var body = {text: q, lang: lang};
    if (route !== "terms") body.kind = route;
    return fetch(url, {
      method: "POST", credentials: "same-origin",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(body)
    }).then(function (r) {
      return r.json().then(function (j) { return {ok: r.ok, j: j}; });
    }).then(function (res) {
      if (!res.ok || !res.j || !res.j.ok) {
        var error = (res.j && res.j.error) || "generation_failed";
        if (error === "llm_not_configured") {
          throw new Error(text("model-missing", error));
        }
        throw new Error(error);
      }
      renderGeneration(res.j, route, res.j.model, sid);
    });
  }
  function generateByok(q, route, cfg, sid) {
    return fetch("/api/v1/builder/prompt?kind=" + encodeURIComponent(route) +
                 "&lang=" + encodeURIComponent(lang),
                 {credentials: "same-origin"})
      .then(function (r) { return r.json(); })
      .then(function (prompt) {
        if (!prompt.ok) throw new Error(prompt.error || "prompt");
        return fetch(cfg.base.replace(/\/+$/, "") + "/chat/completions", {
          method: "POST",
          headers: {"Content-Type": "application/json",
                    "Authorization": "Bearer " + cfg.key},
          body: JSON.stringify({
            model: cfg.model, messages: [
              {role: "system", content: prompt.system},
              {role: "user", content: q}],
            temperature: 0.2, max_tokens: 600,
            response_format: {type: "json_object"}})
        });
      })
      .then(function (r) {
        if (!r.ok) throw new Error("provider_status:" + r.status);
        return r.json();
      })
      .then(function (data) {
        var payload = extractJson(data.choices[0].message.content);
        return fetch("/api/v1/builder/validate", {
          method: "POST", credentials: "same-origin",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({kind: route, payload: payload, lang: lang})
        });
      })
      .then(function (r) {
        return r.json().then(function (j) { return {ok: r.ok, j: j}; });
      })
      .then(function (res) {
        if (!res.ok || !res.j || !res.j.ok) {
          var errors = (res.j && res.j.errors) || [];
          throw new Error(errors.length ? errors.join(", ")
            : ((res.j && res.j.error) || "invalid_draft"));
        }
        renderGeneration(res.j, route, cfg.model, sid);
      });
  }
  function ask(q) {
    if (!q) return;
    var sid = activeId;
    if (empty) empty.hidden = true;
    remember({role: "user", text: q}, sid);
    addBubble("user", q);
    input.value = "";
    send.disabled = true;
    status.textContent = form.getAttribute("data-thinking") || "…";
    fetch("/api/v1/route?q=" + encodeURIComponent(q),
          {credentials: "same-origin"})
      .then(function (r) { return r.json(); })
      .then(function (routed) {
        var route = (routed && routed.ok && routed.route) || "qa";
        if (route === "qa") {
          askCatalog(q, true, sid);
          return;
        }
        routeNote(q, route, sid);
        var cfg = byok();
        var task = cfg ? generateByok(q, route, cfg, sid)
          : generateServer(q, route, sid);
        task.catch(function (err) {
          var message = String((err && err.message) || "error");
          if (sid === activeId) status.textContent = message;
          addAssistant(message, {}, sid);
        }).finally(function () {
          send.disabled = false;
          if (sid === activeId) input.focus();
        });
      })
      .catch(function () {
        askCatalog(q, true, sid);
      });
  }
  var slashMenu = document.getElementById("slash-menu");
  var slashIndex = -1;
  function slashCommands() {
    var zh = lang !== "en";
    return [
      {label: zh ? "因子状态" : "Factor status", hint: "/因子",
       insert: "size 因子状态"},
      {label: zh ? "策略指标" : "Strategy metrics", hint: "/策略",
       insert: "观察2 的 DSR/PBO"},
      {label: zh ? "回测" : "Backtest", hint: "/回测",
       insert: "回测 observing2"},
      {label: zh ? "今日选股" : "Selection", hint: "/选股",
       insert: "今日选股 top10"},
      {label: zh ? "预测技能" : "Forecast skill", hint: "/预测",
       insert: "5 日预测 BSS"},
      {label: zh ? "新因子假设" : "New factor idea", hint: "/新因子",
       insert: "设计一个新因子：60日收益波动取负"},
      {label: zh ? "新策略假设" : "New strategy idea", hint: "/新策略",
       insert: "给我一个规则策略：20日突破买入，跌破10日卖出"},
      {label: zh ? "设置" : "Settings", hint: "/设置", href: "/settings"},
      {label: zh ? "运行状态" : "Run status", hint: "/状态", href: "/status"},
    ];
  }
  function hideSlash() {
    if (slashMenu) slashMenu.hidden = true;
    slashIndex = -1;
  }
  function renderSlash() {
    if (!slashMenu) return;
    var query = (input.value || "").replace(/^\//, "").trim().toLowerCase();
    var items = slashCommands().filter(function (cmd) {
      return !query || (cmd.label + " " + cmd.hint + " " + cmd.insert)
        .toLowerCase().indexOf(query) >= 0;
    });
    slashMenu.textContent = "";
    if (!items.length) { hideSlash(); return; }
    items.forEach(function (cmd) {
      var button = document.createElement("button");
      button.type = "button";
      button.setAttribute("role", "option");
      var label = document.createElement("span");
      label.textContent = cmd.label;
      var hint = document.createElement("small");
      hint.textContent = cmd.hint;
      button.appendChild(label);
      button.appendChild(hint);
      button.addEventListener("click", function () {
        hideSlash();
        if (cmd.href) { location.href = cmd.href; return; }
        input.value = cmd.insert;
        input.focus();
      });
      slashMenu.appendChild(button);
    });
    slashMenu.hidden = false;
    slashIndex = 0;
  }
  if (input && slashMenu) {
    input.addEventListener("input", function () {
      if ((input.value || "").charAt(0) === "/") renderSlash();
      else hideSlash();
    });
    document.addEventListener("click", function (e) {
      if (!slashMenu.hidden && e.target !== input &&
          !slashMenu.contains(e.target)) hideSlash();
    });
  }
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    hideSlash();
    ask((input.value || "").trim());
  });
  input.addEventListener("keydown", function (e) {
    if (slashMenu && !slashMenu.hidden) {
      var options = slashMenu.querySelectorAll("button");
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        if (!options.length) return;
        slashIndex = (slashIndex + (e.key === "ArrowDown" ? 1 : -1)
                     + options.length) % options.length;
        options.forEach(function (node, idx) {
          node.setAttribute("aria-selected", idx === slashIndex ? "true" : "false");
        });
        return;
      }
      if (e.key === "Enter") {
        e.preventDefault();
        if (options[slashIndex] || options[0]) {
          (options[slashIndex] || options[0]).click();
        }
        return;
      }
      if (e.key === "Escape") { e.preventDefault(); hideSlash(); return; }
    }
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      form.requestSubmit();
    }
  });
  function startNew() {
    var active = current();
    if (isEmpty(active)) { input.focus(); return; }
    var emptySession = null;
    for (var i = 0; i < sessions.length; i += 1) {
      if (isEmpty(sessions[i])) { emptySession = sessions[i]; break; }
    }
    if (emptySession) {
      activeId = emptySession.id;
      renderThread();
      persist();
      input.focus();
      return;
    }
    var created = newSession();
    sessions.unshift(created);
    activeId = created.id;
    renderThread();
    persist();
    input.focus();
  }
  var newButton = document.getElementById("chat-new");
  if (newButton) newButton.addEventListener("click", startNew);
  var toggle = document.getElementById("chat-artifacts-toggle");
  if (toggle) toggle.addEventListener("click", function () {
    if (shell && shell.getAttribute("data-artifact") === "open") closeArtifacts();
    else openArtifacts();
  });
  function initModelStatus() {
    var el = document.getElementById("model-status");
    if (!el) return;
    function show(label) {
      el.textContent = label + " · ";
      var link = document.createElement("a");
      link.href = "/settings";
      link.textContent = text("settings", "Settings");
      el.appendChild(link);
    }
    if (byok()) { show(text("model-my", "my key")); return; }
    fetch("/api/v1/settings/status", {credentials: "same-origin"})
      .then(function (r) { return r.json(); })
      .then(function (j) {
        show(j && j.operator_key ? text("model-operator", "operator key")
          : text("model-none", "not configured"));
      }).catch(function () { show(text("model-none", "not configured")); });
  }
  Array.prototype.forEach.call(document.querySelectorAll("[data-prompt]"), function (b) {
    b.addEventListener("click", function () {
      input.value = b.getAttribute("data-prompt") || "";
      form.requestSubmit();
    });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") { closeMenu(); closeModal(); }
  });
  loadSessions();
  renderSessions();
  renderThread();
  initModelStatus();
})();
"""

MAX_BUILDER_TEXT = 300

BUILDER_JS = r"""
(function () {
  "use strict";
  var form = document.getElementById("builder-form");
  if (!form) return;
  var out = document.getElementById("draft-json");
  var status = document.getElementById("builder-status");
  var copy = document.getElementById("builder-copy");
  var download = document.getElementById("builder-download");
  var caveat = form.getAttribute("data-caveat") || "";
  var lang = (document.documentElement.lang || "zh")
    .toLowerCase().indexOf("en") === 0 ? "en" : "zh";
  var lastSpec = null;
  var params = new URLSearchParams(window.location.search);
  var prefill = (params.get("factors") || "").split(",");
  prefill.forEach(function (name) {
    var box = form.querySelector('input[type=checkbox][data-name="' +
      name.replace(/"/g, "") + '"]');
    if (box) box.checked = true;
  });
  function num(id, fallback) {
    var el = document.getElementById(id);
    var value = el ? Number(el.value) : NaN;
    return isFinite(value) ? value : fallback;
  }
  function collect() {
    var terms = [];
    Array.prototype.forEach.call(
      form.querySelectorAll(".factor-pick input[type=checkbox]:checked"),
      function (box) {
        var row = box.closest("label");
        var weightInput = row ? row.querySelector("input[type=number]") : null;
        var term = {name: box.getAttribute("data-name") || ""};
        if (weightInput && weightInput.value !== "") {
          term.weight = Number(weightInput.value);
        }
        terms.push(term);
      });
    return terms;
  }
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var terms = collect();
    if (!terms.length) {
      status.textContent = caveat;
      return;
    }
    var body = {
      terms: terms,
      top_k: num("b-topk", 20),
      rebalance_days: num("b-rebalance", 5),
      weighting: (document.getElementById("b-weighting") || {}).value,
      universe: (document.getElementById("b-universe") || {}).value,
      start: (document.getElementById("b-start") || {}).value,
      end: (document.getElementById("b-end") || {}).value,
      lang: lang
    };
    status.textContent = "...";
    fetch("/api/v1/builder/draft", {
      method: "POST",
      credentials: "same-origin",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(body)
    }).then(function (r) {
      return r.json().then(function (j) { return {ok: r.ok, j: j}; });
    }).then(function (res) {
      if (!res.ok || !res.j || !res.j.ok) {
        var errors = (res.j && res.j.errors) || [];
        status.textContent = errors.length ? errors.join(", ") : "error";
        return;
      }
      lastSpec = res.j.spec;
      out.textContent = JSON.stringify(res.j.spec, null, 2);
      var warnings = (res.j.warnings || []).join(", ");
      status.textContent = caveat + (warnings ? " · " + warnings : "");
    }).catch(function () {
      status.textContent = "error";
    });
  });
  var nl = document.getElementById("builder-nl");
  var llmButton = document.getElementById("builder-llm");
  if (llmButton) llmButton.addEventListener("click", function () {
    var text = (nl && nl.value ? nl.value : "").trim();
    if (text.length < 2) return;
    status.textContent = "...";
    fetch("/api/v1/builder/llm", {
      method: "POST",
      credentials: "same-origin",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({text: text, lang: lang})
    }).then(function (r) {
      return r.json().then(function (j) { return {ok: r.ok, j: j}; });
    }).then(function (res) {
      if (!res.ok || !res.j || !res.j.ok) {
        var error = (res.j && res.j.error) || "error";
        var errors = (res.j && res.j.errors) || [];
        if (error === "llm_not_configured") {
          status.textContent = form.getAttribute("data-unavailable") || error;
        } else {
          status.textContent = error + (errors.length ? ": " + errors.join(", ") : "");
        }
        return;
      }
      lastSpec = res.j.spec;
      out.textContent = JSON.stringify(res.j.spec, null, 2);
      var pf = (res.j.spec && res.j.spec.portfolio) || {};
      if (document.getElementById("b-topk")) {
        document.getElementById("b-topk").value = pf.top_k;
      }
      if (document.getElementById("b-rebalance")) {
        document.getElementById("b-rebalance").value = pf.rebalance_days;
      }
      if (document.getElementById("b-weighting")) {
        document.getElementById("b-weighting").value = pf.weighting;
      }
      status.textContent = (res.j.caveat || "") +
        (res.j.note ? " · " + res.j.note : "");
    }).catch(function () {
      status.textContent = "error";
    });
  });
  function extractJson(text) {
    var t = String(text || "").replace(/^```(?:json)?/m, "")
      .replace(/```$/m, "").trim();
    var start = t.indexOf("{"), end = t.lastIndexOf("}");
    if (start < 0 || end <= start) throw new Error("no_json");
    return JSON.parse(t.slice(start, end + 1));
  }
  function showResult(payload, statusEl) {
    var value = payload.spec || payload.hypothesis || payload;
    lastSpec = value;
    out.textContent = JSON.stringify(value, null, 2);
    statusEl.textContent = (payload.caveat || "") +
      (payload.note ? " · " + payload.note : "");
  }
  var byokRun = document.getElementById("byok-run");
  var byokStatus = document.getElementById("byok-status");
  if (byokRun) byokRun.addEventListener("click", function () {
    var text = (document.getElementById("byok-text") || {}).value || "";
    var base = (document.getElementById("byok-base") || {}).value || "";
    var model = (document.getElementById("byok-model") || {}).value || "";
    var key = (document.getElementById("byok-key") || {}).value || "";
    var kind = (document.getElementById("byok-kind") || {}).value || "terms";
    if (text.trim().length < 2 || !key) return;
    var secure = /^https:\/\//i.test(base.trim());
    var local = /^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?\//i
      .test(base.trim());
    if (!secure && !local) {
      byokStatus.textContent = "https_required";
      return;
    }
    byokStatus.textContent = "...";
    fetch("/api/v1/builder/prompt?kind=" + encodeURIComponent(kind) +
          "&lang=" + encodeURIComponent(lang),
          {credentials: "same-origin"})
      .then(function (r) { return r.json(); })
      .then(function (prompt) {
        if (!prompt.ok) throw new Error(prompt.error || "prompt");
        return fetch(base.trim().replace(/\/+$/, "") + "/chat/completions", {
          method: "POST",
          headers: {"Content-Type": "application/json",
                    "Authorization": "Bearer " + key},
          body: JSON.stringify({
            model: model.trim(), messages: [
              {role: "system", content: prompt.system},
              {role: "user", content: text.trim()}],
            temperature: 0.2, max_tokens: 600,
            response_format: {type: "json_object"}})
        });
      })
      .then(function (r) {
        if (!r.ok) throw new Error("provider_status:" + r.status);
        return r.json();
      })
      .then(function (data) {
        var content = data.choices[0].message.content;
        var parsed = extractJson(content);
        return fetch("/api/v1/builder/validate", {
          method: "POST", credentials: "same-origin",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({kind: kind, payload: parsed, lang: lang})
        });
      })
      .then(function (r) {
        return r.json().then(function (j) { return {ok: r.ok, j: j}; });
      })
      .then(function (res) {
        if (!res.ok || !res.j || !res.j.ok) {
          var errors = (res.j && res.j.errors) || [];
          byokStatus.textContent = errors.length ? errors.join(", ")
            : ((res.j && res.j.error) || "error");
          return;
        }
        showResult(res.j, byokStatus);
      })
      .catch(function (err) {
        var message = String((err && err.message) || "error");
        byokStatus.textContent = message.indexOf("Failed to fetch") >= 0
          ? (byokRun.getAttribute("data-unsupported") || message)
          : (message === "no_json"
             ? (byokRun.getAttribute("data-bad") || message) : message);
      });
  });
  var hypRun = document.getElementById("hyp-run");
  var hypStatus = document.getElementById("hyp-status");
  if (hypRun) hypRun.addEventListener("click", function () {
    var text = (document.getElementById("hyp-text") || {}).value || "";
    var kind = (document.getElementById("hyp-kind") || {}).value || "factor";
    if (text.trim().length < 2) return;
    hypStatus.textContent = "...";
    fetch("/api/v1/builder/hypothesis", {
      method: "POST", credentials: "same-origin",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({text: text.trim(), kind: kind, lang: lang})
    }).then(function (r) {
      return r.json().then(function (j) { return {ok: r.ok, j: j}; });
    }).then(function (res) {
      if (!res.ok || !res.j || !res.j.ok) {
        var errors = (res.j && res.j.errors) || [];
        hypStatus.textContent = errors.length ? errors.join(", ")
          : ((res.j && res.j.error) || "error");
        return;
      }
      showResult(res.j, hypStatus);
    }).catch(function () { hypStatus.textContent = "error"; });
  });
  if (copy) copy.addEventListener("click", function () {
    if (!lastSpec) return;
    var text = JSON.stringify(lastSpec, null, 2);
    if (navigator.clipboard) navigator.clipboard.writeText(text);
  });
  if (download) download.addEventListener("click", function () {
    if (!lastSpec) return;
    var blob = new Blob([JSON.stringify(lastSpec, null, 2)],
                        {type: "application/json"});
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "strategy_draft.json";
    a.click();
    URL.revokeObjectURL(a.href);
  });
})();
"""


def builder_page(lang: str | None, factors: Iterable[dict], *,
                 next_path: str = "/builder") -> str:
    lang = _lang(lang)
    rows = []
    for item in factors:
        name = str(item.get("name") or "")
        if not name:
            continue
        direction = str(item.get("direction") or "—")
        state = str(item.get("state") or "—")
        rows.append(
            f'<label><input type="checkbox" data-name="{_esc(name)}">'
            f'<span>{_esc(name)}</span>'
            f'<input type="number" step="0.1" min="-3" max="3" '
            f'aria-label="{_esc(tr(lang, "builder.weight"))}">'
            f'<span class="muted">{_esc(str(term(lang, direction)))}'
            f' · {_esc(status_label(lang, state))}</span></label>')
    picker = ('<div class="factor-pick">' + "".join(rows) + "</div>"
              if rows else str(empty(lang, "builder.empty")))
    params = (
        '<div class="builder-params">'
        f'<label>{_esc(tr(lang, "builder.top_k"))}<input id="b-topk" '
        'type="number" value="20" min="1" max="200"></label>'
        f'<label>{_esc(tr(lang, "builder.rebalance"))}<input id="b-rebalance" '
        'type="number" value="5" min="1" max="60"></label>'
        f'<label>{_esc(tr(lang, "builder.weighting"))}<select id="b-weighting">'
        f'<option value="score">{_esc(tr(lang, "builder.w_score"))}</option>'
        f'<option value="equal">{_esc(tr(lang, "builder.w_equal"))}</option>'
        f'<option value="vol_inv">{_esc(tr(lang, "builder.w_vol_inv"))}</option>'
        f'<option value="risk_parity">{_esc(tr(lang, "builder.w_risk_parity"))}</option></select></label>'
        f'<label>{_esc(tr(lang, "builder.universe"))}<select id="b-universe">'
        f'<option value="main">{_esc(tr(lang, "builder.u_main"))}</option>'
        f'<option value="all">{_esc(tr(lang, "builder.u_all"))}</option>'
        '</select></label>'
        f'<label>{_esc(tr(lang, "builder.start"))}'
        '<input id="b-start" value="2023-03-01"></label>'
        f'<label>{_esc(tr(lang, "builder.end"))}'
        '<input id="b-end" value="2024-06-28"></label>'
        '</div>')
    ai_card = card(
        tr(lang, "builder.ai_title"),
        f'<label class="sr-only" for="builder-nl">'
        f'{_esc(tr(lang, "builder.ai_title"))}</label>'
        f'<textarea id="builder-nl" maxlength="{MAX_BUILDER_TEXT}" '
        f'placeholder="{_esc(tr(lang, "builder.ai_placeholder"))}"></textarea>'
        f'<div class="builder-actions"><button type="button" class="button" '
        f'id="builder-llm">{_esc(tr(lang, "builder.ai_generate"))}</button>'
        '</div>'
        f'<p class="source-note">{_esc(tr(lang, "builder.ai_privacy"))}</p>')
    kinds = (
        f'<option value="terms">{_esc(tr(lang, "builder.kind_terms"))}</option>'
        f'<option value="factor">{_esc(tr(lang, "builder.kind_factor"))}</option>'
        f'<option value="strategy">{_esc(tr(lang, "builder.kind_strategy"))}</option>')
    byok_card = card(
        tr(lang, "builder.byok_title"),
        '<div class="builder-params">'
        f'<label>{_esc(tr(lang, "builder.byok_kind"))}'
        f'<select id="byok-kind">{kinds}</select></label>'
        f'<label>{_esc(tr(lang, "builder.byok_base"))}'
        '<input id="byok-base" value="https://api.deepseek.com/v1"></label>'
        f'<label>{_esc(tr(lang, "builder.byok_model"))}'
        '<input id="byok-model" value="deepseek-flash"></label>'
        f'<label>{_esc(tr(lang, "builder.byok_key"))}'
        '<input id="byok-key" type="password" autocomplete="off"></label>'
        '</div>'
        '<label class="sr-only" for="byok-text">'
        f'{_esc(tr(lang, "builder.ai_title"))}</label>'
        '<textarea id="byok-text" maxlength="300" '
        f'placeholder="{_esc(tr(lang, "builder.ai_placeholder"))}"></textarea>'
        '<div class="builder-actions"><button type="button" class="button" '
        f'id="byok-run" data-unsupported="{_esc(tr(lang, "builder.byok_unsupported"))}" '
        f'data-bad="{_esc(tr(lang, "builder.byok_bad_response"))}">'
        f'{_esc(tr(lang, "builder.byok_generate"))}</button></div>'
        f'<p class="source-note">{_esc(tr(lang, "builder.byok_note"))}</p>'
        f'<p class="chat-status" id="byok-status" role="status"></p>')
    hyp_card = card(
        tr(lang, "builder.hyp_title"),
        '<div class="builder-params">'
        f'<label>{_esc(tr(lang, "builder.byok_kind"))}'
        '<select id="hyp-kind">'
        f'<option value="factor">{_esc(tr(lang, "builder.kind_factor"))}</option>'
        f'<option value="strategy">{_esc(tr(lang, "builder.kind_strategy"))}</option>'
        '</select></label></div>'
        '<textarea id="hyp-text" maxlength="300" '
        f'placeholder="{_esc(tr(lang, "builder.ai_placeholder"))}"></textarea>'
        '<div class="builder-actions"><button type="button" class="button" '
        f'id="hyp-run">{_esc(tr(lang, "builder.hyp_generate"))}</button></div>'
        f'<p class="chat-status" id="hyp-status" role="status"></p>')
    workflow = (
        '<ol class="workflow-steps" aria-label="'
        + _esc(tr(lang, "builder.workflow")) + '">'
        + "".join(
            f'<li><strong>{_esc(tr(lang, key))}</strong></li>'
            for key in ("builder.wf_factors", "builder.wf_score",
                        "builder.wf_portfolio", "builder.wf_execute",
                        "builder.wf_benchmark"))
        + "</ol>")
    body = (
        str(callout(lang, "warn", tr(lang, "builder.title"),
                    tr(lang, "builder.caveat"))) +
        str(card(tr(lang, "builder.workflow"), workflow)) +
        '<div class="builder">'
        '<section>'
        f'<form id="builder-form" data-caveat="{_esc(tr(lang, "builder.caveat"))}" '
        f'data-unavailable="{_esc(tr(lang, "builder.ai_unavailable"))}">'
        f'{card(tr(lang, "builder.factors"), picker)}'
        f'{card(tr(lang, "builder.params"), params)}'
        '<div class="builder-actions">'
        f'<button type="submit" class="button">{_esc(tr(lang, "builder.generate"))}</button>'
        f'<button type="button" class="ghost-button" id="builder-copy">'
        f'{_esc(tr(lang, "builder.copy"))}</button>'
        f'<button type="button" class="ghost-button" id="builder-download">'
        f'{_esc(tr(lang, "builder.download"))}</button>'
        '</div>'
        '<p class="chat-status" id="builder-status" role="status"></p>'
        '</form></section>'
        '<section>' + str(card(tr(lang, "builder.preview"),
                               '<pre id="draft-json"></pre>')) +
        '</section></div>')
    return page(lang, tr(lang, "builder.title"), body, current="builder",
                next_path=next_path, subtitle=tr(lang, "builder.subtitle"),
                scripts=("/static/builder.js",))

REALTIME_JS = r"""
(function () {
  "use strict";
  var el = document.getElementById("realtime-auto");
  if (!el) return;
  var seconds = parseInt(el.getAttribute("data-seconds") || "60", 10);
  if (!isFinite(seconds) || seconds < 15) seconds = 60;
  setTimeout(function () { location.reload(); }, seconds * 1000);
})();
"""


SETTINGS_JS = r"""
(function () {
  "use strict";
  var STORE = "finagent_byok_v1";
  var base = document.getElementById("set-base");
  var model = document.getElementById("set-model");
  var key = document.getElementById("set-key");
  var status = document.getElementById("set-status");
  var operator = document.getElementById("set-operator");
  var tabState = document.getElementById("set-tab");
  if (!base || !key) return;
  function load() {
    try {
      var saved = JSON.parse(sessionStorage.getItem(STORE) || "null");
      if (saved) {
        base.value = saved.base || base.value;
        model.value = saved.model || model.value;
        key.value = saved.key || "";
        if (tabState) tabState.textContent = tabState.getAttribute("data-on");
      }
    } catch (e) {}
  }
  function save() {
    var data = {base: base.value.trim(), model: model.value.trim(),
                key: key.value};
    sessionStorage.setItem(STORE, JSON.stringify(data));
    status.textContent = status.getAttribute("data-saved") || "";
    if (tabState) tabState.textContent = tabState.getAttribute("data-on");
  }
  function clear() {
    sessionStorage.removeItem(STORE);
    key.value = "";
    status.textContent = status.getAttribute("data-cleared") || "";
    if (tabState) tabState.textContent = tabState.getAttribute("data-off");
  }
  function test() {
    if (!key.value) return;
    status.textContent = "...";
    fetch(base.value.trim().replace(/\/+$/, "") + "/chat/completions", {
      method: "POST",
      headers: {"Content-Type": "application/json",
                "Authorization": "Bearer " + key.value},
      body: JSON.stringify({model: model.value.trim(),
                            messages: [{role: "user", content: "ping"}],
                            max_tokens: 1})
    }).then(function (r) {
      status.textContent = r.ok ? status.getAttribute("data-ok")
        : ("http:" + r.status);
    }).catch(function () {
      status.textContent = status.getAttribute("data-bad") || "error";
    });
  }
  var saveButton = document.getElementById("set-save");
  var clearButton = document.getElementById("set-clear");
  var testButton = document.getElementById("set-test");
  if (saveButton) saveButton.addEventListener("click", save);
  if (clearButton) clearButton.addEventListener("click", clear);
  if (testButton) testButton.addEventListener("click", test);
  load();
  fetch("/api/v1/settings/status", {credentials: "same-origin"})
    .then(function (r) { return r.json(); })
    .then(function (j) {
      if (!j.ok || !operator) return;
      operator.textContent = j.operator_key
        ? operator.getAttribute("data-on")
        : operator.getAttribute("data-off");
    }).catch(function () {});
})();
"""


def settings_page(lang: str | None, *, next_path: str = "/settings") -> str:
    lang = _lang(lang)
    body = (
        str(callout(lang, "warn", tr(lang, "settings.byok_short"),
                    tr(lang, "settings.note"))) +
        str(card(tr(lang, "settings.byok"),
                 '<div class="builder-params">'
                 f'<label>{_esc(tr(lang, "settings.base"))}'
                 '<input id="set-base" value="https://api.deepseek.com/v1">'
                 '</label>'
                 f'<label>{_esc(tr(lang, "settings.model"))}'
                 '<input id="set-model" value="deepseek-flash">'
                 '</label>'
                 f'<label>{_esc(tr(lang, "settings.key"))}'
                 '<input id="set-key" type="password" autocomplete="off">'
                 '</label>'
                 '</div>'
                 '<div class="builder-actions">'
                 f'<button type="button" class="button" id="set-save">'
                 f'{_esc(tr(lang, "settings.save"))}</button>'
                 f'<button type="button" class="ghost-button" id="set-clear">'
                 f'{_esc(tr(lang, "settings.clear"))}</button>'
                 f'<button type="button" class="ghost-button" id="set-test">'
                 f'{_esc(tr(lang, "settings.test"))}</button>'
                 '</div>'
                 f'<p class="chat-status" id="set-status" role="status" '
                 f'data-saved="{_esc(tr(lang, "settings.saved"))}" '
                 f'data-cleared="{_esc(tr(lang, "settings.cleared"))}" '
                 f'data-ok="{_esc(tr(lang, "settings.test_ok"))}" '
                 f'data-bad="{_esc(tr(lang, "settings.test_bad"))}"></p>')) +
        str(card(tr(lang, "settings.status_title"),
                 f'<p>{_esc(tr(lang, "settings.operator"))}: '
                 f'<strong id="set-operator" '
                 f'data-on="{_esc(tr(lang, "settings.operator_on"))}" '
                 f'data-off="{_esc(tr(lang, "settings.operator_off"))}">—</strong>'
                 f' · {_esc(tr(lang, "settings.tab"))}: '
                 f'<strong id="set-tab" '
                 f'data-on="{_esc(tr(lang, "settings.tab_on"))}" '
                 f'data-off="{_esc(tr(lang, "settings.tab_off"))}">'
                 f'{_esc(tr(lang, "settings.tab_off"))}</strong></p>')))
    return page(lang, tr(lang, "settings.title"), body, current="settings",
                next_path=next_path, subtitle=tr(lang, "settings.subtitle"),
                scripts=("/static/settings.js",))


def method_page(lang: str | None, *, next_path: str = "/method") -> str:
    lang = _lang(lang)
    zh = lang == "zh"

    def bullets(items: list[str]) -> str:
        return "<ul>" + "".join(f"<li>{_esc(x)}</li>" for x in items) + "</ul>"

    selection = bullets([
        ("样本窗口：stock_daily_qfq 最近 120 个交易日，截止 as_of；宇宙 main（60/00 主板）。"
         if zh else
         "Window: last 120 trading days of stock_daily_qfq up to as_of; universe=main (60/00)."),
        ("过滤：成交额≥5000 万、价格≤200、剔除 ST、剔除涨停、上市≥60 个交易日；"
         "覆盖<20% 或当日代码<3000 直接拒绝排名。"
         if zh else
         "Filters: amount>=50m, price<=200, drop ST and limit-up, listed>=60 sessions; "
         "coverage<20% or <3000 codes on as_of rejects ranking."),
        ("打分：ret(20日) 的日截面 z × 1.0 + idio_vol 的日截面 z × (−1.0)，"
         "winsor 1%/99%，加权求和后取 top 20。"
         if zh else
         "Score: cross-sectional z of 20-day return x1.0 plus z of idio_vol x(-1.0); "
         "winsor 1/99; weighted sum; top 20."),
        ("三个窗口：盘前(08:45)用上一交易日收盘；盘中(13:00)用分钟线拼临时日线；"
         "收盘(21:15)用当日收盘。盘中名单是估计，收盘名单为准。"
         if zh else
         "Three windows: pre-market 08:45 uses previous close; intraday 13:00 rebuilds "
         "a partial day from minute bars; close 21:15 uses the final close."),
        ("已知偏差：industry/ST 用当前快照，survivorship_bias=true；"
         "名单是研究盘，不是投资建议。"
         if zh else
         "Known bias: industry/ST are current snapshots; survivorship_bias=true. "
         "Research list, not advice."),
    ])
    forecast = bullets([
        ("特征：ret5 / ret20 / ret60、vol20、amount20、行业。"
         if zh else "Features: ret5 / ret20 / ret60, vol20, amount20, industry."),
        ("标签：t+1 开盘买入、t+1+h 收盘卖出；只用已成熟标签训练与校准。"
         if zh else
         "Label: enter next open, exit at t+1+h close; only matured labels train/calibrate."),
        ("信号：raw = 0.5·z(ret20) − 0.3·z(vol20) + 0.2·(−z(ret5))；"
         "方向概率经 Platt 校准；分位 q10/q50/q90 按概率分位的历史分布；"
         "另有 EWMA 波动与事件概率。"
         if zh else
         "Signal: raw = 0.5*z(ret20) - 0.3*z(vol20) + 0.2*(-z(ret5)); direction is "
         "Platt-calibrated; quantiles come from historical deciles; plus EWMA vol and event probability."),
        ("Top20 按 |raw_signal| 从大到小挑——这是最极端的信号，不是最确定的结论。"
         if zh else
         "Top 20 is chosen by |raw_signal|, i.e. the most extreme signals, not the surest ones."),
        ("生成时间：每日收盘后 21:25；盘中不重算。h1/h5/h20 成熟期不同，"
         "记分卡 BSS=-6.928（负技能）如实展示。"
         if zh else
         "Generated after the close at 21:25 daily, not intraday. h1/h5/h20 mature at "
         "different dates; scorecard BSS=-6.928 (negative skill) is shown as is."),
    ])
    limits = bullets([
        ("概率校准饱和：top 中大量 p 贴近 0/1，页面显示 >99.9%/<0.1%，"
         "不可读作 100% 确定性。"
         if zh else
         "Calibration saturation: many top probabilities sit at 0/1; the page shows "
         ">99.9%/<0.1% and they must not be read as certainty."),
        ("这不是实盘信号；没有盘中预测模型，也没有收益承诺。"
         if zh else
         "Not a live signal; there is no intraday forecast model and no return promise."),
    ])
    body = (
        str(card(tr(lang, "method.selection"), selection)) +
        str(card(tr(lang, "method.forecast"), forecast)) +
        str(card(tr(lang, "method.limits"), limits)) +
        f'<p class="source-note"><a href="/selection">'
        f'{_esc(tr(lang, "nav.selection"))}</a> · '
        f'<a href="/forecast">{_esc(tr(lang, "nav.forecast"))}</a></p>')
    return page(lang, tr(lang, "method.title"), body, current="about",
                next_path=next_path, subtitle=tr(lang, "method.subtitle"))
