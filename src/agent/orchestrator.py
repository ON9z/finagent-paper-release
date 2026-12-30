"""Main Agent Orchestrator — central loop for the AI trading agent.

Observe → Analyze → Think → Decide → Act → Reflect

For Phase 1: All actions are simulated (paper trading only).
Phase 2: Add alerting between Decide and Act.
Phase 3: Replace PaperBroker with real broker API.
"""

import json
import random
from datetime import date, datetime, timedelta
from typing import Optional

from src.utils.calendar import get_calendar
from src.utils.constants import LLM_CALL_LOG_ACCOUNT
from src.utils.logging_config import get_logger
from src.utils.st_filter import is_st_name   # ⭐ 总账 #201：ST 判定单一事实源

logger = get_logger(__name__)


def _is_trading_time() -> bool:
    """是否在连续竞价时段(9:30-11:30 / 13:00-14:57)。

    2026-08-29 修: 14:57-15:00 是收盘集合竞价(非连续竞价), 与 daemon 的
    CLOSING_AUCTION_START=14:57 口径对齐(此前 15:00 会把收盘竞价误判为可下单)。
    """
    from datetime import time as _t
    now = datetime.now().time()
    return (_t(9, 30) <= now <= _t(11, 30)) or (_t(13, 0) <= now <= _t(14, 57))


# 固定的 system prompt(保持字节级稳定, 让 DeepSeek 上下文缓存命中率高; 动态数据一律放 user 消息)
_SYSTEM_PROMPT_FULL = (
    "你是资深A股投资经理。基于输入数据和大师智慧分析市场。"
    "严格遵守：1)只基于输入数据判断，不编造任何具体公司名称/数字/事件；"
    "2)熟悉A股规则(T+1、涨跌停主板±10%/创业板科创板±20%/北交所±30%、印花税卖出0.05%)；"
    "3)给出明确的方向判断和仓位建议，宁可错过不可做错。"
)
_SYSTEM_PROMPT_LIGHT = (
    "A股分析师。简洁判断方向，只基于输入数据，不编造。"
)
_SYSTEM_PROMPT_TOOLS = (
    "你是A股量化研究员, 可通过工具查询真实数据(问财资讯/问财AI选股/行情/持仓/知识图谱)。"
    "工具返回为空时据实说明, 严禁编造股票代码/名称/数据。"
)

# ── AI 选股闸门（**默认拒绝**）────────────────────────────────────────────
# 从 `_stage_ai_select` 产出的 BUY 候选，经 `_tick` 会**直接并入策略师投票的信号列表**
# ⇒ 也就是 **LLM 的输出本来在交易决策路径上**。
#
# ⚠ 在这道常量之前，这条路径**唯一的保险丝是「`.env` 里恰好没有 IWENCAI_API_KEY`」** ——
#   即 `query_iwencai_stocks` 优雅返回空 ⇒ 没有信号。**那是巧合，不是设计**：
#   补一个 key 是部署时的常规动作，一补就得到一个**不可审计**的交易信号源。
#   （不可审计的理由：`llm_call_log` 的写者把账户**硬编码成 `portfolio_2`**（见 `_persist_llm_call_log`），
#     猎豹账户的 LLM 调用根本不落库；且写失败只 `logger.debug` = 静默失败。）
#
# ⇒ `docs/decision-llm-distillation-20260919.md` 的 L4 明写：
#   「小模型只做**非决策**角色（抽取/分类/格式化）；一旦参与交易相关判断，需可解释/可审计」
#   ⇒ 现状与 L4 **方向相反**。本常量把那条路径**显式关掉**（而非依赖缺 key）。
#
# ⚠ 与 `paper_broker.FAST_TRACK_READ_ONLY` 同模式：**故意不放 config**。
#   要重新启用必须**改代码**，并在改之前先补上 L0 评估集与双账户审计
#   （见 `evals/` 与总账 C7.1）。
#
# ✅ **2026-10-06 已开**（用户当轮逐字点名「开」）。上面那两个前置条件**逐条已核**：
#   ① **L0 评估集** ✅ `evals/tasks.jsonl`（32 条 / 4 类；判据确定性、无 LLM 当裁判）+ `evals/run.py`。
#   ② **双账户审计** ✅ `llm_calls.account` 原先 **810/810 全 NULL**（列在、无人填）⇒ 本笔接通：
#      `AgentOrchestrator.llm` 与 `_task_llm` **两个构造点**均传 `account=LLM_CALL_LOG_ACCOUNT`；
#      ⛔ 其余构造点（公告解析/因子/CLI/调度器）**故意仍为 NULL** —— `_record_llm_call` 自己的规矩是
#      「取不到就 None ⇒ 落 NULL。**不猜、不填默认值**」，而它们**本就不属于任何账户**
#      ⇒ ⚠ 把历史 NULL 一律 backfill 成 `portfolio_2` 是【主体挂错】（且无症状）。
#      另：`_persist_llm_call_log` 的写失败由 `debug` 升为 `warning`（原话「写失败只 logger.debug = 静默失败」）。
#      回归锁：`tests/test_llm_account_attribution_wiring.py`（含已知坏样本喂靶）。
#
# ⚠⚠ **但它今天仍然【不产生任何行为】** —— 这条路径还有**第二把独立的开关**，此刻也是关的：
#   `.env` 里 **`IWENCAI_API_KEY` 不存在**（2026-10-06 实测）⇒ `query_iwencai_stocks` 优雅返回 `[]`
#   ⇒ `_stage_ai_select` 返回 `[]` ⇒ `signals + []` ⇒ 零变化。
#   ⇒ ⭐ 所以**本常量为 True ≠ 这条路径在跑**。要判「它到底动没动」，⛔ 别读这个常量，跑：
#       python -X utf8 -c "import re,pathlib;t=pathlib.Path('.env').read_text(encoding='utf-8',errors='replace');print('IWENCAI key present =', bool((dict(re.findall(r'^([A-Z0-9_]+)=(.*)$',t,re.M)).get('IWENCAI_API_KEY') or '').strip()))"
#   ⚠ 补 key 是**采购/部署**动作（付费 API）⇒ ⛔ 不在我的授权面内，归用户。
#
# ⚠⚠ **还剩一件真的没做**（`A52` Step 2 / Step 3.5，⚠ 与本常量无关，⛔ 别以为开了它就完成了）：
#   候选股的 `confidence`/`combined_score` 仍是**兜底常量 0.5**（标签 `fallback_no_llm_score`）
#   ⇒ ⭐ **一旦补上 key，LLM 的候选会带着同一个 0.5 进池** —— 那是「**形状**，不是信号」
#     （源码自己的话）。⇒ 补 key **之前**应先落 Step 2 的分数 schema，否则「共同选股」仍是空的。
AI_SELECT_ENABLED = True

# ⚠⚠ 2026-09-23（A26/A38 · 用户 09-23 22:3x 裁决「拆 0.5」）：
#   `_stage_ai_select` 原先把每只候选的 `confidence` / `combined_score` **写死成字面量 `0.5`**。
#   ⚠ **`0.5` 的真实含义是「没有分数可用」** —— LLM 只给了**股票名单**（`query_iwencai_stocks`
#     的返回里没有 per-stock 把握度），不是"LLM 判断这几只都是中等信心"。
#
#   ⇒ 危害（这不是风格问题，是**可观测性**问题）：
#     1. LLM 的"意见"**进不了任何排序** —— 6 只候选彼此不可区分、且都被赋**中位分**；
#        即便 `AI_SELECT_ENABLED` 打开，「LLM 参与选股」也只是**形状**，不是**信号**。
#     2. 更隐蔽的：**「LLM 赋了 0.5」与「我们兜底填了 0.5」在数据里完全同形**
#        ⇒ 任何"分数探针"都会**恒绿**（恒真判据）。这正是 `D2` 探针的**硬前置**：
#        **不把这两个来源分开，D2 永远证明不了任何事**。
#
#   ⇒ 本次只做**最小改正**（不提分、不改排序、不动交易路径）：具名 + 标源 + 落日志。
#      ⚠ **真正的"给 LLM 赋分"是另一步**（需先定义 LLM 输出的分数 schema），**不在本次**。
#   ⚠ 沿用 `AI_SELECT_ENABLED` 的同款惯例：**故意不放 config，改要改代码**。
AI_SELECT_FALLBACK_SCORE = 0.5
AI_SELECT_FALLBACK_TAG = "fallback_no_llm_score"   # ⚠ 与"LLM 赋分"必须可区分


class FactCheckRejected(Exception):
    """⭐ `A52` Step 1：LLM 选股的输出**没通过事实核查** ⇒ 整批拒绝。

    ## ⚠ 为什么是【异常】而不是「返回空列表 + 一个原因字段」
    ⭐ 外部复核逐字：「**必须被看见的东西，不能走一条【可以不读】的返回路径。异常默认传播，
      不捕就停，符合「停止可判定」**」 ✓
    ⚠ 若只是返回空列表，⚠ 它与「今天就是没候选」**不可区分** ⇒ ⭐ 那是**静默 0 只** ✓

    ## ⚠ 四条硬条件（⚠ 违反其一 = 本机制不存在）
    1. ⭐ **必须在通用 `except` 之前捕** ✓
    2. ⭐ **通用 `except` 碰到它必须重抛（或转 fatal），⛔ 不准吞** ✓
    3. ⭐ **捕获后必须做三件事**：落日志 · 进当天 gate · 把原因写进 `result`（⚠ 即"进自动判定"）✓
    4. ⭐ **未捕获 ⇒ 顶层停止，⛔ 不降级继续** ✓

    ⚠ `payload` 至少含：`empty_reason="fact_check_all_rejected"` · `freshness="not_requested"`
    （⚠ **未检查新鲜度也必须显式记，⛔ 不能记成「通过」**）✓
    """

    def __init__(self, payload: dict):
        self.payload = payload
        super().__init__("ai_select 事实核查未通过: %s" % (payload.get("warnings") or [])[:3])


def _encode_tool_calls(tool_calls: list[dict]) -> list[dict]:
    """把 chat_with_tools 规范化后的 tool_calls 转回 OpenAI 线上格式(回填对话)。"""
    out = []
    for tc in tool_calls or []:
        out.append({
            "id": tc.get("id", ""),
            "type": "function",
            "function": {
                "name": tc.get("name", ""),
                "arguments": json.dumps(tc.get("arguments", {}) or {}, ensure_ascii=False),
            },
        })
    return out


class AgentOrchestrator:
    """Main orchestrator for the AI trading agent — post-market analysis brain.

    **Account binding**: Orchestrator runs ONCE daily after market close (15:05)
    and NEVER trades intraday — its ``act`` stage is auto-skipped outside
    continuous-trading hours (``_is_trading_time``). Note: the ``act`` code
    itself opens **both** accounts (main_paper[:5] + portfolio_2[:3], see
    ``_stage_act``), so it is a *dormant* second trading path, not an active
    one. Intraday trading for both accounts is handled by TradingDaemon.

    Coordinates:
    - Data pipeline (market data, news)
    - Analysis engine (technical, regime, sentiment)
    - LLM client (reasoning, briefing)
    - Memory system (experience retrieval)
    - Strategist (signal generation, multi-strategy voting)
    - Risk manager (trade filtering, validator config)
    - Paper broker (simulated execution)
    - Reflector (end-of-day learning)

    Usage:
        agent = AgentOrchestrator(config)
        agent.run_daily_cycle(target_date)
    """

    # 盘后快照的 31 只核心股(与 _stage_observe 一致)。重放时用同一池子重建时点快照,
    # 保证 _generate_signals_from_snapshot 的输入宇宙与真实盘完全对齐。
    CORE_SNAPSHOT_SYMBOLS: list[str] = [
        "000001", "600519", "000858", "300750", "601318", "600036", "000333", "002415",
        "601012", "600809", "000651", "603259", "300059", "688981", "601166", "000002",
        "600276", "601888", "002594", "300015", "000568", "600887", "002475", "300124",
        "600030", "000063", "601398", "600900", "000725", "601857", "600585",
    ]

    def __init__(self, config: Optional[dict] = None):
        """Initialize orchestrator — operates BOTH accounts post-market.

        Post-market (15:05+): runs daily cycle across main_paper (hunter/5万)
        and portfolio_2 (validator/50万). The daemon handles intraday-only for
        the hunter account. Safe mode applies to both.
        """
        from src.utils.global_state import global_state

        self.config = config or {}
        self.ACCOUNTS = [
            {"name": "main_paper", "capital": 50_000, "role": "hunter"},
            {"name": "portfolio_2", "capital": 500_000, "role": "validator"},
        ]

        # Register with global state for daemon safe_mode coordination
        self._global = global_state
        global_state.orchestrator_running = True
        self._agent_config = self.config.get("agent", {})
        self._sim_config = self.config.get("simulation", {})
        self._calendar = get_calendar()

        # Lazy-initialized components
        self._llm_client = None
        self._memory = None
        self._strategist = None
        self._risk_manager = None
        self._reflector = None
        self._briefing_generator = None
        self._fact_checker = None
        self._scheduler = None
        self._bilibili = None
        self._sina_learner = None

        # Data freshness sentinel
        self.safe_mode = False           # True = data stale, only allow SELL/平仓
        self._last_data_timestamp = None  # Timestamp of most recent valid quote
        self._safe_mode_triggered_at = None  # When safe_mode was activated
        # 同日减仓闸门在 _safe_reduction_already_done() → 持久化于 sim_orders, 跨进程/重启生效

        # LLM cost control — tiered calling strategy
        # ⭐ `A52` Step 1：事实核查未过 ⇒ 本日阻断（⚠ 先例 = `_safe_reduction_already_done`
        #   的"当天有效"语义；⚠ 那一处判据落 DB 跨进程生效，⚠ **本处为实例级，DB 化是下一笔**）✓
        # ⭐⭐ 2026-09-29 —— **「下一笔」就是本笔**：判据已落 DB，⛔ 内存 set 已撤
        #   （详见下面 `_ai_select_blocked_today` / `_mark_ai_select_blocked` 的 docstring）✓
        self._ai_select_blocked_dates: set[str] = set()   # ⚠ 保留名字：现在只作**本次进程内的
        #   fast-path 缓存**，⛔ 不再是判据本身 —— 判据在 DB ✓


        self._llm_call_count = {"full": 0, "light": 0, "skipped": 0}
        self._llm_estimated_cost = 0.0  # Cumulative CNY saved/spent

    def _get_recent_trade_outcomes(self, days: int = 7) -> dict:
        """Get recent trade outcome stats per symbol from memory.
        Returns {symbol: {avg_pnl_pct, trades, wins, losses}}."""
        from datetime import timedelta
        import json, re
        try:
            memories = self.memory.get_recent(limit=100, category="trade_decision")
            cutoff = (date.today() - timedelta(days=days)).isoformat()
            symbol_stats = {}
            for m in memories:
                if m.get("date", "") < cutoff:
                    continue
                # 修 08-21: 原实现用英文正则猜 content 里的 "Actual change: X%", 但实际写入是
                # 中文 "实际+X%" 或 "Regime: ..." 前缀 → chg 恒为 0 → 历史盈亏降权永不生效。
                # 改为优先读 context JSON 的 symbol/actual_change(反射器写入的权威数据)。
                sym, chg, executed = None, None, None
                # 1) 优先: context JSON 的 symbol / actual_change
                ctx = m.get("context", "")
                if ctx:
                    try:
                        ctx_data = json.loads(ctx) if isinstance(ctx, str) else ctx
                        sym = ctx_data.get("symbol", "")
                        executed = ctx_data.get("executed", None)
                        # 优先 T+N 回填的真实盈亏; 无则退回同日 actual_change 作弱代理
                        chg = ctx_data.get("actual_change_tn", None)
                        if chg is None:
                            chg = ctx_data.get("actual_change", None)
                    except Exception:
                        sym, chg, executed = None, None, None
                # 补②: 显式标记 executed=false 的未成交样本, 无真实资金下注,
                # 不参与交易级学习(否则会污染历史盈亏降权)。老记录无此字段 → 保留。
                if executed is False:
                    continue
                # 2) 回退: 从 content 解析(兼容旧记录, 中英文都试)
                if not sym or chg is None:
                    content = m.get("content", "")
                    m2 = re.match(r'(BUY|SELL)\s+(\d{6})', content)
                    if m2:
                        sym = sym or m2.group(2)
                        cm = re.search(r'实际\s*([+-]?\d+\.?\d*)%', content)
                        if cm:
                            chg = float(cm.group(1))
                        else:
                            em = re.search(r'Actual change:\s*([+-]?\d+\.?\d*)%', content)
                            chg = float(em.group(1)) if em else None
                # 没有可用盈亏数据(如 pending 决策快照) → 跳过
                if not sym or chg is None:
                    continue

                if sym not in symbol_stats:
                    symbol_stats[sym] = {"changes": [], "trades": 0, "wins": 0}
                symbol_stats[sym]["changes"].append(chg)
                symbol_stats[sym]["trades"] += 1
                if chg > 0:
                    symbol_stats[sym]["wins"] += 1

            result = {}
            for sym, stats in symbol_stats.items():
                changes = stats["changes"]
                result[sym] = {
                    "avg_pnl_pct": round(sum(changes) / len(changes), 2) if changes else 0,
                    "trades": stats["trades"],
                    "wins": stats["wins"],
                    "losses": stats["trades"] - stats["wins"],
                }
            return result
        except Exception as e:
            logger.debug(f"Trade outcome parsing skipped: {e}")
            return {}

    # ============================================================
    # Lazy initialization
    # ============================================================

    @property
    def llm(self):
        if self._llm_client is None:
            from src.agent.llm_client import LLMClient
            llm_cfg = self._agent_config.get("llm", {})
            self._llm_client = LLMClient(
                provider=llm_cfg.get("provider", "deepseek"),
                model=llm_cfg.get("model"),
                api_key=llm_cfg.get("api_key"),
                api_base=llm_cfg.get("api_base"),
                temperature=llm_cfg.get("temperature", 0.3),
                max_tokens=llm_cfg.get("max_tokens", 4096),
                # ⭐ 2026-10-06（双账户审计，`AI_SELECT_ENABLED` 的**自声明前置条件**之一）：
                #   本客户端**只服务鳄鱼**（`AgentOrchestrator` = portfolio_2 盘后）⇒
                #   构造点就**知道**归属 ⇒ 填它**不是「猜」**（`llm_client._record_llm_call`
                #   逐字：「取不到就 None ⇒ 落 NULL。**不猜、不填默认值**」）。
                #   ⚠ 值取**既有单一源** `LLM_CALL_LOG_ACCOUNT`（⛔ 不另写一个字面量，
                #   否则两处会分叉 —— 见 `tests/test_llm_call_log_account_single_source.py`）。
                account=LLM_CALL_LOG_ACCOUNT,
            )
        return self._llm_client

    def _task_llm(self, task: str):
        """任务级 LLM 客户端(按 provider 缓存), 由 llm_router.TASK_TIERS 路由 (Track E)。

        与 self.llm(共享 deepseek, 供 orchestrator 自身推理/工具调用) 分离: 让路由表真正
        生效——简报/复盘/学习官等 T1 任务在有 DASHSCOPE_API_KEY 时切 qwen-turbo(输入省 ~20%),
        无 key 时回退 deepseek(与现状完全一致, 无行为变化)。按 provider 缓存避免每任务建一个
        session(无 key 时全部任务坍缩回同一个 deepseek 客户端)。
        """
        from src.agent.llm_client import LLMClient
        from src.agent.llm_router import route_model
        provider = route_model(task)
        cache = self.__dict__.setdefault("_task_llm_cache", {})
        # ⚠ 缓存键**必须含 task**（2026-09-23 加归属维度时发现）：
        #   原键只有 provider ⇒ 若只把 task 传给构造器，**第一个用该 provider 的 task
        #   会把自己的归属钉在这个被复用/缓存的客户端上**，之后所有 task 都报成它
        #   ⇒ 审计表里全是错的归属，而且**看起来完全正常**。
        key = (provider, task, LLM_CALL_LOG_ACCOUNT)
        if key not in cache:
            # ⭐ 2026-10-06：同上，**构造点就知道归属** ⇒ 一并填 `account=`（双账户审计前置）。
            #   ⚠ 缓存键**同时**加了 account —— 理由与上面那条「键必须含 task」逐字同源：
            #     归属维度若不在键里，一个被复用的客户端会把**第一个**用户的归属钉死，
            #     之后全是错的，而**看起来完全正常**。
            cache[key] = LLMClient(provider=provider, task=task,
                                   account=LLM_CALL_LOG_ACCOUNT)
        return cache[key]

    @property
    def memory(self):
        if self._memory is None:
            from src.agent.memory import AgentMemory
            mem_cfg = self._agent_config.get("memory", {})
            self._memory = AgentMemory(
                embedding_model_name=mem_cfg.get(
                    "embedding_model", "paraphrase-multilingual-MiniLM-L12-v2"
                ),
            )
        return self._memory

    @property
    def strategist(self):
        if self._strategist is None:
            from src.agent.strategist import Strategist
            strat_cfg = self._agent_config.get("strategist", {})
            self._strategist = Strategist(
                llm_client=self._task_llm("strategist"),
                voting_method=strat_cfg.get("voting_method", "weighted"),
                min_confidence=strat_cfg.get("min_confidence", 0.6),
            )
        return self._strategist

    @property
    def risk_manager(self):
        if self._risk_manager is None:
            from src.agent.risk_manager import RiskManager
            self._risk_manager = RiskManager(self._sim_config)
        return self._risk_manager

    @property
    def reflector(self):
        if self._reflector is None:
            from src.agent.reflector import Reflector
            self._reflector = Reflector(llm_client=self._task_llm("reflector"), memory_system=self.memory)
        return self._reflector

    @property
    def briefing_gen(self):
        if self._briefing_generator is None:
            from src.agent.briefing import BriefingGenerator
            self._briefing_generator = BriefingGenerator(llm_client=self._task_llm("briefing"))
        return self._briefing_generator

    @property
    def fact_checker(self):
        if self._fact_checker is None:
            from src.agent.fact_checker import FactChecker
            self._fact_checker = FactChecker()
        return self._fact_checker

    @property
    def scheduler(self):
        if self._scheduler is None:
            from src.agent.scheduler import TradingScheduler
            self._scheduler = TradingScheduler()
        return self._scheduler

    @property
    def bilibili(self):
        if self._bilibili is None:
            from src.agent.bilibili_learner import BilibiliLearner
            self._bilibili = BilibiliLearner(cache_enabled=True)
        return self._bilibili

    @property
    def sina_learner(self):
        if self._sina_learner is None:
            from src.agent.sina_learner import SinaLearner
            self._sina_learner = SinaLearner(cache_enabled=True)
        return self._sina_learner

    # ============================================================
    # Main Daily Cycle
    # ============================================================

    def run_daily_cycle(
        self,
        target_date: Optional[date] = None,
        stages: Optional[list[str]] = None,
    ) -> dict:
        """Execute the complete daily agent cycle.

        After market close (15:30+): skip ACT — no trading after hours.
        Thread-safe: prevents concurrent runs via mutex (#13).
        """
        # ── MEDIUM FIX #13: Prevent concurrent orchestrator runs ──
        import threading as _threading
        if not hasattr(self, '_cycle_lock'):
            self._cycle_lock = _threading.Lock()
        if not self._cycle_lock.acquire(blocking=False):
            logger.warning("Daily cycle already running — skipping duplicate invocation")
            return {"status": "skipped", "reason": "concurrent_run_blocked"}
        try:
            return self._run_daily_cycle_impl(target_date, stages)
        finally:
            self._cycle_lock.release()

    def _run_daily_cycle_impl(
        self,
        target_date: Optional[date] = None,
        stages: Optional[list[str]] = None,
    ) -> dict:
        """Internal implementation of daily cycle (called under lock)."""
        if target_date is None:
            target_date = self._calendar.most_recent_trading_day()

        all_stages = ["observe", "analyze", "think", "decide", "act", "reflect", "brief"]
        if stages is None:
            stages = all_stages

        # Auto-skip ACT if outside trading hours — 无论 stages 是否显式传入都必须生效
        # (A股 9:30-11:30/13:00-15:00 连续竞价, 盘前/午间/盘后严禁交易)
        if not _is_trading_time() and "act" in stages:
            stages.remove("act")
            logger.info("非交易时段: skipping ACT stage")

        logger.info("Agent daily cycle starting", date=str(target_date), stages=stages)

        results = {"date": str(target_date)}
        context = {}  # Shared context across stages

        # Stage 1: OBSERVE
        if "observe" in stages:
            results["observe"] = self._stage_observe(target_date, context)

        # ── SAFE MODE GATE ──────────────────────────────────────────────
        # If observe detected stale data, skip decision and execution.
        # Only REFLECT and BRIEF run (to report the safe_mode event).
        if self.safe_mode and ("decide" in stages or "act" in stages):
            logger.critical(
                "SAFE MODE ACTIVE — skipping DECIDE and ACT stages. "
                "Only closing existing positions is permitted."
            )
            if "decide" in stages:
                stages.remove("decide")
                results["decide"] = {
                    "status": "skipped_safe_mode",
                    "reason": "数据失效保护：跳过决策阶段",
                    "safe_mode": True,
                }
            if "act" in stages:
                # Run a reduced ACT stage that only allows SELL
                results["act"] = self._stage_act_safe_only(target_date, context)
                stages.remove("act")
        # ─────────────────────────────────────────────────────────────────

        # Stage 2: ANALYZE
        if "analyze" in stages:
            results["analyze"] = self._stage_analyze(target_date, context)

        # Stage 3: THINK
        if "think" in stages:
            results["think"] = self._stage_think(target_date, context)

        # Stage 4: DECIDE
        if "decide" in stages:
            results["decide"] = self._stage_decide(target_date, context)

        # Stage 5: ACT
        if "act" in stages:
            results["act"] = self._stage_act(target_date, context)

        # Stage 6: REFLECT
        if "reflect" in stages:
            results["reflect"] = self._stage_reflect(target_date, context)

        # Stage 7: BRIEF
        if "brief" in stages:
            results["brief"] = self._stage_brief(target_date, context)

        logger.info("Agent daily cycle complete", date=str(target_date))

        # ── 落库 LLM 决策日志(llm_call_log): 接入鳄鱼重放(阶段④)的前置 ──
        self._persist_llm_call_log(target_date, results)

        return results

    def _persist_llm_call_log(self, target_date: date, results: dict) -> None:
        """落库鳄鱼(portfolio_2)每日 LLM 决策日志, 供重放引擎回读决策 + 审计。

        记录一次 daily cycle 的完整 LLM 路径:
          - llm_tier / thinking_reasoning: _stage_think 的 LLM 层级与推理输出
          - reasoning: strategist.recommend 的推荐理由(LLM)
          - recommendations_json: 最终决策(规则打分, LLM 仅顾问文本)
          - executed_json: _stage_act 执行结果(盘后自动调度跳过 act 时为 NULL)

        幂等: UNIQUE(date, account) + INSERT OR REPLACE, 同日多次 cycle 最后一次覆盖。

        ⚠ 2026-10-06 **订正原话**「try/except 静默」：它**绝不阻断** daily cycle（这一点不变，
          ⛔ 一个监控不该把被监控的东西弄挂），但**写失败必须可见** ——
          `AI_SELECT_ENABLED` 的 kill switch 注释**逐字**把这条列为它的前置条件未达标的理由之一：
          「写失败只 `logger.debug` = **静默失败**」· ⚠ 而「**未记**」与「**没发生**」在审计里同形。
        ⇒ 改为 `warning`（含 `exc_info`）；⭐ 阻断与否**不变**，变的是**能不能被看见**。
        """
        try:
            import sqlite3 as _sql
            think = results.get("think") or {}
            decide = results.get("decide") or {}
            act = results.get("act") or {}

            recs_payload = decide.get("recommendations") or {}
            recs = recs_payload.get("recommendations", []) if isinstance(recs_payload, dict) else []

            # 只序列化稳定字段, 剔除信号/LLM 里可能夹带的非 JSON 对象
            recs_clean = [
                {k: r.get(k) for k in
                 ("symbol", "direction", "confidence", "reason", "strategy_name", "combined_score")}
                for r in recs if isinstance(r, dict)
            ]

            executed_clean = None
            if isinstance(act, dict) and (act.get("executed") or act.get("trades")):
                executed_clean = {
                    "executed": act.get("executed", 0),
                    "rejected": act.get("rejected", 0),
                    "trades": act.get("trades", []),
                }

            _c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db", timeout=5)
            try:
                _c.execute(
                    "CREATE TABLE IF NOT EXISTS llm_call_log ("
                    "id INTEGER PRIMARY KEY AUTOINCREMENT,"
                    "date TEXT NOT NULL,"
                    "account TEXT NOT NULL,"
                    "llm_tier TEXT,"
                    "thinking_reasoning TEXT,"
                    "reasoning TEXT,"
                    "recommendations_json TEXT,"
                    "executed_json TEXT,"
                    "created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),"
                    "UNIQUE(date, account))"
                )
                _c.execute(
                    "INSERT OR REPLACE INTO llm_call_log "
                    "(date, account, llm_tier, thinking_reasoning, reasoning, "
                    " recommendations_json, executed_json) VALUES (?,?,?,?,?,?,?)",
                    (
                        str(target_date),
                        LLM_CALL_LOG_ACCOUNT,
                        think.get("llm_tier"),
                        (think.get("reasoning") or "")[:2000] or None,
                        (recs_payload.get("reasoning") or "")[:2000] or None,
                        json.dumps(recs_clean, ensure_ascii=False) if recs_clean else None,
                        json.dumps(executed_clean, ensure_ascii=False) if executed_clean else None,
                    ),
                )
                _c.commit()
            finally:
                _c.close()
        except Exception as e:
            # ⚠ 2026-10-06：`debug` → `warning`（+ exc_info）。
            #   ⛔ 仍**不抛**（docstring：「绝不阻断 daily cycle」）—— 变的只是**可见性**。
            logger.warning("llm_call_log persist **failed**（⚠ 本日 LLM 决策日志**未落库**，"
                           "这与「本日没有决策」在审计里同形）: %s", e, exc_info=True)

    def replay_daily_cycle(self, target_date: date) -> dict:
        """重放鳄鱼盘后决策(阶段④): 时点快照 + 确定性规则管线, LLM 与记忆/持仓均 stub。

        与真实盘 `_run_daily_cycle_impl` 的区别:
          - 快照来自 stock_daily(收盘价/涨跌幅), 非 Sina 实时盘口 → 时点数据墙, 无未来函数。
          - regime 走 `_stage_analyze`(内部 `IndexRepo` 按 target_date 截止, 已时点化)。
          - 决策只跑确定性核心 `_generate_signals_from_snapshot` → `strategist.recommend`,
            LLM(顾问文本)临时 stub 掉 → 回退 `_default_reasoning`。
          - 跳过 `_stage_decide` 的 SignalEngine.filter/记忆/持仓/MAB/拥挤/反退化调整——
            它们读「当前」记忆与持仓(非 target_date 时点), 无法重建; 见 driver 残留说明。

        返回 {date, regime, snapshot_stocks, signals, recommendations, degraded}。
        确定性: 同 target_date 多次调用结果一致(无随机、无 LLM、无当前态依赖)。
        """
        context: dict = {}

        # 1. 时点快照: 31 核心股收盘价 + 涨跌幅(percent) + 名称
        snapshot_stocks: list[dict] = []
        try:
            import sqlite3 as _sql
            _qmarks = ",".join("?" * len(self.CORE_SNAPSHOT_SYMBOLS))
            _c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db", timeout=5)
            try:
                _names = dict(_c.execute(
                    f"SELECT code, name FROM stocks WHERE code IN ({_qmarks})",
                    self.CORE_SNAPSHOT_SYMBOLS).fetchall())
                _rows = _c.execute(
                    f"SELECT code, close, change_pct FROM stock_daily "
                    f"WHERE code IN ({_qmarks}) AND date=?",
                    (*self.CORE_SNAPSHOT_SYMBOLS, target_date.isoformat())).fetchall()
            finally:
                _c.close()
            for _code, _close, _chg in _rows:
                if _close is None or _close <= 0:
                    continue
                snapshot_stocks.append({
                    "code": _code,
                    "name": _names.get(_code, _code),
                    "price": float(_close),
                    "change_pct": float(_chg) if _chg is not None else 0.0,
                })
        except Exception as e:
            logger.warning("replay snapshot build failed", error=str(e))

        degraded = len(snapshot_stocks) < 10  # 少于 10 只 → 快照残缺, 降级标注
        context["market_snapshot"] = {"stocks": snapshot_stocks, "indices": []}
        context["safe_mode"] = False

        # 2. 时点 regime(内部按 target_date 截止)
        analysis = self._stage_analyze(target_date, context)
        regime = analysis.get("regime", "RANGING")

        # 3. 确定性核心: 信号生成 → 推荐(LLM 顾问文本 stub)
        signals = self._generate_signals_from_snapshot(context["market_snapshot"], regime)

        recommendations: list[dict] = []
        if signals:
            strat = self.strategist
            saved_llm = strat._llm
            strat._llm = None  # 顾问文本不重跑 LLM
            try:
                rec = strat.recommend(market_context=context, regime=regime, signals=signals)
                recommendations = rec.get("recommendations", [])
            finally:
                strat._llm = saved_llm

        return {
            "date": target_date.isoformat(),
            "regime": regime,
            "snapshot_stocks": len(snapshot_stocks),
            "signals": signals,
            "recommendations": recommendations,
            "degraded": degraded,
        }

    def _stage_observe(self, target_date: date, context: dict) -> dict:
        """Stage 1: Quick market snapshot via Sina with data-freshness sentinel.

        If the latest quote is &gt;120 seconds old, the system enters SAFE MODE:
        - All new BUY orders are frozen
        - Only SELL (closing existing positions) is allowed
        - Safe mode auto-recovers when fresh data returns
        """
        logger.info("Stage: OBSERVE")
        from datetime import datetime as _dt
        result = {"status": "ok", "data_available": False}

        fetch_start = _dt.now()

        try:
            from src.data.sources.sina_client import SinaClient
            sc = SinaClient(cache_enabled=True)

            # ── Data Freshness Sentinel: use cache_enabled=False for a single
            #    probe symbol to test if Sina is actually responding live ──
            live_probe_ok = False
            try:
                sc_probe = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
                probe = sc_probe.get_stock_quotes(["000001"])
                if probe is not None and len(probe) > 0:
                    probe_price = float(probe.iloc[0]["price"])
                    if probe_price > 0:
                        live_probe_ok = True
                        self._last_data_timestamp = _dt.now()
            except Exception:
                pass  # Probe failure → will be detected below

            # Full market snapshot — enough stocks for proper signal generation
            all_symbols = self.CORE_SNAPSHOT_SYMBOLS
            stock_quotes = sc.get_stock_quotes(all_symbols)
            if stock_quotes is not None and len(stock_quotes) > 0:
                # Validate data quality — reject obviously bogus data
                avg_chg = stock_quotes["change_pct"].mean()
                if abs(avg_chg) > 20:
                    logger.warning("Bogus data detected: avg_chg=%.1f%%, using cached", avg_chg)
                    result["status"] = "data_error"
                else:
                    valid = stock_quotes.dropna(subset=["price", "change_pct"])
                    valid = valid[valid["price"] > 0]
                    result["stocks"] = len(valid)
                    result["data_available"] = True
                    # Update timestamp on successful full fetch
                    if live_probe_ok:
                        self._last_data_timestamp = _dt.now()
            else:
                result["data_available"] = False

            # Quick index snapshot
            major_idx = ["000001", "399001", "399006", "000300"]
            idx_quotes = sc.get_index_quotes(major_idx)
            if idx_quotes is not None and len(idx_quotes) > 0:
                result["indices"] = len(idx_quotes)

            # ── DATA FRESHNESS SENTINEL ──────────────────────────────────
            # Skip freshness check on non-trading days (weekends, holidays).
            # Market is closed — no data expected — don't trigger false safe_mode.
            try:
                if not self._calendar.is_trading_day(target_date):
                    logger.debug("Non-trading day: data sentinel sleeping")
                    result["safe_mode_skipped"] = "non_trading_day"
                    # Still propagate safe_mode state if already active
                    context["safe_mode"] = self.safe_mode
                    context["last_data_timestamp"] = self._last_data_timestamp
                    context["market_snapshot"] = {
                        "stocks": stock_quotes.to_dict("records") if stock_quotes is not None and len(stock_quotes) > 0 else [],
                        "indices": idx_quotes.to_dict("records") if idx_quotes is not None and len(idx_quotes) > 0 else [],
                    }
                    return result
            except Exception:
                logger.warning("Calendar check failed, proceeding with normal sentinel check", exc_info=True)

            now = _dt.now()
            data_age = None
            if self._last_data_timestamp is not None:
                data_age = (now - self._last_data_timestamp).total_seconds()

            # Determine freshness: live probe succeeded OR data fetched within 120s
            data_is_fresh = (
                live_probe_ok or
                (self._last_data_timestamp is not None and data_age is not None and data_age < 120)
            )

            if not data_is_fresh:
                age_str = f"{data_age:.0f}s" if data_age else "unknown"
                logger.critical(
                    f"DATA FRESHNESS SENTINEL: data age={age_str} > 120s threshold. "
                    f"Entering SAFE MODE — freezing all new BUY orders."
                )
                self.safe_mode = True
                self._safe_mode_triggered_at = now
                self._global.safe_mode = True  # ★ Propagate to daemon
                result["status"] = "safe_mode"
                result["data_available"] = False
                result["safe_mode_reason"] = f"数据源疑似失效（数据{age_str}未更新），进入安全模式"
            elif self.safe_mode and data_is_fresh:
                # Auto-recover: fresh data is back
                logger.info(
                    f"DATA FRESHNESS SENTINEL: fresh data restored (age={data_age:.0f}s). "
                    f"Exiting SAFE MODE."
                )
                self.safe_mode = False
                self._safe_mode_triggered_at = None
                self._global.safe_mode = False  # ★ Propagate to daemon
                result["status"] = "recovered"
                result["safe_mode_reason"] = "数据恢复，退出安全模式"
            # ─────────────────────────────────────────────────────────────

            # Propagate safe_mode to context for all downstream stages
            context["safe_mode"] = self.safe_mode
            context["last_data_timestamp"] = self._last_data_timestamp

            # Store for later stages
            context["market_snapshot"] = {
                "stocks": stock_quotes.to_dict("records") if stock_quotes is not None and len(stock_quotes) > 0 else [],
                "indices": idx_quotes.to_dict("records") if idx_quotes is not None and len(idx_quotes) > 0 else [],
            }
        except Exception as e:
            logger.warning("Observe snapshot skipped", error=str(e))
            result["status"] = "offline"
            result["note"] = "Working with cached/offline data"
            # Network error = also trigger safe mode
            self.safe_mode = True
            self._safe_mode_triggered_at = _dt.now()
            self._global.safe_mode = True  # ★ Network outage → safe mode
            context["safe_mode"] = True

        return result

    def _stage_analyze(self, target_date: date, context: dict) -> dict:
        """Stage 2: Run analysis engine."""
        logger.info("Stage: ANALYZE")
        result = {}

        from src.data.storage.repositories import IndexRepo, NorthboundRepo

        # 当日市场宽度 (涨跌家数/中位数/微盘/行业) — 09-10 起接进 regime 与简报的独立维度。
        # 全市场一次算好, 供 regime 正交项 + 简报 breadth_line/sector_text 复用, 避免重复查询。
        daily_breadth = None
        try:
            from src.analysis.market_breadth import compute_daily_breadth
            daily_breadth = compute_daily_breadth()
            result["daily_breadth"] = daily_breadth
        except Exception as e:
            logger.warning("Daily breadth compute failed", error=str(e))

        # Regime detection
        try:
            from src.analysis.regime import detect_regime, get_regime_advice, compute_market_breadth
            with IndexRepo() as repo:
                start = target_date - timedelta(days=120)
                daily = repo.get_daily("000001", start, target_date)  # SSE Composite (47 rows, reliable)

            if daily:
                import pandas as pd
                df = pd.DataFrame([{
                    "date": d.date, "close": d.close,
                    "volume": d.volume or 0, "change_pct": d.change_pct or 0,
                } for d in daily])
                regime_result = detect_regime(
                    df, market_breadth=compute_market_breadth(),
                    daily_breadth=daily_breadth["up_down_ratio"] if daily_breadth else None)
                result["regime"] = regime_result["regime"]
                result["regime_confidence"] = regime_result["confidence"]
                result["advice"] = get_regime_advice(regime_result["regime"])
        except Exception as e:
            logger.warning("Regime detection failed", error=str(e))
            result["regime"] = "RANGING"

        # Northbound analysis
        try:
            from src.analysis.northbound_analyzer import analyze_northbound_flow
            with NorthboundRepo() as repo:
                start = target_date - timedelta(days=30)
                flows = repo.get_flow(start, target_date)

            if flows:
                import pandas as pd
                flow_df = pd.DataFrame([{
                    "date": f.date, "net_flow_rmb": f.net_flow_rmb,
                } for f in flows])
                nb_result = analyze_northbound_flow(flow_df)
                result["northbound"] = nb_result
        except Exception as e:
            logger.warning("Northbound analysis failed", error=str(e))

        # Sentiment aggregation
        # ⭐ 账本 `A178`（2026-11-03 · B2）：这里原来是**只传 target_date**
        #   ⇒ `compute_sentiment_from_db` 三个仓储形参全 None ⇒ 三个 `if <repo>:` 全不成立
        #   ⇒ 四个局部量恒 0 ⇒ 合成分**恒为常数**（2026-11-01 实测；本条是唯一调用点）。
        #   现在：① 三个仓储真传；② `price_volume` 那 0.25 权重用现成的
        #   `compute_price_volume_sentiment`（此前全仓零调用点 = 孤儿）从指数日线供数。
        try:
            import pandas as _pd
            from src.analysis.sentiment import (
                compute_sentiment_from_db, compute_price_volume_sentiment,
            )
            from src.data.storage.repositories import (
                IndexRepo, MarginRepo, NewsRepo, NorthboundRepo,
            )

            pv_score = 0.0
            try:
                with IndexRepo() as _ir:
                    _idx = _ir.get_daily("000001", target_date - timedelta(days=30),
                                         target_date)
                if _idx and len(_idx) >= 5:
                    pv_score = compute_price_volume_sentiment(_pd.DataFrame([{
                        "change_pct": d.change_pct or 0.0,
                        "volume": d.volume or 0,
                    } for d in _idx]))
            except Exception as e:
                logger.warning("Price-volume sentiment failed", error=str(e))

            with NewsRepo() as _nr, NorthboundRepo() as _nbr, MarginRepo() as _mr:
                sentiment = compute_sentiment_from_db(
                    news_repo=_nr, northbound_repo=_nbr, margin_repo=_mr,
                    price_volume_score=pv_score, target_date=target_date)
            result["sentiment"] = sentiment
        except Exception as e:
            logger.warning("Sentiment aggregation failed", error=str(e))

        # 极端情绪反向(恐慌/亢奋极值) — 09-04 网格结构性否决后, 作为「下跌敢买」的提醒级信号
        try:
            from src.analysis.panic_extreme import get_panic_extreme
            panic = get_panic_extreme(target_date)
            if panic:
                result["panic_extreme"] = panic
        except Exception as e:
            logger.warning("Panic extreme detection failed", error=str(e))

        context["analysis"] = result
        return result

    def _stage_think(self, target_date: date, context: dict) -> dict:
        """Stage 3: LLM reasoning with accumulated wisdom + past mistake avoidance."""
        logger.info("Stage: THINK")
        result = {}

        analysis = context.get("analysis", {})
        regime = analysis.get("regime", "RANGING")

        # 1. Situational memory retrieval — triggered by market conditions
        try:
            # Always recall regime-relevant memories
            recall_queries = [f"Market regime: {regime}"]

            # Trigger 1: High volatility (ATR > recent average)
            try:
                from src.analysis.technical import compute_atr
                snapshot = context.get("market_snapshot", {})
                idx_data = snapshot.get("indices", [])
                if idx_data and len(idx_data) > 0:
                    import pandas as pd
                    idx_df = pd.DataFrame(idx_data)
                    if len(idx_df) >= 20 and 'close' in idx_df.columns:
                        c = idx_df['close']
                        vol20 = c.pct_change().rolling(20).std().iloc[-1] if len(c)>=20 else 0
                        vol5 = c.pct_change().rolling(5).std().iloc[-1] if len(c)>=5 else 0
                        if vol5 > vol20 * 1.5 and vol20 > 0:
                            recall_queries.append("高波动 + 急跌 + 后续走势")
                            logger.info("High volatility triggered situational recall")
            except Exception:
                pass

            # Trigger 2: Significant drawdown today
            portfolio_snapshot = context.get("portfolio_snapshot", {})
            daily_pnl = portfolio_snapshot.get("daily_pnl_pct", 0)
            if daily_pnl is not None and daily_pnl < -0.02:
                recall_queries.append("单日亏损 + 应对策略 + 是否止损")

            # Execute all recall queries
            all_memories = []
            for query_text in recall_queries[:3]:  # Max 3 queries
                memories = self.memory.recall(query_text, top_k=3, category="trade_decision")
                all_memories.extend(memories)

            # Deduplicate by content
            seen = set()
            unique = []
            for m in all_memories:
                key = m.get("content", "")[:100]
                if key not in seen:
                    seen.add(key)
                    unique.append(m)

            result["memories_retrieved"] = len(unique)
            context["relevant_memories"] = unique
            if len(unique) > 0:
                logger.info("Situational recall: %d unique memories for %d trigger(s)",
                           len(unique), len(recall_queries))
        except Exception as e:
            logger.warning("Memory recall failed", error=str(e))

        # 1b. Retrieve RadarEngine watchlist from previous market close
        try:
            radar_memories = self.memory.recall(
                "RadarEngine盘后扫描关注列表",
                top_k=1,
                category="market_observation",
            )
            if radar_memories:
                radar_content = radar_memories[0].get("content", "")
                result["radar_watchlist"] = radar_content
                context["radar_watchlist"] = radar_content
                logger.info(f"Radar watchlist loaded for LLM consideration")
        except Exception as e:
            logger.debug(f"Radar watchlist retrieval skipped: {e}")
            result["memories_retrieved"] = 0

        # 2. Get accumulated wisdom (never-forget lessons)
        try:
            wisdom = self.memory.get_wisdom(limit=5)
            context["wisdom"] = wisdom
            result["wisdom_loaded"] = len(wisdom)
        except Exception:
            context["wisdom"] = []
            result["wisdom_loaded"] = 0

        # 3. Check for similar past mistakes to avoid
        try:
            warnings = self.memory.avoid_repeat_mistakes(
                f"regime:{regime}"
            )
            context["mistake_warnings"] = warnings
            result["warnings"] = len(warnings)
        except Exception:
            context["mistake_warnings"] = []
            result["warnings"] = 0

        # 4. Weekly consolidation (Friday — only once per day)
        if target_date.weekday() == 4:
            try:
                # Check if already consolidated today
                existing = self.memory.get_recent(limit=20, category="lesson_learned")
                already = any("本周要点" in m.get("content","") and str(target_date) in m.get("date","") for m in existing)
                if not already:
                    from src.agent.llm_router import require_off_peak
                    require_off_peak("weekly_summary")
                    consolidation = self.memory.consolidate_weekly(llm_client=self.llm)
                    result["weekly_consolidation"] = consolidation.get("status", "skipped")
                else:
                    result["weekly_consolidation"] = "already_done"
            except Exception as e:
                logger.warning("Weekly consolidation failed", error=str(e))

        # 5. LLM reasoning — tiered by regime (cost-optimized)
        snapshot = context.get("market_snapshot", {})
        stocks = snapshot.get("stocks", [])
        avg_chg = sum(s.get("change_pct", 0) for s in stocks) / max(len(stocks), 1)

        # Data quality check — bail early on bogus data
        if abs(avg_chg) > 15:
            result["reasoning"] = "市场数据异常，使用缓存数据，按标准策略执行。"
            result["llm_tier"] = "skipped_data_error"
            self._llm_call_count["skipped"] += 1
            context["thinking"] = result
            return result

        # ── Tiered LLM Strategy ──────────────────────────────────────
        # TIER 1 (FULL): STRONG_BULL / STRONG_BEAR → full prompt, 800 tokens
        #   Rationale: trending markets need deep reasoning for entry/exit timing
        # TIER 2 (LIGHT): WEAK_BULL / WEAK_BEAR → short prompt, 300 tokens
        #   Rationale: weak trends benefit from LLM but don't need full depth
        # TIER 3 (SKIP): RANGING → no LLM, strategist voting suffices
        #   Rationale: mean-reversion strategies outperform in choppy markets;
        #   LLM adds noise not signal in sideways conditions
        # ─────────────────────────────────────────────────────────────

        llm_tier = "skipped"
        reasoning = ""

        if regime in ("STRONG_BULL", "STRONG_BEAR"):
            llm_tier = "full"
        elif regime in ("WEAK_BULL", "WEAK_BEAR"):
            llm_tier = "light"
        else:
            llm_tier = "skipped"

        try:
            if llm_tier != "skipped" and self.llm:
                wisdom = self.memory.get_wisdom(limit=15)

                if llm_tier == "full":
                    thinking_prompt = self._build_thinking_prompt(target_date, context)
                    # H1: 全 tier 日给 LLM 工具拉真实数据再推理; 失败回退纯 chat()
                    reasoning = self._thinking_with_tools(thinking_prompt)
                    if not reasoning:
                        reasoning = self.llm.chat(
                            prompt=thinking_prompt,
                            system=_SYSTEM_PROMPT_FULL,
                            temperature=0.3,
                            max_tokens=800,
                            task="orchestrator",   # 账本 A131：落 llm_calls.task（⛔ 不改路由/模型/成本）
                        )
                    self._llm_call_count["full"] += 1
                    # Cost estimate: DeepSeek ~1 CNY/M input, ~2 CNY/M output
                    # Full prompt ~2K tokens → ~0.002 CNY input + ~0.0016 CNY output
                    self._llm_estimated_cost += 0.004

                elif llm_tier == "light":
                    # Light call: shorter prompt with key data only
                    light_prompt = self._build_light_prompt(target_date, context)
                    reasoning = self.llm.chat(
                        prompt=light_prompt,
                        system=_SYSTEM_PROMPT_LIGHT,
                        temperature=0.2,
                        max_tokens=300,
                        task="orchestrator",   # 账本 A131：落 llm_calls.task（⛔ 不改路由/模型/成本）
                    )
                    self._llm_call_count["light"] += 1
                    self._llm_estimated_cost += 0.0015

                # ★ #206（2026-10-14，静默失败片）: full/light tier 的 `chat()` 可能**合法地**
                #   返回空串(见 `llm_client.py:238`「内容为空串 ⇒ 调用方必炸」)。原实现把空
                #   `reasoning` 直接写进简报的「AI分析」⇒ 一段空白(⛔ 不是「LLM 说没话说」)。
                #   ⚠ 只有 tier==skipped 那条分支有默认文案(下面 else), 全/轻 tier 的空响应**原样落库**。
                #   ⇒ 空 ⇒ 与下面 `except` 同路, 用兜底文案 + tier 标 `error`(⛔ 不新增机制)。
                if not (reasoning or "").strip():
                    logger.warning("THINK: LLM 返回空/空白(len=%s) ⇒ 用兜底 reasoning (#206)",
                                   len(reasoning or ""))
                    reasoning, llm_tier = "LLM reasoning unavailable.", "error"
                result["reasoning"] = reasoning
                result["llm_tier"] = llm_tier
                # 记忆写入已移到 _stage_reflect (_remember_daily_review)。
                # 08-27 修: 此处在 _stage_decide **之前**执行, 写出来的"AI分析"结构上
                # 不可能含当日决策与成交 —— 用户实际看到的就是一条只讲行情、不讲
                # 「做了什么、几点做的、为什么」的记忆。且旧实现 reasoning[:200] 会把
                # 内容腰斩在"操作建议2."处, 一天跑两轮(15:05/16:55)还会留下两条基于
                # 不同时点数据、互相矛盾的记录。
            else:
                # Skipped: use strategist-driven default reasoning
                self._llm_call_count["skipped"] += 1
                result["llm_tier"] = "skipped"
                result["reasoning"] = (
                    f"市场{regime}（震荡市），均涨{avg_chg:+.2f}%，"
                    f"跳过LLM直接使用策略师投票结果。"
                    f"震荡市中均值回归策略表现更稳定。"
                )
                logger.info(
                    f"LLM SKIPPED (RANGING market, cost saved ~0.004 CNY). "
                    f"Total saved: {self._llm_call_count['skipped']} calls"
                )
        except Exception as e:
            logger.warning("LLM thinking failed", error=str(e))
            result["reasoning"] = "LLM reasoning unavailable."
            result["llm_tier"] = "error"

        context["thinking"] = result
        return result

    def _tools_enabled(self) -> bool:
        """H1 工具开关: agent.tools.enabled, 默认 True。"""
        try:
            return bool(self._agent_config.get("tools", {}).get("enabled", True))
        except Exception:
            return True

    def _run_tool_loop(self, system: str, user_prompt: str, tools: list[dict],
                       max_rounds: int = 3, max_tool_calls: int = 6) -> dict:
        """工具调用循环: LLM 通过 function-calling 调 tools 拉真实数据, 最后输出文本。

        返回 {"text": str, "tool_calls": [{"name","args","result","error"}], "error": str|None}。
        任何异常/超限都降级为返回已收集内容, 不抛给调用方(主流程不因工具失败中断)。
        """
        from src.agent.tools.registry import get_tool_registry
        from src.agent import tool_result_boundary as _trb
        registry = get_tool_registry()
        # ⭐ 每次工具循环一个 nonce：工具结果是外部数据，必须能被指认出来（防间接注入）。
        nonce = _trb.make_nonce()

        messages: list[dict] = []
        sys_txt = (system + "\n\n" + _trb.boundary_instruction(nonce)) if system \
            else _trb.boundary_instruction(nonce)
        messages.append({"role": "system", "content": sys_txt})
        messages.append({"role": "user", "content": user_prompt})

        executed: list[dict] = []
        final_text = ""
        try:
            for _round in range(max_rounds):
                # 账本 A131：落 llm_calls.task（⛔ 不改路由/模型/成本）
                resp = self.llm.chat_with_tools(messages, tools=tools, max_tokens=800,
                                                task="orchestrator")
                tcs = resp.get("tool_calls") or []
                messages.append({
                    "role": "assistant",
                    "content": resp.get("content"),
                    "tool_calls": _encode_tool_calls(tcs),
                })
                if not tcs:
                    final_text = resp.get("content") or ""
                    break
                for tc in tcs:
                    if len(executed) >= max_tool_calls:
                        break
                    name = tc.get("name", "")
                    args = tc.get("arguments", {})
                    out = registry.execute(name, args)
                    executed.append({
                        "name": name, "args": args,
                        "result": out.get("result") if out.get("ok") else None,
                        "error": out.get("error"),
                    })
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc.get("id", ""),
                        # ⭐ 2026-10-22：不再原样 json.dumps —— 工具结果是**外部数据**，
                        #   包进带 nonce 的边界，数据里的伪造闭合符打不断块（自检 7/7，含负控）。
                        "content": _trb.wrap_tool_result(
                            name, _trb.dumps_tool_out(out), nonce),
                    })
                if len(executed) >= max_tool_calls and not final_text:
                    break
            # 已调工具但无最终文本 → 追加一轮强制总结(不带工具)
            if not final_text and executed:
                messages.append({"role": "user",
                                 "content": "请基于以上工具查询结果, 给出最终分析结论(中文, 200字内)。"})
                try:
                    # 账本 A131：落 llm_calls.task（⛔ 不改路由/模型/成本）
                    resp = self.llm.chat_with_tools(messages, tools=None, max_tokens=800,
                                                    task="orchestrator")
                    final_text = resp.get("content") or ""
                except Exception:
                    pass
            return {"text": final_text, "tool_calls": executed, "error": None}
        except Exception as e:
            logger.warning("tool loop failed: %s", e)
            return {"text": final_text, "tool_calls": executed, "error": str(e)}

    def _thinking_with_tools(self, thinking_prompt: str) -> str:
        """H1: 全 tier 日给 thinking LLM 工具拉真实数据(问财资讯/行情/持仓/知识图谱)。

        成功返回工具增强后的推理文本; 失败/关闭返回空串(调用方回退纯 chat())。
        """
        if not self._tools_enabled():
            return ""
        try:
            from src.agent.tools.registry import get_tool_registry
            tools = get_tool_registry().schemas(subset=[
                "search_iwencai", "query_market_data", "get_portfolio_status",
                "get_stock_industry", "get_industry_stocks",
            ])
            out = self._run_tool_loop(system=_SYSTEM_PROMPT_FULL, user_prompt=thinking_prompt,
                                      tools=tools, max_rounds=2, max_tool_calls=4)
            return out.get("text", "")
        except Exception:
            return ""

    def _stage_ai_select(self, context: dict, regime: str) -> list[dict]:
        """H1: 问财 AI 选股信号源(仅全 tier 日调用)。

        让 LLM 调 query_iwencai_stocks(需 IWENCAI_API_KEY, 无 key 优雅返回空)找候选股,
        可搭配 search_iwencai/get_industry_stocks 补上下文。返回 ai_select BUY 信号列表。
        """
        try:
            from src.agent.tools.registry import get_tool_registry
            tools = get_tool_registry().schemas(subset=[
                "query_iwencai_stocks", "search_iwencai",
                "get_industry_stocks", "get_stock_industry",
            ])
            prompt = (
                f"当前市场状态: {regime}。\n"
                "请用工具 query_iwencai_stocks 找出适合当前市场的候选股票"
                "(如「当前强势板块龙头」「低估值高股息股」), 最多调用 2 次。\n"
                "可先用 search_iwencai 搜热点, 或 get_industry_stocks 补行业成分。\n"
                "工具返回空(未配置 key)时直接说「无候选」。"
            )
            out = self._run_tool_loop(system=_SYSTEM_PROMPT_TOOLS, user_prompt=prompt,
                                      tools=tools, max_rounds=3, max_tool_calls=4)
            # ⭐⭐ 2026-09-29 `A52` Step 1：**把 LLM 的输出送事实核查，不过就整批拒绝** ✓
            #  ⚠ 判据（外部复核给的，⛔ 不改）：⭐ **喂编造代码 ⇒ 必须在 LLM 路径变红** ✓
            #  ⚠ 只取【代码类】警告当拒绝理由（⭐ 判据窄 = 假阳性少）：
            #     ⭐ `无效代码: …`（编造）· ⭐ `代码核查未能执行: …`（⚠ **没检查 ≠ 通过**）✓
            #  ⚠ 不传 target_date ⇒ ⭐ 新鲜度那一关**不做**，⚠ **但必须显式记 `not_requested`** ✓
            _reject = []
            try:
                _fc_text = json.dumps(out, ensure_ascii=False, default=str)
                _validated, _warnings = self.fact_checker.check(_fc_text)
                _reject = [w for w in (_warnings or [])
                           if w.startswith("无效代码") or w.startswith("代码核查未能执行")]
            except Exception as _e:                      # ⚠ ⛔ 不许静默：核查失败也拒
                _reject = ["代码核查未能执行: %s（⚠ 这不是「通过」）" % type(_e).__name__]
            if _reject:
                raise FactCheckRejected({
                    "empty_reason": "fact_check_all_rejected",
                    "freshness": "not_requested",
                    "warnings": _reject,
                    "regime": regime,
                })
            candidates: list[dict] = []
            seen: set[str] = set()
            for tc in out.get("tool_calls", []):
                if tc.get("name") != "query_iwencai_stocks":
                    continue
                result = tc.get("result") or []
                if not isinstance(result, list):
                    continue
                for st in result:
                    if not isinstance(st, dict):
                        continue
                    code = str(st.get("code", "") or "").zfill(6)
                    if not code or code == "000000" or code in seen:
                        continue
                    seen.add(code)
                    candidates.append(st)
            signals: list[dict] = []
            for st in candidates[:6]:
                code = str(st.get("code", "") or "").zfill(6)
                name = str(st.get("name", "") or code)
                chg = st.get("change_pct", "")
                signals.append({
                    "symbol": code, "name": name,
                    "direction": "BUY", "strategy_name": "ai_select",
                    "confidence": AI_SELECT_FALLBACK_SCORE, "source": "llm_tool",
                    # ⚠ 标源：让下游/探针能区分「LLM 赋分」与「兜底常量」（D2 的硬前置）
                    "score_source": AI_SELECT_FALLBACK_TAG,
                    # ⭐ 2026-10-16: 标**实际产源**(问财/妙想) —— ⛔ 别让运维侧看着「问财」
                    #   却其实是妙想的回落命中(两者在数据里同形, 只能靠这个标签分).
                    "reason": f"🤖{st.get('source_label') or '问财'}AI选股[{chg}]",
                    "combined_score": AI_SELECT_FALLBACK_SCORE,
                })
            # ⚠ 审计日志（用户 09-23 明文要求「输出实际值」）：把**实际用的分数与来源**落日志。
            #   ⚠ 用 info 不用 warning：这是**已知兜底**，不是异常 —— 但必须**可见**，
            #     否则「LLM 赋分」与「兜底」在运维侧又一次不可区分。
            if signals:
                logger.info(
                    "ai_select: %d 只候选, score=%.3f, source=%s（⚠ 兜底常量, 非 LLM 评分）",
                    len(signals), AI_SELECT_FALLBACK_SCORE, AI_SELECT_FALLBACK_TAG)
            return signals
        except FactCheckRejected:
            # ⚠⚠ 2026-09-29 `A52` Step 1 —— **硬条件 ②：⛔ 不准吞** ✓
            #   ⚠ **这条是被测试抓出来的，不是我想出来的**：本函数**自己**的宽 `except`
            #     会先把它抓走 ⇒ ⭐ **异常在【本函数内】就被吃掉，根本到不了调用点**
            #     ⇒ ⚠ 那正是外部复核列的**恒真路径 #5**（「宽 except 吞掉具名异常 ⇒
            #     不崩、不记录、继续跑，**等于不存在**」）✓
            raise
        except Exception as e:
            logger.warning("ai_select failed: %s", e)
            return []

    def _emit_decision_proposals(self, target_date: date, recs: list[dict]) -> None:
        """Write ``DecisionProposed`` events for the decide-stage recommendations.

        Flag-gated: ``AGENT_LEDGER_ENABLED`` defaults to False. When off this is
        a no-op; when on it only writes events (never places an order).
        """
        try:
            from src.agent import agent_flags as _flags
            if not _flags.AGENT_LEDGER_ENABLED:
                return
            from src.agent import decision_ledger as _dl
            from src.agent import pit_snapshot as _ps
            from src.agent import proposal_builder as _pb

            conn = _dl.connect()
            _dl.init_schema(conn)
            _ps.init_schema(conn)
            now = _dl.utc_now()
            for rec in recs[:20]:
                symbol = str(rec.get("symbol", "") or "")
                if not symbol:
                    continue
                side = str(rec.get("direction", "HOLD") or "HOLD")
                event_time = f"{target_date.isoformat()}T15:00:00+08:00"
                snap_id = _ps.register_data_snapshot(
                    conn, "orchestrator_decide", event_time,
                    f"decision:{target_date}:{symbol}:{side}", now=now,
                )
                _pb.propose(
                    conn, account="portfolio_2", stage="decide",
                    symbol=symbol, intent=side,
                    hypothesis=str(rec.get("reason", ""))[:500],
                    confidence=float(rec.get("confidence", 0.5) or 0.5),
                    confidence_source=str(rec.get("confidence_source", "rule")),
                    snapshot_id=snap_id,
                )
            conn.close()
        except Exception:
            logger.exception("emit decision proposals failed")

    def _stage_decide(self, target_date: date, context: dict) -> dict:
        """Stage 4: Generate trading decisions with learning from past outcomes."""
        logger.info("Stage: DECIDE")
        result = {}

        analysis = context.get("analysis", {})
        regime = analysis.get("regime", "RANGING")
        market_snapshot = context.get("market_snapshot", {})

        # Build signals from real-time market data if available
        signals = context.get("signals", [])
        if not signals and market_snapshot:
            signals = self._generate_signals_from_snapshot(market_snapshot, regime)

        # Run through SignalEngine's 4-layer pipeline (position limits, crowding, wisdom, history)
        try:
            from src.agent.signal_engine import SignalEngine
            engine = SignalEngine(account_size="small")
            filter_context = {
                "wisdom": context.get("wisdom", []),
                "recent_outcomes": self._get_recent_trade_outcomes(days=7),
            }
            signals = engine.filter(signals, filter_context)
            logger.info("SignalEngine filter: %d → %d signals", len(context.get("signals", signals)), len(signals))
        except Exception:
            pass  # SignalEngine is optional enhancement

        # Apply learning + wisdom + position diversity
        try:
            recent_outcomes = self._get_recent_trade_outcomes(days=7)
            # Load wisdom to influence signals
            wisdom = self.memory.get_wisdom(limit=10)
            wisdom_text = " ".join(wisdom) if wisdom else ""
            # Check current positions across BOTH accounts
            from src.simulation.portfolio import PaperPortfolio
            held_symbols = {}
            for pf_name in ["main_paper", "portfolio_2"]:
                try:
                    with PaperPortfolio(name=pf_name) as pf:
                        for p in pf.get_active_positions():
                            existing_pct = held_symbols.get(p.symbol, 0)
                            new_pct = (p.market_value or 0) / (pf.total_value or 1)
                            held_symbols[p.symbol] = max(existing_pct, new_pct)
                except Exception:
                    pass
            for sig in signals:
                sym = sig.get("symbol", "")
                # ── MEDIUM FIX #14: Ordered adjustments with position-limit final override ──
                # Step 1: Position limit — HARD KILL (0 confidence, cannot be resurrected)
                if held_symbols.get(sym, 0) > 0.20:
                    sig["confidence"] = 0
                    sig["reason"] = sig.get("reason", "") + " [仓位超限]"
                    continue  # Skip further adjustments for killed signals
                # Step 2: History-based adjustment
                if sym in recent_outcomes:
                    outcome = recent_outcomes[sym]
                    if outcome.get("avg_pnl_pct", 0) < -2:
                        sig["confidence"] = max(0.1, sig.get("confidence", 0.5) - 0.3)
                        sig["reason"] = sig.get("reason", "") + f" [亏损{outcome['avg_pnl_pct']:.1f}%降权]"
                    elif outcome.get("avg_pnl_pct", 0) > 2:
                        sig["confidence"] = min(0.85, sig.get("confidence", 0.5) + 0.1)
                # Wisdom-based adjustment
                # 修 08-21: 原用 w[:10] in sig_reason 对中文无空格长文本几乎永不命中。
                # 改为按股票代码匹配——wisdom 叙事点名该股时才有指导意义。
                if wisdom_text and sym and sym in wisdom_text:
                    sig["confidence"] = min(0.9, sig.get("confidence", 0.5) + 0.03)
                # Cap confidence
                sig["confidence"] = min(0.90, max(0.05, sig.get("confidence", 0.5)))
        except Exception:
            pass

        # MAB + Crowding integration (advanced framework)
        try:
            from src.agent.advanced_framework import CrowdingMonitor
            # Check signal crowding
            crowding = CrowdingMonitor.check_crowding(
                signals, [{"symbol": s.get("symbol",""), "value": 0} for s in signals[:20]]
            )
            if crowding["warnings"]:
                for sig in signals:
                    sym = sig.get("symbol", "")
                    if any(sym in str(c) for c in crowding["crowded_symbols"]):
                        sig["confidence"] = min(sig.get("confidence", 0.5), 0.35)
                        sig["reason"] = sig.get("reason", "") + " [拥挤]"
        except Exception:
            pass

        # Anti-degradation: confidence penalty check (机制3)
        try:
            from src.simulation.dual_portfolio import DualPortfolioManager
            dpm = DualPortfolioManager()
            # Count recent wins (only from trade_decision entries)
            recent = self.memory.get_recent(limit=10, category="trade_decision")
            consecutive_wins = 0
            for m in recent:
                outcome = m.get("outcome", "")
                content = m.get("content", "")
                # 修 08-21: 原找英文 " correct"/"incorrect", 实际 outcome 是
                # pending/profitable/loss、中文「正确/错误」在 content → 恒为 neutral。
                is_correct = (outcome in ("profitable", "correct", "正确") or
                              "正确" in content)
                is_incorrect = (outcome in ("loss", "wrong", "incorrect", "错误") or
                                "错误" in content)
                if is_correct and not is_incorrect:
                    consecutive_wins += 1
                elif is_incorrect:
                    break  # Stop counting on first loss
                # else: neutral outcome, don't break but don't count
            for sig in signals:
                conf = sig.get("confidence", 0.5)
                adj_conf, warning = dpm.apply_confidence_penalty(conf, consecutive_wins)
                if warning:
                    sig["confidence"] = adj_conf
                    sig["reason"] = (sig.get("reason", "") + f" [{warning[:50]}]")
        except Exception:
            pass

        # H1: 问财 AI 选股信号源(仅全 tier 日) — 低置信候选, 交策略师投票
        # ⚠ 2026-09-21: 前置 `AI_SELECT_ENABLED`（**默认 False**，见文件顶部常量注释）。
        #   原实现只靠 `regime` + 一个**恰好没配的 API key** 兜着 —— 那是巧合不是设计。
        # ⭐ `A52` Step 1：**当天已阻断过 ⇒ 本次不再调用**（⚠ 硬条件 ④：
        #   前面拒过一次，后面的调用必须先查那道 gate，⛔ 不是每次都重新问一遍）✓
        if (AI_SELECT_ENABLED and regime in ("STRONG_BULL", "STRONG_BEAR")
                and self._tools_enabled()
                # ⭐ 2026-09-29：判据落 DB（跨重启）—— ⚠ 内存 set 只作**同进程内的 fast-path**
                and str(target_date) not in self._ai_select_blocked_dates
                and not self._ai_select_blocked_today(target_date)):
            try:
                ai_sigs = self._stage_ai_select(context, regime)
                if ai_sigs:
                    signals = (signals or []) + ai_sigs
                    result["ai_select_count"] = len(ai_sigs)
                    logger.info("问财AI选股: %d 候选信号", len(ai_sigs))
            except FactCheckRejected as _fcr:
                # ⭐⭐ 2026-09-29 `A52` Step 1：**三件事，一件都不能少**（外部复核硬条件 ③）
                #   ⚠ **必须写在通用 `except` 之前** —— 否则被它吞掉（硬条件 ①②）✓
                _p = _fcr.payload
                self._ai_select_blocked_dates.add(str(target_date))     # ⭐ 当天 gate（②）—— 进程内
                # ⭐ 2026-09-29：**同时落 DB** ⇒ ⭐ **重启后仍然拦住**（⚠ 而原文自己写着
                #   「本处为实例级，DB 化是下一笔」⇒ 本笔就是那一笔）✓
                self._mark_ai_select_blocked(target_date, "; ".join(_p["warnings"])[:300])
                result["ai_select_fact_check_blocked"] = _p["empty_reason"]
                result["ai_select_fact_check_reason"] = "; ".join(_p["warnings"])[:300]
                result["ai_select_freshness"] = _p["freshness"]         # ⚠ 未检查也要显式记
                result["ai_select_count"] = 0
                logger.warning(                                          # ⭐ 落日志（①）
                    "ai_select **整批拒绝**（事实核查未过）⇒ 本日阻断: %s"
                    "（⚠ 这与「今天没候选」是**两件不同的事**）", _p["warnings"])
            except Exception as e:
                logger.warning("ai_select wiring failed: %s", e)

        # === Deep Thinking: evaluate FINAL recommendations, not raw signals ===
        # (Raw signals don't have per-stock context needed for accurate evaluation)

        # Get recommendations from strategist
        recommendations = self.strategist.recommend(
            market_context=context,
            regime=regime,
            signals=signals,
        )
        result["recommendations"] = recommendations
        result["signal_count"] = len(recommendations.get("recommendations", []))

        # Store decision in memory with reasoning for better reflection
        try:
            recs = recommendations.get("recommendations", [])
            decision_lines = []
            for r in recs[:5]:
                sym = r.get("symbol", "?")
                direction = r.get("direction", "?")
                strategy = r.get("strategy_name", "?")
                reason = r.get("reason", "")[:100]
                conf = r.get("confidence", 0)
                decision_lines.append(
                    f"{direction} {sym} {strategy} | 置信度:{conf:.0%} | {reason}")
            content = f"Regime: {regime}. {len(recs)} signals.\n" + "\n".join(decision_lines)
            # 市场状态摘要(非交易决策)——标 trade_decision 会被 _get_recent_trade_outcomes/
            # accumulate_experience 误读，内嵌的 BUY/SELL 符号会与个股决策记录重复计数
            self.memory.smart_remember(
                category="market_observation",
                content=content[:500],
                context=json.dumps({"regime": regime, "signal_count": len(recs)}, ensure_ascii=False),
                outcome="pending",
                importance=0.5,
                date=target_date.isoformat(),
            )
        except Exception:
            pass

        # ⭐ agent 控制面：flag 关闭时零行为；打开时只写决策事件，不下单。
        self._emit_decision_proposals(
            target_date, recommendations.get("recommendations", []))

        context["decisions"] = result
        return result

    def _ai_select_blocked_today(self, target_date: date) -> bool:
        """今日 ai_select 是否已因【事实核查未过】被整批阻断过（**跨进程/重启生效**）。

        ## ⭐ 为什么必须是 DB 而不是内存（本方法的全部理由）

        `A52` Step 1 的硬条件逐字要求「当天已阻断过 ⇒ 本次不再调用」，而
        ⚠ **原实现是实例级 `set`**（那一版自己的注释也写着「DB 化是下一笔」）⇒
        ⭐ **它在进程重启后归零**。⚠ 本仓**每天 08:00 有计划重启** + watchdog 也会重启
        ⇒ ⭐ **阻断若发生在 08:00 之后，重启后就被忘掉 ⇒ 当天还会再问一遍** ——
        ⛔ **那正是这道 gate 要防的事** ✓

        先例（照抄形状，⛔ 不另发明）：`_safe_reduction_already_done`，其 docstring 逐字
        「用 DB(而非内存 `global_state`)判定，**因为 `global_state` 在进程重启后归零**」✓

        ⚠ 判据落在**已有的** `gate_rejections` 表（⛔ 不新建表）：`gate='fact_check'` 一行即代表
        「该日整批被阻」⇒ ⭐ **语义正好对上那张表的用途**（闸拒了什么）✓
        """
        try:
            import sqlite3 as _sql
            from src.utils.config_loader import get_data_dir   # ⭐ 权威取法（daemon 同款）
            _c = _sql.connect(str(get_data_dir() / "database" / "market_data.db"))
            try:
                row = _c.execute(
                    "SELECT 1 FROM gate_rejections "
                    "WHERE gate = 'fact_check' AND date = ? LIMIT 1",
                    (str(target_date),),
                ).fetchone()
            finally:
                _c.close()          # ⚠ 无论成败都关 —— ⛔ 不把连接留在异常路径上
            return row is not None
        except Exception as e:
            # ⚠ 查不到 ⇒ 按【未阻断】处理（与先例同向：宁可多问一次，⛔ 不假装已阻断）
            #   ⭐ 但必须【出声】—— 静默降级正是本仓反复吃亏的形状
            logger.warning("ai_select blocked-today 查询失败（按未阻断处理）: %s", e)
            return False

    def _mark_ai_select_blocked(self, target_date: date, reason: str) -> None:
        """把「本日整批被阻」落一行进 `gate_rejections`（⚠ 让 `_ai_select_blocked_today` 跨重启可见）。

        ⚠ **写失败 ⛔ 绝不阻断**（同族：`trading_daemon._record_trade_memory` 的
        「失败静默不阻断撮合」）—— ⭐ 但**必须出声**（⛔ 不静默）✓
        ⚠ 短事务、⛔ 不跨网络、⛔ 不碰别的列 —— 本仓明训：**长事务跨网络 I/O 会饿死写者** ✓
        """
        try:
            import sqlite3 as _sql
            from datetime import datetime as _dt
            from src.utils.config_loader import get_data_dir   # ⭐ 权威取法（daemon 同款）
            _c = _sql.connect(str(get_data_dir() / "database" / "market_data.db"), timeout=10)
            try:
                _c.execute(
                    "INSERT INTO gate_rejections"
                    "(date, symbol, portfolio, signal_type, gate, verdict, reason, "
                    " signal_id, created_at, strategy_name, price, confidence) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (str(target_date), "", "", "AI_SELECT", "fact_check", "reject",
                     (reason or "")[:500], None, _dt.now().isoformat(), "ai_select", 0.0, 0.0),
                )
                _c.commit()
            finally:
                _c.close()
        except Exception as e:
            # ⚠ 写不进去 ⇒ 本进程内仍然靠 `_ai_select_blocked_dates` 兜着（内存 fast-path）
            #   ⇒ ⭐ **本日的阻断不会失效，只是【重启后】会失效** ⇒ 如实告警 ✓
            logger.warning("ai_select 阻断标记写库失败（本进程内仍生效，⚠ 重启后会失效）: %s", e)

    def _safe_reduction_already_done(self, target_date: date) -> bool:
        """今日是否已执行过 SAFE MODE 减仓(持久化于 sim_orders, 跨进程/重启生效)。

        动机: 同一交易日可能被多次进入 ACT —— web_server 重启触发 catch-up 补跑 +
        计划任务各跑一遍收盘全流程, 都会在 safe_mode 下走减仓分支。若无闸门, 会重复减 20%。
        用 DB(而非内存 global_state)判定, 因为 global_state 在进程重启后归零。
        """
        try:
            import sqlite3 as _sql
            _c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            row = _c.execute(
                "SELECT 1 FROM sim_orders "
                "WHERE notes LIKE 'SAFE MODE Day%' AND date(placed_at) = date(?) "
                "LIMIT 1",
                (str(target_date),),
            ).fetchone()
            _c.close()
            return row is not None
        except Exception:
            return False

    def _stage_act_safe_only(self, target_date: date, context: dict) -> dict:
        """Safe-mode ACT: freeze new BUY, gradual reduction only if prolonged.

        Day 1: Block all new positions. Do NOT liquidate — brief outages happen.
        Day 2+: If safe_mode persists >1 trading day, reduce 20% of positions
                per cycle. Full liquidation only after 5+ days of no data.
        """
        from datetime import datetime as _dt
        logger.critical("Stage: ACT (SAFE MODE — BUY frozen, gradual reduction only)")

        result = {"executed": 0, "rejected": 0, "trades": [], "safe_mode": True,
                  "action": "freeze_only"}

        # 触发后第几个交易日(Day 1 = 触发日), 用含首尾的 trading_days_count 直接得到 1-based 天数。
        # 08-25 前误写 count_trading_days(方法不存在) → AttributeError 被 except 静默接住
        # → 回退日历天数, 导致标签恒 "DayN"=日历天数(非交易日)。现已改用正确方法名。
        days_in_safe = 0
        if self._safe_mode_triggered_at:
            try:
                cal = getattr(self, '_calendar', None)
                if cal and hasattr(cal, 'trading_days_count'):
                    days_in_safe = max(1, cal.trading_days_count(
                        self._safe_mode_triggered_at.date(), _dt.now().date()))
                else:
                    # Fallback: 无交易日历时用日历天数近似(触发日=Day1)
                    days_in_safe = max(1, (_dt.now() - self._safe_mode_triggered_at).days + 1)
            except Exception:
                days_in_safe = max(1, (_dt.now() - self._safe_mode_triggered_at).days + 1)
        result["safe_mode_days"] = days_in_safe

        # Day 1: Freeze only, no liquidation (days_in_safe=1 = 触发当日)
        if days_in_safe < 2:
            logger.info("SAFE MODE Day 1: freezing new BUY only, no forced sells")
            result["action"] = "freeze_only"
            context["actions"] = result
            return result

        # Day 2-4: Gradual 20% reduction per cycle (days_in_safe=2..4)
        if days_in_safe < 5:
            reduction_pct = 0.20
            logger.info(f"SAFE MODE Day {days_in_safe}: gradual {reduction_pct:.0%} reduction")
        else:
            # Day 5+: Full liquidation
            reduction_pct = 1.0
            logger.critical(f"SAFE MODE Day {days_in_safe}: FULL liquidation triggered")

        # 每交易日闸门: 当日已减仓则跳过(防止同日多进程/重启重复减 20%)
        if self._safe_reduction_already_done(target_date):
            logger.info(
                f"SAFE MODE Day{days_in_safe}: 今日({target_date})已减仓, 跳过重复减仓")
            result["action"] = "already_reduced_today"
            context["actions"] = result
            return result

        try:
            from src.simulation.portfolio import PaperPortfolio
            from src.simulation.paper_broker import PaperBroker
            from src.simulation.fee_calculator import calculate_total_fee
            from src.data.sources.sina_client import SinaClient

            sc = SinaClient(cache_enabled=True)

            for pf_name in ["main_paper", "portfolio_2"]:
                try:
                    with PaperPortfolio(name=pf_name) as portfolio:
                        positions = portfolio.get_active_positions()
                        if not positions:
                            continue

                        symbols = [p.symbol for p in positions if (p.available_qty or 0) >= 100]
                        if not symbols:
                            continue

                        quotes = sc.get_stock_quotes(symbols)
                        if quotes is None or len(quotes) == 0:
                            continue
                        # process_pending_orders(ORM 路径) 要求 dict 形 price_map
                        # {symbol:{"open","close","pre_close","limit_up","limit_down","is_st"}},
                        # 此前传 float → _get_fill_price 里 .get() 抛 AttributeError → 熔断减仓全被 REJECT
                        price_map = {}
                        for _, r in quotes.iterrows():
                            _code = str(r["code"])
                            _price = float(r["price"])
                            _pre_close = float(r.get("prev_close", _price))
                            from src.simulation.constraints import _detect_market_from_symbol, check_price_limit
                            _market = _detect_market_from_symbol(_code)
                            try:
                                import sqlite3 as _sql
                                _c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
                                _st = _c.execute("SELECT name FROM stocks WHERE code=?", (_code,)).fetchone()
                                _c.close()
                                _is_st = 1 if _st and is_st_name(_st[0]) else 0
                            except Exception:
                                _is_st = 0
                            _limits = check_price_limit(_code, _price, _pre_close, _market, _is_st)
                            price_map[_code] = {
                                "open": float(r.get("open", _price)),
                                "close": _price, "pre_close": _pre_close,
                                "high": float(r.get("high", _price)),
                                "low": float(r.get("low", _price)),
                                "limit_up": _limits["limit_up_price"],
                                "limit_down": _limits["limit_down_price"],
                                "is_st": _is_st,
                            }

                        broker = PaperBroker(portfolio)

                        for pos in positions:
                            symbol = pos.symbol
                            available = pos.available_qty or 0
                            if available < 100:
                                continue
                            current_price = price_map.get(symbol, {}).get("close", 0)
                            if current_price <= 0:
                                continue

                            # Sell only the reduction_pct portion
                            sell_qty = int(available * reduction_pct / 100) * 100
                            if sell_qty < 100:
                                continue

                            sell_amount = current_price * sell_qty
                            fees = calculate_total_fee(sell_amount, symbol, "SELL")
                            order_result = broker.place_order(
                                symbol=symbol, direction="SELL", quantity=sell_qty,
                                order_type="LIMIT",
                                limit_price=round(current_price * 0.995, 2),
                                notes=f"SAFE MODE Day{days_in_safe}: {reduction_pct:.0%} gradual reduction",
                            )

                            if order_result.get("success"):
                                result["executed"] += 1
                                result["trades"].append({
                                    "symbol": symbol, "direction": "SELL",
                                    "quantity": sell_qty, "price": current_price,
                                    "reason": f"SAFE MODE Day{days_in_safe} 分批减仓{reduction_pct:.0%}",
                                })

                        if result["executed"] > 0:
                            broker.process_pending_orders(target_date, price_map, skip_slippage=True)
                            portfolio.take_snapshot(target_date)

                except Exception as e:
                    logger.warning(f"Safe-mode reduction failed for {pf_name}: {e}")
                    continue

            result["action"] = f"reduced_{reduction_pct:.0%}"
            logger.info("Safe-mode ACT complete", executed=result["executed"],
                        days_in_safe=days_in_safe, action=result["action"])
        except Exception as e:
            logger.error("Safe-mode ACT failed", error=str(e))
            result["error"] = str(e)

        context["actions"] = result
        return result

    def _stage_act(self, target_date: date, context: dict) -> dict:
        """Stage 5: Execute paper trades with realistic A-share constraints."""
        logger.info("Stage: ACT")
        result = {"executed": 0, "rejected": 0, "trades": []}

        decisions = context.get("decisions", {})
        recommendations = decisions.get("recommendations", {}).get("recommendations", [])

        if not recommendations:
            context["actions"] = result
            return result

        try:
            from src.simulation.portfolio import PaperPortfolio
            from src.simulation.paper_broker import PaperBroker
            from src.simulation.constraints import (
                check_t1_constraint, check_price_limit,
                check_circuit_breaker, check_board_lot, check_st_stock,
            )
            from src.simulation.fee_calculator import calculate_total_fee
            from src.data.sources.sina_client import SinaClient
            from src.data.storage.database import get_session
            from src.data.storage.models import Stock

            # Iron Rule #4: cross-account anti-hedging check
            try:
                from src.simulation.dual_portfolio import DualPortfolioManager
                dpm = DualPortfolioManager()
                # Check all signal pairs against current holdings for hedging
                for i, s1 in enumerate(recommendations[:3]):
                    for s2 in recommendations[i+1:4]:
                        if not dpm.check_anti_hedging(s1, s2):
                            logger.warning("ANTI-HEDGING BLOCKED: %s %s vs %s %s",
                                         s1.get("symbol"), s1.get("direction"),
                                         s2.get("symbol"), s2.get("direction"))
            except Exception:
                pass  # Anti-hedging is non-blocking on error

            with PaperPortfolio(name="main_paper", initial_capital=50_000) as portfolio:
                broker = PaperBroker(portfolio)

                # Get real-time prices (filter empty symbols)
                symbols = list({r["symbol"] for r in recommendations[:5] if r.get("symbol")})
                sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
                quotes = sc.get_stock_quotes(symbols) if symbols else None

                # Lookup names using portfolio's own session (avoid session conflict)
                name_map = {}
                for sym in symbols:
                    st = portfolio._session.get(Stock, sym)
                    name_map[sym] = st.name if st else sym

                price_map = {}
                if quotes is not None and len(quotes) > 0:
                    for _, row in quotes.iterrows():
                        code = str(row["code"])
                        price = float(row["price"])
                        pre_close = float(row.get("prev_close", price))
                        # 用 constraints.check_price_limit 统一计算涨跌停(处理创业板/科创板/北交所/ST, 修正此前 ETF 误判)
                        from src.simulation.constraints import _detect_market_from_symbol, check_price_limit
                        market = _detect_market_from_symbol(code)
                        try:
                            import sqlite3 as _sql
                            _c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
                            _st = _c.execute("SELECT name FROM stocks WHERE code=?", (code,)).fetchone()
                            _c.close()
                            is_st_val = 1 if _st and is_st_name(_st[0]) else 0
                        except Exception:
                            is_st_val = 0
                        _limits = check_price_limit(code, price, pre_close, market, is_st_val)
                        price_map[code] = {
                            "open": float(row.get("open", price)),
                            "close": price, "pre_close": pre_close,
                            "high": float(row.get("high", price)),
                            "low": float(row.get("low", price)),
                            "limit_up": _limits["limit_up_price"],
                            "limit_down": _limits["limit_down_price"],
                            "is_st": is_st_val,
                        }

                # Retail risk management
                total_value = portfolio.total_value
                if total_value < 100_000:
                    max_single = total_value * 0.25  # 小资金放宽到25% (1手最低限制)
                    min_lots = 1
                else:
                    max_single = total_value * 0.15
                    min_lots = 1
                max_total_invested = total_value * 0.70  # 留30%现金
                daily_trades = 0
                max_daily = 5

                # Cross-validation: advisory only, does NOT block execution
                try:
                    from src.agent.fact_checker import FactChecker
                    fc = FactChecker()
                    for rec in recommendations[:5]:
                        validated = fc.cross_validate_signal(rec)
                        cv = validated.get("cross_validation", {})
                        if cv.get("concerns"):
                            rec["cross_validation_notes"] = str(cv.get("concerns", []))
                except Exception:
                    pass

                # Execute each recommendation with realistic checks
                for rec in recommendations[:5]:
                    if daily_trades >= max_daily:
                        break

                    symbol = rec.get("symbol", "")
                    direction = rec.get("direction", "BUY")
                    confidence = rec.get("confidence", 0.5)

                    if self.safe_mode and direction == "BUY":
                        result["rejected"] += 1
                        continue

                    # ── 盘后保护: 15:05 后严禁 BUY ──
                    # (时序竞态: run_daily_cycle 可能在 15:04:59 进入, 此时跳过 ACT
                    #  的检查通过; 但 observe/analyze/think/decide 耗时后, ACT 实际
                    #  执行时已过 15:05。故在每个 BUY 下单前再查一次时间)
                    if direction == "BUY" and not _is_trading_time():
                        result["rejected"] += 1
                        logger.warning("非交易时段禁止买入: %s", symbol)
                        continue

                    if symbol not in price_map:
                        continue

                    info = price_map[symbol]
                    price = info["close"]
                    pre_close = info["pre_close"]

                    # 1. Price limit check (can't buy at limit-up, can't sell at limit-down)
                    # ⭐ 2026-09-30（账本 `128`）：原来是容差式 `abs(price - limit) < 0.01`（「**恰好等于**」语义）
                    #   ⇒ ⚠ 价【越过】涨跌停时判 False ⇒ **放行**。⭐ 改成与 `constraints.check_price_limit`
                    #   同一个口径（`price >= limit_up` / `price <= limit_down`）✓
                    is_lu = price >= info["limit_up"]
                    is_ld = price <= info["limit_down"]
                    allowed, reason = check_circuit_breaker(is_lu, is_ld, direction)
                    if not allowed:
                        result["rejected"] += 1
                        logger.info("Trade rejected", symbol=symbol, reason=reason)
                        continue

                    # 2. T+1 check for SELL
                    if direction == "SELL":
                        pos = portfolio.get_position(symbol)
                        if not pos or (pos.available_qty or 0) < 100:
                            result["rejected"] += 1
                            continue

                    # 3. Position size — use RiskManager with confidence as win-probability proxy
                    # Map signal confidence to win probability (conservative: 0.50-0.75 range)
                    win_prob = 0.45 + confidence * 0.35  # confidence 0.6 → 0.66 win_prob
                    win_loss_ratio = 1.5  # Default risk/reward assumption
                    if self.risk_manager:
                        try:
                            trade_value = self.risk_manager.calculate_position_size(
                                win_probability=win_prob,
                                win_loss_ratio=win_loss_ratio,
                                portfolio_value=total_value,
                                max_bet_pct=0.12 if total_value < 100_000 else 0.08,
                            )
                        except Exception:
                            trade_value = total_value * 0.08  # Safe fallback
                    else:
                        trade_value = total_value * 0.08
                    quantity = int(trade_value / price / 100) * 100
                    quantity = max(100, min(quantity, 5000 if total_value < 100_000 else 10000))

                    # ── 行业集中度约束(防单一行业重仓, 与 daemon 盘中一致) ──
                    if direction == "BUY":
                        try:
                            from src.agent.knowledge_graph import KnowledgeGraph
                            _over, _ind_name, _new_w = KnowledgeGraph().check_industry_concentration(
                                symbol, quantity * price, total_value, "main_paper", max_weight=0.40)
                            if _over:
                                result["rejected"] += 1
                                continue
                        except Exception:
                            pass

                    # 4. Check max single + total invested limit
                    if direction == "BUY":
                        existing_pos = portfolio.get_position(symbol)
                        existing_value = (existing_pos.market_value or 0) if existing_pos else 0
                        # Check total invested (散户留现金)
                        total_invested = portfolio.positions_value + quantity * price
                        if total_invested > max_total_invested:
                            result["rejected"] += 1
                            continue
                        # Check single position limit
                        if existing_value + quantity * price > max_single:
                            quantity = int((max_single - existing_value) / price / 100) * 100
                            if quantity < 100:
                                continue

                    # 5. Cash check
                    if direction == "BUY":
                        fees = calculate_total_fee(price * quantity, symbol, "BUY")
                        total_cost = price * quantity + fees["total"]
                        if total_cost > portfolio.cash:
                            quantity = int((portfolio.cash * 0.95) / price / 100) * 100
                            if quantity < 100:
                                continue

                    # 6. Realistic adverse slippage (BUY fills higher, SELL fills lower)
                    slippage = abs(random.gauss(0, 0.001))  # mean ~0.08% (half-normal), σ=0.1%
                    if direction == "SELL":
                        slippage = -slippage
                    fill_price = round(price * (1 + slippage), 2)

                    # Place order — slippage already models adverse fill; use a tight limit
                    limit_price = round(price * 1.002, 2) if direction == "BUY" else round(price * 0.998, 2)
                    order_result = broker.place_order(
                        symbol=symbol, direction=direction, quantity=quantity,
                        order_type="LIMIT",
                        limit_price=limit_price,
                        notes=f"{rec.get('reason', '')} | 置信度:{confidence:.0%}",
                    )

                    if order_result["success"]:
                        result["executed"] += 1
                        daily_trades += 1
                        result["trades"].append({
                            "symbol": symbol, "name": name_map.get(symbol, symbol),
                            "direction": direction, "quantity": quantity,
                            "price": fill_price, "confidence": confidence,
                            "reason": rec.get("reason", ""),
                        })
                    else:
                        result["rejected"] += 1

                # Process pending orders
                if result["executed"] > 0:
                    broker.process_pending_orders(target_date, price_map, skip_slippage=True)

                # End-of-day snapshot
                portfolio.take_snapshot(target_date)

            # --- Second pass: validator account (portfolio_2, 500K) ---
            try:
                with PaperPortfolio(use_sqlite3=True, name="portfolio_2") as portfolio2:
                    broker2 = PaperBroker(portfolio2)
                    p2_result = {"executed": 0, "rejected": 0, "trades": []}
                    for rec in recommendations[:3]:  # Fewer trades for large account
                        symbol = rec.get("symbol", "")
                        direction = rec.get("direction", "BUY")
                        if direction != "BUY" or symbol not in price_map:
                            continue
                        # ── 盘后保护(第二遍复查, 防时序竞态): 15:05 后严禁 BUY ──
                        # (第一遍 main_paper 有复查, 但 portfolio_2 此前裸奔;
                        #  run_daily_cycle 15:04:59 进入时检查通过, 各阶段耗时后 ACT 已过 15:05)
                        if not _is_trading_time():
                            result["rejected"] += 1
                            logger.warning("非交易时段禁止买入(portfolio_2): %s", symbol)
                            continue
                        info = price_map[symbol]
                        price = info["close"]
                        is_lu = price >= info["limit_up"] if info.get("limit_up") else False
                        is_ld = price <= info["limit_down"] if info.get("limit_down") else False
                        allowed, _ = check_circuit_breaker(is_lu, is_ld, direction)
                        if not allowed:
                            continue
                        # ── 高开过滤(方案二): 现价相对前收涨>3% → 取消买入(防追高) ──
                        _pre_close = info.get("pre_close")
                        if _pre_close and _pre_close > 0 and price > 0:
                            _gap = (price - _pre_close) / _pre_close
                            if _gap > 0.03:
                                result["rejected"] += 1
                                continue
                        # ── 追涨硬闸门 #24~#28(共享函数, 与 daemon 盘中同一份逻辑) ──
                        # 2026-08-26: inline SQL 已下沉到 src/analysis/chase_filters.py。
                        # 注意本路径在自动调度下永不执行(post_market 15:05 时 _is_trading_time()
                        # 已 False, act 阶段被移除), 真正的盘中拦截在 trading_daemon。此处保留调用
                        # 仅为 DRY + 未来若 orchestrator 重新支持盘中/手动 CLI 场景时行为一致。
                        try:
                            from src.analysis.chase_filters import apply_chase_filters
                            _reject = apply_chase_filters(symbol)
                            if _reject:
                                result["rejected"] += 1
                                logger.info("追涨过滤(portfolio_2): %s %s 禁追", symbol, _reject)
                                continue
                        except Exception:
                            pass
                        total_value = portfolio2.total_value or 500_000
                        # ── 仓位硬约束(方案一): 单票上限10%, 含已有持仓 ──
                        max_single = total_value * 0.10  # 10% 上限
                        existing = portfolio2.get_position(symbol)
                        existing_val = (existing.market_value or 0) if existing else 0
                        available_room = max_single - existing_val
                        if available_room <= 0:
                            continue  # 已满仓，跳过

                        # ── 日线模型否决已移除(2026-08-28, #113/#114 决策) ──
                        # 原「方案四」: 模型预测「跑输板块」概率>0.55 → 否决买入。
                        # 移除理由(均回测驱动): 日线模型无可靠 alpha —— GBDT 强基线在同特征上
                        # test AUC 0.523(前复权)/0.496(不复权), 且「横截面 rank 归一化」实验
                        # (08-28) 非但没拉起来, 反而把 AUC 压到 0.487(比掷硬币还差)。即该模型
                        # ≈掷硬币, 此否决 = 随机砍掉一半合法买入, 只增噪声不减风险。故移除。

                        trade_value = min(total_value * 0.08, available_room)
                        quantity = int(trade_value / max(price, 0.01) / 100) * 100
                        quantity = max(100, min(quantity, 5000))
                        # ── 行业集中度约束(防单一行业重仓, 与 daemon 盘中一致) ──
                        try:
                            from src.agent.knowledge_graph import KnowledgeGraph
                            _over, _ind_name, _new_w = KnowledgeGraph().check_industry_concentration(
                                symbol, price * quantity, total_value, "portfolio_2", max_weight=0.40)
                            if _over:
                                result["rejected"] += 1
                                continue
                        except Exception:
                            pass
                        if direction == "BUY" and portfolio2.cash >= price * quantity:
                            fees = calculate_total_fee(price * quantity, symbol, "BUY")
                            if price * quantity + fees["total"] <= portfolio2.cash:
                                order_result = broker2.place_order(
                                    symbol=symbol, direction="BUY", quantity=quantity,
                                    order_type="LIMIT", limit_price=round(price * 1.002, 2),
                                    notes=f"Validator: {rec.get('reason', '')}",
                                )
                                if order_result.get("success"):
                                    p2_result["executed"] += 1
                                    result["trades"].append({
                                        "symbol": symbol, "name": name_map.get(symbol, symbol),
                                        "direction": "BUY", "quantity": quantity,
                                        "price": price, "confidence": rec.get("confidence", 0.5),
                                        "reason": f"Validator: {rec.get('reason', '')}",
                                    })
                    if p2_result["executed"] > 0:
                        broker2.process_pending_orders(target_date, price_map, skip_slippage=True)
                    portfolio2.take_snapshot(target_date)
                    result["executed"] += p2_result["executed"]
            except Exception:
                pass  # Validator pass is optional; don't fail if large account has issues

            logger.info("Trades executed", executed=result["executed"],
                       rejected=result["rejected"])

        except Exception as e:
            logger.error("Act stage failed", error=str(e))
            result["error"] = str(e)

        context["actions"] = result
        return result

    def _stage_reflect(self, target_date: date, context: dict) -> dict:
        """Stage 6: End-of-day reflection with accuracy tracking."""
        logger.info("Stage: REFLECT")
        result = {}

        decisions = context.get("decisions", {})
        analysis = context.get("analysis", {})

        # Build actual changes from market snapshot
        snapshot = context.get("market_snapshot", {})
        actual_changes = {}
        for s in snapshot.get("stocks", []):
            code = s.get("code", "")
            chg = s.get("change_pct", 0)
            if code:
                actual_changes[code] = chg

        # Reflect on today's decisions
        recommendations = decisions.get("recommendations", {}).get("recommendations", [])
        # 修 08-21: 原硬编码 {} → 反射器 _reflect_performance 永不写 lesson_learned。
        # 用鳄鱼账户(portfolio_2)真实绩效驱动。
        portfolio_performance = {}
        try:
            from src.simulation.portfolio import PaperPortfolio
            with PaperPortfolio(name="portfolio_2") as pf:
                portfolio_performance = pf.get_performance_metrics() or {}
        except Exception as e:
            logger.warning("portfolio_performance fetch skipped: %s", e)

        # 补②: 当日实际成交的 (symbol, direction) 集合, 用于剔除未成交信号样本。
        # 信号生成 ≠ 成交; 只有真正下注的决策才给 trade_decision 学习。
        filled_orders = set()
        try:
            from src.data.storage.database import get_session
            from src.data.storage.models import SimTrade
            from datetime import datetime as _dt
            _s = get_session()
            try:
                _start = _dt.combine(target_date, _dt.min.time())
                _rows = _s.query(SimTrade.symbol, SimTrade.direction).filter(
                    SimTrade.executed_at >= _start
                ).all()
                filled_orders = {(r[0], r[1]) for r in _rows if r[0] and r[1]}
            finally:
                _s.close()
        except Exception as e:
            logger.warning("filled_orders query skipped: %s", e)

        from src.agent.llm_router import require_off_peak
        require_off_peak("reflector")
        lessons = self.reflector.reflect_daily(
            target_date=target_date,
            decisions=recommendations,
            market_data={
                "regime": analysis.get("regime", "RANGING"),
                "sentiment": analysis.get("sentiment", {}).get("label", "neutral"),
                "northbound_net": analysis.get("northbound", {}).get("ma5", 0),
                "changes": actual_changes,
            },
            portfolio_performance=portfolio_performance,
            filled_orders=filled_orders,
        )
        result["lessons_learned"] = len(lessons)

        # Track signal accuracy — CLOSED FEEDBACK LOOP
        #
        # 08-27 修: 旧实现用 compute_signal_accuracy(signals=当日推荐,
        # outcomes=actual_changes) —— actual_changes 取自生成这批信号的**同一个**当日
        # 快照, 判 "BUY and actual>0" 对动量信号恒真 → 100% 是构造出来的, 还被喂进
        # update_strategy_weights 天天给动量策略一个假满分。改用 T+N 已回填的真实未来
        # 收益(实测真口径 37.5%, 买入 60% / 卖出 0%)。
        _MIN_N_REPORT = 5    # 低于此不写记忆(样本太少, 写了只是噪声)
        _MIN_N_WEIGHT = 20   # 低于此不动策略权重(权重误调比不调更贵)
        try:
            accuracy = self.memory.compute_tn_signal_accuracy(window_days=30)
            result["signal_accuracy"] = accuracy
            n = accuracy.get("n", 0)
            overall = accuracy.get("overall_accuracy")

            if n < _MIN_N_REPORT:
                # 不写记忆也不调权重, 但留日志——否则学习闭环再次静默断链无迹可循
                logger.info("Signal accuracy: insufficient T+N samples", **accuracy)
            else:
                logger.info("Signal accuracy (T+N)", **accuracy)

                def _pct(v, cnt):
                    return f"{v:.0%}(n={cnt})" if v is not None else f"无样本(n={cnt})"

                self.memory.smart_remember(
                    category="general",
                    content=(
                        f"信号准确率(T+3真实收益, 近{accuracy.get('window_days', 30)}日, "
                        f"n={n}): {overall:.0%} | "
                        f"买入{_pct(accuracy.get('buy_accuracy'), accuracy.get('n_buy', 0))} "
                        f"卖出{_pct(accuracy.get('sell_accuracy'), accuracy.get('n_sell', 0))}"
                    ),
                    importance=0.6,
                    date=str(target_date),
                )

                # 策略权重: 样本足够才动, 且只用有样本的方向
                if n < _MIN_N_WEIGHT:
                    logger.info(
                        "Strategy weights NOT updated (T+N samples below threshold)",
                        n=n, need=_MIN_N_WEIGHT,
                    )
                else:
                    try:
                        regime = analysis.get("regime", "RANGING")
                        perf = {}
                        ba = accuracy.get("buy_accuracy")
                        sa = accuracy.get("sell_accuracy")
                        if ba is not None and accuracy.get("n_buy", 0) >= _MIN_N_REPORT:
                            perf["momentum"] = {"win_rate": ba, "regime": regime}
                            perf["trend_following"] = {"win_rate": ba * 0.9, "regime": regime}
                        if sa is not None and accuracy.get("n_sell", 0) >= _MIN_N_REPORT:
                            perf["risk_control"] = {"win_rate": sa, "regime": regime}
                            perf["mean_reversion"] = {"win_rate": sa * 0.85, "regime": regime}
                        if perf:
                            self.strategist.update_strategy_weights(perf)
                        if overall is not None:
                            try:
                                from src.agent.fact_checker import FactChecker
                                calibrated = FactChecker().calibrate_confidence(
                                    llm_confidence=0.6,  # baseline
                                    historical_accuracy=overall,
                                )
                                # 校准值当前闭环里没有下游消费者, 原实现把纯函数
                                # 返回值直接丢弃(计算结果静默消失)。改为日志输出,
                                # 至少让校准后的置信度可见, 而非硬塞进某个变量。
                                logger.info(
                                    "LLM confidence calibrated",
                                    llm_confidence=0.6,
                                    historical_accuracy=overall,
                                    calibrated_confidence=calibrated,
                                )
                            except Exception:
                                pass
                    except Exception:
                        pass
        except Exception as e:
            logger.debug(f"Accuracy tracking: {e}")

        # 当日复盘记忆: AI 分析 + 当日实际成交(替代原 _stage_think 里的"AI分析"记忆)
        try:
            self._remember_daily_review(target_date, context)
        except Exception as e:
            logger.debug(f"Daily review memory: {e}")

        # 盘后归因(Piece 2): 识别「错过的大涨股」→ 四级归因 + 模式分类, 按账户分离。
        # 确定性规则, 不依赖 LLM(防幻觉)。结果落库 attribution_stats + 存 context +
        # 写结构化摘要到 agent_memories 供 LLM 简报检索(B5, 摘要非 raw 计数, 防污染)。
        try:
            from src.agent.attribution import (
                analyze_missed_winners, analyze_avoided_losers, suggest_actions,
                cumulative_weaknesses, synthesize_review, snapshot_ranking,
            )
            attribution = {}
            summary_parts = [f"盘后归因({target_date})"]
            for acct, label in (("main_paper", "猎豹"), ("portfolio_2", "鳄鱼")):
                w = analyze_missed_winners(target_date, portfolio=acct)
                l = analyze_avoided_losers(target_date, portfolio=acct)
                attribution[acct] = {**w, "losers": l}
                if w.get("guarded"):
                    summary_parts.append(
                        f"- {label}({acct}): 错过 {w['n_missed']} 只"
                        f"(大涨 {w['n_big']} / 中等 {w['n_medium']} / 尾盘拉升 {w['n_tail_spike']}), "
                        f"无信号 {w['by_dimension'].get('signal', 0)} / "
                        f"被闸门拦 {w['by_dimension'].get('gate', 0)} / "
                        f"未执行 {w['by_dimension'].get('execution', 0)}; "
                        f"躲过暴跌 {l['n_avoided']}"
                    )
                    # B2: 短板→建议映射, 取最高优先级一条写入记忆供 LLM 驱动调整
                    for act in suggest_actions(w)[:1]:
                        summary_parts.append(
                            f"  建议[{act['priority']}]: {act['suggestion']} ({act['evidence']})"
                        )
                    # Piece 3: 累积短板(7日), 只取榜首一条, 供 LLM 看「趋势」非「单日」
                    # 同时落历史快照(weakness_ranking_history)供跨日看趋势。
                    top7 = cumulative_weaknesses(target_date, days=7, acct=acct)
                    if top7:
                        summary_parts.append(
                            f"  累计短板(7日): {top7[0]['weak']}"
                            f"(score {top7[0]['score']}, 出现 {top7[0]['days_seen']} 天)"
                        )
                    snapshot_ranking(target_date, acct=acct, days=7)
                    logger.info(
                        f"Missed-winner attribution[{acct}]",
                        n_missed=w["n_missed"], n_big=w["n_big"], n_medium=w["n_medium"],
                        by_dimension=w["by_dimension"], patterns=w["patterns"], losers=l,
                    )
            result["attribution"] = attribution
            if any(a.get("guarded") for a in attribution.values()):
                # B5: 结构化摘要写记忆(供 LLM 简报), 非 raw 计数
                try:
                    self.memory.smart_remember(
                        category="general",
                        content="\n".join(summary_parts),
                        importance=0.5,
                        date=str(target_date),
                        dedup_key=f"attribution:{target_date}",
                    )
                except Exception as e:
                    logger.debug(f"attribution memory: {e}")
                # Piece 4: LLM 合成复盘文字(只喂确定性数字, 防幻觉)
                try:
                    review = synthesize_review(target_date, attribution, self.llm)
                    if review:
                        result["attribution_review"] = review
                        logger.info("Attribution review synthesized", chars=len(review))
                except Exception as e:
                    logger.warning(f"Attribution review synthesis failed: {e}")
            else:
                logger.info("Missed-winner attribution skipped (data incomplete)")
        except Exception as e:
            logger.warning(f"Missed-winner attribution failed: {e}")

        context["reflections"] = result
        return result

    def _remember_daily_review(self, target_date: date, context: dict) -> None:
        """写当日复盘记忆: AI 分析 + **当天实际做了什么、几点、什么价、为什么**。

        08-27 审计结论: 原"AI分析"记忆写在 ``_stage_think``(决策之前), 所以永远只有
        行情判断、没有操作记录; 回看时无法回答"今天干了什么、为什么干"。本方法在
        ``_stage_reflect`` 末尾跑, 此时成交已落 ``sim_trades``, 直接读真实成交明细拼进
        记忆。用固定 ``dedup_key`` 保证一天一条 —— 旧实现一天两轮会留下两条互相矛盾的
        记录(15:05 那条说"电子领跌", 16:55 那条说"电子领涨")。
        """
        thinking = context.get("thinking", {}) or {}
        reasoning = (thinking.get("reasoning") or "").strip()
        tier = thinking.get("llm_tier", "unknown")

        # 当日真实成交(双账户), 按时间排序
        trade_lines = []
        try:
            import sqlite3
            from src.utils.config_loader import get_data_dir
            conn = sqlite3.connect(str(get_data_dir() / "database" / "market_data.db"))
            rows = conn.execute(
                """SELECT p.name, t.symbol, t.direction, t.quantity, t.price,
                          substr(t.executed_at, 12, 5), o.reason, o.notes
                   FROM sim_trades t
                   JOIN sim_portfolios p ON p.id = t.portfolio_id
                   LEFT JOIN sim_orders o ON o.id = t.order_id
                   WHERE substr(t.executed_at, 1, 10) = ?
                   ORDER BY t.executed_at""",
                (str(target_date),)).fetchall()
            conn.close()
            for name, sym, direction, qty, px, hhmm, reason, notes in rows:
                why = (reason or notes or "").strip().replace("\n", " ")
                acct = "猎豹" if name == "main_paper" else ("鳄鱼" if name == "portfolio_2" else name)
                trade_lines.append(
                    f"  {hhmm} [{acct}] {direction} {sym} {int(qty)}股 @{px:.2f}"
                    + (f" — {why[:60]}" if why else ""))
        except Exception as e:
            logger.debug(f"daily review: trades query failed: {e}")

        if not reasoning and not trade_lines:
            return

        parts = [f"当日复盘({target_date})"]
        if trade_lines:
            parts.append(f"实际成交 {len(trade_lines)} 笔:")
            parts.extend(trade_lines)
        else:
            parts.append("实际成交: 无")
        if reasoning:
            # 不再截到 200 字 —— 那会把"操作建议"整段砍掉, 正是最该留的部分
            parts.append(f"AI分析({tier}): {reasoning[:1200]}")

        self.memory.smart_remember(
            category="market_observation",
            content="\n".join(parts),
            importance=0.5,
            date=str(target_date),
            dedup_key=f"daily_review:{target_date}",
        )

    def _stage_brief(self, target_date: date, context: dict) -> dict:
        """Stage 7: Generate comprehensive daily report with portfolio review."""
        logger.info("Stage: BRIEF")
        result = {}

        analysis = context.get("analysis", {})
        thinking = context.get("thinking", {})
        decisions = context.get("decisions", {})
        reflections = context.get("reflections", {})

        # Get BOTH portfolios for the report
        portfolio_data = None
        portfolio2_data = None
        try:
            from src.simulation.portfolio import PaperPortfolio
            from src.data.sources.sina_client import SinaClient
            sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)

            for pf_name, target_var in [("main_paper", "p1"), ("portfolio_2", "p2")]:
                try:
                    with PaperPortfolio(name=pf_name) as pf:
                        data = pf.get_performance_metrics()
                        positions = []
                        syms = []
                        for pos in pf.get_active_positions():
                            syms.append(pos.symbol)
                        # Fetch real-time prices
                        price_map = {}
                        if syms:
                            try:
                                q = sc.get_stock_quotes(syms)
                                if q is not None:
                                    for _, r in q.iterrows():
                                        price_map[str(r["code"])] = float(r["price"])
                            except: pass
                        for pos in pf.get_active_positions():
                            # 盘前实时价=0 时回退到持仓 current_price(昨日收盘价)
                            rt = price_map.get(pos.symbol, 0) or pos.current_price or 0
                            positions.append({
                                "symbol": pos.symbol,
                                "name": pos.symbol,
                                "qty": pos.total_qty,
                                "cost": round(float(pos.avg_cost), 2) if pos.avg_cost else 0,
                                "price": round(float(rt), 2) if rt else 0,
                                "pnl_pct": round((rt - float(pos.avg_cost)) / float(pos.avg_cost) * 100, 1) if pos.avg_cost and rt else 0,
                            })
                        data["positions"] = positions
                        if pf_name == "main_paper":
                            portfolio_data = data
                        else:
                            portfolio2_data = data
                except Exception:
                    pass
        except Exception:
            pass

        # Get today's ACTUAL trades from DB
        today_trades = []
        try:
            from src.data.storage.database import get_session
            from src.data.storage.models import SimTrade, SimPortfolio, SimOrder
            from datetime import datetime as dt
            s = get_session()
            try:
                today_start = dt.combine(target_date, dt.min.time())
                trades_raw = s.query(SimTrade).filter(
                    SimTrade.executed_at >= today_start
                ).order_by(SimTrade.executed_at.desc()).all()
                # Preload portfolio names (avoid N+1)
                pf_ids = list({t.portfolio_id for t in trades_raw if t.portfolio_id})
                pf_map = {}
                if pf_ids:
                    pfs = s.query(SimPortfolio).filter(SimPortfolio.id.in_(pf_ids)).all()
                    pf_map = {pf.id: pf.name for pf in pfs}
                # 关联订单, 拿 order_type/reason 供「今日反思」区分止损 vs 主动卖出
                oids = list({t.order_id for t in trades_raw if t.order_id})
                order_map = {}
                if oids:
                    orders = s.query(SimOrder).filter(SimOrder.id.in_(oids)).all()
                    order_map = {o.id: o for o in orders}
                for t in trades_raw:
                    pf_name = pf_map.get(t.portfolio_id, "?")
                    o = order_map.get(t.order_id)
                    today_trades.append({
                        "direction": t.direction,
                        "symbol": t.symbol,
                        "quantity": t.quantity,
                        "price": round(t.price, 2) if t.price else 0,
                        "amount": round(t.amount, 0) if t.amount else 0,
                        # 费用字段必须透传, 否则 generate_daily_report 里 total_fee 恒 0
                        # (08-28 实锤: 4 笔卖出实费 ~22 元, 简报却写「费用0元」)。
                        "commission": round(t.commission, 2) if t.commission else 0,
                        "stamp_tax": round(t.stamp_tax, 2) if t.stamp_tax else 0,
                        "transfer_fee": round(t.transfer_fee, 2) if t.transfer_fee else 0,
                        "portfolio": pf_name,
                        "time": str(t.executed_at)[:19] if t.executed_at else "",
                        "order_type": o.order_type if o else "",
                        "reason": o.reason if o else "",
                    })
            finally:
                s.close()
        except Exception:
            pass

        # Get today's signals with actual outcomes
        signals_with_outcome = []
        recs = decisions.get("recommendations", {}).get("recommendations", [])
        snapshot = context.get("market_snapshot", {})
        for rec in recs[:8]:
            sym = rec.get("symbol", "")
            chg = 0
            for s in snapshot.get("stocks", []):
                if s.get("code") == sym:
                    chg = s.get("change_pct", 0)
                    break
            signals_with_outcome.append({
                **rec,
                "actual_change": chg,
                "name": rec.get("name", sym),
            })

        # Get reflection lessons
        lessons = []
        try:
            from datetime import timedelta as _td
            _monday = (target_date - _td(days=target_date.weekday())).isoformat()  # 本周一
            recent = self.memory.get_recent(limit=20, category="lesson_learned")
            lessons = [{"content": m.get("content", "")} for m in recent
                       if str(m.get("date", "")) >= _monday][:3]
        except Exception:
            pass

        # 周度总结(本周市场+新闻), 周六日也能在简报看到
        weekly_summary = ""
        try:
            recent_obs = self.memory.get_recent(limit=20, category="market_observation")
            weekly_parts = [m.get("content", "") for m in recent_obs if "本周" in str(m.get("content", ""))]
            if weekly_parts:
                weekly_summary = "周度总结: " + " | ".join(weekly_parts[:2])
        except Exception:
            pass

        # Build market summary (with LLM cost tracking)
        llm_tier = thinking.get("llm_tier", "unknown")
        # 缓存命中率(DeepSeek 上下文缓存, 命中价约未命中的 1/10)
        cache_hit = ""
        try:
            _cs = self.llm.cache_stats()
            if _cs.get("hit_tokens", 0) + _cs.get("miss_tokens", 0) > 0:
                cache_hit = f"cache_hit={_cs['hit_rate']:.0%} "
        except Exception:
            pass
        llm_cost_info = (
            f"[LLM: {llm_tier}] "
            f"full={self._llm_call_count['full']} "
            f"light={self._llm_call_count['light']} "
            f"skipped={self._llm_call_count['skipped']} "
            f"{cache_hit}"
            f"~{self._llm_estimated_cost:.3f}CNY"
        )
        result["llm_stats"] = {
            "tier": llm_tier,
            "calls": dict(self._llm_call_count),
            "estimated_cost_cny": round(self._llm_estimated_cost, 4),
        }
        # 收益归因(账户收益 vs 沪深300 基准, 判断 alpha vs beta)
        attribution_text = ""
        try:
            from src.analysis.attribution import AttributionAnalyzer
            _attr = AttributionAnalyzer()
            _attr_parts = []
            for _pn in ("main_paper", "portfolio_2"):
                _r = _attr.analyze(_pn)
                if "error" not in _r:
                    _attr_parts.append(
                        f"{_pn}: {_r['account_return']:+.2%} vs 沪深300 {_r['benchmark_return']:+.2%} "
                        f"(超额 {_r['excess_return']:+.2%}, 区间{_r.get('period','')})"
                    )
            if _attr_parts:
                attribution_text = "收益归因: " + " | ".join(_attr_parts)
        except Exception:
            pass

        # 板块涨跌排名(真实数据, 供 LLM 基于数据生成板块分析, 防幻觉)
        # 08-28 修(板块数据前一日): 显式要求「当日」板块(as_of_date=target_date)。原默认
        # 「最近完整交易日」在 15:05 当日 stock_daily 尚未入库时会**静默返回昨天**的排名,
        # 把昨天的板块讲成今天(08-27 实锤: 15:05 简报说电子领跌, 当日电子实为全市场
        # 第一领涨 +4.05%)。as_of_date 语义 = 当日数据不完整(close>0 行数<=1000)时返回
        # [], 宁可标「待入库」也不输出错板块。
        sector_text = ""
        try:
            from src.agent.knowledge_graph import KnowledgeGraph
            _leaders = KnowledgeGraph().get_sector_leaders(as_of_date=str(target_date))
            if _leaders:
                _up = "，".join(f"第{i+1}名 {x['industry']}({x['change_pct']:+.1f}%)" for i, x in enumerate(_leaders[:3]))
                _down = "，".join(f"{x['industry']}({x['change_pct']:+.1f}%)" for x in _leaders[-3:])
                sector_text = f"板块领涨: {_up} | 领跌: {_down}"
            else:
                sector_text = "板块领涨: 当日数据待入库(收盘采集尚未完成)"
            # 板块宽度(按行业内部上涨率): 抓「避险指纹」(银行95%涨) 与「普跌」(医药80%跌)。
            # 只看领涨/领跌(行业均值)会漏掉 09-10 二八分化的关键信号 —— 权重股把均值撑住,
            # 但行业内部八成个股跌。仅统计成员 ≥20 的行业, 避免「1/1涨=100%」的小行业噪音。
            _b = analysis.get("daily_breadth") or {}
            _by_sec = [s for s in (_b.get("by_sector") or []) if s.get("total", 0) >= 20]
            if len(_by_sec) >= 2:
                _hi, _lo = _by_sec[0], _by_sec[-1]
                sector_text += (
                    f" | 板块宽度: {_hi['industry']}{_hi['up_ratio']:.0%}涨({_hi['up']}/{_hi['total']})"
                    f" vs {_lo['industry']}{_lo['up_ratio']:.0%}涨({_lo['up']}/{_lo['total']})"
                )
        except Exception:
            pass

        # 今日市场广度(全市场均涨/上涨家数) — 08-28 实锤: 简报只写「市场状态 STRONG_BULL」
        # 却不写今日指数, 读者看到「STRONG_BULL」+「指数全跌」自相矛盾。regime 是中期分类
        # (20~120 日均线+动量), 本就允许「牛市中的单日回调」, 但要靠这一行把「今日方向」
        # 与「中期 regime」并列呈现, 才不误导。
        breadth_line = ""
        try:
            # 全市场广度(涨家数/总数/均涨/中位/涨跌停/微盘) — 必须用 stock_daily 全市场,
            # 不能用 31 只核心自选股。09-07 实锤: 旧代码用 market_snapshot.stocks(31 只大盘防御股)
            # 算, 报「今日市场均涨 -0.52%」, 而当日全市场创业板 +3.41% —— 自选股口径冒充全市场。
            # 09-10 起优先用 _stage_analyze 算好的 daily_breadth(含中位数/涨跌停/微盘口径),
            # 补上「权重股护盘、八成个股崩塌」时只看均涨会漏掉的中位数负向信号。
            _b = analysis.get("daily_breadth")
            if _b and _b.get("total", 0) >= 1000:
                _extra = []
                if _b.get("median_change_pct") is not None:
                    _extra.append(f"中位{_b['median_change_pct']:+.2f}%")
                if _b.get("limit_up_count") or _b.get("limit_down_count"):
                    _extra.append(f"涨停{_b['limit_up_count']}/跌停{_b['limit_down_count']}")
                if _b.get("microcap_vs_all") is not None:
                    _extra.append(f"微盘vs中位{_b['microcap_vs_all']:+.2f}%")
                _extra_str = (" (" + "/".join(_extra) + ")") if _extra else ""
                breadth_line = (f"今日市场: 均涨{_b['avg_change_pct']:+.2f}% "
                                f"({_b['up']}/{_b['total']}只上涨){_extra_str}")
            else:
                # 当日全市场行情未入库(<1000 只) → 退回自选股口径, 明确标注避免冒充全市场
                _snap_stocks = context.get("market_snapshot", {}).get("stocks", [])
                if _snap_stocks:
                    _avg = sum(s.get("change_pct", 0) for s in _snap_stocks) / len(_snap_stocks)
                    _up = sum(1 for s in _snap_stocks if s.get("change_pct", 0) > 0)
                    breadth_line = (f"今日自选: 均涨{_avg:+.2f}% "
                                    f"({_up}/{len(_snap_stocks)}只上涨, 全市场待入库)")
        except Exception:
            pass

        # 极端情绪反向提醒(恐慌/亢奋极值) — 只在极端时出现, 避免噪音
        panic_line = ""
        try:
            _pe = analysis.get("panic_extreme")
            if _pe and _pe.get("signal") in ("恐慌极值", "亢奋极值"):
                panic_line = f"\n⚠ {_pe['signal']}({_pe.get('panic_type','')}): {_pe.get('text','')}"
        except Exception:
            pass

        # 监控层(regime)与动作层(panic)矛盾报警: 熊市但恐慌未触发 = 阴跌(无反向边际)。
        # 依据 scripts/_breadth_panic_backtest.py: 3日宽度崩塌 <-0.25 后 20 日收益≈基线(证伪),
        # 只有绝对低位(up_ratio<15%)才有反向边际。提醒人工「别把阴跌当恐慌抄底」。
        contradiction_line = ""
        try:
            _reg = analysis.get("regime", "RANGING")
            _pe2 = analysis.get("panic_extreme")
            if (_reg in ("STRONG_BEAR", "WEAK_BEAR") and _pe2
                    and _pe2.get("signal") == "正常" and _pe2.get("up_ratio") is not None):
                contradiction_line = (
                    f"\n⚠ 矛盾: regime={_reg}(熊) 但恐慌未触发(up_ratio "
                    f"{_pe2['up_ratio']*100:.0f}%) → 阴跌无反向边际, 勿当恐慌抄底。")
        except Exception:
            pass

        # 决策感知的盘后 AI 分析（item 3）：用「今日推荐 + 成交 + 持仓」重新生成，
        # 取代 _stage_think 里「无决策上下文」的 reasoning，杜绝「持有万科A/今日不新开仓」
        # 一类结构幻觉。LLM 失败时回退旧 reasoning（宁可少讲也不编）。
        post_decision_analysis = self._generate_post_decision_analysis(
            target_date, context, decisions, today_trades,
            portfolio_data, portfolio2_data,
        )
        ai_analysis = post_decision_analysis or thinking.get("reasoning", "")

        market_summary = (
            f"市场状态: {analysis.get('regime', 'RANGING')} | "
            f"情绪: {analysis.get('sentiment', {}).get('label', 'neutral')}\n"
            f"{breadth_line}{panic_line}{contradiction_line}\n"
            f"{llm_cost_info}\n"
            f"{attribution_text}\n"
            f"{sector_text}\n"
            f"{weekly_summary}\n"
            f"AI分析: {ai_analysis[:300]}"
        )

        # ── 时段分层简报: 盘前/盘中/盘后生成不同深度的简报 ──
        from datetime import datetime as _dt, time as _t
        _now = _dt.now().time()
        if _now < _t(9, 30):
            # 盘前: 简短盘前简报(隔夜外盘+昨收指数+盘前新闻, 不编造, 不生成板块/深度分析)
            _pre_news, _pre_idx = self._collect_premarket_context()
            briefing = self.briefing_gen.generate_morning_briefing(
                news_headlines=_pre_news, index_data=_pre_idx)
            brief_type = "morning"
        elif _now < _t(15, 0):
            # 盘中: 盘中简报(实时走势)
            briefing = self.briefing_gen.generate_midday_briefing(
                market_data=market_summary[:400])
            brief_type = "midday"
        else:
            # 盘后: 完整日报
            briefing = self.briefing_gen.generate_daily_report(
                target_date=target_date,
                market_summary=market_summary,
                portfolio_data=portfolio_data,
                portfolio2_data=portfolio2_data,
                today_trades=today_trades,
                today_signals=signals_with_outcome,
                reflections=lessons,
            )
            brief_type = "evening"

        # Fact check (所有时段都检查——morning/midday 是 LLM 生成, evening 含 LLM 的 AI 分析)
        try:
            validated, warnings = self.fact_checker.check(briefing, target_date)
            if warnings:
                logger.warning("Fact check warnings", count=len(warnings))
                result["fact_check_warnings"] = len(warnings)
            briefing = validated
        except Exception:
            pass

        result["briefing_length"] = len(briefing)
        result["brief_type"] = brief_type

        try:
            self.briefing_gen.save_briefing(briefing, target_date, brief_type)
            result["saved"] = True
        except Exception:
            result["saved"] = False

        # 推送每日简报(飞书/钉钉, 完整版; 未配置则静默跳过)
        try:
            from src.utils.notify import get_notifier
            get_notifier().send(f"每日简报 {target_date}", briefing)
        except Exception:
            pass

        context["briefing_text"] = briefing
        return result

    def _collect_premarket_context(self) -> tuple[str, str]:
        """盘前简报数据源: 隔夜外盘 + 昨收指数 + 盘前/隔夜新闻。

        返回 (news_text, index_text)。任一路失败都降级为空串、不抛错,
        避免盘前简报因单一外部源故障而中断整条流水线。
        """
        from datetime import datetime, timedelta

        news_text = ""
        index_text = ""

        # 1) 隔夜外盘情绪 (A50/离岸人民币/纳斯达克金龙) — 已有模块, 自带 5 分钟缓存
        try:
            from src.data.overnight import fetch_overnight_sentiment
            ov = fetch_overnight_sentiment()
            if ov.get("fetched_at"):
                index_text += (
                    f"隔夜外盘: A50 {ov['a50_change']:+.2f}% | "
                    f"金龙 {ov['hxc_change']:+.2f}% | "
                    f"离岸人民币 {ov['cnh_change']:+.2f}%\n"
                )
        except Exception:
            pass

        # 1b) 海外宏观 (贵金属/利率/通胀) — 补「海外宏观→A股情绪」盲区, record-only 非信号
        try:
            from src.data.overseas_macro import format_briefing_line
            _om_line = format_briefing_line()
            if _om_line:
                index_text += _om_line + "\n"
        except Exception:
            pass

        # 2) 昨收指数 (上证/深成/创业板) — index_daily 表最近一个交易日
        try:
            import sqlite3
            _conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            try:
                _rows = _conn.execute(
                    "SELECT code, close, change_pct FROM index_daily "
                    "WHERE date=(SELECT MAX(date) FROM index_daily) "
                    "AND code IN ('000001','399001','399006') ORDER BY code"
                ).fetchall()
            finally:
                _conn.close()
            if _rows:
                _label = {"000001": "上证", "399001": "深成", "399006": "创业板"}
                _parts = []
                for _code, _close, _chg in _rows:
                    _name = _label.get(_code, _code)
                    _parts.append(f"{_name} {_close:.2f}({_chg:+.2f}%)" if _chg is not None
                                  else f"{_name} {_close:.2f}")
                index_text += "昨收: " + " | ".join(_parts) + "\n"
        except Exception:
            pass

        # 3) 盘前/隔夜新闻 (新浪财经 + 东财 7×24 快讯, 无盘中 30 分钟过滤)
        try:
            from src.data.news.scraper import scrape_sina, scrape_eastmoney_fast
            _arts = scrape_sina(limit=60) + scrape_eastmoney_fast(limit=60)
            _cutoff = datetime.now() - timedelta(hours=18)
            _recent = [a for a in _arts
                       if a.get("publish_time") and a["publish_time"] > _cutoff]
            _recent.sort(key=lambda a: a["publish_time"], reverse=True)
            _seen = set()
            _headlines = []
            for a in _recent:
                _t_ = a.get("title", "").strip()
                if _t_ and _t_ not in _seen:
                    _seen.add(_t_)
                    _headlines.append(_t_[:60])
                if len(_headlines) >= 12:
                    break
            if _headlines:
                news_text = "\n".join(f"- {h}" for h in _headlines)
        except Exception:
            pass

        return news_text, index_text

    def _generate_signals_from_snapshot(self, snapshot: dict, regime: str) -> list[dict]:
        """Generate trading signals optimized for retail investors (散户).

        Rules:
        - Prefer stocks under 100 CNY (affordable per lot)
        - Max 20% per position, 60% total invested
        - Prioritize ETFs for diversification
        - Conservative sizing for small accounts
        """
        signals = []
        stocks = snapshot.get("stocks", [])
        if not stocks:
            return signals

        for s in stocks:
            chg = s.get("change_pct", 0)
            code = s.get("code", "")
            name = s.get("name", "")
            price = s.get("price", 0)

            # Skip stocks too expensive for account size
            # 1 lot = 100 shares; keep single position < 15% of account
            max_price = 400  # 1 lot = 40,000 = 8% of 50万 (reasonable)
            if price > max_price and code[0] not in ("1", "5"):
                continue

            # Skip very cheap stocks (<3 CNY — likely distressed)
            if price < 3:
                continue

            # ETF preference bonus
            is_etf = code[0] in ("1", "5")
            etf_bonus = 0.15 if is_etf else 0

            if regime in ("STRONG_BULL", "WEAK_BULL"):
                if chg > 1:
                    signals.append({"symbol": code, "name": name, "direction": "BUY",
                        "strategy_name": "momentum", "confidence": min(0.75, 0.5+abs(chg)/15+etf_bonus),
                        "reason": f"强势上涨{chg:+.1f}%，趋势跟踪" + ("(ETF更安全)" if is_etf else ""),
                        "combined_score": min(0.85, 0.4+abs(chg)/10+etf_bonus)})
                # Counter-regime: allow SELL on significant drops even in bulls
                elif chg < -3:
                    signals.append({"symbol": code, "name": name, "direction": "SELL",
                        "strategy_name": "risk_control", "confidence": 0.5,
                        "reason": f"牛市异常回落{chg:+.1f}%，考虑减仓",
                        "combined_score": 0.6})  # At threshold so strategist can consider
            elif regime == "RANGING":
                # Asymmetric thresholds by design: BUY at +1.5% (catch early strength),
                # SELL at -2.5% (only exit on significant weakness). This biases toward
                # holding positions in choppy markets — mean-reversion logic benefits
                # from wider sell thresholds to avoid whipsaw.
                if chg > 1.5:
                    signals.append({"symbol": code, "name": name, "direction": "BUY",
                        "strategy_name": "momentum", "confidence": 0.5+etf_bonus,
                        "reason": f"震荡偏强{chg:+.1f}%，短线关注" + ("(ETF优先)" if is_etf else ""),
                        "combined_score": 0.5+etf_bonus})
                elif chg < -2.5:
                    signals.append({"symbol": code, "name": name, "direction": "SELL",
                        "strategy_name": "risk_control", "confidence": 0.5,
                        "reason": f"震荡走弱{chg:+.1f}%，注意风险",
                        "combined_score": 0.55})  # Near threshold for strategist review
            elif regime in ("STRONG_BEAR", "WEAK_BEAR"):
                if chg > 1.5:
                    signals.append({"symbol": code, "name": name, "direction": "SELL",
                        "strategy_name": "risk_control", "confidence": 0.6,
                        "reason": f"熊市反弹{chg:+.1f}%，散户宜减仓",
                        "combined_score": 0.55})
                # Counter-regime: allow value BUY on significant dips
                elif chg < -5 and is_etf:
                    signals.append({"symbol": code, "name": name, "direction": "BUY",
                        "strategy_name": "value_investing", "confidence": 0.35,
                        "reason": f"熊市深跌{chg:+.1f}%，ETF分批建仓机会",
                        "combined_score": 0.35})

        signals.sort(key=lambda x: -x["combined_score"])
        return signals[:8]  # Fewer signals for smaller account

    def _build_thinking_prompt(self, target_date: date, context: dict) -> str:
        """Build comprehensive LLM thinking prompt with full market context."""
        analysis = context.get("analysis", {})
        memories = context.get("relevant_memories", [])
        wisdom = context.get("wisdom", [])
        warnings = context.get("mistake_warnings", [])
        snapshot = context.get("market_snapshot", {})

        parts = [
            f"## 市场分析任务 — {target_date}",
            f"当前市场状态: **{analysis.get('regime', 'RANGING')}**",
        ]

        # Position advice
        if analysis.get("advice"):
            a = analysis["advice"]
            parts.append(f"仓位建议: {a.get('position_advice','')} | 策略重点: {a.get('strategy_focus','')}")
            parts.append(f"风险等级: {a.get('risk_level','')} | {a.get('description','')}")

        # Market data from snapshot
        if snapshot:
            stocks = snapshot.get("stocks", [])
            if stocks:
                gainers = sorted(stocks, key=lambda x: -x.get("change_pct", 0))[:5]
                losers = sorted(stocks, key=lambda x: x.get("change_pct", 0))[:5]
                parts.append(f"\n实时行情 ({len(stocks)}只):")
                parts.append("领涨: " + " | ".join(
                    f"{s['name']}({s['code']}) {s['change_pct']:+.1f}%" for s in gainers[:3]
                ))
                parts.append("领跌: " + " | ".join(
                    f"{s['name']}({s['code']}) {s['change_pct']:+.1f}%" for s in losers[:3]
                ))

        # Northbound
        if analysis.get("northbound"):
            nb = analysis["northbound"]
            parts.append(f"\n北向资金: {nb.get('trend','neutral')}趋势, 连续{nb.get('consecutive_days',0)}天")

        # Sentiment
        if analysis.get("sentiment"):
            s = analysis["sentiment"]
            parts.append(f"市场情绪: {s.get('label','neutral')} (score={s.get('composite_score',0):.3f})")

        # 极端情绪反向(恐慌/亢奋极值) — 提醒级, 让 LLM 的市场方向判断看到极端信号
        if analysis.get("panic_extreme"):
            pe = analysis["panic_extreme"]
            parts.append(
                f"极端情绪: {pe.get('signal','正常')} | 涨停家数 {pe.get('limit_up',0)} "
                f"(z={pe.get('z_limit_up')}) 跌停家数 {pe.get('limit_down',0)} "
                f"(z={pe.get('z_limit_down')})")
            if pe.get("text"):
                parts.append(f"  {pe['text']}")

        # Wisdom
        if wisdom:
            parts.append("\n## 历史经验（务必参考）")
            for w in wisdom[:3]:
                parts.append(f"- {w[:150]}")

        # Relevant memories (situational recall) — 修 08-21: 原取了 memories 变量却从未拼入
        if memories:
            parts.append("\n## 相关历史记忆（辅助参考）")
            for m in memories[:5]:
                txt = m.get("content", "") if isinstance(m, dict) else str(m)
                if txt:
                    parts.append(f"- {txt[:150]}")

        # Warnings
        if warnings:
            parts.append("\n## 过往失误（严禁重复）")
            for w in warnings[:3]:
                parts.append(f"- ⚠️ {w[:120]}")

        # RadarEngine watchlist from yesterday's post-market scan
        radar_wl = context.get("radar_watchlist", "")
        if radar_wl:
            parts.append(f"\n## 📡 盘后量化扫描关注列表（自上而下+自下而上联动）")
            parts.append(radar_wl[:800])  # Truncate to avoid token waste

        parts.append("\n## 请分析:")
        parts.append("1. 当前市场最显著的特征是什么？")
        parts.append("2. 基于历史经验，今天应该注意什么风险？")
        parts.append("3. 给出市场层面的仓位方向判断（加仓/减仓/持有），不涉及具体个股。")
        parts.append("\n注意: 你此刻没有账户持仓和当日买卖信号数据，严禁编造任何股票名称、价格、持仓或具体买卖建议。")
        parts.append("请用中文，控制在200字以内。")

        return "\n".join(parts)

    def _build_light_prompt(self, target_date: date, context: dict) -> str:
        """Build a lightweight LLM prompt for WEAK_BULL/WEAK_BEAR regimes.

        Only includes the most essential data to minimize token usage.
        Target: ~500 tokens input (vs ~2000 for full prompt).
        """
        analysis = context.get("analysis", {})
        regime = analysis.get("regime", "RANGING")
        snapshot = context.get("market_snapshot", {})

        parts = [
            f"## 市场快评 — {target_date}",
            f"状态: {regime}",
        ]

        # Top movers only
        stocks = snapshot.get("stocks", [])
        if stocks:
            top3 = sorted(stocks, key=lambda x: -abs(x.get("change_pct", 0)))[:3]
            parts.append("异动: " + " | ".join(
                f"{s['name']} {s['change_pct']:+.1f}%" for s in top3
            ))

        # Radar watchlist
        radar = context.get("radar_watchlist", "")
        if radar:
            # Include only first 3 candidates
            lines = radar.split("\n")[:5]
            parts.append("扫描: " + " ".join(lines))

        parts.append("给1句话市场方向判断（30字内），不涉及具体个股、价格或持仓。")
        return "\n".join(parts)

    def _generate_post_decision_analysis(self, target_date: date, context: dict,
                                          decisions: dict, today_trades: list,
                                          portfolio_data, portfolio2_data) -> str:
        """决策感知的盘后 AI 分析（item 3，08-28 落地）。

        简报「AI分析」原取自 _stage_think 的 reasoning，而 think 在 _stage_decide **之前**
        执行，LLM 手里没有当日推荐/成交/持仓 → 只能编（08-28 实锤：AI分析写「持有万科A、
        今日不新开仓」，实为 5 个 BUY 信号 + 4 笔卖出）。这里在 decide/act 之后、已拿到
        today_trades 与持仓的当下重新生成一版「知道今天做了什么」的分析，喂给 LLM 的数据 =
        今日推荐 + 今日实际成交 + 当前持仓 + 市场广度，输出才是「做了什么、为什么、明日怎么办」。
        LLM 不可用/失败时返回空串，调用方回退到旧 reasoning。
        """
        if not self.llm:
            return ""
        analysis = context.get("analysis", {})
        regime = analysis.get("regime", "RANGING")
        parts = [f"## 盘后决策复盘 — {target_date}", f"市场状态: {regime}"]

        # 今日市场广度
        snap_stocks = context.get("market_snapshot", {}).get("stocks", [])
        if snap_stocks:
            _avg = sum(s.get("change_pct", 0) for s in snap_stocks) / len(snap_stocks)
            _up = sum(1 for s in snap_stocks if s.get("change_pct", 0) > 0)
            parts.append(f"今日市场: 均涨{_avg:+.2f}% ({_up}/{len(snap_stocks)}只上涨)")

        # 今日策略师推荐（decide 的 recommendations，即简报「今日信号回顾」那 5 条）
        recs = decisions.get("recommendations", {}).get("recommendations", [])
        if recs:
            parts.append("\n## 今日策略师推荐")
            for r in recs[:5]:
                _nm = r.get("name") or r.get("symbol", "?")
                parts.append(
                    f"- {r.get('direction', '?')} {_nm} "
                    f"(置信度{r.get('confidence', 0):.0%}): {str(r.get('reason', ''))[:60]}")
        else:
            parts.append("\n## 今日策略师推荐: 无")

        # 今日实际成交（含止损/强平理由，让 LLM 区分被动止损 vs 主动卖出）
        if today_trades:
            parts.append("\n## 今日实际成交")
            for t in today_trades[:12]:
                parts.append(
                    f"- {t.get('time', '')[:16]} {t.get('direction', '?')} {t.get('symbol', '?')} "
                    f"{t.get('quantity', 0):.0f}股 @{t.get('price', 0):.2f} "
                    f"[{t.get('portfolio', '?')}] {str(t.get('reason', ''))[:50]}")
        else:
            parts.append("\n## 今日实际成交: 无")

        # 当前持仓
        pos_lines = []
        for _label, _pd in (("小账户", portfolio_data), ("大账户", portfolio2_data)):
            if not _pd:
                continue
            _pos = _pd.get("positions", [])
            if _pos:
                for p in _pos:
                    pos_lines.append(
                        f"  {_label} {p.get('symbol', '?')} {p.get('qty', 0):.0f}股 "
                        f"成本{p.get('cost', 0):.2f} 现价{p.get('price', 0):.2f} "
                        f"({p.get('pnl_pct', 0):+.1f}%)")
            else:
                pos_lines.append(f"  {_label}: 空仓")
        parts.append("\n## 当前持仓")
        parts.extend(pos_lines or ["  空仓"])

        parts.append("\n## 请基于以上数据输出（中文，200字内）：")
        parts.append("1. 今天实际做了什么（推荐 vs 成交 vs 持仓是否一致）？")
        parts.append("2. 今日操作的问题或亮点（如止损过紧、追高、空仓错过上涨）。")
        parts.append("3. 明日一句话方向。严禁编造数据之外的信息。")
        prompt = "\n".join(parts)

        try:
            reasoning = self.llm.chat(
                prompt=prompt,
                system=_SYSTEM_PROMPT_FULL,
                temperature=0.3,
                max_tokens=400,
                task="orchestrator",   # 账本 A131：落 llm_calls.task（⛔ 不改路由/模型/成本）
            )
            self._llm_call_count["full"] += 1
            self._llm_estimated_cost += 0.004
            return reasoning.strip()
        except Exception as e:
            logger.warning("post-decision analysis failed: %s", e)
            return ""

