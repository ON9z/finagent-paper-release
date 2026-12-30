"""Trading-hours auto scheduler with network time sync and sleep resilience.

Fires agent pipeline at key times every trading day:
- 09:25  Pre-market briefing
- 11:35  Mid-day check
- 15:05  Post-market full pipeline
- 20:00  Evening reflection

Key features:
- Network time (NTP) for accuracy, local fallback
- No strict time window — fires anytime after scheduled time if not yet run
- Survives sleep/wake: on resume, immediately checks and fires missed events
- Keeps system awake during trading hours
"""

import contextlib
import json
import os
import threading
import time as time_module
from datetime import date, datetime, time, timedelta
from typing import Optional, Callable

from src.utils import atomic_state
from src.utils.logging_config import get_logger
# ⭐⭐ 账本 `T-6` 的 D4 重构 · **阶段 0（影子期）**（2026-10-01）：
#   ⚠ 目的 = **先把「谁和谁互斥」量出来**，⛔ 不改任何控制流（⛔ 不阻断、⛔ 不等待）✓
#   ⭐ 形状见 `docs/T6-D4-refactor-design-20261001.md`；⭐ 锁本体复用本仓已有的
#     `src/utils/resource_lock.py`（⛔ 不新建第 4 处手写锁 —— 那条有计数闸管着）✓
from src.utils.resource_lock import LOCK_DIR, resource_lock, window_lock_path

logger = get_logger(__name__)

#: ⭐ **参与「盘后屏障」的事件** —— ⚠ 判据不是「哪些事件重要」，而是
#: **「哪些事件在跑的时候，下游那两件事不能并发写同一张表」**（顾问逐字纠正过：
#: 那两处等待的本质是**串行屏障**，⛔ 不是「等两件写库」）✓
#: ⚠ 故这里只放**上游**：`post_market`（写 `stock_daily_qfq` 的前置）与 `factor_pnl`（读它）✓
_BARRIER_EVENTS = ("post_market", "factor_pnl")

#: ⭐ 屏障锁的**资源名**（⚠ **按【被争用的那个东西】命名，⛔ 不按事件名**）——
#: ⛔ 若按事件名命名，`post_market` 与 `factor_pnl` 会拿**两把不同的锁** ⇒ 谁也挡不住谁 ⇒ 屏障失效 ✓
_BARRIER_RESOURCE = "post_market_barrier"

#: ⭐⭐ D4 阶段 0 的**观察出口** —— 每次「屏障锁被占」落一行 jsonl（⚠ 与锁**同目录** ⇒ 概念一致；
#: ⭐ 且在盘上 ⇒ **跨重启保留**）✓
_SHADOW_LOG = os.path.join(LOCK_DIR, "d4_shadow.jsonl")


def _shadow_record(event_name: str, window: str) -> None:
    """⭐ D4 阶段 0 的观察出口。

    ## ⚠ 为什么必须【落文件】，⛔ 不能只打日志（⚠ 本笔实测到的真问题）

    ⭐ `web_server` 由 `watchdog.bat` 以 `start /min "" "%PYTHON%" -m src.web_server` 起，
    ⛔ **没有任何重定向** ⇒ ⚠ `logger.warning` 只会落进**一个最小化的控制台窗口**
    ⇒ ⭐ **观察数据会随那个窗口一起消失** ✓
    ⚠ 而本仓**已经吃过这个形状**（`restart_and_verify.py` 的 docstring 逐字：它由计划任务起、
    「**没有任何重定向** ⇒ **计划任务的 stdout 默认被丢弃**」）⇒ ⭐ 判据：**「只打印」不是出口** ✓

    ## ⭐ 观察怎么用（⚠ 可复跑）

        grep -c . logs/locks/d4_shadow.jsonl        # 被占次数
        # 逐条看：cat logs/locks/d4_shadow.jsonl

    ⛔ **绝不影响调度**：全程 try/except，失败**静默** —— ⚠ 一次观察不该把被观察的东西弄挂 ✓
    """
    try:
        import json as _json
        os.makedirs(LOCK_DIR, exist_ok=True)
        with open(_SHADOW_LOG, "a", encoding="utf-8") as f:
            f.write(_json.dumps(
                {"ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                 "event": event_name, "window": window}, ensure_ascii=False) + "\n")
    except Exception:
        pass

# 持久化「今日已跑事件」状态, 防止 web_server 重启后冷启动把 post_market 等
# 已跑过的事件当「错过」再跑一遍(08-25 盘后 reflection 因此重复跑 ~6 次,
# importance 被 smart_remember 指纹去重每次 +0.02 抬到虚高)。见记忆
# finagent-learning-check-20260825。
_STATE_FILE = r"<EXCLUDED_DATA_ROOT>\database\scheduler_state.json"

# ⚠ backlog #7(2026-09-25): **模块级**共享锁（原先每个实例一把 `self._state_lock`）。
#   本进程里 `TradingScheduler` 有**两个**构造点（`web_server.py:3036` 起的那把，
#   与 `orchestrator.scheduler` 的惰性那把）⇒ 每实例一把锁 = **两个实例之间零互斥**
#   ⇒ 交替 `os.replace` ⇒ **互相抹掉对方的 `_last_run`**。改成模块级后，
#   「同进程多实例」与「跨进程」两条路各有自己的闸（后者见 `atomic_state.state_lock`）。
_STATE_LOCK = threading.RLock()

# Key trading schedule (Beijing Time, UTC+8)
SCHEDULE = [
    ("pre_market", time(9, 25), "盘前简报"),
    # itick 全球行情每日增量 → itick_daily 表(贵金属/美元指数/全球股指)。放 9:20(盘前简报前):
    # 隔夜全球数据此刻才定稿——美股收盘 4-5am 北京时间、伦敦金银/外汇 UTC 自然日 8am 定稿、
    # 恒生 16:00 已定。批量 klines 2 次调用(forex+indices 各一批), 幂等 INSERT OR REPLACE。
    # 故意**不进 _TRADING_DAY_EVENTS**: 全球市场在 A股节假日仍交易, 应该天天补。
    ("itick_daily", time(9, 20), "itick全球行情增量"),
    # 集合竞价快照: 9:25 竞价撮合后采集 final 快照落 observation_auction 观察层累积
    # (forward-only, API 无历史)。9:30 起 ~55-70 批 × 100 只 ≈ 40-60s, 轻量走进程内。
    ("auction_collect", time(9, 30), "集合竞价采集"),
    ("mid_day", time(11, 35), "午间检查"),
    ("post_market", time(15, 5), "收盘全流程"),
    # 期货主连日线每日更新 → futures_daily 表(tqsdk 主连, ~9s 轻量)。期货 15:00 日盘收盘后
    # 当日数据即就绪, 放 16:00 避开 post_market 的 SQLite 写高峰(正常 ~15:25 结束, Sina 主源
    # 失效回退 tencent/akshare 时可达 16:00+, 09-15 实测 15:40 仍在采被重启误杀); 写独立表
    # futures_daily, 与 factor_pnl/qfq_daily 无并发冲突。观察层数据, 失败不阻断(不 raise)。
    ("futures_daily", time(16, 0), "期货主连日线更新"),
    # 因子P&L追踪: 全量重算观察层 12 条(factor×variant×horizon; 见 observation-tracker-config.json)
    # 横截面(~20min 重活), 必须等 post_market
    # 的 stock_daily 采集写完之后再跑(正常 ~15:25; Sina 失效回退时 16:05 可能仍没写完→读残缺),
    # 且独立子进程隔离 OOM。16:05 落在
    # keep-awake(8:50-16:30)窗口内, handler 内再显式 prevent_sleep 兜底跨 16:30。
    ("factor_pnl", time(16, 5), "因子P&L追踪"),
    # 前复权日线每日追加: 必须在 factor_pnl(16:05, ~20min) 之后跑, 否则 factor_pnl 读到
    # 的是「追加进行中」的半更新 qfq。16:30 起跑 ~2h(全宇宙 ~6800 只后端缺口追加), 当日
    # factor_pnl 用昨日 qfq(1 日滞后, 对 h=20 前向观察无影响), 追加把 qfq 补到当日供次日用。
    ("qfq_daily", time(16, 30), "前复权日线追加"),
    # zzshare 语义采集(涨停原因/板块爆点/AI报告/热搜) → 观察层, 供 LLM 研究员参考。
    # 盘后 18:30: plates_rank 数据 ~18:01 才定稿(其 time 字段), 且排在 qfq_daily(16:30~18:30)
    # 之后避免与 stock_daily_qfq 并发。轻量(约 20 次 HTTP), 进程内跑, 不隔离。
    ("zzshare_semantic", time(18, 30), "zzshare语义采集"),
    # mairui 历史涨停池(T+1 定稿) → limitup_pool_mairui 表(封单资金 zj, 可回 2020)。
    # 落地理由: 该表此前**零调度** —— 唯一驱动是随会话死掉的 session cron, 后果是
    # 2025-02-13→2026-07-15 **348 交易日断层**(占 21%, 且落在 split=0.7 的 test 段)。
    # 放 18:40: zzshare(18:30 轻量 ~20 次 HTTP)之后, 且避开 post_market/qfq_daily 的写高峰。
    # 跑**无参数默认模式**(扫描 index_daily 全区间 + done 集合过滤)⇒ 断电/宕机数天也能自愈;
    # 不用 `--days 3` —— 那只补 3 天, 3 天以上的断层要人工。稳态 = 1 请求/交易日。
    # 交易日专属: 采集器自己按 index_daily 过滤交易日(非交易日 = 0 次 HTTP), 但仍登记,
    # 免得节假日冷启动时白起一个子进程。
    ("mairui_ztgc", time(18, 40), "mairui涨停池(T+1)"),
    # mairui 历史**跌停池**(T+1 定稿) → limitup_pool_dtgc(跌停封单资金 zj, 可回 2020)。
    # 同族端点(`/hslt/dtgc`) ⇒ ⚠ 与 mairui_ztgc **共用** mairui 配额池(500/日) 与
    # `_LOCK_RESOURCE="mairui_quota"` 的**当日窗口锁**; 而那道锁在撞上时是
    # **「后来者跳过并 rc=0」**（mairui_pool_common.main 的 `[锁] ... → 本次跳过`）,
    # ⛔ 不是排队 ⇒ 三个 mairui 事件**必须隔开**, 挤在一起会**静默**少采一天。
    # 放 19:20: 在 mairui_ztgc(18:40, 最坏 ~10min) 与 announcements(19:10) 之后,
    # evening(20:00) 之前。
    # ⚠⚠ 为什么**两步**(`--days 30` + 无参数默认模式) —— 本仓自己量出来的:
    #   `plan()` 的 `end` **硬编码为「昨天」** ⇒ 本表天然滞后 1 交易日(故哨兵容差取 1);
    #   而 `planned = todo[:limit]` 是按日期**升序**取前 N。⭐ 2026-10-09 实测
    #   (`--dry-run`): 本表未采 **1600** 个交易日, 而单批上限 400 ⇒ **要 4 天才排到「最近」**
    #   ⇒ 若不先跑 ①, 那几天表尾**不动** ⇒ 哨兵会在第 2 天起连续 FAIL(容差 1)。
    #   ① `--days 30`: 先锁住「最近 30 个交易日」(≈10 请求, 幂等) ;
    #   ② 无参数默认模式: 再从最早(2020-01-01)起排干历史断层。两者都幂等可续。
    # 交易日专属: 采集器自己按 index_daily 过滤交易日(非交易日 = 0 次 HTTP), 但仍登记,
    # 免得节假日冷启动时白起一个子进程。
    ("mairui_dtgc", time(19, 20), "mairui跌停池(T+1)"),
    # mairui 历史**炸板池**(T+1 定稿) → limitup_pool_zbgc(炸板样本, 与 ztgc 的 zbc>0 互斥不冗余)。
    # 与上面 mairui_dtgc **同形**(同族端点 `/hslt/zbgc`、同锁、同两步、同容差 1) ⇒ 理由不重复;
    # 放 19:40 = 与 mairui_dtgc(19:20, 最坏 ~8min) 隔开 20min, 且仍在 evening(20:00) 之前。
    ("mairui_zbgc", time(19, 40), "mairui炸板池(T+1)"),
    # 天启至数 ApocData 连板天梯(/limit-step) → limit_board_ladder(连板 2..N 的梯队, 每日快照)。
    # 放 19:00: 在 mairui_ztgc(18:40)之后、evening(20:00)之前, 且当日榜单此时已定稿。
    # **1 次配额/日**(免费档 200/日, 走 src/utils/source_quota.py 记账)。
    # ⚠ 未登记进 EVENT_BUDGET_MIN 会落到 DEFAULT(90min) —— 已显式登记为 60。
    # 交易日专属: 「连板天梯」是当日概念, 非交易日没有。
    ("limit_board", time(19, 0), "连板天梯(ApocData)"),
    # ApocData 公告**原料**采集(逐股, 见 src/data/market/announcements_apocdata.py)。
    # 放 19:10: limit_board(19:00)之后 —— 连板天梯是池子的组成部分之一, 先采它池子才全。
    # ⚠ **逐股, 1 股 1 次** (实测: /announcements 没有全市场模式, 四种按日期写法全 HTTP 400)
    #   ⇒ 池子大小 = 配额消耗 ⇒ 模块内硬上限 DAILY_CAP=150, 触顶**响亮报数**。
    # ⚠ 只采**原料**(公告全文); AI 解析是第二步(用户 09-22 定调: DeepSeek 主)。
    ("announcements", time(19, 10), "公告原料采集(ApocData)"),
    ("evening", time(20, 0), "晚间复盘"),
    # PandaAI 每日算力巡检 → logs/panda_credit_daily.log（脚本自己追加一行/次）。放 20:45:
    # 在 evening(20:00)之后, 且离 23:59 作废还有 3 小时余量。只巡检, ⛔ 不带 --spend。
    # ⚠【为什么在调度器里而不是 session cron】(2026-09-27, 账本 A74): 原驱动是一条 recurring
    #   session cron, **7 天后自动过期(≈2026-10-01)** ⇒ 到期即【静默断】, 而它看起来一直在工作。
    #   与 zzshare_semantic(本文件上方 :74 的注释) 完全同型 —— 那条也是"唯一驱动是随会话死掉的
    #   session cron" ⇒ 同样改挂日任务。⛔ 别只是再挂一次 cron 续命。
    # ⚠【故意不进 _TRADING_DAY_EVENTS】: 算力按【自然日】作废 ⇒ 节假日照样到期、照样要巡检,
    #   与 itick_daily 同理(那条的理由是"全球市场在 A股节假日仍交易, 应该天天补")。
    # ⚠ 花钱政策未开: 脚本自身也只到「计划」为止(panda_credit_daily.py:164-165 逐字
    #   「此处刻意留空, 不是忘了写」) ⇒ 本条是**只读巡检**, 不产生任何外部副作用。
    ("panda_credit", time(20, 45), "PandaAI 算力巡检"),
    # 因子总结一致性检查（账本 `10` 的残余；⚠ **它不是「未接线的功能」** —— 见下）。
    # ⚠【它是什么】：`scripts/check_summary_consistency.py` —— 一个**只读**的独立一致性
    #   检查器，断言 4 条算术不变量：代码侧因子清单（`factor_library.FACTORS` + 本脚本内的
    #   `DIMENSIONS`）与 DB 登记表 `factor_registry` 之间必须**双向**加总自洽。rc=0 通过 /
    #   rc=1 有矛盾。⛔ 它不写任何库。
    # ⚠【要防的事故（已发生过）】：有人往代码侧清单加了新因子却忘了在登记表登记 ⇒
    #   「代码意图 28 个 vs 实库 23 个」这种漂移**持续了若干天**，因为**没有任何东西会去跑它**
    #   （账本 `10` 实测：`.bat`/`.ps1`/计划任务/进程内调度表**四条通路全部零命中**）。
    # ⭐【为什么是【这个形状】】：账本 `10` 的残余**逐字**：「唯一与 `A22` 相容的形状 =
    #   挂进【已有的】进程内 `TradingScheduler`」⇒ 即**在已有入口内加一个事件**，
    #   ⛔ 不是新建计划任务/.bat/顶层驱动（`APPLY-G3.json` 原给的「新建调度入口」与
    #   `A22` 结案教训「挂到**已有**通道（准则 09『别新建入口』）」相反）。
    # ⚠⚠【为什么是【独立事件】而不是挂进 `panda_credit`(20:45) 分支】—— 这是**有意的，
    #   别「顺手合并」**：A16 的契约是**一个分支末尾恰好一个产出声明**（`return {...}` 一个 dict）。
    #   `panda_credit` 是「算力巡检」，本条是「因子账本一致性」——两件不相干的事塞进一个分支
    #   ⇒  `events_status` 只能记**一个** status ⇒ 状态字段重新变成「**主动误导**」
    #   （那正是 `A16` 存在的理由），且失败时**主体挂错**（算力巡检报了 failed，而真正坏的是
    #   因子账本）⇒ 同族教训 [[work-style-attribution-needs-the-owner-file]]。
    #   ⚠ 外部顾问建议过「并入 20:45 只读巡检分支」；⚠ 它当时拿到的是我**概括过**的 A22，
    #   而账本 `10` 自己的判词（上面那句）**支持独立事件** ⇒ 采账本，不采顾问。
    # ⚠【为什么不进 `_TRADING_DAY_EVENTS`】：它查的是**代码侧清单 vs DB 登记表的静态账**，
    #   与「今天开不开市」无关 —— 周末/节假日照样有人改代码、改库（账本 `10` 记的漂移就是
    #   「持续若干天」而不是「持续若干个交易日」）。与 `panda_credit`/`itick_daily` 同理。
    # ⚠【为什么 20:40】：锚点是**逻辑阶段**「日终盘点 / 健康评分之前的第一步」，⛔ 不是随便挑的
    #   钟点。20:40 = 当天最后一件事（20:45 只读巡检 = 日终盘点）**之前一步**，且晚于
    #   `evening`(20:00)。⇒ 当天引入的漂移**当天**就进 `events_status`（`failed` 会扣健康分
    #   并告警），⛔ 不跨日。⚠ 为什么不在盘前：它查的是账本/登记面，不是交易路径，盘前跑
    #   只会把告警挤到开盘前最忙的窗口。
    ("summary_consistency", time(20, 40), "因子总结一致性检查"),
    # 因子生成闭环(立项B P1) → generated_factors/(审计 jsonl + rejected/ + survived/)。
    # ⚠【用户 2026-10-08 裁决 `MC-3`=**排期**】⇒ 本条即那次裁决的落地；授权见
    #   `docs/anchor/MECH-FROZEN.md` **第六次解冻**（同批含 MC-1/MC-2）。
    # ⚠【它写什么】：**只写仓内目录** `generated_factors/`（record-only）——
    #   ⛔ 不写任何生产库、⛔ 不自动接线 `factor_hypotheses`/执行账本。
    #   设计逐字（`docs/factor-generation-loop-design.md` §4.8）：**不自动 promote，不自动接线**，
    #   survive 候选要**人审**才进观察层 ⇒ 排期它**不会**产生任何可交易的副作用 ✓
    # ⚠⚠【为什么是 22:00 —— ⭐ 判据 = **晚于当日所有其它事件的【最坏预算上界】**】：
    #   各事件「起跑点 + `EVENT_BUDGET_MIN`」的最晚者是 `evening`（20:00 + 120min = 22:00）
    #   ⇒ 取 22:00 = 当日**最后一个**可能仍在跑的重活收口之后。
    #   ⚠ 依据取自本文件自己的 `EVENT_BUDGET_MIN`（⛔ 不是"随便挑个晚钟点"）：
    #     post_market 15:05+240=19:05 · qfq_daily 16:30+300=**21:30**（写 `stock_daily_qfq` 的
    #     那个写者）· panda_credit 20:45+60=21:45 · summary_consistency 20:40+60=21:40
    #     · evening 20:00+120=**22:00** ← 最晚。
    #   ⚠ **本事件读全市场 df（与 `factor_pnl` 同量级的重活）**，故安排在各重活之后。
    #   ⚠⚠ **未核**：上面「避免与 `evening` 抢内存」这句是**推断**（我没量过 `evening` 的峰值内存，
    #     也没量过本事件在真实库上的峰值）⇒ 若实测确有大内存争用，第一顺位调整是挪到 22:30
    #     （一行改动），**第二顺位**才是给它加等待屏障（⚠ `_BARRIER_EVENTS` 当前是**影子期**，
    #     只记不阻断 ⇒ 别指望它替你串行）。
    # ⚠【为什么**不**进 `_TRADING_DAY_EVENTS`】：它吃的是**历史**序列（`--since 2018-01-01`），
    #   与「今天开不开市」无关；且 LLM 预算/研究进度按**自然日**计 —— 与 `panda_credit`/`itick_daily`
    #   /`summary_consistency` 同理（三条都不进）。⚠ 周末由 `_tick` 的 `weekday()>=5` 早退兜住。
    ("factor_generation", time(22, 0), "因子生成闭环(LLM写码→沙箱→回测)"),
    # 因子研究员闭环(提案→作弊审计→回测→落库)；⭐ 2026-10-14 用户批准
    #   「把 factor_researcher.run() 接入排期」。⚠【与 factor_generation 是**两套子系统**】：
    #   后者跑 `scripts/run_factor_generation.py`，**只写仓内** `generated_factors/`（record-only，
    #   ⛔ 不碰生产库）；本事件跑 `src.agent.factor_researcher --propose N`，**写生产库
    #   `factor_hypotheses`** 并喂 MC-1 消费者（`docs/reverse-candidates.jsonl`）。
    # ⚠【它解除的是 Q2「反向计价」对象的**休眠**】：`run()` 是 `_backtest_one`→`_verdict`→
    #   `direction_signal` 的**唯一**通路，此前**不在任何自动路径上** ⇒ 库里的 verdict 全不带
    #   direction_signal ⇒ MC-1 消费者恒无输入（对象已造、线已接，而【入口饿着】）。
    # ⚠【为什么 23:15】：与 factor_generation 同为「读全市场 df」的重活，须排在它**之后**
    #   （22:00 + 其 60min 预算 = 23:00）⇒ 取 23:15 避免两个重活并发抢内存。
    # ⚠【为什么不进 `_TRADING_DAY_EVENTS`】：同 factor_generation —— 吃**历史**序列，
    #   与「今天开不开市」无关；周末由 `_tick` 的 `weekday()>=5` 早退兜住。
    ("factor_researcher_propose", time(23, 15), "因子研究员闭环(提案→回测→落库)"),
]


def schedule_banner(schedule: list | None = None) -> str:
    """启动横幅: 从 `SCHEDULE` **派生**事件清单(可测纯函数)。

    ⚠⚠ 2026-09-23 修。原实现是 `web_server.py:2919` 里一个**写死的字面量**:
        print("  Scheduler: 09:25/11:35/15:05/20:00 events (auto-triggered)")
    而 `SCHEDULE` 当时已有 **13 个事件** ⇒ **横幅漏报 9 个**
    (`itick_daily` / `auction_collect` / `futures_daily` / `factor_pnl` / `qfq_daily` /
     `zzshare_semantic` / **`mairui_ztgc` 18:40** / `limit_board` / `announcements`)。

    **危害不是"少一行字"**: 2026-09-23 早盘我就是**拿这行日志判断**「18:40 的 mairui
    事件到底加载了没有」——照它读，结论会是**"没有"**, 而它其实**已注册**
    (`_TRADING_DAY_EVENTS` 里就有)。⚠ 与 [[finagent-no-scheduled-deploy]] 那条
    「任务名在说谎」**同一个形状**: **标签不是行为**(记忆 `work-style-done-marker-only-for-terminal-jobs`)。

    ⇒ 判据: **横幅里的事件集合必须 == `SCHEDULE` 的事件集合**（两侧任一多/少都该被发现）。
      故连 **数量**一起打印 —— 数不对一眼可见。
    """
    sch = SCHEDULE if schedule is None else schedule
    ordered = sorted(sch, key=lambda e: (e[1].hour, e[1].minute))
    hhmm = "/".join(e[1].strftime("%H:%M") for e in ordered)
    return f"  Scheduler: {len(ordered)} events — {hhmm} (auto-triggered)"


# 交易日专属事件(非交易日跳过): factor_pnl/qfq_daily 依赖当日 stock_daily 采集, 同属交易日专属。
# zzshare_semantic 同样依赖当日盘后定稿数据, 也属交易日专属。
_TRADING_DAY_EVENTS = ("pre_market", "auction_collect", "mid_day", "post_market",
                       "futures_daily", "factor_pnl", "qfq_daily", "zzshare_semantic",
                       "limit_board", "announcements",
                       "mairui_ztgc", "mairui_dtgc", "mairui_zbgc")

# 每个事件 status 停在 "running" 多久才算「卡死」(见 TradingScheduler._stuck_events)。
#
# ⚠️ 必须是 **per-event 预算**, 不能用单一全局常量: 各 handler 的合法时长差一个量级,
# 任何单值都会误伤最长的那一个。09-17 的 v1 修复用了全局 90min, 结果把 post_market
# 的假阳性换成了 qfq_daily 的假阳性 —— qfq_daily 16:30 起跑 ~2h(scheduler.py:57-59),
# 90min 时(18:00)必然误报, 每个正常交易日都报一次「中途死亡」。
#
# 定标依据(取实测上限 × 余量, 不凭印象):
#   post_market  09-08 实测 15:05→17:14 = **129min**(web_server.py:2341), 取 240
#   qfq_daily    16:30 起 ~2h, 子进程超时 4h(web_server.py:2445), 取 300
#   factor_pnl   基线 ~26min, 子进程超时 60min, 取 120
# 未列入的事件用 DEFAULT。改 handler 时长时**必须同步改这里**。
EVENT_BUDGET_MIN = {
    "pre_market": 60,
    "auction_collect": 60,
    "mid_day": 60,
    "post_market": 240,
    "futures_daily": 60,
    "factor_pnl": 120,
    "qfq_daily": 300,
    "zzshare_semantic": 60,
    # mairui_ztgc 09-19 接入。稳态 ~5s(1 日 ≈1 请求 + 落库); 最坏 400 日缺口 × 1s 节流
    # + 落库 ≈ 7-10min, 子进程硬超时 1500s(web_server.py 同名 handler)。取 60 留足余量。
    "mairui_ztgc": 60,
    # mairui_dtgc / mairui_zbgc(2026-10-09 接入)。同上, **但是两步**:
    #   ① `--days 30`(≈10 请求 ≈15s) + ② 默认模式(最坏 400 请求 ≈ 7-10min)
    #   ⇒ 两个子进程串行, 最坏 ≈ 15min; 每个子进程硬超时 1500s。
    #   取 60 留足余量(⛔ 未登记会落到 DEFAULT=90 —— 显式登记让预算表自解释)。
    "mairui_dtgc": 60,
    "mairui_zbgc": 60,
    # limit_board 09-22 接入。稳态 = **1 次 HTTP + 1 次落库**(≈秒级);
    # 采集器自带 50 行上限告警(API 的 limit 静默截断)。取 60 留足余量。
    "limit_board": 60,
    # announcements: 86 只(09-22 实测池) × (1 请求 + 0.6s 节流) ≈ 2min; 满上限 150 只 ≈ 3.5min。
    # 取 60 留足余量。
    "announcements": 60,
    "itick_daily": 60,
    # panda_credit(2026-09-27 接入, 账本 A74): 只读巡检 —— 1-2 次 HTTP(余额 + 假设队列)
    # + 追加 1 行日志, 秒级。取 60 留足余量。
    "panda_credit": 60,
    # summary_consistency(账本 `10` 接入): 只读检查 —— 起一个子进程跑
    # `scripts/check_summary_consistency.py`(纯本地: 一次 import + 一次 SELECT, 无 HTTP),
    # 秒级。取 60 留足余量。⚠ 登记它是**因为**未登记的会落到 `STUCK_AFTER_MIN_DEFAULT`(90)
    # ⇒ 显式登记让预算表**自解释**（同 `limit_board` 那条的理由）。
    "summary_consistency": 60,
    # factor_generation(MC-3 接入, 2026-10-08 用户裁决「排期」): 一批 5 条候选 ——
    #   设计 §6 逐字「批量 N=5 一轮 ~1-2 分钟」; 首次跑另有一次性代价(全市场 df 载入 +
    #   parquet + 预计算 28 现有因子做新颖性比对)。⭐ 子进程硬超时取 2700s(web_server 同名
    #   handler) ⇒ 预算取 60 让「卡死」报警**晚于**子进程被杀(2700s=45min < 60min) ✓
    # ⚠ 未登记会落到 `STUCK_AFTER_MIN_DEFAULT`(90)—— 显式登记让预算表自解释
    #   (同 `limit_board`/`summary_consistency` 那条的理由)。
    "factor_generation": 60,
    # factor_researcher_propose(2026-10-14 用户批准接入排期): 一批 N=3 条候选 ——
    #   run() 一次性代价 = 全市场 df 载入 + 相关矩阵(~20s) + 每条一次回测；LLM 提案 3 次。
    #   子进程硬超时取 2400s(40min) ⇒ 预算取 60 让「卡死」报警**晚于**子进程被杀 ✓
    "factor_researcher_propose": 60,
    "evening": 120,
}
STUCK_AFTER_MIN_DEFAULT = 90

# ---- A16(2026-09-23): 「handler 跑了但 0 产出」不许报 ok ----------------------
# 主症状实测(09-23): `{"itick_daily": {"status":"ok","ts":"09:20:18","error":""}}`,
#   而当日实际落库 **0 条** + 两次 401。链路: `increment()` 的两批 klines 各抛异常
#   → 被它自己的 `except: continue` 吞掉 → 返回 `{}` → `total=0` 被 print 出来
#   → handler **正常 return** → `_dispatch` 无条件 `_mark("ok")`。
#   「ok」的定义是「跑完了」, 而这里**跑了但什么都没产出** ⇒ 状态字段**主动误导**。
#   同族记忆: [[work-style-wired-but-never-seen]] / 「跑了≠产出」。
#
# 判据(**默认拒绝**, 本项目硬规矩 [[work-style-guard-shape-default-deny]]):
#   **handler 不声明产出数 ⇒ 状态不能是 ok。**
#   沉默(没声明)与「明确声明无产出」必须分开 —— 否则**下一个加事件的人**
#   会自动继承一个假的 ok, 且没有任何人被通知(这正是 A14/mairui 的形状:
#   靠人眼发现, 不是靠机制)。
#
# ⚠ 取值 `empty` / `unverified` **有意不是** `failed`:
#   `failed` 会扣 /api/health 分并触发告警; 而「0 产出」在**幂等**采集器上
#   (当日无新数据 / 早就采完 / 无缺口不写)是**正常**的 —— 报成 failed 会把
#   告警训成噪音(同 `_stuck_events` docstring 里 09-17 的教训)。
#   它们只是**不许叫 ok**, 且必须**可见**(见 `get_status().empty_today`)。
OUTCOME_NO_COUNT = "no-count"


def judge_outcome(outcome) -> tuple[str, str, str]:
    """把 handler 的**产出声明**判成 `(status, error, note)`。纯函数, 可喂靶。

    handler 的契约(见 `web_server.on_schedule_event` 每个分支末尾的 `return`):
        return {"produced": <落库行数 int>, "target": "<写到哪>", "note": "..."}
        return {"produced": OUTCOME_NO_COUNT, "target": ..., "note": "<证据在哪>"}

    `OUTCOME_NO_COUNT` 是**显式声明**「本事件不产出可计数行」(子进程事件/复合复盘)。
    它**必须**带非空 `note` 说明真正的证据在哪, 否则与「没声明」同样判 `unverified`:
    一个**不用解释的口子 = 没有口子**。
    """
    if not isinstance(outcome, dict) or "produced" not in outcome:
        return (
            "unverified",
            "handler 未声明产出数(默认拒绝: 不声明 ⇒ 不报 ok)。修法=在该事件分支末尾 "
            'return {"produced": <落库行数>|OUTCOME_NO_COUNT, "target": "...", "note": "..."}',
            "",
        )
    target = str(outcome.get("target") or "").strip()
    note = str(outcome.get("note") or "").strip()
    produced = outcome.get("produced")
    if produced == OUTCOME_NO_COUNT:
        if not note:
            return ("unverified",
                    "声明了 no-count 但 note 为空 —— 必须写清产出证据在哪(否则等于没声明)",
                    "")
        return ("ok", "", note)
    # ⚠ `bool` 是 `int` 的子类: `True > 0` ⇒ 会被静默当成 1 条产出。显式挡掉。
    #   (同族教训: [[work-style-guard-wrong-missing-value]] —— 判据要取**类别**不取字面值)
    if isinstance(produced, bool) or not isinstance(produced, int):
        return ("unverified",
                f"produced 类型非法({type(produced).__name__}) —— 只接 int 或 "
                f"{OUTCOME_NO_COUNT!r}", "")
    if produced < 0:
        return ("unverified", f"produced 为负({produced}) —— 计数不可能是负数", "")
    if produced > 0:
        return ("ok", "", note or f"{target or '产出'} {produced}")
    return ("empty",
            f"跑了但 0 产出 — {target or '产出目标未声明'}(handler 正常返回, 一行都没写)",
            note)


# ---- backlog #80: 调度线程自身的存活探针 -------------------------------------
# WHY: `_run` 循环每轮调 `get_network_time()` 与 `_is_trading_day()`。前者有 timeout=3,
#   后者(akshare)没有 ⇒ 网络挂起时**循环永久停摆**, 而 `thread.is_alive()` 恒为 True。
#   web_server._health_monitor 只查 is_alive ⇒ 卡住时 health 仍报 100, 全天事件不触发。
#   心跳 = 每轮循环写一个时刻, 让「活着」和「在推进」变成两件事。
#
# 定标: 正常节拍 = CHECK_INTERVAL(30s) 或 CHECK_INTERVAL_ACTIVE(10s) + 单轮 tick 耗时
#   (tick 是本地 DB + 缓存日历, 秒级)。取 180s = 慢节拍的 6 倍, 远高于抖动,
#   又远低于最小的事件预算(60min) —— 在「事件卡死」报警之前很久就能报出「循环卡死」。
SCHEDULER_HEARTBEAT_STALE_SEC = 180
# `_is_trading_day` 里 akshare 日历调用的硬墙钟上界。akshare 不暴露 timeout 参数,
# 故用 future.result(timeout=) 兜。超时后退避, 免得每个 tick 都泄漏一个卡住的线程。
CALENDAR_FETCH_TIMEOUT_SEC = 20
CALENDAR_TIMEOUT_BACKOFF_SEC = 600

# Keep-awake window. Must cover the post-market collection run, which starts
# at 15:05 and normally returns ~15:25 (serial full-market stock_daily) plus
# the 15:30 money-flow/valuation jobs. On Sina-primary failure it falls back to
# tencent/akshare and can run past 16:00 (09-15: killed at 15:40 mid-collection).
# A 15:10 cutoff lets the machine sleep mid-collection and truncate the batch
# (observed 2026-08-18: 3460/5453).
TRADING_START = time(8, 50)
TRADING_END = time(16, 30)
CHECK_INTERVAL = 30  # seconds between checks
CHECK_INTERVAL_ACTIVE = 10  # seconds during active hours


def _fetch_time_from_url(url: str, parser: str = "http_date",
                         extra_headers: dict = None) -> datetime | None:
    """Fetch Beijing time from a single URL. Returns None on failure."""
    from datetime import timezone as dt_timezone, timedelta as dt_timedelta
    from email.utils import parsedate_to_datetime
    import urllib.request, json as _json
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        if extra_headers:
            headers.update(extra_headers)
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=3) as resp:
            if parser == "http_date":
                date_str = resp.headers.get("Date", "")
                if date_str:
                    utc_dt = parsedate_to_datetime(date_str)
                    return (utc_dt + dt_timedelta(hours=8)).replace(tzinfo=None)
            elif parser == "json_datetime":
                data = _json.loads(resp.read().decode())
                dt_str = data.get("datetime", "")
                if dt_str:
                    return datetime.fromisoformat(dt_str).replace(tzinfo=None)
    except Exception:
        pass
    return None


_last_ntp_sync: Optional[datetime] = None
_NTP_SYNC_INTERVAL = 1800  # 30 minutes between network time syncs


def get_network_time() -> datetime:
    """Get current Beijing time (UTC+8) from network (cached 30min).
    Fires 3 sources in parallel, takes first successful result (~1s)."""
    global _last_ntp_sync

    now_local = datetime.now()
    # Only sync every 30 minutes; system clock drift is negligible in that window
    if _last_ntp_sync is not None:
        elapsed = (now_local - _last_ntp_sync).total_seconds()
        if elapsed < _NTP_SYNC_INTERVAL:
            return now_local

    from concurrent.futures import ThreadPoolExecutor, as_completed

    sources = [
        ("https://www.baidu.com", "http_date", None),
        ("https://hq.sinajs.cn/list=sh000001", "http_date",
         {"Referer": "https://finance.sina.com.cn"}),
        ("https://worldtimeapi.org/api/timezone/Asia/Shanghai", "json_datetime", None),
    ]

    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {
            executor.submit(_fetch_time_from_url, url, parser, headers): url
            for url, parser, headers in sources
        }
        for future in as_completed(futures):
            result = future.result()
            if result is not None:
                for f in futures:
                    f.cancel()
                _last_ntp_sync = result
                return result

    # Fallback: local time
    _last_ntp_sync = now_local
    return now_local


# backlog #80: 日历抓取失败/超时后的退避截止时刻(epoch 秒)。0 = 不处于退避。
_calendar_timeout_until: float = 0.0


def _set_calendar_backoff(err: Exception) -> None:
    """进入退避: CALENDAR_TIMEOUT_BACKOFF_SEC 内不再发起 akshare 日历调用。

    WHY 必须退避: `future.result(timeout=)` 只是**放弃等待**, 底层线程仍在
    `requests` 里阻塞且无法被杀(CPython 无线程级取消)。不退避 ⇒ 每个 tick(10-30s)
    都再泄漏一个卡住的线程 ⇒ 一分钟十几个僵尸线程, 比原缺陷更糟。
    """
    global _calendar_timeout_until
    _calendar_timeout_until = time_module.time() + CALENDAR_TIMEOUT_BACKOFF_SEC


def _prevent_sleep():
    """Request system to stay awake (Windows)."""
    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000002)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
    except Exception:
        pass


def _allow_sleep():
    """Allow system to sleep again."""
    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)  # ES_CONTINUOUS
    except Exception:
        pass


# Public aliases so event handlers (web_server) can hold the system awake for
# the full duration of a long post-market pipeline.
prevent_sleep = _prevent_sleep
allow_sleep = _allow_sleep


class TradingScheduler:
    """Background scheduler with network time sync and sleep resilience.

    Unlike cron-based approaches, this scheduler survives sleep/wake:
    - On every tick, checks if an event's time has passed AND it hasn't run today
    - No strict time window — fires even hours after scheduled time if missed
    - Prevents system sleep during trading hours (8:50-15:10)

    Usage:
        sched = TradingScheduler()
        sched.on_event = lambda name, desc: print(f"[{name}] {desc}")
        sched.start()
    """

    def __init__(self):
        self._thread: Optional[threading.Thread] = None
        self._running = False
        # ⭐⭐ 账本 `#80`（2026-10-01）：本进程的启动时刻 —— `_stuck_events` 用它**替代【24h 上界】**。
        #   ⚠ 原 24h 尘封的**目的逐字**是「防『陈旧状态』（**进程早亡但 state 里仍留 `running`**）」
        #     ⇒ ⭐ 而「这条 `running` 是不是【本进程】写的」用**启动时刻比较**就能判，
        #       ⛔ 不需要猜年龄、⛔ 也不需要新增 owner/generation/heartbeat 四件套 ✓
        #   ⭐ 语义：`started < self._started_at` ⇒ 上个进程留下的 ⇒ **尘封**（原位保留）；
        #           `started >= self._started_at` ⇒ **本进程自己写的** ⇒ ⭐ 即使 > 24h 也**照报** ✓
        self._started_at: datetime = datetime.now()
        # ⚠ 这两个必须在 `_load_state()` **之前**初始化 —— `_load_state` 会置
        #   `_state_corrupt`, 若初始化写在它后面就会把 True 覆盖回 False
        #   (2026-09-20 实踩: 测试里 `_state_corrupt` 恒 False, 损坏保护形同虚设)。
        # backlog #81: True = 状态文件存在但解析失败 = 状态未知(非「今天没跑」)。
        self._state_corrupt: bool = False
        # backlog #80: (date, is_trading) 单日缓存, 防 HTTP handler 触发网络调用。
        self._trading_day_cache: Optional[tuple[date, bool]] = None
        # backlog #80: 调度循环心跳(monotonic 秒)。None = 循环从未跑过。
        self._last_loop_ts: Optional[float] = None
        self._last_run: dict[str, str] = self._load_state()  # event -> date string (persisted across restarts)
        # event -> {"date","status","ts","error"}; status ∈ running/ok/failed/skipped
        # ⚠ 只记录结果, **不**据此自动补跑 —— 见 _check_and_fire 的长注释。
        self._last_status: dict[str, dict] = self._loaded_status
        self.on_event: Optional[Callable] = None
        self._was_asleep = False
        self._first_tick = True  # Skip all missed events on startup
        # 保护 _last_status/_save_state 并发写。⚠ #7：**指向模块级共享锁**（不再是每实例一把），
        #   见 `_STATE_LOCK` 处的说明。保留 `self._state_lock` 这个属性名, 免得改到别处。
        self._state_lock = _STATE_LOCK

    def _load_state(self) -> dict[str, str]:
        """Load last-run state from disk so a restart doesn't re-fire today's events.

        兼容两种磁盘格式:
          旧(扁平): {"pre_market": "2026-08-27", ...}
          新(带壳): {"_last_run": {...}, "_status": {event: {...}}}
        旧文件读进来 _status 为空, 不影响运行。

        ⚠ backlog #81(2026-09-20): 必须区分两种「读不出」——
          (a) 文件**不存在** = 首次运行, 合法空状态 ⇒ 返回 {}。
          (b) 文件在但**解析不了** = 被写坏(截断/半写/非法 JSON) ⇒ 状态**未知**,
              不是「今天什么都没跑」。置 `_state_corrupt`, 由 `_tick` 决定不补跑。
        原实现把 (a)(b) 一起 `except: return {}` ⇒ 截断文件被读成「全新一天」⇒
        冷启动把今天所有已过点事件当「错过」全量补跑(**含 post_market 下单链路**)。
        这就是「幽灵补跑整日」的完整链条。

        ⚠ backlog #7(2026-09-25): 读/写逻辑搬进 `src/utils/atomic_state.py`(共享实现),
        本函数只保留**本文件特有**的语义(两种磁盘格式、`_state_corrupt` 的处置)。
        新增两件事: ① **顺手回收陈旧 tmp**(仅超时且 pid 不存在); ② **checksum 校验**
        —— 抓「合法 JSON 但内容对不上」(位翻转/错 tmp 被 replace) 这一类, 截断那类
        `json.load` 本来就拦得住。⚠ 无 `_checksum` 的旧文件按 v1 **接受**。
        """
        self._loaded_status: dict[str, dict] = {}
        self._state_corrupt = False
        # ① 回收陈旧 tmp —— 每进程一次。⚠ `_save_state` 只删**自己**的 tmp,
        #    进程被 kill/断电时留下的那份**没人管** ⇒ 单调累积(准则 13)。
        try:
            _removed = atomic_state.cleanup_stale_tmps(_STATE_FILE)
            if _removed:
                logger.warning("Scheduler 回收陈旧状态临时文件", removed=_removed)
        except Exception as e:
            logger.warning("Scheduler 回收陈旧 tmp 失败(忽略, 不影响启动)", error=str(e))
        data, status = atomic_state.read_state(_STATE_FILE)
        if status == "missing":
            return {}                       # (a) 首次运行
        if status == "corrupt":
            # (b) 损坏。**只拷贝不改动原件** —— 若是瞬时占用(杀软/索引器)而非真损坏,
            #     把唯一的状态文件 rename 走会造成不必要的状态丢失。
            self._state_corrupt = True
            bad = atomic_state.quarantine(_STATE_FILE)
            if bad:
                logger.error("Scheduler state file CORRUPT -> copy quarantined", quarantine=bad)
            else:
                logger.error("Scheduler state file CORRUPT (quarantine failed)", path=_STATE_FILE)
            return {}
        if "_last_run" in data:
            st = data.get("_status") or {}
            self._loaded_status = st if isinstance(st, dict) else {}
            lr = data.get("_last_run") or {}
            return lr if isinstance(lr, dict) else {}
        return data           # 旧扁平格式

    def _save_state(self) -> None:
        """Persist last-run state (event -> date) so web_server restart stays idempotent.

        ⚠ backlog #81(2026-09-20): 原实现 `open(_STATE_FILE, "w")` 是
        **truncate-then-write**, 非原子 —— 进程在 `json.dump` 中途被杀(或磁盘满/断电)
        就留下**半个 JSON**。配合 `_load_state` 的静默 `return {}`, 下次启动即
        「幽灵补跑整日」。修法: 临时文件 + `fsync` + `os.replace`(Windows 走
        MoveFileEx, 同卷原子) ⇒ 截断窗口从「整个 dump 时长」缩到 0: 读者要么看到
        旧文件、要么看到新文件, **不会看到半个**。
        ⚠ 原来还把异常 `pass` 掉 —— 写失败意味着「下次重启会重跑今天的事件」,
          这种后果不能静默, 改成 logger.error。

        ⚠ backlog #7(2026-09-25): 搬进 `atomic_state.write_state`(同一实现两处复用),
        另加 **跨进程文件锁**(旁路 `.lock`, 见 `atomic_state.state_lock` 的失败方向)。
        ⚠ `_state_lock` 已改为**模块级**共享 RLock —— 原先是 `self.`(每实例一把),
          而本进程里 `TradingScheduler` 有**两个**构造点(`web_server.py:3036` 起的那个
          与 `orchestrator.scheduler` 的惰性那个) ⇒ 两个实例**互不互斥**、交替 `replace`
          ⇒ **互相抹掉对方的 `_last_run`** ⇒ 正是"重复跑"的来源。
        ⚠ **仍未解决的一半(已报用户)**: 锁只让**写**不交错, ⛔ 不阻止**丢失更新**
          (各持自己内存里的 `_last_run`, 后写覆盖先写)。根治要"锁内重读 + 合并",
          那是**语义改动**, ⛔ 未获授权不动。
        """
        with _STATE_LOCK:
            try:
                atomic_state.write_state(_STATE_FILE, {
                    "_last_run": self._last_run,
                    "_status": getattr(self, "_last_status", {}),
                })
            except Exception as e:
                logger.error("Scheduler state save FAILED "
                             "(restart may re-fire today's events)", error=str(e))

    def _mark(self, event_name: str, today_str: str, status: str,
              error: str = "", note: str = "") -> None:
        """记录事件执行结果(running/ok/failed/skipped/empty/unverified/unwired), 落盘。

        `note`(A16 起): handler 对**产出**的声明原文(条数, 或 no-count 的理由) ——
        让 `events_status` 能回答「这个 ok 是**凭什么**给的」, 而不是只有一个裸结论。
        ⚠ 只**新增**键, 不删改旧键: 消费方(`failed_today`/`_stuck_events`)都是按键取值,
          新增键对它们透明(已核: 全仓只有 `== "failed"` / `== "running"` 两处比较)。
        """
        with self._state_lock:
            self._last_status[event_name] = {
                "date": today_str, "status": status,
                "ts": datetime.now().strftime("%H:%M:%S"),
                "error": error[:300],
                "note": note[:300],
            }
            self._save_state()

    def _run_handler_and_mark(self, event_name: str, description: str,
                              today_str: str) -> str:
        """跑 handler, 再按它的**产出声明**落状态。返回 status。

        ⚠ 这是全仓**唯一**的 handler→status 通路: 启动补跑(同步)与主循环(独立线程)
          **都**必须走这里。改前是两处各自 `_mark(..., "ok")` —— 只修一处就是
          **半个修复**, 而半个修复比没有修复更误导(准则 17 / `work-style-fix-class-then-regrep`)。
          结构上由 `tests/test_a16_zero_output_not_ok.py` 的 AST 断言兜住(全文件只允许
          出现一次 `self.on_event(...)` 调用, 且它必须在这个函数里)。
        """
        try:
            # ⭐⭐ 账本 `T-6` 的 D4 重构 · **阶段 0（影子期）**（2026-10-01）：
            #   ⭐ 对**参与屏障的事件**取一把**窗口锁**，⚠ 而**拿到与否都不改变行为** ——
            #     `not got` ⇒ **只记一条**，⛔ 不阻断、⛔ 不等待 ✓
            #   ⚠ 为什么挂在这里：⭐ 本方法是**全仓唯一的 handler→status 通路**
            #     （它自己的 docstring 逐字；⚠ 且已有 AST 守卫 `test_a16_zero_output_not_ok` 兜着）
            #     ⇒ ⭐ 一处覆盖**启动补跑**与**主循环**两条通路 ✓
            #   ⭐ 影子期要回答的问题只有两个：
            #     ① **`would-block` 是不是恒 0**（⚠ 恒 0 ⇒ 持有侧根本没生效）
            #     ② **观察到「上游在跑时下游想进」的实际次数与时刻**（⭐ 那才是阶段 1 的依据）
            #   ⚠⚠ **必须保持 `self.on_event(...)` 在全仓只有【一处】** ——
            #     `tests/test_a16_zero_output_not_ok.py` 的 AST 断言就是这么写的
            #     （⭐ 我第一版写成 if/else 两处 ⇒ **那条守卫正是为拦这个而存在**）
            #     ⇒ ✅ 形状：**锁的上下文对象**二选一，`on_event` 只有一处 ✓
            _lock_cm = (resource_lock(window_lock_path(LOCK_DIR, _BARRIER_RESOURCE, str(today_str)),
                                     log=logger)
                        if event_name in _BARRIER_EVENTS else contextlib.nullcontext(True))
            with _lock_cm as _got:
                if not _got:
                    # ⚠ **影子期：只记，⛔ 绝不阻断**（⭐ 这一行就是阶段 0 的全部行为）✓
                    logger.warning("D4/shadow: 屏障锁被占 —— 本事件与他者并发（⛔ 阶段 0 不阻断）",
                                   ev=event_name, window=str(today_str))
                    _shadow_record(event_name, str(today_str))
                outcome = self.on_event(event_name, description)
        except Exception as e:
            # handler 上抛 ⇒ failed(与改前一致: 抛了就一定是 failed, 不会被误记 ok)。
            self._mark(event_name, today_str, "failed", str(e))
            # ⚠ 2026-09-23 修: 原为 `logger.error(..., event=ev, ...)` —— structlog 的
            #   **保留首位键就是 `event`**(消息本体) ⇒ 传 `event=` 会抛
            #   `TypeError: got multiple values for argument 'event'`。
            #   即**「handler 抛异常」这条路自身的日志是坏的**(异常还没记完就又炸一次)。
            #   实测: 本文件的 `test_handler_that_raises_is_still_failed` 抓到它。
            #   ⇒ 关键字改成 `ev=`(非保留键)。
            logger.error("Event handler error", ev=event_name, error=str(e))
            return "failed"
        status, error, note = judge_outcome(outcome)
        self._mark(event_name, today_str, status, error, note)
        if status != "ok":
            # 响亮报数: 状态字段之外**必须**留一条日志 —— 否则「为什么不 ok」
            # 只能靠人去读源码猜。⚠ 同样不能用 `event=`(structlog 保留键)。
            logger.warning("Event finished without ok", ev=event_name,
                           status=status, error=error)
        return status

    @property
    def is_running(self) -> bool:
        return self._running

    def start(self):
        """Start the scheduler in a background daemon thread."""
        # 线程已死但 _running 仍 True(真崩溃)时需重建线程, 否则直接 return 会永久空转。
        if self._running and self._thread is not None and self._thread.is_alive():
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        logger.info("Trading scheduler started (network time + sleep resilient)")

    def stop(self):
        """Stop the scheduler."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        _allow_sleep()
        logger.info("Trading scheduler stopped")

    def _run(self):
        """Main scheduler loop with dynamic check interval."""
        last_tick = 0.0
        while self._running:
            now = time_module.time()
            # Detect sleep: if > 90s since last tick, we were sleeping
            if last_tick > 0 and (now - last_tick) > 90:
                self._was_asleep = True
                logger.info("Wake detected — checking for missed events")

            try:
                self._tick()
            except Exception as e:
                logger.error("Scheduler tick error", error=str(e))

            last_tick = time_module.time()
            # backlog #80: 心跳**必须写在 tick 之后**。写在之前的话, 一个卡死的 tick
            # 会让心跳停在「刚进 tick」那一刻, 依然能测出停摆但不精确;
            # 写在之后, 心跳间距 = 一轮真实耗时 ⇒ 停摆立刻反映为 age 增长。
            # 用 monotonic(不受系统时间被 NTP 校正的影响)。
            self._last_loop_ts = time_module.monotonic()

            # Dynamic interval: faster during trading hours
            current_t = datetime.now().time()
            if TRADING_START <= current_t <= TRADING_END:
                _prevent_sleep()
                time_module.sleep(CHECK_INTERVAL_ACTIVE)
            else:
                _allow_sleep()
                time_module.sleep(CHECK_INTERVAL)

    def _tick(self):
        """Single scheduler tick — fire any events whose time has passed."""
        # Use network time for accuracy
        now = get_network_time()
        today = now.date()
        today_str = str(today)

        # First tick after startup: fire the most recent missed event.
        # If started at 15:10, fire post_market. If before 09:25, wait normally.
        if self._first_tick:
            self._first_tick = False
            # 周末冷启动: 不触发任何事件(与正常路径 weekday>=5 return 一致), 不标记已运行
            if today.weekday() >= 5:
                return
            # ⚠ backlog #81: 状态文件损坏 ⇒ 「今天跑过什么」**未知**, 不是「什么都没跑」。
            #   此时**拒绝补跑**: 沿本文件 :423-432 已确立的风险排序 ——
            #   「重跑 = 重复下单。在不确认每个 handler 幂等之前, 这比漏跑更危险」。
            #   把已过点的事件标记为 failed(而非 skipped)是**故意**的:
            #   /api/health 只读 failed_today/stuck_today, 标 skipped 等于没告警,
            #   而「今天的事件确实没跑」在语义上就是失败。告警必须写在写者内部。
            #   ⚠ 本判**先于** `_is_trading_day` —— 这条路不需要日历, 没必要让一个
            #     已知要放弃的启动路径再去打一次网络(最长 20s)。
            # ⚠ 直接取属性, **不要**用 `getattr(..., False)` 兜底: 那样在属性缺失
            #   时会静默当成「状态没损坏」⇒ 正是 `work-style-selfheal-needs-target`
            #   那类假阴性。该属性由 __init__ 恒定建立, 缺失就该 AttributeError。
            if self._state_corrupt:
                _why = "状态文件损坏, 拒绝补跑(避免重复下单)"
                _n = 0
                for event_name, event_time, _d in SCHEDULE:
                    if now > datetime.combine(today, event_time):
                        self._last_run[event_name] = today_str
                        self._mark(event_name, today_str, "failed", _why)
                        _n += 1
                self._save_state()      # 用良好的新文件覆盖损坏状态, 次日自愈
                logger.error("Scheduler started with CORRUPT state -> catch-up REFUSED",
                             events_marked_failed=_n)
                return

            is_trading = self._is_trading_day(today)

            missed_events = []
            for event_name, event_time, description in SCHEDULE:
                if self._last_run.get(event_name) == today_str:
                    continue  # 已跑过(持久化状态), 重启不重跑
                event_dt = datetime.combine(today, event_time)
                if now > event_dt:
                    missed_events.append((event_name, event_time, description))

            if missed_events:
                # Fire ALL missed events in chronological order (oldest first)
                logger.info(f"Scheduler startup: firing {len(missed_events)} missed events")
                for event_name, event_time, description in missed_events:
                    # 交易日专属事件在非交易日(节假日)冷启动时跳过, 避免幻影交易
                    if event_name in _TRADING_DAY_EVENTS and not is_trading:
                        logger.info(f"  Skip (non-trading day): [{event_name}] {description}")
                        continue
                    # ⚠ 先标记再触发(与主循环 _tick 对齐), 不要「跑完再统一标记」。
                    #   否则重活(如 qfq_daily ~2h 阻塞 subprocess)期间进程被重启, 该事件
                    #   未落盘 → 重启后 first-tick 又当「错过」重跑一遍。09-08 实锤:
                    #   20:32/20:58 两次重启, qfq_daily 每次重跑, 回补子进程被杀→重启→再杀,
                    #   永远跑不完, 还和 factor_pnl 撞 SQLite 文件锁。先落盘 _last_run,
                    #   中途崩了 status 卡 running(stuck_today 可报警), 不盲目补跑(同主循环)。
                    self._last_run[event_name] = today_str
                    self._mark(event_name, today_str, "running")
                    self._save_state()
                    if self.on_event:
                        logger.info(f"  Catch-up: [{event_name}] {description}")
                        # A16(09-23): 原来这里是「on_event 不抛 ⇒ _mark("ok")」。
                        # 与主循环的 `_dispatch` 是**两条各自判 ok 的通路** ⇒ 统一到
                        # `_run_handler_and_mark`(内部已 catch → failed, 异常路径行为不变)。
                        self._run_handler_and_mark(event_name, description, today_str)

            # Mark ALL past events as done to avoid re-firing
            for event_name, event_time, _ in SCHEDULE:
                event_dt = datetime.combine(today, event_time)
                if now > event_dt:
                    self._last_run[event_name] = today_str
            self._save_state()
            return

        # Weekend skip
        if today.weekday() >= 5:
            return

        # Check if trading day
        is_trading = self._is_trading_day(today)

        # Check each scheduled time
        for event_name, event_time, description in SCHEDULE:
            event_key = f"{today_str}_{event_name}"

            # Already ran today?
            if self._last_run.get(event_name) == today_str:
                continue

            # Time not yet passed?
            event_dt = datetime.combine(today, event_time)
            if now < event_dt:
                continue

            # Time has passed and not yet run → FIRE
            # No strict window: fires even if hours late (sleep recovery)

            # Trading-day-only events skip on non-trading days
            if event_name in _TRADING_DAY_EVENTS and not is_trading:
                # Still record as "skipped" so we don't keep checking
                self._last_run[event_name] = today_str
                self._mark(event_name, today_str, "skipped", "非交易日")
                continue

            # ⚠ 这里**故意**在执行前就标记 _last_run —— 不要「修」成执行后再标记。
            #   两种失败模式必须权衡:
            #     先标记(现状): handler 中途崩 → 当日不再补跑, 剩余步骤永久缺失。
            #     后标记(诱人的"修法"): handler 中途崩 → 下一轮(60s后)整个重跑,
            #       而 post_market 是「收盘全流程」, 前半段含**下单/落库**,
            #       重跑 = 重复下单。在不确认每个 handler 幂等之前, 这比漏跑更危险。
            #   所以真正的缺陷不是「标记早了」, 是「崩了没人知道」。修法是把结果
            #   记下来并可观测(running→ok/failed), 让 /api/health 能报警,
            #   而不是盲目自动补跑。要不要自动补跑, 取决于逐个 handler 确认幂等性,
            #   那是单独一件事。
            self._last_run[event_name] = today_str
            self._mark(event_name, today_str, "running")
            delay = (now - event_dt).total_seconds() / 60
            delay_str = f" ({delay:.0f}min late — wake recovery)" if delay > 5 else ""
            logger.info(
                "Scheduler firing event=%s time=%s%s",
                event_name, event_time.strftime("%H:%M"), delay_str,
            )

            if self.on_event:
                # 独立线程派发: 一个事件 handler 卡死(如 post_market 卡在 Sina
                # 重试)不得阻塞调度循环, 否则后续事件(如 20:00 evening/学习官)
                # 永远不会触发。08-28 post_market 卡 6.5h 导致 evening 未跑。
                # _last_run 已在派发前标记, 保证每个事件当日只跑一次(不重复下单)。
                def _dispatch(ev: str = event_name, desc: str = description,
                              ts: str = today_str) -> None:
                    # A16(09-23): 原为「handler 不抛异常 ⇒ `_mark("ok")`」——
                    # 这正是主症状的来源(itick_daily 09-23 实际 0 条 + 两次 401, 却报 ok)。
                    # 改走统一通路: 按 handler 的**产出声明**判
                    # (不声明 ⇒ unverified, 声明 0 ⇒ empty, 两者都**不是** ok)。
                    self._run_handler_and_mark(ev, desc, ts)
                threading.Thread(
                    target=_dispatch, daemon=True,
                    name=f"sched-{event_name}",
                ).start()
            else:
                # ⚠ 2026-09-23 改（总账 A16 的「无 handler」分支）：
                #   原为 `self._mark(..., "ok", "no handler")` —— **事件没有任何 handler，
                #   却记成 "ok"**。「ok」的定义是「跑完了」，而这里**什么都没跑**。
                #
                # ⚠ 实测（09-23，枚举 SCHEDULE vs web_server.py 的 dispatcher 分支）：
                #   当时 **13/13 全对上** ⇒ 这条路径**当前不是活的**，是**潜在**的。
                #   ⇒ 不许把它报成「修掉了一个正在发生的静默失败」。
                #
                # 为什么仍要改（用户永久要求：做任何事都要考虑未来）：
                #   ① 下次往 `SCHEDULE` 加事件、忘了在 `web_server.on_schedule_event`
                #      加分支 ⇒ 该事件会**静默地什么都不做，并显示 ok**。
                #      这正是 `mairui_ztgc`「调度已接线但未生效」的同形状
                #      （A14/d-20260919；当时靠人眼发现，不是靠机制）。
                #   ② `events_status` **有**消费者：A14 的验收判据就是
                #      `events_status.mairui_ztgc == "ok"` ⇒ 假 ok 会让验收**假绿**。
                #
                # ⚠ 状态取值 `"ok"/"running"/"failed"/"skipped"` 之外新增 `"unwired"`：
                #   已核消费者（09-23 grep 全仓）：`failed_today` 只比 `=="failed"`、
                #   `_stuck_events` 只比 `=="running"` ⇒ **新值对它们透明**，不会误触。
                #   ⚠ 而 A14 那种 `== "ok"` 的判据会**正确地变红** —— 那正是要的效果。
                self._mark(event_name, today_str, "unwired", "no handler")

    def _is_trading_day(self, d: date) -> bool:
        """Check if date is a trading day via Sina calendar (cached).

        ⚠ backlog #80: `SinaClient.get_trade_calendar()` 最终调
        `ak.tool_trade_date_hist_sina()`, 而 akshare 内部 requests **不暴露 timeout**
        ⇒ 网络挂起时本函数**永不返回**。它每天必在**调度线程**上被调用 ⇒ 调度循环
        永久停摆而线程仍 is_alive。故用 `future.result(timeout=)` 加硬墙钟上界。
        ⚠ 超时**杀不掉**底层线程(CPython 限制), 所以必须**退避**: 否则每个 tick 都会
        再泄漏一个卡住的线程。退避期内直接走「周一到周五」兜底(本函数原有行为)。
        """
        # 已算出过的答案本进程内复用: `get_status`(HTTP handler)也会调到这里,
        # 若走网络会把一次仪表盘请求拖到 20s。只缓存**成功**的日历答案 ——
        # 退避期的「周一到周五」兜底在节假日是错的, 缓存它会让错值粘一整天。
        if self._trading_day_cache is not None and self._trading_day_cache[0] == d:
            return self._trading_day_cache[1]
        if time_module.time() < _calendar_timeout_until:
            return d.weekday() < 5          # 退避期内不再发起(避免线程堆积)
        try:
            from concurrent.futures import ThreadPoolExecutor
            from src.data.sources.sina_client import SinaClient

            def _fetch():
                sc = SinaClient(cache_enabled=True)
                return sc.get_trade_calendar()

            with ThreadPoolExecutor(max_workers=1) as ex:
                cal = ex.submit(_fetch).result(timeout=CALENDAR_FETCH_TIMEOUT_SEC)
            if cal is not None and len(cal) > 0:
                trade_dates = set(cal.iloc[:, 0].astype(str))
                res = str(d) in trade_dates
                self._trading_day_cache = (d, res)
                return res
        except Exception as e:
            _set_calendar_backoff(e)
            logger.warning("Trading calendar unavailable -> weekday fallback",
                           error=str(e))
        return d.weekday() < 5

    # ---- backlog #80: 存活探针 + 「该跑没跑」 ---------------------------------

    def loop_age_seconds(self) -> Optional[float]:
        """距上一次调度循环心跳的秒数; None = 循环从未跑过(未启动/已退出)。"""
        if self._last_loop_ts is None:
            return None
        return time_module.monotonic() - self._last_loop_ts

    def is_loop_stuck(self, threshold_sec: int = SCHEDULER_HEARTBEAT_STALE_SEC) -> bool:
        """#80: 线程**活着但循环不推进**(卡在无超时的网络调用里)。

        ⚠ 与 `is_running` / `thread.is_alive()` 的区别是本质的: 那两者对「卡在
        requests 里」**恒为 True**。web_server._health_monitor 只查 is_alive ⇒
        卡住时 health 仍报 100 而全天事件一个都不触发(09-18 实测过这种「全空但 100」)。
        """
        age = self.loop_age_seconds()
        return age is not None and age > threshold_sec

    def missing_events(self, now: datetime | None = None,
                       grace_min: int = 10) -> list:
        """#80: 今天**该跑却没跑**的事件 —— 时刻已过 + 超过宽限 + 无 `_last_run` 记录。

        ⚠ 与 `_stuck_events` 互补, 两者覆盖面不相交:
          `_stuck_events` 判「跑了但 status 卡在 running」—— 前提是**先有一条记录**。
          本条判「压根没启动」—— 那种情况下 `_last_status` 里**一条记录都没有**,
          故原实现的两条告警(failed_today/stuck_today)对它**全盲**。
          08-28 实测: 今日事件全空、handler 一个没跑, health 仍报 score 100。

        非交易日不报: 周末直接返回空; `_TRADING_DAY_EVENTS` 在非交易日会被标
        「skipped」并写 `_last_run`, 因此天然不会落到这里。
        宽限 grace_min 用来吸收「时刻刚到、tick 还没转到」的竞态(实际延迟 ≤30s)。
        """
        if now is None:
            now = datetime.now()
        today = now.date()
        if today.weekday() >= 5:
            return []
        today_str = str(today)
        is_trading = self._is_trading_day(today)
        out = []
        for event_name, event_time, _desc in SCHEDULE:
            if self._last_run.get(event_name) == today_str:
                continue
            due = datetime.combine(today, event_time)
            if now < due + timedelta(minutes=grace_min):
                continue
            if event_name in _TRADING_DAY_EVENTS and not is_trading:
                continue        # 非交易日豁免(与 _tick 的跳过逻辑一致)
            out.append(event_name)
        return out

    def get_next_event(self) -> Optional[dict]:
        """Get the next scheduled event."""
        now = get_network_time()
        today = now.date()
        today_str = str(today)

        for event_name, event_time, description in SCHEDULE:
            if self._last_run.get(event_name) == today_str:
                continue
            event_dt = datetime.combine(today, event_time)
            if now < event_dt:
                return {
                    "event": event_name,
                    "time": event_time.strftime("%H:%M"),
                    "description": description,
                    "in_seconds": (event_dt - now).total_seconds(),
                }
        return None

    def _stuck_events(self, now: datetime | None = None) -> list:
        """status==running 且持续超过**该事件自己的预算**(EVENT_BUDGET_MIN)才判「卡死」。

        ⚠️ running 是 handler **执行中的正常状态**, 不是异常。只看 status=="running"
        会让每个正常执行中的事件都误报: 09-17 实测 itick_daily 起跑 10s 就被报
        「调度事件中途死亡」, health 100→75, 19s 后正常跑完回 100 → 报警被训成噪音,
        真卡死时反而被忽略。

        ⚠️ 也不能用单一全局阈值: 各 handler 合法时长差一个量级(qfq_daily ~2h vs
        itick_daily 秒级), 任何单值都会误伤最长那位 —— 这正是 v1(全局 90min)的错。

        回归测试见 tests/test_stuck_events.py(加它就是因为 v1 没有测试而被重犯)。

        #157 修(09-18): 加可选 `now` 参数 —— 原来硬取 `datetime.now()`, 导致测试无法注入
        固定时刻 ⇒ 该测试**时间依赖**(当 now 的当日分钟数 < mins_ago 时, now-mins_ago
        跨到前一日, 而 `ts` 只有时分秒 ⇒ 拼出的时间戳落在未来 ⇒ 误判不卡死)。
        实测: 同一套件 23:13 跑 356 passed/0 failed, 01:0x 跑 386 passed/**15 failed**。
        参数化后测试可注入固定 now ⇒ 时间无关。**默认行为不变**(None ⇒ 真实 now)。
        """
        out = []
        if now is None:
            now = datetime.now()
        # #81 连带: 用锁内拷贝遍历, 避免与 _mark 的并发写撞 RuntimeError。
        _last_run, last_status = self._snapshot()
        for k, v in last_status.items():
            if v.get("status") != "running":
                continue
            budget = EVENT_BUDGET_MIN.get(k, STUCK_AFTER_MIN_DEFAULT)
            try:
                started = datetime.strptime(f"{v['date']} {v['ts']}",
                                            "%Y-%m-%d %H:%M:%S")
            except (KeyError, ValueError, TypeError):
                out.append(k)          # ts 缺失/坏 → 无法判龄, 保守仍报
                continue
            # #156 修(09-18): **删掉 `v["date"] != str(date.today())` 过滤** ——
            # `_mark` 写的 date 是**事件启动日**，而 ts **只有时分秒**；
            # 跨午夜运行的事件（post_market 240min / qfq_daily 300min / factor_pnl 120min
            # 都可能跨）其 date 是**昨天** ⇒ 原过滤把它们**整段跳过** ⇒ 即使远超预算也永不报卡死。
            # 改为只按「从启动到 now 的时长 vs 该事件自己的预算」判定 —— 跨午夜自然成立。
            # ⚠ 原过滤的本意应是防「陈旧状态」（进程早亡但 state 里仍留 running）。
            #    保留这个保护，但改用**时间上界**而非「必须今天」：超过 24h 视为尘封，不报。
            age = now - started
            # ⚠⚠ 2026-10-01 修（账本 `#80`）：⭐ **24h 上界【换掉】** —— 它有一个**永久失明**的洞：
            #   「**单个**事件卡 `running` 且 **> 24h**、而循环整体仍在推进」这个形状
            #   ⇒ `is_loop_stuck()` = False（它判的是「**整个循环**不推进」）· 本条 = 不报（尘封）
            #   ⇒ ⭐ **两边都不报** ✓
            #   ⭐ 而那段注释**自己写了尘封的目的**：「防『**陈旧状态**』（**进程早亡但 state 里
            #   仍留 `running`**）」⇒ ⭐ 那么「**这条记录是不是本进程写的**」才是真判据 ——
            #   用**启动时刻**比较即可（⛔ 不必猜年龄）✓
            #   ⭐ 于是：早于本进程 ⇒ 上个进程的陈旧状态 ⇒ 尘封（原位保留）；
            #          晚于/等于本进程 ⇒ 本进程自己写的 ⇒ **照报**（即使 > 24h）✓
            #   ⚠ 边界（照实）：⭐ 若本进程**真的**活着跑了一个事件 > 24h，那正是要报的；
            #     ⚠ 而「上个进程的 running 永远不会被报」这件事**在语义上是对的**（它已经不是现场）✓
            if started < self._started_at:
                continue               # 上个进程留下的陈旧 running ⇒ 不报，防永久误报
            if age >= timedelta(minutes=budget):
                out.append(k)
        return out

    def _snapshot(self) -> tuple[dict, dict]:
        """在锁内取 `_last_run`/`_last_status` 的**浅拷贝**, 供无锁只读消费。

        ⚠ backlog #81 连带(2026-09-20): 原来 `get_status` 与 `_stuck_events` 都
        **无锁**遍历 `_last_status`, 而 `_mark`(handler 线程)同时往里写 ⇒ 遍历中
        字典变长会抛 `RuntimeError: dictionary changed size during iteration`
        ⇒ `/api/status` 直接 500。取值拷贝后, 消费者既不会撞上这个异常, 也不必
        在**持锁**状态下做可能打到网络的活(`_is_trading_day` 最长 20s)——
        那会把 handler 线程的 `_mark` 一起堵住。
        """
        with self._state_lock:
            return dict(self._last_run), {k: dict(v)
                                          for k, v in self._last_status.items()}

    def get_status(self) -> dict:
        """Get scheduler status for dashboard."""
        today_str = str(date.today())
        last_run, last_status = self._snapshot()      # 锁内取拷贝
        # 下面几项可能触发网络(日历)⇒ 一律在锁**外**算。
        stuck = self._stuck_events()
        loop_age = self.loop_age_seconds()
        return {
            "running": self._running,
            "today": today_str,
            "events_today": {k: v for k, v in last_run.items() if v == today_str},
            "next_event": self.get_next_event(),
            "schedule": [{"event": e, "time": t.strftime("%H:%M"), "desc": d}
                         for e, t, d in SCHEDULE],
            "time_source": "network",
            "was_asleep": self._was_asleep,
            # 今日各事件的**执行结果**(不只是「触发过」)。events_today 只能回答
            # 「标记了吗」, 而标记发生在执行前 → 崩了也是「已标记」。要判断
            # 「跑完了吗」必须看这里的 status。
            "events_status": {k: v for k, v in last_status.items()
                              if v.get("date") == today_str},
            "failed_today": [k for k, v in last_status.items()
                             if v.get("date") == today_str
                             and v.get("status") == "failed"],
            # ---- A16(09-23): 「跑了但没有产出」的两类, 与 failed **分开列** ----
            #   empty_today      handler **声明**了产出数, 但数出来是 0
            #                    (幂等采集器「本次无新增」/ 上游被吞掉的失败都在这里)
            #   unverified_today handler 根本**没声明**产出数 ⇒ 默认拒绝, 不给 ok
            # ⚠ 为什么**不**并进 failed_today: 这两类**不**扣 /api/health 分
            #   (else 每天都会误报空枪, 告警被训成噪音)。但不并入 ≠ 可以看不见 ——
            #   它们必须能被一条查询捞出来, 否则就回到 A16 的「状态字段主动误导」。
            # ⚠ 边界: 这两个字段目前**只有** `/api/scheduler`(`get_status`)暴露,
            #   `/api/health` 的扣分逻辑**未**接线(那次改动在 web_server 的 health 块,
            #   不在本次授权范围)。⇒ 它们是**可观测**, 不是**会告警**。
            "empty_today": [k for k, v in last_status.items()
                            if v.get("date") == today_str
                            and v.get("status") == "empty"],
            "unverified_today": [k for k, v in last_status.items()
                                 if v.get("date") == today_str
                                 and v.get("status") == "unverified"],
            # status 卡在 running **超过该事件自己的预算** = 进程在 handler 执行
            # 中途死了(崩溃/休眠/被杀)。⚠️ 必须带时长门槛: running 本身就是执行中
            # 的正常状态, 无门槛会让每次正常执行都误报(见 _stuck_events docstring)。
            "stuck_today": stuck,
            # ---- backlog #80 存活探针 + 「该跑没跑」 ----
            # 下面两个字段覆盖 _stuck_events / failed_today 的盲区:
            #   loop_stuck    线程活着但循环不推进(卡在无超时网络调用)
            #   missing_today 该跑却没跑(连一条状态记录都没有, 前两者全盲)
            "loop_age_sec": None if loop_age is None else round(loop_age, 1),
            "loop_stuck": self.is_loop_stuck(),
            "heartbeat_stale_sec": SCHEDULER_HEARTBEAT_STALE_SEC,
            "missing_today": self.missing_events(),
            "state_corrupt": self._state_corrupt,
        }
