# -*- coding: utf-8 -*-
"""数据新鲜度哨兵（只读）—— 「表停更 X 天」必须由脚本说出来，不靠人偶然发现。

存在理由（2026-09-19，A12）:
  `valuation_baostock_hist` **停更 10 天**（`max=2026-09-08`）而**无人知**：
  scheduler 没有它的事件、`web_server` 里 0 命中 —— 它只在被人想起来时才动。
  这与 `finagent-*` 记忆里记的那个元模式**第 2 次复发**同型：
  **「一次性回补 + 无每日接线」的表，停更后没有任何传感器会响。**

⚠ 本脚本**只读**（`mode=ro`）—— **不做**写库接线（那一步等用户确认，见 A12）。
⚠ **2026-10-01 补一句（账本 `A130`）**：⭐ 本脚本**新增了一个开关 `--notify`**（有 FAIL 时推一次飞书）。
  ⭐ **默认⛔不推** ⇒ ⛔ 「只读」这条契约**未被破坏**（⚠ 但**多了一个副作用 ⇒ 就多了一个开关**，
  这是本笔的处置形状）✓ ⭐ 且它**只推 `fails`**（有生产者却落后），⛔ 不推「设计如此」的停更 ✓

⚠ 口径（**这决定了它会不会变成假阳性机器**）:
  ① **滞后按「交易日」不按「日历日」**。日历日口径下，每个周一都会把「周一 vs 周五」
     报成「滞后 3 天」⇒ 周末/节假日必然误报。交易日序列直接取自
     `stock_daily` 的 `DISTINCT date`（已有索引 `ix_stock_daily_date`，实测 0.000s）——
     **它本身就是我们已采集到的交易日历**，不需要联网也不需要新表。
  ② **「无每日生产者」的表不判 FAIL，只报事实 + 标注设计如此**。
     `valuation_baostock_hist` 的停更是**写在代码里的设计**
     （`backfill_valuation_hist_recent.py:4`：「无每日追加器(value 因子已证伪, 活估值走
     valuation_daily / valuation_baostock_daily)」）⇒ 停更本身**不是缺陷**，
     缺的是**传感器**。把它判成 FAIL 会让哨兵第一天就变成噪声源，
     然后所有人学会忽略它 —— 那比没有哨兵更坏。

  ⚠ ②的反面（2026-09-20 修）：**「无每日生产者」这个标签它自己也会说谎**。
     `valuation_baostock_daily` 曾被列进 `NO_PRODUCER`，理由写的是「无调度事件」——
     而事实是它在 `backup_task.bat:68` 有接线（`if %IS_TRADE%==1` 块内）。
     ⇒ **一张有生产者的表被永久豁免 FAIL**，正是
     `work-style-guard-must-fail-on-known-bad` 说的「守了一个永不为真的条件」；
     它比没有守卫更坏：**买走注意力**（docstring ①③ 之外的第三种失效）。
     ⇒ 该集合的判据 = **在三个接线位置（`*.bat` / `src/agent/scheduler.py` /
     `src/web_server.py`）里找不到这张表的写者**（一次性回补脚本不算：它只在被人
     想起来时才动）。判据由 `find_producers()` 落地，由
     `tests/test_no_producer_guard.py` 锁死（含**喂靶**：把已知有生产者的表塞进来必须红）。
  ③ **读不到就报「无数据」，绝不报「正常」**（同 `check_pending.py` 的 fail-loud 铁律）。

⏳ **两条带日期的待核项**（2026-09-20 追验时下的**可证伪预测**，会过期 ⇒ 到期请先验它们，
   不要等它烂掉。两条都写明了「不成立意味着什么」——不成立就是**新缺陷**，不是解释掉。）:
   P1（核对日 = **2026-09-21 盘后**）: `trading_daemon.py:1396` 那处把 `gate='capacity_top3'`
      的可见性修复是在 **09-19** 落地的，而 09-19/20 非交易日 ⇒ **从 09-21 起
      `gate_rejections` 应当出现 `capacity_top3` 行**。
      **若不出现** ⇒ 那个修复没生效（或该循环没被走到）⇒ 回头查函数, **别当成「没信号」**。
      ⚠⚠ **2026-09-24 已核完 —— 结论是【第三个候选】，而原判据【漏了它】**：
      实测 `gate_rejections` 里 `capacity_top3` = **0 行**，而**代码【在】**（`trading_daemon.py:1478-1480`
      `_log_gate_rejections_bulk(_dropped_buys, "capacity_top3", …)`），其中
      `_dropped_buys = [s for s in signals[3:] if s.get("direction") == "BUY"]`。
      ⇒ ⭐ **它落的对象是「第 4 名之后的 BUY」** ⇒ ⚠ **实测 09-10~09-24 每天 BUY 数 ≤ 1**
      （唯一有 BUY 的一天是 09-17 = **1 条**，其余全 0）⇒ **`signals[3:]` 【恒空】⇒ 0 行**。
      ⇒ ⭐ **判定 = 【零对象】**（⛔ 不是"修复没生效"、⛔ 不是"恒假闸"）：**闸门的对象不存在**。
      ⚠ 而 BUY 趋近 0 是 **09-06 的显式收口**（`factor_graveyard` 实测挡 2473 条：`anomaly` 2035 /
      `momentum` 993 / `chart_math` 56；SELL 全放行）⇒ **因果闭环**。
      ⭐ **判据的修正（写给下一个写"可证伪预测"的人）**：「若不出现」必须列**三个**候选 ——
      **(1) 修复没生效 · (2) 该循环没被走到 · (3) 【它的对象不存在】**。
      ⚠ 漏掉 (3) 会让一条**必然失败的预测**看起来像"修复坏了"。
      背景见 `EVENT_GATED` 里 `goal_ledger` 那条注释（三步机制）。
   P2（核对日 = **2026 年 9 月最后一个交易日**）: `exec_nav` 的写者 `record_nav` 只在
      **月末再平衡**里被调（`execution_pipeline.py:552` 的 `_is_month_end` 分支），而执行账本
      `exec_account.created_at=2026-09-05` **晚于上一个月末(08-31)** ⇒ 至今没经历月末。
      **届时仍 0 行** ⇒ 真缺陷（月末分支/其 invoker 有问题），而不是「月末还没到」。

用法:
    python scripts/freshness_sentinel.py            # 报告（人读）
    python scripts/freshness_sentinel.py --strict   # 有 FAIL 则退出码 1
    python scripts/freshness_sentinel.py --json
    python scripts/freshness_sentinel.py --db X.db --clock 2026-09-08   # 供测试/回放
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DEFAULT_DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"

# ★ N8（2026-09-26）：上一次的 FAIL 集基线 —— 让退出码表达【变化量】而不是【存在量】。
# ⚠ 模块级常量（⛔ 不写进函数体）：测试可 monkeypatch 它指向临时路径；
#   ⭐ 这正是「硬编码路径 ⇒ patch 静默失效」那次事故的直接对策。
# ⚠ 落点在 logs/（gitignored）—— ⛔ 不然会脏 git status。
FAILSET_STATE = "logs/freshness_last_fails.json"

# 市场时钟 = 最近一个**已采集到**的交易日。它同时是「交易日序列」的来源。
CLOCK_TABLE, CLOCK_COL = "stock_daily", "date"

# 有每日生产者、应当跟上时钟的表 ⇒ 落后超过容忍度 = FAIL
# (表名, 日期列, 允许落后的交易日数, 生产者/理由)
RULES = [
    ("stock_daily",            "date", 0, "post_market DailyPipeline"),
    ("stock_daily_qfq",        "date", 0, "qfq_daily 16:30 追加"),
    ("money_flow_daily",       "date", 0, "post_market 采集"),
    ("index_daily",            "date", 0, "post_market 采集"),
    ("block_trades",           "date", 0, "post_market 采集"),
    ("dragon_tiger",           "date", 0, "post_market 采集"),
    ("observation_auction",    "date", 0, "auction_collect 09:30"),
    ("futures_daily",          "trade_date", 0, "futures_daily 16:00"),
    ("observation_factor_pnl", "date", 1, "factor_pnl 16:05（重活, 依赖当日采集）"),
    # ⚠ 09-20 修：这里原来写「无每日调度」—— **事实错误**：它在 `backup_task.bat:54`
    #   有接线（`collect_valuation.py`，脚本自己跳非交易日）。改的是**理由**，
    #   容差 2 **沿用未重新定标**（要改得先量它的产物是 T 还是 T-1，见下一条的教训）。
    ("valuation_daily",        "date", 2, "backup_task.bat:54 collect_valuation.py（自跳非交易日）"),
    # ── 09-20 修（本条是「守卫永不为真」的实例）─────────────────────────────
    # 这张表**曾被错列进 NO_PRODUCER**，理由是「collect_valuation_baostock.py 按需跑,
    # 无调度事件」—— **该理由是事实错误**：它的接线在 `backup_task.bat:68`
    # （`if %IS_TRADE%==1` 块内 ⇒ 仅交易日）。09-16 那一跑成功 50/50
    # （`backup_log.txt:26907-26912`）。
    # ⇒ 后果：一张**有生产者**的表被永久豁免 FAIL（= 守了一个永不为真的条件）。
    # 容差=1 是**实测定标**，不是拍的：采集器 15:50 跑，而 Baostock 当日估值此刻
    #   **尚未入库**（脚本 docstring:61 自己写明）⇒ 产物**天然滞后 1 个交易日**。
    #   证据：09-16 那一跑落库的是 `20260915`，表里**没有** `20260916`。
    #   ⚠ 若容差取 0，则**每个交易日都会 FAIL**（lag 恒为 1）⇒ 又变成噪声源（见 docstring ②）。
    #   ⚠ 这条定标是 `work-style-instrument-calibration-first` 的直接应用：容差先量再取。
    ("valuation_baostock_daily", "date", 1,
     "backup_task.bat:68 collect_valuation_baostock.py（15:30, 仅交易日; 产物天然滞后 1td）"),
]

# ══ day-1 基线预填（2026-09-20，lead 批准）══════════════════════════════════
# 来源: `docs/evidence-20260920-freshness-cadence-classification.md`（commit `082200d`，
#   另一队员**只读**交付，采样 09-20 16:0x）。
# WHY 必须预填: deny-by-default 若**裸**上线，第一天就打出 35 条 `UNCLASSIFIED` —— 那正是
#   docstring ② 警告的「第一天就变噪声源」。预填后**只有新表**会触发 `UNCLASSIFIED`。
# ⚠ 登记依据**不是**本文件的 `find_producers()`：实测它对**库模块里的写者** 0 命中
#   （下面 16 张新表里 **13 张 MISS**，见 `tests/test_no_producer_guard.py` 的已知假阴性一节）。
#   依据是源表的**判据层级**列（另一个队员逐张查过写者 + invoker）。带 `未验(仅未点名)` 的
#   一律**不进这里**，进 `UNVERIFIED` 桶（只知哨兵没点名，**写者没查过**）。
# ⚠ 容差**实测定标**（我 09-20 量的「近 20/40 个交易日里几日有行」），不是拍的：
#   `d20/20` 或「== 表的历史长度」（表很新但期内每日有行）⇒ tol=0；已知 T-1 源 ⇒ tol=1。
RULES += [
    # ── 与已登记表同一批 post_market / 同一模块（源表: 已验(写者+invoker)）──
    ("dragon_tiger_seat",     "date", 0,
     "同 src/data/market/dragon_tiger.py:824（与 dragon_tiger 同一次 post_market）"),
    ("limitup_pool_daily",    "trade_date", 0, "limitup_pool.py ← pipeline.py:599 post_market"),
    ("limitup_pool_ths",      "trade_date", 0, "limitup_pool_ths.py ← pipeline.py:606 post_market"),
    # ⚠ 容差 **1**（2026-10-09 用户逐字裁定「把 limitup_pool_mairui 容差从 0 改成 1」；
    #   同批接入的 dtgc/zbgc 同容差）。**实测定标，不是拍的**：采集器 `plan()` 里
    #   `end = end or (datetime.now() - timedelta(days=1))` 是**硬编码的「昨天」**
    #   （`mairui_pool_common.py`）⇒ 表尾天然滞后 1 个交易日。取 0 ⇒ **每个交易日都 FAIL**
    #   （假阳性源，同本文件 :227-229 `valuation_baostock_daily` 那条取 1 的道理）。
    ("limitup_pool_mairui",   "trade_date", 1, "limitup_pool_mairui.py ← mairui_ztgc 18:40（总账 A14）"),
    # ── 2026-10-09 从 `NO_PRODUCER` **移来**（用户逐字授权接线 ⇒ 生产者出现）───────────
    # ⚠ 为什么必须**同一笔**移出: 本列表上方的判据是「在接线位置里搜不到写者」。接线后
    #   `find_producers()` 会在 `web_server.py` 命中（规则①，表名以**真接线**形态出现；
    #   2026-10-15 前是「出现即算」，见 `_credit_state`）⇒ 而
    #   `tests/test_no_producer_guard.py::test_current_no_producer_members_have_no_producer`
    #   断言「NO_PRODUCER 成员**都**找不到生产者」⇒ ⛔ 留着不动会让那条用例**红**
    #   （= 一张真有生产者的表被永久豁免 FAIL，正是该守卫存在的理由）。
    ("limitup_pool_dtgc", "trade_date", 1,
     "limitup_pool_dtgc.py ← mairui_dtgc 19:20（2026-10-09 接入；两步: --days 30 + 默认模式）"),
    ("limitup_pool_zbgc", "trade_date", 1,
     "limitup_pool_zbgc.py ← mairui_zbgc 19:40（2026-10-09 接入；同上）"),
    ("limit_board_ladder",    "trade_date", 0, "limit_board_ladder.py ← limit_board 19:00（09-22 接入 ApocData /limit-step）"),
    # ⚠ 用 `fetched_at`（采集时刻）而不是 `ann_date`（公告日）—— 公告是**历史**的，
    #   ann_date 的 max 可能很久（茅台最新是 08-15）⇒ 按它判会永远「停更」。
    #   本哨兵要答的是「采集器今天跑了吗」，那是 fetched_at。
    ("apocdata_announcements", "fetched_at", 0, "announcements_apocdata.py ← announcements 19:10（09-22 接入；只采原料，解析是第二步）"),
    # 2026-10-05 换源 (U16=B)：旧 IOPV 采集器的上游(akshare fund_etf_spot_em→东财 push2)约 09-18 起
    #   RemoteDisconnected ⇒ etf_premium_daily 冻结（改归 NO_PRODUCER/DORMANT）。本槽交给新 NAV 表。
    # ⚠ 2026-10-17（用户授权 · 处方 ⑤ 的**第二支**）：**容差保持 0**，改的是**比对基准** ——
    #   见本文件 `SOURCE_EXPECT_LAG_TD`。⭐ 理由：生产者在 18:30 这个时点上**结构性只给到 T-1**
    #   （源侧 `asof` = 上一交易日；四个独立观测见 `docs/goal1-negverdict-audit-20261016.md §4.9`），
    #   而 `collect_etf_premium_nav.py:87-93` 写 `date = asof`。
    #   ⇒ 若按「与 clock 齐平」判，它**每个交易日都 FAIL**（= 判定 `:118-122` 自己写下过的假红）。
    ("etf_premium_nav_daily", "date", 0, "collect_etf_premium_nav.py ← evening_collect.bat:13（2026-10-05 起每日跑）；⚠ 源侧契约 T-1（见 SOURCE_EXPECT_LAG_TD）"),
    ("environment_daily",     "date", 0, "environment_encoder.write_daily ← pipeline.py:588"),
    ("exec_orders",           "ts", 0,
     "execution_ledger.py ← execution_pipeline.py:274-313; ⚠ 执行路径表: 交易被闸停时会自然落后 ⇒ 届时按 EVENT_GATED 复议"),
    ("exec_repos",            "ts", 0, "同上（execution_ledger.py）"),
    # ── zzshare_semantic 18:30 观察层（源表: 已验(三位置)，web_server.py:1940-1942）──
    ("observation_sentiment", "date", 0, "short_term_sentiment.py:285 ← web_server.py:1940"),
    ("observation_seal_quality", "date", 0, "short_term_sentiment.py:450 ← web_server.py:1941"),
    ("observation_daban_opportunity", "date", 0, "short_term_sentiment.py:654 ← web_server.py:1942"),
    ("observation_plate_rank", "date", 0, "zzshare_semantic_collector.py ← zzshare_semantic 18:30"),
    ("observation_ths_hot",   "date", 0, "同上（zzshare_semantic 18:30）"),
    ("observation_uplimit_reason", "date", 0, "同上（zzshare_semantic 18:30）"),
    # ── 单独两条 ──
    ("margin_trading",        "date", 1,
     "两融 **T-1 披露**（源表注「T-1 源」）⇒ 容差 1（实测 19/20；tol=0 会每交易日误报）"),
    ("observation_overseas_macro", "date", 0,
     "record_overseas_macro ← web_server.py:1842 pre_market; ⚠ 实测 0/20 —— 它是 §G 那条"
     "**静默故障**（SCHEMA 18 列 vs 活表 16 列 ⇒ INSERT 必抛, 调用点 `except: pass`）；"
     "`4c5e128` 已修但**迁移未执行** ⇒ 本行**今天就该 FAIL**，下一次 pre_market 成功后自愈"),
    # ══ 09-20 第二批：原 `UNVERIFIED` 9 张**逐张追完写者与 invoker** ⇒ 全部落 DAILY ══
    # 判据 = 写者 + invoker 两列都查到（三位置 + 一跳, 且**写语句/ORM**才算写者）。
    # ⚠ 这 9 张里 **3 张的写者在库模块里 ⇒ `find_producers` 0 命中**（见
    #   `PRODUCER_SCAN_FALSE_NEGATIVE`）—— 登记依据是**读代码追到的调用链**, 不是扫描器。
    ("daily_briefings", "date", 0,
     "写者 briefing.py:364 save_briefing → **ORM** `s.add(DailyBriefing(...))`（模型 "
     "models.py:737-738 `__tablename__='daily_briefings'`）; invoker **三条**: "
     "pre_market（web_server.py:1887 'morning'）+ mid_day（:2084 'midday'）+ post_market "
     "经 orchestrator `_stage_brief`（orchestrator.py:2430）; 密度 20/20"),
    ("attribution_stats", "date", 0,
     "写者 attribution.py:539 `_persist_stats` ← `:352 analyze_missed_winners` ← "
     "orchestrator `_stage_reflect`（orchestrator.py:1979）← **post_market** "
     "`agent.run_daily_cycle`（web_server.py:2213-2217）; 密度 14/14"),
    ("weakness_ranking_history", "date", 0,
     "写者 attribution.py:717 `snapshot_ranking` ← orchestrator `_stage_reflect`"
     "（orchestrator.py:2004）← **post_market** 同上; 密度 13/13"),
    ("gate_rejections", "date", 0,
     "写者 trading_daemon.py:2353/2417 `_log_gate_rejection(s)_bulk` ← daemon 信号循环"
     "（:1159/:1407）; invoker = **TradingDaemon 进程内跑在 web_server 里**"
     "（创建点 web_server.py:64）; 密度 15/15"),
    ("pre_gate_signals", "date", 0,
     "写者 trading_daemon.py:2290 `_persist_pre_gate_signals` ← daemon（:1359）; "
     "同上 invoker; 密度 17/17"),
    # ⛔⛔ 2026-09-29：**`strategy_signals` 已【移出 `RULES`】，改挂 `EVENT_GATED`**（见下方那段）——
    #   ⚠⚠ **原因（本笔实测）**：`evaluate()` 是把 `RULES` / `NO_PRODUCER` / `EVENT_GATED` …
    #   **各当【独立的一段】跑**的，⛔ **它【不读】`CADENCE` 那个字典** ⇒
    #   ⭐ **一张表若同时出现在两段里，会被处理【两次】**：`RULES` 那段判 `FAIL`、
    #   `EVENT_GATED` 那段报 `INFO` ⇒ ⛔ **`fails` 里照样有它** ✓
    #   ⇒ 故「`CADENCE.update()` 后写者胜」那句是**【假象】**（⚠ 它只更新了一个没人读的字典）——
    #   ⭐ 本仓 `A104` 格内早前记的「机制上可行：`RULES` 先全量设 DAILY、`EVENT_GATED` 再覆盖 ⇒
    #   **后写者胜**」**是错的**，本笔订正 ✓ **真正的判据 = 它有没有从 `RULES` 里【移走】** ✓
    #   ⭐ **而抓住它的是【已有的闸】**：`tests/test_no_producer_guard.py` 那个测试
    #   **自动参数化到 `EVENT_GATED` 的每一张表**（`[t for t, _c, _w in fs.EVENT_GATED]`）
    #   ⇒ ⭐ **我加一条，它就自动多一条断言** ⇒ **当场红** ✓（⚠ 而我上一次全套跑在改动【之前】）
    #
    # ⚠⚠ 以下为原 `RULES` 条目里那段 WHY 的【原文保留】（⭐ 分层≠删除；它有独立价值）——
    #   2026-09-27 订正（窗口 857d5316，⚠ 由邻会话 `<USER>-f5` 核到源码后交我）——
    #   ⭐ **本条注记里原来的两个行号【都漂了】**，而它们正是「引用只写行号」那条病的标本：
    #     · 旧写「`trading_daemon.py:2236` `_persist_signal`」⇒ ⚠ `:2236` 现在是**空行**，
    #       ⭐ **真定义 = `def _persist_signal`（`trading_daemon.py:2524`）**；
    #     · 旧写「`← daemon（:1692）`」⇒ ⚠ `:1692` 现在是 `_detect_market_from_symbol`，
    #       ⭐ **真调用点 = `trading_daemon.py:1866`**；
    #     · 旧写「`src/replay/driver.py:321` `_persist_signals`」⇒ ⚠ `:321` 是 `finally:`，
    #       ⭐ **真定义 = `def _persist_signals`（`replay/driver.py:325`）**。
    #   ⇒ ⭐ **故一律用【符号名 + 行号】**（⚠ 本仓「引用只写行号 ⇒ 复核自己会歧义」）✓
    # ⭐⚠ 而这里有一条**解释「某天 0 行」的机制**（⚠ 原注记没写，是 `A104` 订正时补的）：
    #   daemon 那条调用点**在 Goal 账本闸门之后** ——
    #     `:1855 validate_buy_intent(...)` ⇒ `:1857 if not ok:` ⇒ `:1863 continue`（⛔ 被否决不落库）
    #     ⇒ ⭐ 只有**过闸的**才走到 `_persist_signal`（`:1865` 注释逐字「**此前 `strategy_signals` 恒空**」）
    #   ⇒ ⭐ **所以「某天 0 行」有一个合法解释：那天候选全被闸掉**（⚠ 但那是「机制上允许」，
    #     ⛔ 不是任何具体日期的证据）。
    #   ⭐ **两个写者**: ① `trading_daemon._persist_signal`（定义 `trading_daemon.py:2524`;
    #     调用点 `trading_daemon.py:1866`，⚠ **在 Goal 账本闸门之后** ⇒ 只有过闸的才落）
    #     ② `replay.driver._persist_signals`（定义 `src/replay/driver.py:325`）
    #     ← replay_task.bat（FinAgent_Replay, Ready）
    #     —— ②只写 `strategy_name='replay'` 且先 DELETE 自己的行 ✓
    ("sim_daily_snapshots", "date", 1,
     "写者 portfolio.py:844 `take_snapshot` ← **post_market**（web_server.py:2204）+ "
     "orchestrator 各 stage; ⚠ 实测 **18/20**（有零星漏日, 非结构性）⇒ tol=1 吸收单日漏, "
     "连续 2 日仍报"),
    ("t1_settlement", "date", 1,
     "写者 portfolio.py:951/969 `settle_t1` ← **post_market**（web_server.py:2206，注释"
     "「每日期仅一次」）+ replay driver; ⚠ 实测 **17/21**（零星漏日）⇒ tol=1"),
    ("llm_call_log", "date", 0,
     "写者 orchestrator.py:477 `_persist_llm_call_log` ← `:421` in `_run_daily_cycle_impl` "
     "← **post_market** 同上; 密度 16/16（⚠ 条件性: 当日 cycle 没调 LLM 就不写）"),
]

# 无每日生产者（**设计如此**）—— 只报新鲜度, **不判 FAIL**
#
# ⚠ 判据（09-20 明确，见 docstring ②的反面）：**在三个接线位置里搜不到这张表的写者**
#   —— `*.bat` / `src/agent/scheduler.py` / `src/web_server.py`。
#   一次性的回补脚本（`backfill_*.py`）**不算**生产者：它只在被人想起来时才动。
# ⚠ 每加/改一条**必须**先验一遍（`find_producers()` 或跑
#   `tests/test_no_producer_guard.py`）：一张真有生产者的表混进来 ⇒ 它**永久豁免 FAIL**。
NO_PRODUCER = [
    # 逐条判据（09-20 实核）：
    #   valuation_baostock_hist —— `*.bat` 0 命中；scheduler.py 0 命中；web_server.py 0 命中。
    #   磁盘上的写者只有一次性脚本：`backfill_valuation_universe.py`（10 年回补，经
    #   `run_backfill_10yr.bat` 手动跑）、`backfill_valuation_hist_recent.py`（**无任何调用方**）、
    #   `backtester_ground_truth.py:109`（写的是**合成测试库**，非生产库）。
    #   ⇒ 确认「无每日生产者」。**计划任务清单已枚举**（09-20 `Get-ScheduledTask`）：
    #   跑 `backfill_*` 的任务只有 `FinAgent_BackfillIdle`(周, Ready) → `backfill_idle.py`，
    #   而它只串行跑 block_trade/fund_holdings/stock_daily/money_flow 四个回补，
    #   **不碰**本表；`run_backfill_10yr.bat` **无任何计划任务**（手动）。
    #   ⚠ 若哪天给某个 `backfill_valuation_*.py` 挂了计划任务，这条就过期了（守卫会红，
    #   但**只**在它被塞进 NO_PRODUCER 时才红 —— 所以新增计划任务时要同步看这里）。
    ("valuation_baostock_hist", "date",
     "一次性 10 年回补; 无每日追加器 — backfill_valuation_hist_recent.py:4 明示「设计如此」"),
    # 09-20 lead 定调（本轮）：**归 DORMANT_BY_DESIGN**，理由 = 「月频表，唯一写者是一次性
    #   回补，**无月度接线**」—— 不是「月频所以不用管」，是**它压根没人写**。
    #   判据仍是那条：**失败能不能自己回来** —— 它没有生产者接线，所以不存在「自愈」。
    #   ⚠ 这本身是一条**真待办**（与总账 A12「一次性回补完没接调度」**同元模式的第 3 次**）：
    #     自 2026-08-31 起不会再更新。归总账跟踪，**本脚本不修它**（不造生产者）。
    ("daily_basic_monthly", "trade_date",
     "月频表; 唯一写者 backfill_daily_basic_dv.py（一次性回补）, 无月度接线 ⇒ 2026-08-31 后不再更新"),
    # ── day-1 预填（源表 D 段，全部 `已验(写者+invoker)`；容差无意义: 只报事实）──
    ("northbound_flow", "date",
     "写者全是 backfill_*.py, **无任何调度/bat/ps1 入口**（源表: 已验写者+invoker）"),
    ("limitup_seal", "date",
     "唯一写者 backfill_limitup_5min.py（一次性回补）, **无接线**"),
    ("futures_member_ranking", "trade_date",
     "唯一写者 tqsdk_ranking_pull.py（**手工长跑**, lead 持有）, 无调度 —— 数据在动但**没有计划任务会拉起它**"),

    ("environment_research", "date",
     "environment_encoder 的 **手工子命令**才写（每日写的是 environment_daily, 另一张表）"),

    # ── 2026-10-05 换源 (U16=B)：「旧 IOPV 表 ↔ 新 NAV 表」在这一桶里对调 ─────────────────
    # ⚠ 判据仍按本列表 :238-242：**在三个接线位置(`*.bat`/`scheduler.py`/`web_server.py`)里搜不到写者**。
    #   ⭐ 实测 2026-10-05：`evening_collect.bat:13` 已由 `collect_etf_premium.py` 改为
    #   `collect_etf_premium_nav.py` ⇒ 新表有每日生产者(移入 RULES)，旧表再无 ⇒ 留在这里。
    ("etf_premium_daily", "date",
     "**冻结的旧 IOPV 口径表**（沉积层，⛔ 不删）：写者 `collect_etf_premium.py` 的上游"
     "（akshare fund_etf_spot_em→东财 push2）约 2026-09-18 起 RemoteDisconnected ⇒ 表 max 停在 09-18。"
     "⭐ 2026-10-05 换源(U16=B)：每日链改跑 NAV 采集器 ⇒ 本表**再无每日生产者**、其消费者"
     "（#28 追高否决）已迁往 `etf_premium_nav_daily` ⇒ 归 DORMANT_BY_DESIGN，只报事实"),

    # ── 2026-10-01 登记（⚠ 这两张是**本轮自己新建**的：dtgc/zbgc 采集器 → 写新表）─────────
    # ⚠⚠ **为什么必须在【建表的那一轮】就登记**：本哨兵对「有日期列且非空但未分类」的表是**默认拒绝**
    #   ⇒ ⭐ 新表一旦落行，就会以 `UNCLASSIFIED` 出现在出口里 ⇒ **把刚补好的 rc 又变回「恒非 0」**
    #   （⚠ 那正是本轮 A/N8 刚修掉的东西）⇒ ⭐ 判据：**建新表的人必须同时登记 cadence，⛔ 不能让默认拒绝替他记账** ✓
    # ⭐ **2026-10-09 已**从本桶**移出**（用户逐字授权接线 ⇒ 生产者出现）⇒ 现在在 `RULES`(DAILY, 容差 1)。
    #   ⚠ 留下的教训仍有效：「接线是决策」—— 但那次决策**已经做了**，故这两条不再属本桶。
]

# 日历日口径（全球市场, **交易日也开**）—— 用日历日差, 不用交易日序列
CALENDAR_RULES = [
    ("itick_daily", "trade_date", 3, "itick_daily 09:20 每日（含节假日, 故意不进 _TRADING_DAY_EVENTS）"),
]

# 表名 → 数据源注册表里的 `name`（**只登记确实需要连的**；`data_source_registry` 是单一事实源）
_TABLE_TO_SOURCE = {
    "itick_daily": "itick",   # ⚠ 表名(itick_daily) ≠ 源名(itick)，必须显式映射
}


def _expired_source_note(table: str, got):
    """该表的源**已到期**、且数据确实停在到期日或更早 ⇒ 返回说明串（供改判 `INFO`），否则 None。

    ⚠⚠ 2026-09-23 加，与 `post_deploy_verify.py` 的同名逻辑**同源同因**：
      `itick_daily` 的源 2026-09-19 到期（**用户 09-19 告知** + token 实测
      `HTTP 401 Invalid API key`）⇒ 而本哨兵的规则仍期待它「每日更新」⇒ **永久 FAIL**。
      ⚠ 仓内**五处**曾全写「不过期」⇒ 一手告知被二手口径压过
        （记忆 `work-style-verify-source-liveness`：**单向的规矩 = 半个规矩**）。

    ✅ 做法：**不删规则、不静默转绿** —— 改发 `INFO`（`_add` 只把 `FAIL` 收进 `fails`），
       理由串里写明到期日与用户裁决「**接口留着，不用管**」。

    ⚠ **反向守卫**：若表里已经有**晚于到期日**的行 ⇒ 说明源复活或有别的写者
      ⇒ 返回 None，**交回正常判定**（那时该不该 FAIL 由 lag 说话）。
    """
    src = _TABLE_TO_SOURCE.get(table)
    if not src:
        return None
    try:
        import sys as _s, os as _o
        _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
        from data_source_registry import DATA_SOURCES
        for e in DATA_SOURCES:
            if e.get("name") != src:
                continue
            exp = e.get("expiry")
            if not exp:
                return None
            if got is not None and str(got)[:10] > str(exp):
                return None      # 到期后还有新行 ⇒ 正常判定（可能确实该红）
            return (f"**源已于 {exp} 到期**（用户 09-19 告知；token 实测 401；"
                    f"用户裁决=接口留着不用管）⇒ 停更**符合预期**")
    except Exception as _e:
        return f"(读 data_source_registry 失败: {type(_e).__name__} ⇒ 按未到期处理)"
    return None

# ══ 分型（cadence）══════════════════════════════════════════════════════════
# WHY 必须有分型（2026-09-20）: **「有生产者 ⇒ lag 应为 0」是无效判据。**
#   实测反例 `observation_plate_boom`: 只在 API 真返回板块爆点时才落行 ⇒ 日期序列
#   天然稀疏（实测 09-16, 09-11, 09-10, 09-08, 09-07, 09-04, 09-03, 09-01, 08-31 …，
#   行数 1~5 行/日，间隔 1~5 个交易日），而 `zzshare_semantic` 每天都跑了 ——
#   **lag=2td 是它的常态，不是缺陷**。谁把 lag 当判据，谁就造出假阳性。
#   ⇒ lag 的含义**取决于 cadence**；不分型就判 FAIL = 又一次「哨兵变噪声源」。
CADENCE_DAILY = "DAILY"                    # 每个交易日都该落行 ⇒ 按交易日算容差
CADENCE_CAL_DAILY = "CALENDAR_DAILY"       # 每天（含节假日）都该落行 ⇒ 按日历日
CADENCE_EVENT_GATED = "EVENT_GATED"        # 事件驱动、**天然稀疏** ⇒ lag 无意义, 只报不判 FAIL
CADENCE_PERIODIC = "PERIODIC"              # 月/季 ⇒ 大容差（本脚本暂只报事实）
CADENCE_DORMANT = "DORMANT_BY_DESIGN"      # 无生产者 + 消费者已证伪 ⇒ 只报事实
CADENCE_NON_SENSOR = "NON_SENSOR"          # 进度/备份/临时表 ⇒ 显式排除, **必须写理由**
CADENCE_UNVERIFIED = "UNVERIFIED"          # 只知「哨兵没点名」, **写者没查过** ⇒ 不冒充已定性

# 事件驱动（天然稀疏）—— **只报事实, 永不 FAIL**（理由见 CADENCE 的 WHY）
EVENT_GATED = [
    ("observation_plate_boom", "date",
     "zzshare_semantic @18:30 → zzshare_semantic_collector.py:251 INSERT OR IGNORE; "
     "只在真爆点日落行 ⇒ 天然稀疏（实测 1~5 行/日, 间隔 1~5td）, lag 无判据意义"),
    # ── 09-20 从 NO_PRODUCER **移来**（追验后定性变了）─────────────────────
    # 原判 DORMANT_BY_DESIGN，理由取自源表「被 FAST_TRACK_READ_ONLY 闸死(09-05)」。
    # 09-20 逐层追验**推翻了那个理由**，并找到真机制（三步，每步都有代码/数据依据）:
    #   ① 写者 trading_daemon.py:1681 `validate_buy_intent`（goal_ledger.py:66）**只在 BUY 分支**，
    #      且它**三条路径全都会写**（追高拒/研究不足/通过）⇒ 只要被调到就必有行。
    #   ② 执行/闸门循环只迭代 **`signals[:3]`**（:1412「执行容量只取 top3」）⇒ 一个 BUY 信号
    #      必须**排进前 3** 才能到达 :1681。实测：`pre_gate_signals` 记的是**全部**信号
    #      （:1359），08-28 有 **167 条 BUY**，而当日 `gate_rejections` / `goal_ledger` **都 0 行**
    #      —— 因为 `signals[3:]` 在 09-19 之前是**静默丢弃**的（见 :1396-1403 那段修的注释）。
    #   ③ 09-04 / 09-17 各恰好 1 条 BUY **确实进了前 3**，而这两天 `chase_filter`
    #      恰好各拒 1 条（:1562/:1577，**在 :1681 之前**）⇒ 被追高闸门吃掉 ⇒ 那两条也没落表。
    #   ⇒ 结论: 写者是**活的、可达的**，只是触发条件**数据依赖且稀疏** ⇒ 归 `EVENT_GATED`
    #     （不是「无生产者」）。**lag 无判据意义**：MAX=08-27 只说明「那天之后没有 BUY 排进过前 3」。
    #   ⚠ **可证伪的预测**（下次读这段的人请先验它）: `gate='capacity_top3'` 的可见性修复
    #     在 **09-19** 落地（:1396 注释），而 09-19/20 非交易日 ⇒ 从 **09-21** 起
    #     `gate_rejections` 应当出现 `capacity_top3` 行。**若不出现**，则那个修复没生效
    #     （或该循环根本没被走到）—— 那时该回头查，而不是认为「没信号」。
    ("goal_ledger", "date",
     "写者 goal_ledger.py:66 ← daemon BUY 分支 :1681; **触发=BUY 排进 top3 才到达**"
     "（只取 signals[:3]）⇒ 数据依赖稀疏。lag 无判据意义; 详见本条注释里的三步机制与证伪预测"),
    # ── 2026-09-29（账本 `A104`；外部复核判「**改已有映射 = 量具修复**，⛔ 不新增档/不新增告警」）──
    # 原判 `RULES` 里的 `CADENCE_DAILY` + **`tol = 0`**（= 日频、零容差）⇒ ⭐ **它会【每天假红】**。
    # 三步机制（每步都有代码/实测依据）:
    #   ① 写者是**活的**：`trading_daemon.py:1866` `self._persist_signal(sig)`，而它
    #      **在 Goal 闸门【之后】**—— `:1855` `ok, gate_reason = validate_buy_intent(...)` ⇒
    #      `:1857` `if not ok:` ⇒ `:1863` `continue`（**被否决 ⇒ 根本不落库**）✓
    #   ② ⭐ **实测（09-29，只读）**：全表几十行、**按策略各停在不同日子**
    #      （`anomaly` 15 · `chart_math` 6 · `momentum` 7 · `intelligent_sell` 5 · `ml_minute` 3）
    #      ⇒ **它是【事件驱动 / 按策略稀疏】，⛔ 不是日频** ✓
    #   ③ ⭐ **「某天 0 行」有实证解释**：`gate_rejections` 按日实测 ——
    #      09-21:21 · **09-22:386 · 09-23:356 · 09-24:259** · 09-28:468 · 09-29:385，
    #      而 `strategy_signals` 有行的日子是 09-15/16/18/21/23/29 ⇒
    #      ⭐ **在那些「0 行」的日子，闸门当天大量拒绝** ⇒ 「**候选全被闸掉**」与数据一致 ✓
    #   ⚠ **本条自己声明过它的性质**：`:1865` 注释逐字「信号落库：建立「**信号→订单→成交**」
    #     追溯链（**此前 `strategy_signals` 恒空**）」⇒ ⭐ 它是一张**追溯链**表，⛔ 不是日频数据表 ✓
    #   ⇒ 结论：**写者活的、可达，只是触发条件数据依赖且稀疏** ⇒ 归 `EVENT_GATED` ✓
    #     ⚠ **lag 无判据意义**：`MAX(date)` 只说明「那天之后没有候选穿过闸门」。
    #   ⚠ **可证伪的预测**（下次读这段的人请先验它）：⭐ 若某天 `gate_rejections` **有**行
    #     而 `strategy_signals` **仍 0 行**，且**不是**因为被闸拒（即真的走到了 `:1866`）⇒
    #     ⭐ 那说明 `_persist_signal` 自己坏了 ⇒ 该回头查**那条**，⛔ 不是认为「没信号」 ✓
    ("strategy_signals", "date",
     "写者 trading_daemon.py:1866 _persist_signal ← **在 Goal 闸门之后**（:1857 被否决即 continue）"
     "⇒ 候选被闸掉的日子天然 0 行；另 replay 侧另有写者。实测按策略稀疏（5 个策略停在不同日子）"
     "⇒ 事件驱动, lag 无判据意义; 详见本条注释里的三步机制与证伪预测"),
    # ── 2026-10-01 登记（⭐ 用户当场授权「把 4 张未分类表登记进档位」）───────────────
    # ⚠ 这 4 张原先全落进 `UNCLASSIFIED`（默认拒绝）⇒ 那个分档**不判 OK 也不判 FAIL**，
    #   而 `--strict` 把「有 UNCLASSIFIED」也算非零 ⇒ ⭐ **出口码结构上不可能为 0**
    #   （10-01 一手：UNCLASSIFIED=4）。落地判断：4 张 = 本桶 1（llm_calls，有调用才落一行）
    #   ＋ PERIODIC 1（exec_nav，月末）＋ NO_PRODUCER 1（etf_premium_nav_daily）
    #   ＋ UNVERIFIED 1（observation_policy_events，写者未核）。
    # ⚠ 本桶的成员会被 `tests/test_no_producer_guard.py` 要求「扫描器命中或进假阴性清单」
    #   ⇒ 本表**必须**同时在 `PRODUCER_SCAN_FALSE_NEGATIVE` 里登记（下面那张表已加）。
    ("llm_calls", "ts",
     "`src/agent/llm_client.py` 每次 LLM 调用落一行 ⇒ 事件驱动（⚠ 实测 515 行 / max=09-30；"
     "⭐ 它 `task IS NULL` 占 44% 是【字段填充】缺陷，见账本 A131 —— ⛔ 那是另一件事，别记成本表的 cadence 缺陷）"),
]

# 周期性（月/季）。⚠ 2026-10-01 起**非空**（第 1 条 = `exec_nav`，见下）。
#   09-20 时它曾空着，理由：唯一的候选 `daily_basic_monthly` 归 **DORMANT_BY_DESIGN**（月频 + **无月度接线**
#   ⇒ 一个没有生产者接线的表，不是「周期表还新鲜着」，是「没人写它」—— 见 NO_PRODUCER 里那条的完整理由）。
#   ⇒ 本分型**保留**，供**真有周期生产者**的表用（登记时才有内容，不预造实例）。
#   ⚠ 但要留住这条实测依据（09-20）：**月频 ⇒ 交易日口径对它无意义** ——「08-31 到 09-30
#   之间落后几个交易日」是个没有含义的数。周期表只能用**日历日/月频容差**，
#   **不能**套 DAILY 的交易日判据（这正是把 cadence 从布尔推成枚举的第二个理由）。
PERIODIC: list[tuple[str, str, int, str]] = [
    # ── 2026-10-01 登记第 1 条（⭐ 用户当场授权「把 4 张未分类表登记进档位」）─────────
    # ⚠⚠ 登记时**当场抓到一个潜伏缺陷**（本条就是它的第一个实例，所以记在这里）：
    #   本列表的类型声明、`CADENCE.update()` 与 `DATED_KNOWN` 三处都按 **4 元组**
    #   `(表名, 日期列, 容差, 理由)` 消费，⛔ 而 evaluate() 的消费循环原先按 **3 元组**解包
    #   ⇒ ① 真往里放一条就 `ValueError: too many values to unpack`；② 更坏的是那个循环
    #   还把 `tol` 传给了 `_add`，而 `tol` 在 3 元组解包下**根本没被绑定** ⇒ 它会**静默沿用
    #   上一个循环（RULES）留下的 `tol`** ✓
    #   ⭐ 之所以一直没爆：**本列表自 09-20 起就是空的**（"保留但空着，不预造实例"）——
    #   ⇒ **一个"空着的分型"会把它的消费循环里的错一起冻住**（判据：给空集合填第一个实例时，
    #   要把它**下游的消费代码**当成从未执行过来读一遍）✓
    #   ✅ 已修：消费循环改成 4 元组解包（与类型声明一致）。
    ("exec_nav", "ts", 35,
     "**月频**（月末再平衡才写）：写者 `execution_pipeline._is_month_end` 分支里的 `record_nav`；"
     "⚠ 执行账本 `created_at=2026-09-05` **晚于上一个月末(08-31)** ⇒ 至今没经历过月末"
     "（哨兵 docstring 的 P2 可证伪预测就挂在这条上）。⚠ 实测 2026-10-01 只有 **1 行**、max=09-30"),
]

# 非传感器（进度/备份/临时）—— 显式排除，**每条必须写理由**（由测试强制非空）。
# ⚠ 边界: `stock_daily_qfq_2018_tmp` / `_2018_adj` / `_adj` / `_new` 那一族是
#   **正在进行的数据修复目标**（另一队员持有 qfq 跨代码污染的修复），**不是**垃圾表
#   ⇒ 明确**不**收进这里，让它们走默认拒绝（可见）。「别误排」的教训。
NON_SENSOR = [
    ("_market_cap_progress", "day",
     "回补**进度/续跑账本**（backfill_market_cap.py:130 PROGRESS_TABLE），不是数据传感器；"
     "它的「产物是否在推进」由 scripts/longrun_sentinel.py 负责（分工），本哨兵不重复盯"),
    ("sim_daily_snapshots_bak_20260825", "date",
     "**备份快照**（表名即 bak_20260825），设计上停止增长；用新鲜度判它=要求备份继续长大"),
    # ── day-1 预填（源表 E 段）──────────────────────────────────────────────
    # ⚠ 这四张**不是垃圾表**: 它们是 `finagent-qfq-crosscode-corruption`（qfq 跨代码污染）
    #   的**正在进行的数据修复目标**（另有一队员持有）。显式排除**必须写理由** ——
    #   否则下一个人会把它们当废物清掉。它们不是「市场传感器」, 故不进 DAILY。
    ("stock_daily_qfq_2018_tmp", "date",
     "⚠ **qfq 跨代码污染的修复中转表**（非垃圾）; 修复期间由修复脚本写, 无调度 ⇒ 不当传感器盯"),
    ("stock_daily_qfq_2018_adj", "date",
     "⚠ 同上（修复中转）; MAX 停在 09-01 = 修复段的历史边界, 不是停更"),
    ("stock_daily_qfq_adj", "date",
     "⚠ 修复中转表（前复权调整中间态）; 由修复脚本写"),
    ("stock_daily_qfq_new", "date",
     "⚠ 修复中转表（重算结果暂存）; 由修复脚本写"),
    # ── 09-22 补：默认拒绝抓到的唯一一张「有日期列且非空但未分类」表 ────────────
    ("futures_daily_bak_20260921", "trade_date",
     "**迁移备份**，非传感器：`scripts/migrate_futures_daily_add_src.py:102` 在给 `futures_daily` "
     "加 `src` 列前 `CREATE TABLE ... AS SELECT * FROM futures_daily` 建的。迁移**已完成**"
     "（本表已有 `src` 列，行数 175,120 > 备份 175,116），**备份的断言职责已履行**。"
     "⚠ 刻意**不删**：① 删备份不可逆 ② 本哨兵自己的规矩是「未分类 ⇒ 登记进分类表」而不是清表 "
     "③ 它 17MB 无害。**下一个人若想清它，先确认 `futures_daily.src` 列仍在、且迁移脚本已无回滚需求。**"),
    # ── 2026-11-02 补：三张 `observation_*` 表**根本没进过任何名单** ──────────────
    # WHY 必须显式登记（⛔ 不是「它们不重要所以不管」）: 本哨兵的日期列探测只认
    #   `DATE_COL_CANDIDATES = (date, trade_date, day, dt, timestamp, ts)`（严格相等，
    #   不认后缀）⇒ 这三张的 `last_date` / `created_time` **一个也匹配不上**
    #   ⇒ 它们**连默认拒绝（UNCLASSIFIED）都进不去**，等于对哨兵不存在。
    #   ⚠ 「沉默」与「正常」不可区分，正是本文件 `dated_tables` 那段要治的本体缺陷。
    #   判据来源：`tests/test_observation_tables_are_registered.py` 从库 schema **派生**
    #   全部 `observation_*` 表并要求 ⊆ 本分类表（缺哪张就把名字打出来并红）。
    ("observation_ai_report", "created_time",
     "**无逐业务日的 `date` 列**，只有 `created_time` / `collected_at` 这类时间戳（帖子/研报抓取流，"
     "按条落行而不是按业务日一行）⇒ 新鲜度 lag 对它没有判据意义"),
    ("observation_deadzone_env_state", "last_date",
     "**无逐业务日的 `date` 列**，只有 `last_date` / `updated_at`（因子死区的**状态快照**，"
     "一行一个 (factor, axis, bucket) 当前态，不是时序）⇒ 不是业务日传感器"),
    ("observation_deadzone_state", "last_date",
     "**无逐业务日的 `date` 列**，只有 `last_date` / `updated_at`（同族状态快照，"
     "一行一个 factor 的当前态）⇒ 不是业务日传感器"),
]

# ══ `UNVERIFIED`：**只知哨兵没点名，写者没查过** ═══════════════════════════
# WHY 单独一桶（而不是塞进 DAILY/DORMANT）: 源交付把「判据层级」分了档, 其中
#   `未验(仅未点名)` 的行**只被证明过「哨兵没点名」**这一件事 —— **写者没查**。
#   按 cadence 归进 DAILY/DORMANT 就等于**拿未验冒充已定性**（lead 明令禁止）。
#   ⇒ 既让第一天安静（不判 FAIL）, 又**不冒充**已定性。
# ⚠ 这一桶**必须显式计数 + 逐张列出**（否则它自己就变成一个**新的沉默洞** ——
#   09-20 已经修过一个同形状的东西）。
# ⚠ 我在源表之外**补量了日期密度**（附在理由里）作为**线索**，但那**不是**分类依据：
#   「每天都有一行」推不出「写者是谁/是不是每日接线」。
UNVERIFIED: list[tuple[str, str, str]] = [
    # ══ 09-20 清空：原 9 张**逐张追完写者 + invoker** ⇒ 全部落 DAILY（见 RULES 末段）。
    # 桶**保留**（机制仍在）：留给「源表判据层级 = 未验(仅未点名)」的未来行 ——
    # 只知哨兵没点名、写者没查 ⇒ 既不许按 cadence 归桶（冒充已定性），也不许静默（沉默洞）。
    # ⚠ 本桶的**数量本身是有意义的状态**：非空 = 有「没查过」的表；空 = 只可能写「确实判不了」。
    # ── 2026-10-01 登记第 1 条（⭐ 用户当场授权「把 4 张未分类表登记进档位」）─────────
    # ⚠ 为什么**不**放 EVENT_GATED：那张表停更「设计如此」，是一句**已定性的声明**；
    #   而本笔**没核过它的写者**（只实测到 4 行 / max=09-30）⇒ ⭐ 按本桶的立意，
    #   「没查过」就不许冒充已定性。⚠ 若要升到 EVENT_GATED，先补「写者 + invoker」两处证据。
    ("observation_policy_events", "date",
     "只实测到 4 行 / max=2026-09-30；**写者与 invoker 本笔均未查**（⇒ 判不了 cadence）"),
]
# ⚠ 源交付另称「未验共 12 张，但只逐一点名了 9 张」⇒ **余 3 张未点名 = 未核**。
#   预填后 `UNCLASSIFIED` 为 0 说明算术闭合（51 张非空 = 分类表里的 51 张）——
#   即那 3 张不在「非空有日期」集合里（或源表把 9 数成了 12）。**未定位, 不再追**（成本 > 信息价值）。

# 「已分类」= 出现在**任一**名单里的表 ⇒ 只有这些表**不会**被报 UNCLASSIFIED。
# ⚠ 这是**唯一**的分类事实源：新增名单必须同步登记在这里，否则新表落在默认拒绝里
#   （安全方向：多一次「需判定」的告警，而不是静默漏掉它）。
CADENCE: dict[str, str] = {}
CADENCE.update({t: CADENCE_DAILY for t, _c, _t_, _w in RULES})
CADENCE.update({t: CADENCE_CAL_DAILY for t, _c, _t_, _w in CALENDAR_RULES})
CADENCE.update({t: CADENCE_DORMANT for t, _c, _w in NO_PRODUCER})
CADENCE.update({t: CADENCE_EVENT_GATED for t, _c, _w in EVENT_GATED})
CADENCE.update({t: CADENCE_PERIODIC for t, _c, _t_, _w in PERIODIC})
CADENCE.update({t: CADENCE_NON_SENSOR for t, _c, _w in NON_SENSOR})
CADENCE.update({t: CADENCE_UNVERIFIED for t, _c, _w in UNVERIFIED})


def classified_specs() -> list[tuple[str, str]]:
    """所有**已分类**表的 `(表名, 日期列)`（去重保序）—— 供测试/自证脚本建最小库。

    WHY 要有这个函数: 测试若自己拼 `RULES + NO_PRODUCER + CALENDAR_RULES`，那么
    **新加一个 bucket（如 EVENT_GATED）就会让旧用例碎掉** —— 新表在最小库里不存在
    ⇒ NODATA ⇒ `main()` 返回 2。09-20 实测就是这么碎的（既有 2 条用例当场红）。
    ⇒ 把「已分类 = 哪些表」收敛到**这一个函数**，加 bucket 时测试不用改。
    """
    out: list[tuple[str, str]] = []
    for t, c in ([(t, c) for t, c, _t_, _w in RULES]
                 + [(t, c) for t, c, _t_, _w in CALENDAR_RULES]
                 + [(t, c) for t, c, _w in NO_PRODUCER]
                 + [(t, c) for t, c, _w in EVENT_GATED]
                 + [(t, c) for t, c, _t_, _w in PERIODIC]
                 + [(t, c) for t, c, _w in NON_SENSOR]
                 + [(t, c) for t, c, _w in UNVERIFIED]):
        if (t, c) not in out:
            out.append((t, c))
    return out

# ── 非表检查：备份目录新鲜度（2026-09-19 审计发现后新增）────────────────────
# 为什么需要（实测）：近 5 周里备份在 **3 个交易日静默没跑** —— 08-21(周五) /
#   09-17(周四) / 09-18(周五)，而**没有任何东西会告诉你**。
#   根因面：计划任务设的是「只使用交互方式」（需登录）⇒ 没登录就**静默跳过**。
#   ⇒ 同 `work-style-alarm-inside-writer` 家族：**告警必须在写者缺席时也会响**。
#   ⇒ 与 A12（valuation_baostock_hist 停更 10 天无人知）是**同一个元模式**。
BACKUP_DIR = Path("<EXCLUDED_DATA_ROOT>/backups")
BACKUP_TOL = 1      # 日历日。15:30 之前检查时最新备份是昨天的 ⇒ lag=1 不该报 FAIL


# ── NO_PRODUCER 的**判据**：接线位置（09-20 新增）───────────────────────────
# WHY 需要它: 这个集合的含义是「**没有东西会按计划写它**」—— 而 09-20 发现
#   `valuation_baostock_daily` 被错列进来（它有接线），于是**永久豁免 FAIL**。
#   一个只能靠人读注释来维持的判据，等于没有判据 ⇒ 把它变成**可执行的**。
#
# 接线位置 = 会被**自动跑**的入口 + 它拉起的脚本:
#   ① `src/agent/scheduler.py`（SCHEDULE）/ `src/web_server.py`（事件 handler = 执行体）
#   ② 计划任务直接执行的 `.bat` / `.py`（见 SCHEDULED_ENTRYPOINTS 的实测）
#   ③ **②拉起的脚本** —— ⚠ 这一步不能省：`.bat` 里写的是**脚本名**
#      （`backup_task.bat:68` 是 `collect_valuation_baostock.py`，**不是**表名）。
#      09-20 实测教训：只扫「表名是否出现在 .bat/调度器里」的版本对
#      `valuation_baostock_daily` 返回 **0 命中** ⇒ 它会对**已知坏样本放行**
#      （= 又一个「永不为真的守卫」）。这就是 `work-style-instrument-calibration-first`
#      说的「先确认判据在这个场景有效」——先量了一遍才发现它是假的。
#
# ⚠ **局限（必须先读）**：只认**字面表名**。若写者用变量/别名落库
#   （`to_sql(tbl, ...)` / f-string 拼表名），这里**会漏** ⇒ 返回空**不等于**
#   「证明无生产者」，只等于「在这些位置**没找到证据**」。
#   故它只用于**审计 `NO_PRODUCER` 的每一条**，**不能**反过来自动判某张表 FAIL。
#   （否则就是一个「猜错缺失值」的守卫 —— 见 `work-style-guard-wrong-missing-value`。）
#
# ⚠ **方向和默认值**：默认**收全部** `.bat`，只对「实测没有计划任务」的入口做减法。
#   反过来（默认不收、只收白名单）会把**新加的计划任务**变成假阴性 = 又一次「永久豁免
#   FAIL」；默认收全量的代价只是「手动脚本被误认成生产者」= **多一次告警**，是安全方向。
WIRING_SOURCES = ("src/agent/scheduler.py", "src/web_server.py")

# 「写」这个**类别**的 SQL 关键词（用于把读者排除掉，见 `_scan_writes` 的 WHY）。
# 刻意**不含** `CREATE INDEX`：建索引是 DDL，`backfill_valuation_universe.py` 那种
# 「建表 + 建索引」的脚本本身就带 CREATE TABLE，不需要靠 CREATE INDEX 兜。
WRITE_MARKERS = ("INSERT", "REPLACE INTO", "UPDATE ", "DELETE FROM", "to_sql",
                 "CREATE TABLE", "ALTER TABLE", "TRUNCATE")

# 计划任务**直接执行**的入口（`.py`）。
# ⚠ **2026-09-24 订正判据**：原写「2026-09-20 实测 `Get-ScheduledTask`，**只收 State=Ready**」——
#   ⛔ **`State=Ready` 是错的判据**：它对**「已触发过的一次性任务」永远为真**
#   （`Ready` 的语义是"**没有东西在阻止它**"，不是"它会再跑"—— 即**一条否定式事实穿了肯定式的衣服**）。
#   实测（09-24）：6 条里 **4 条**的触发器是 `Time`（一次性）、`LastRun=09-18`、`State` **仍为 Ready**
#   ⇒ 判据看见的是 `Ready`，而事实是**永不再触发**。
# ✅ **正确判据 = `NextRunTime` 是否为空**（+ 是否 `Disabled`），⛔ **不看 `State`**。
#   权威实现见 `scripts/check_pending.py:467 check_dead_scheduled_tasks()`（判据 `:462`，已接线 `main():820`，有测试）。
#   ⇒ **新增条目时照那条判据做，别照 `State` 做。**
# （`.bat` 不用列在这里 —— 默认全收，见 MANUAL_ONEOFF_ENTRYPOINTS 的减法。）
# ⚠ 会过期：新增计划任务后要同步这里，否则那件事的生产者**看不见**（假阴性）。
SCHEDULED_ENTRYPOINTS = (
    "backfill_idle.py",                 # FinAgent_BackfillIdle (周, Ready)
    "scripts/optimize_db.py",           # FinAgent-DB-Optimize (周, Ready)
    # ⚠ 下面 4 条**已登记为历史产物**（判据 = `NextRunTime` 为空 ⇒ **不会再触发**；⛔ 不是看 `State`）：
    #   触发器均为 `Time`（一次性），最后一次运行 = **2026-09-18**。
    #   登记簿：`docs/historical-scheduled-tasks.md`（逐条列名 + 保留理由）。
    #   ⚠ 实测这 4 个脚本的**写面为空**（逐个 grep：0 / 0 / 0 / 0）⇒ 把它们列在这里
    #   **当前不产生假豁免**；但**保留**是因为它们仍是那 4 个任务的动作目标（登记状态不变时才有意义）。
    "scripts/restart_and_verify.py",    # FinAgent_0800_restart  (已登记历史产物 · Next 空 · last 09-18)
    "scripts/itick_restart_0805.py",    # FinAgent_0805_itick  (已登记历史产物 · Next 空 · last 09-18)
    "scripts/fix_batch_0830.py",        # FinAgent_0830_fixverify (已登记历史产物 · Next 空 · last 09-18)
    "scripts/verify_e1_1450.py",        # FinAgent_1456_e1verify (已登记历史产物 · Next 空 · last 09-18)
)

# 实测**没有**计划任务（`Get-ScheduledTask` 里查不到，或其任务全 Disabled）的入口
# ⇒ 只能**人手动跑** ⇒ 不算「每日生产者」（同 docstring ②：只在被人想起来时才动）。
# 只列**实际影响判据**的那些（多列无害，但会掩盖真正的减法）。
MANUAL_ONEOFF_ENTRYPOINTS = (
    # 手动 10 年回补链。它是写 `valuation_baostock_hist` 的 `backfill_valuation_universe.py`
    # 的**唯一**调用方 ⇒ 不排除它，`hist` 就会因这个手动链被误判成「有生产者」。
    "run_backfill_10yr.bat",
    # 手动（无计划任务）：写 money_flow_daily（RULES 表，误判无害，但一并记实）。
    "backfill_task.bat",
    # ⚠ 重要事实：`auto_run.bat`（`-m src.main schedule run-daily`）的**三个**任务
    #   FinAgent_PreMarket / PostMarket / NightLearn **全是 Disabled** ⇒ 这条链**不会自动跑**。
    "auto_run.bat",
    "finagent.bat", "mairui_task.bat", "web_server.bat",
)


def _wiring_files(root: Path) -> list[Path]:
    """会被自动跑的入口文件：scheduler/web_server + 计划任务执行的 .py + 全部 `.bat`（减法后）。"""
    cand = [root / p for p in WIRING_SOURCES]
    cand += [root / p for p in SCHEDULED_ENTRYPOINTS]
    manual = {p.lower() for p in MANUAL_ONEOFF_ENTRYPOINTS}
    for p in sorted(root.glob("*.bat")) + sorted((root / "scripts").glob("*.bat")):
        rel = p.relative_to(root).as_posix()
        if rel.lower() in manual or p.name.startswith("_"):
            continue                    # 手动入口 `_*`（`_detached` 一族）不算接线
        cand.append(p)
    return [p for p in cand if p.is_file()]


def _invoked_scripts(root: Path, entry: Path) -> list[Path]:
    """入口文件里提到的 `.py` 脚本（`backup_task.bat` → `collect_valuation_baostock.py`）。

    ⚠ 这是**关键的一跳**：`.bat` 里写的是脚本名，表名只在脚本里。

    ══════════════════════════════════════════════════════════════════════════
    ⭐⭐ 2026-10-03 实测：**这个函数读的是入口【原文】，⛔ 不过 `_read_lines`**
    ⇒ `#` 注释 / docstring 里**提到一个带 `.py` 的路径**，那个文件就进③级。
    同一天刚修好的「散文算证据」那一类，**在另一个函数里还剩第三个实例**（下面 F1）。
    ⛔ **本轮故意不修**（⛔ 不是漏了）—— 判据如下，⛔ 别凭「同类就该一起改」去改：
    ══════════════════════════════════════════════════════════════════════════

    【F1 · 散文边】实测（`logs/tmp/_r183_invoked_raw.py`，2026-10-03）：
      `_wiring_files` 24 个入口里，**19 个文件**只因散文被拉进③级
      （③级文件总数 59 ⇒ 剔掉散文会变 41）。
    ⚠⚠ **⛔ 别用「剥散文」去修它** —— ⚠ 但**它的代价【不是】「静默退化」**（2026-10-03 复量订正）：
      这是 `work-style-mechanism-must-be-measured` 那种「结论对、机制错」的现场 ——
      「散文提及」是个**坏代理**，而它在**两个方向上都错**（准则 [16]）：
        · 方向一（假阳性）：`web_server.py:559` 一句注释提 `src/agent/attribution.py`
          ⇒ 不该算「web_server 会跑它」；
        · 方向二（假阴性，**已经存在**）：正则要求**带 `.py` 的字面路径**
          ⇒ 对**真** `import src.agent.attribution` 一律**看不见**（真实依赖整类漏）。
      ⇒ ⭐ 一个**代理**的坏法不是「偏一点」，而是**两个方向都可能骗你**。
      ⚠⚠ **剥散文【不改变】方向二**（既不治它、也不加重它）—— ⛔ 别写成「把方向二留得更糟」：
        那是本段**初稿的错话**（同一次初稿里还写着「朝本项目最贵的方向退化」）——
        2026-10-03 复量后**这两句一起撤回**，理由见下面那条实测。
      ⇒ 真正的理由是：**它只治一半，同时丢掉一条【真的】写者证据**。
      实测「若只剥散文」（`logs/tmp/_r183_invoked_verdict.py`）：
        **2 张表命中归零** —— `attribution_stats` 3→0 · `weakness_ranking_history` 3→0
        （⚠ 这两张**确有真写者**，见 `PRODUCER_SCAN_FALSE_NEGATIVE` 上方那段）
        · `apocdata_announcements` 4→1 · `stock_daily` 17→16（判定不变）。
      ⭐⭐ **那个代价的【形状】已量清**（`logs/tmp/_r184_f1_live.py`，2026-10-03）：
        · 42 张受审计表里，证据**全部**来自纯散文边的**恰好 2 张** = 上面那 2 张，
          而它们命中的是**真 SQL**（`src/agent/attribution.py:561/572/574` 与 `:737/749/752`）
          ⇒ ⭐ **结论对、路径假**（同 F3）。
        · ⚠ 这两张靠「真 SQL + 假边」维持闭合 ⇒ 真写者若被删、散文提及还在，闭合式断言【仍然绿】。
          ⭐ **这是【设计如此】，⛔ 不是新缺陷**（⛔ 别写成「本守卫失明」—— 那条比它声明的强）——
          两条声明早就在：`find_producers` docstring「返回空**不等于**证明无生产者，
          只等于『在这些位置没找到证据』」＋ 本文件 `WIRING_SOURCES` 上方那段
          「⚠ **局限（必须先读）**：只认字面表名 …」；
          ⭐ 记忆库也已沉淀（`work-style-guard-shape-default-deny.md` 09-20 列的
          **三类结构性盲区**，本处即其中②「写者在**库模块**里、入口只 `import`」）
          ⇒ 口径 = **已知局限 · 已登记 · 故意不修**。
        · ⚠ 而**不是**「顶掉 `NO_PRODUCER` ⇒ 永久豁免」：那条路由
          `audit_no_producer() == {}`（`tests/test_no_producer_guard.py:147`）守着 ⇒
          那边的假阳性会**红**，⛔ 不会静默 ⇒ **别把两个方向混成一个**。
        · 所以剥散文的代价是**响的**（2 张归零 ⇒ 当场逼你登记），⛔ 不是静默退化。
      ⭐ **消费者枚举**（全仓 grep，含 `.bat`/`.md`）：`find_producers` / `audit_no_producer`
        的**活**消费者**只有 1 个** = `tests/test_no_producer_guard.py`
        （其余：本文件自身 · `docs/` 历史 · `web_server.py:2341` 一句注释）
        ⇒ **爆炸半径 = 1 个测试**；⚠ 反过来说，它**不产生任何运行时判决**（测试自己写着
        「0 命中 ≠ 无生产者」）⇒ 修它的收益全在**证据质量**上，⛔ 别记成「修了个线上故障」。
      ⇒ ⛔ **做完判据 = 把「哪些 `.py` 会被这个入口自动跑」换成真依赖解析**
        （`.bat` 取命令行、`.py` 取 import 图），**两个方向一起治**；
        ⛔ 判据不是「③级文件数变少」，而是「①②③对**已知有生产者**样本的召回不降、
        且 `test_no_producer_guard` 的闭合式断言仍绿」。
      ⚠ 今天量到的基线（可复跑）：③级 59 文件 · 42 张受审计表命中 22→(剥散文)19。
    【F2 · 自噬】`tests/test_no_producer_guard.py` **本身在③级里**（经 `web_server.py:2345`
      一句注释提到它的路径）⇒ 这个守卫的**测试文件**是守卫自己的输入，
      实测它给 `stock_daily` 贡献 3 处命中（`:179/:180/:182`，是 fixture 里的
      `CREATE TABLE stock_daily` / `INSERT INTO stock_daily`）。
      ⚠ 同族：`work-style-generator-must-not-match-its-own-glob`。
    【F3 · 死入口】`scripts/fix_batch_0830.py` 在 `SCHEDULED_ENTRYPOINTS` 里
      （`:602` 注明「已登记历史产物 · Next 空 · last 09-18」= **不会再跑**），
      而它的 `TASKS` 列表（`:37-44`，那是它**要改哪些文件**的清单，⛔ 不是它要跑的脚本）
      ⇒ 实测 `t1_settlement` 的**全部 6 处命中**都靠它把 `src/simulation/portfolio.py`
      拉进③级。⚠ 这次**结论对**（`portfolio.py` 确由 post_market 跑），但**路径是假的**。
    【F4 · 字面量】同 F1 方向二：入口是 `.py` 时（`scheduler.py` / `web_server.py`）
      几乎**只**在散文里出现 `.py` 字面量 ⇒ 这两级的③级边**结构上主要由散文构成**。
    """
    try:
        txt = entry.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    out: list[Path] = []
    for m in re.findall(r"([A-Za-z0-9_./\\-]+\.py)", txt):
        p = root / m.replace("\\", "/")
        if p.is_file() and p not in out:
            out.append(p)
    return out


def _strip_comment(line: str) -> str:
    """去掉行内 `#` 注释 —— **注释里提到表名不是接线证据**。

    ⚠ 为什么必须有（2026-09-22 实测，本守卫的**假阳性**）：
      规则①是「表名**出现**即算证据」。我在 `web_server.py` 的公告 handler 里写了一句
      **注释**：`# ... 池子 = 当日 pre_gate_signals ∪ limitup_pool_daily; ...`
      ⇒ `find_producers("limitup_pool_daily")` 立刻命中 `web_server.py:1995`，
      而那张表**仍然是**已知假阴性（真写者在 `limitup_pool.py ← pipeline.py:599`）
      ⇒ 闭合式测试变红（「既命中又在假阴性清单里」）。
      这正是项目自己记过的那条：**grep 命中 ≠ 代码存在，注释也命中**
      （`work-style-grep-hit-may-be-a-comment`）。
    ⚠ 本实现是**朴素**切分：字符串字面量里的 `#` 也会被切掉 ⇒ 可能**漏**掉
      「字符串里含 `#` 的真写语句」（罕见）。这个方向的取舍是有意的：
        漏判 ⇒ 返回「没找到证据」（本函数返回空**本来就**只表示这个）；
        误判 ⇒ 宣称「有生产者」⇒ 会**顶掉 `NO_PRODUCER` 判据**（见 `find_producers` docstring ②）。
    """
    i = line.find("#")
    return line if i < 0 else line[:i]


# ── 「非执行文本」的两半：`#` 注释（09-22 修）与 **docstring**（2026-10-03 修）────────
# ⚠ 两者是**同一类**缺陷：一段**不执行**的文字里同时出现「表名 + 写关键词」
#   ⇒ 被 `find_producers` 当成「有生产者」的证据 ⇒ **顶掉 `NO_PRODUCER` 判据**
#   ⇒ 那张表**永久豁免**告警（= 本守卫存在的理由，见 tests 文件 docstring）。
#   09-22 只治了 `#` 那一半（`_strip_comment`）⇒ 2026-10-03 闭包测试又被 docstring 那一半打红。
_DOC_OWNERS = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def _docstring_spans(src: str) -> list[tuple[int, int, int, int]]:
    """**真 docstring** 的字符 span 列表 `[(起行, 起列, 止行, 止列), ...]`（行 1-based、列 0-based）。

    ⭐ 判据 = 「**模块 / 类 / 函数体的首条语句**且是字符串字面量」——
      ⛔ **不是**「是不是三引号」（2026-10-03 实测的纠错，⛔ 别把它改回去）：
        `\"\"\"INSERT OR REPLACE INTO <表>\"\"\"` / `\"\"\"CREATE TABLE IF NOT EXISTS <表> (` 这类
        **三引号里就是真 SQL 写语句**（本项目写 SQL 的常见形状）⇒ 按「三引号」剥会
        把**真命中一起剥掉**。实测（朴素状态机版）：`block_trades` / `margin_trading` /
        `valuation_baostock_daily` / `valuation_daily` **4 张表假掉队**；换 AST 后全部回来。
    解析失败（语法错 / 源文件根本不是 Python）⇒ 返回 **空** ⇒ 该文件**退回旧行为**
      （⚠ 宁可漏剥，⛔ 不静默多剥 —— 少剥=可能假阳性，多剥=可能假阴性，两者都不该静默发生，
       而**返回空是「什么都没做」**这个最容易复核的退化形状）。
    """
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return []
    out: list[tuple[int, int, int, int]] = []
    for node in ast.walk(tree):
        if not isinstance(node, _DOC_OWNERS):
            continue
        body = getattr(node, "body", None)
        if not body:
            continue
        first = body[0]
        if (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)
                and isinstance(first.value.value, str)):
            v = first.value
            out.append((v.lineno, v.col_offset,
                        v.end_lineno or v.lineno,
                        v.end_col_offset if v.end_col_offset is not None else 0))
    return out


def _line_starts(text: str) -> list[int]:
    """每行起始**字符**下标（按 `\\n` 切）—— ⚠ 与 `ast` 的行号口径一致。

    ⛔ **别用 `str.splitlines()`**：它还会在 `\\v` / `\\f` / `\\x1c`-`\\x1e` / `\\x85` /
      `\\u2028` / `\\u2029` 上切 ⇒ 与 CPython 的行号**错位**（本仓文本含这些字符的文件虽少，
      但错位是**静默**的）。`read_text` 已做通用换行 ⇒ `\\r\\n` 也是 `\\n` ⇒ 按 `\\n` 切即准。
    """
    out = [0]
    for i, ch in enumerate(text):
        if ch == "\n":
            out.append(i + 1)
    return out


def _char_col(seg: str, byte_col: int) -> int:
    """把 `ast` 的列偏移换成**字符**偏移。

    ⛔⛔ **必须换**（2026-10-03 实测的严重缺陷）：`ast` 的 `col_offset` / `end_col_offset`
      是 **UTF-8 字节**偏移，⛔ **不是字符下标**。本仓**满行中文**（1 字 3 字节）⇒
      直接拿它当字符下标会**向右越界**，把**后面几行的真代码一起抹成空格**。
      实测样本：某脚本的 docstring 行 45 个字符 = **118 字节** ⇒ 多剥 73 个字符
      ⇒ 紧跟着的 `import re, sys` / `sys.path.insert(...)` / `import backlog_status as BS`
      **三行真代码被清空**（⇒ 扫描器**丢掉真命中**，即假阴性方向）。
      ⚠ 它当时**被另一处探针缺陷盖住了**（对照组 0 命中 ⇒ 「丢失的位置」那条判据空满足）。
    """
    return len(seg.encode("utf-8")[:max(0, byte_col)].decode("utf-8", "ignore"))


def _blank_spans(text: str, spans: list[tuple[int, int, int, int]]) -> str:
    """把 spans 覆盖的**字符**换成空格 —— ⚠ **换行保留**（⇒ 行数/行号都不变，下游按行号定位）。

    ⚠ 为什么按**字符**而不是「整行清空」（外部复核明确要求，我采纳）：docstring 可能与
      真代码**同行**（`def f(): \"\"\"doc\"\"\"`）⇒ 整行清空会连带抹掉那行上的真代码。
    ⚠ 列偏移**必须过 `_char_col`**（UTF-8 字节 → 字符），见它 docstring 里那个实测缺陷。
    """
    if not spans:
        return text
    starts = _line_starts(text)
    n = len(text)

    def _seg(ln: int) -> str:
        lo = starts[ln - 1]
        hi = starts[ln] if ln < len(starts) else n
        return text[lo:hi]

    buf = list(text)
    for (sl, sc, el, ec) in spans:
        if not (1 <= sl <= len(starts) and 1 <= el <= len(starts)):
            continue                    # span 越界 ⇒ 跳过（⛔ 不猜）
        a = starts[sl - 1] + _char_col(_seg(sl), sc)
        b = starts[el - 1] + _char_col(_seg(el), ec)
        for i in range(max(0, a), min(b, n)):
            if buf[i] != "\n":
                buf[i] = " "
    return "".join(buf)


# 缓存**按路径**存（一文件一条 ⇒ ⛔ 不会随调用次数单调累积，见 work-style 的「准入≠清理」）。
# ⚠ 为什么必须有：`find_producers` 是**每张表一次**，每次都重扫同一批文件
#   ⇒ 不缓存会把 `ast.parse` 重复 表数 × 文件数 遍（本函数是热路径）。
_READ_CACHE: dict[str, tuple[int, int, list[str]]] = {}


def _read_lines(p: Path) -> list[str]:
    """读文件 → 抹掉**真 docstring** → 逐行去 `#` 注释（两个扫描器共用）。

    ⚠ 两步是**同一类**缺陷的两半：理由见 `_strip_comment` 与 `_docstring_spans` 的 docstring。
    ⚠ 缓存键含 `(mtime_ns, size)` ⇒ 文件一变就失效（⛔ 不靠「反正不会变」）。

    ⭐ **消费者枚举**（准则：造了一条判据 ⇒ 它该被用在几处？）—— 本仓读**文件内容**的地方共 3 处：
      · `_scan_any`   ✅ 走本函数（接线入口：表名出现即算 —— 原始命中）
      · `_scan_writes` ✅ 走本函数（入口拉起的脚本 / 其余入口：须是写语句）
      · `_credit_state` ✅ 走本函数（规则①的**信用三态**，2026-10-15 加：真接线/读/散文）
        ⚠ 它与 `_scan_any` **必须同一份口径** —— 命中的行号来自 `_scan_any`，
          分类时若改读原文，行内容会与命中的那行**不是同一份**（准则 32）
      · `_invoked_scripts` ⛔ **不走** —— 它读入口**原文**去取 `.py` 路径
        （⚠ 那是**另一个问题**「哪些文件在③级里」，⛔ 不是「文件里哪句算证据」；
         理由与本函数无关，见它的 docstring 里的 F1）
      · `:1493` 读的是 JSON 状态文件，⛔ 不是扫描输入。
    """
    try:
        st = p.stat()
    except OSError:
        return []
    k = str(p)
    ent = _READ_CACHE.get(k)
    if ent is not None and ent[0] == st.st_mtime_ns and ent[1] == st.st_size:
        return ent[2]
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    text = _blank_spans(text, _docstring_spans(text))
    out = [_strip_comment(x) for x in text.splitlines()]
    _READ_CACHE[k] = (st.st_mtime_ns, st.st_size, out)
    return out


def _scan_any(files: list[Path], table: str, root: Path) -> list[str]:
    """表名**出现**即计数（不看读写）—— 只用于**接线入口**（`文件:行号` 列表）。"""
    hits = []
    for p in files:
        lines = _read_lines(p)
        if not lines:
            continue                    # 读不到就跳过（不谎报命中）
        for i, line in enumerate(lines, 1):
            if table in line:
                hits.append(f"{p.relative_to(root).as_posix()}:{i}")
    return hits


# ── 规则① 的**信用三态**（2026-10-15 用户裁定 · 待裁-8 · 类型① 解冻）──────────────
# ⚠ 为什么需要：规则① 原判据是「表名**出现**即算证据」⇒ 注释/字符串/读语句/日志都算
#   ⇒ **假信用**：写者若被删，哨兵**永不变红**。实测 44 张「有生产者预期」表里
#   `daily_briefings`(一条 SELECT) · `dragon_tiger`(下标键 + 日志) · `llm_calls`(散文)
#   的「有生产者」**唯一证据就是这类**（`llm_calls` 那条正是 `test_no_producer_guard`
#   闭合断言长期变红的原因 —— 它**既命中、又在假阴性清单里**）。
# ⚠ 为什么**不**用「非注释行 / 非读语句」那种**否定式**规则：实测**会误伤** ——
#   `limitup_pool_mairui` 的真接线**也是字符串**（`_run_mairui_pool_event("src.data…", …)`）
#   ⇒ 按 token 类型或按「排除读语句」分，会把它一起打成「无生产者」（假阴性，
#   正是 ① 当初要防的方向）。
_WIRING_PATH_STR = re.compile(r"""["'][\w./]*(?:src|scripts)[\w./]*["']""")
_IMPORT_LINE = re.compile(r"^\s*(?:from\s+\S+\s+import|import\s+\S+)")
_SQL_READ = re.compile(r"\b(?:SELECT|FROM|WHERE|JOIN)\b", re.I)


def _credit_state(hit: str, root: Path) -> str:
    """规则①单条命中的**信用三态**：`wiring` / `read` / `prose`。

    ⭐ 只有 `wiring` 计入「有生产者」（用户 2026-10-15 逐字：真接线（import/派发表）·
    读语句 · 散文/日志 —— 后两态不计入）。

    **判据**（⭐ 结构性；判据的**单位是行**，而调用方要求的是**表** —— 见下）：
      · `wiring` = 本行是 `import` / `from … import` 语句；**或**本行+下一行的窗口里
        存在**像模块路径**的字符串常量（含 `src.` / `scripts/`）。
        ⇒ 真接线在仓里的两种形态 = **import 库模块** · **派发表**（模块路径与表名同处）。
      · `read`   = 本行含 SQL 读关键词（`SELECT` / `FROM` / `WHERE` / `JOIN`）。
      · `prose`  = 其余（`x[表名]` 下标键 · print · f-string · 纯描述串）。

    ⚠ **已知局限**（⛔ 未核就写未核）：
      · 窗口只取「本行 + 下一行」⇒ 参数跨 ≥3 行的调用/字典项会漏判 `wiring`。
        ⭐ 偏**保守**方向：少给信用 ⇒ 更接近「无生产者」⇒ 与 ① 的病同向，⛔ 不制造假信用。
      · 逐**行**分类可能把派发表的**续行**判成 `prose`（如 `web_server.py:2631`）——
        **不影响结论**：调用方只要求「至少一条命中是 `wiring`」。
      · 与 `_scan_any` **同一份** `_read_lines` 口径（注释/docstring 已抹），⛔ 不另读原文。
    """
    p, ln = hit.rsplit(":", 1)
    lines = _read_lines(root / p)
    i = int(ln) - 1
    if not (0 <= i < len(lines)):
        return "prose"
    if _IMPORT_LINE.match(lines[i]):
        return "wiring"
    if _WIRING_PATH_STR.search(" ".join(lines[i + 0: i + 2])):
        return "wiring"
    if _SQL_READ.search(lines[i]):
        return "read"
    return "prose"


def _scan_writes(files: list[Path], table: str, root: Path) -> list[str]:
    """表名出现在**写语句**里才计数 —— 用于**入口拉起的脚本**（`文件:行号` 列表）。

    ⚠ 为什么脚本这一级必须区分写/读（09-20 实测的**第二个**校准坑）：
      `backfill_block_trade_2016.py` / `backfill_fund_holdings_2016.py` /
      `backfill_stock_daily_2016.py` 里有 `SELECT COUNT(*) FROM valuation_baostock_hist`
      —— 那是**等回补完成的轮询（读者）**，而它们的父入口 `backfill_idle.py` 是
      **计划任务（Ready）**。只按「表名出现」判定 ⇒ 这三个读者把 `hist` 判成
      「有生产者」⇒ **判据恒红**（假阳性机器，docstring ② 警告的那类失效）。
    ⚠ 但**不能**把这个更严的规则用到入口那一级 —— 见 `find_producers` 的 WHY。
    ⚠ 判据取的是**类别**（"写" 这个类别）而非**形状**（"表名前后几个字符"）：
      所以用 SQL 写关键词，不用"表名是否被引号包住"这类形状特征。
    """
    hits = []
    for p in files:
        lines = _read_lines(p)
        if not lines:
            continue
        for i, line in enumerate(lines):
            if table not in line:
                continue
            # 窗口=本行 + 前 2 行：多行 SQL 会把关键词与表名分在两行
            #   (`"""` 换行后 `CREATE TABLE IF NOT EXISTS <表>`)
            ctx = " ".join(lines[max(0, i - 2):i + 1])
            if any(w in ctx for w in WRITE_MARKERS):
                hits.append(f"{p.relative_to(root).as_posix()}:{i + 1}")
    return hits


def find_producers(table: str, root: Path | None = None) -> list[str]:
    """找「谁会自动写 `table`」的证据 → `['相对路径:行号', ...]`（空 = 没找到）。

    **三级判据，规则故意不同**（09-20 在带标签样本上定标的结果）：
      ① **调度器/handler 本体**（`scheduler.py` / `web_server.py`）：表名**以真接线形态
         出现**才算证据（⚠ 2026-10-15 收紧，见 `_credit_state`：原口径是「表名出现即算」
         ⇒ 读语句/日志/散文都给信用 = **假信用**）。信用的三态 = 真接线（import/派发表）·
         读语句 · 散文/日志，**只有真接线计入**。
         为什么**不**要求写关键词：写者常常在**库模块**里（`src/data/market/dragon_tiger.py`
         的 `INSERT INTO dragon_tiger`），入口只 `import` 它 ⇒ 本体里根本没有 SQL 字样。
         实测：若这里也用写规则，`dragon_tiger` / `futures_daily` / `observation_auction` /
         `observation_factor_pnl` / `index_daily` **5/10 个 RULES 表全部漏判**（假阴性 =
         「有生产者说成没有」= 正是本判据要防的那个方向）。
      ② **其余入口**（`.bat`、计划任务直接执行的 `.py`）：必须是**写语句**。
         ⚠ 为什么①的宽松规则**不能**推广到他们（09-20 实测的**假阳性**）：
           `scripts/optimize_db.py`（Ready 计划任务）里有
           `"northbound_flow": [("idx_northbound_flow_date","date")]` —— 那是**建索引清单**，
           不是写者。宽松规则会把 `northbound_flow` 误判成「有生产者」，而它实测
           **无任何调度写者**（写者全是 `backfill_*.py`）⇒ 直接顶掉 NO_PRODUCER 的判据。
      ③ **一跳**：①②拉起的 `.py`（`.bat` 里写的是**脚本名**）—— 同样是写语句规则。

    ⚠ 局限见 `WIRING_SOURCES` 上方：只认**字面**表名（变量/别名会漏）+ 写关键词；
      返回空**不等于**「证明无生产者」，只等于「在这些位置**没找到证据**」。
      ⚠ **已知假阴性**（实测，故本函数**不得**用于自动判 FAIL）：写者在库模块里且本体不提名
      ⇒ `dragon_tiger_seat`（`src/data/market/dragon_tiger.py:407`）、
      `observation_plate_boom`（`zzshare_semantic_collector.py:251`）等 0 命中。
    """
    root = root or Path(__file__).resolve().parent.parent
    entries = _wiring_files(root)
    sched = {p for p in (root / s for s in WIRING_SOURCES) if p.is_file()}
    hits = [h for h in _scan_any(sorted(sched), table, root)        # ① 本体
            if _credit_state(h, root) == "wiring"]                  # 信用里真接线形态才算
    hits += _scan_writes([p for p in entries if p not in sched], table, root)   # ② 其余入口
    for e in entries:                                              # ③ 一跳：入口 → 脚本
        hits += _scan_writes(_invoked_scripts(root, e), table, root)
    # 去重保序（同一个脚本可能被多个入口拉起）
    return list(dict.fromkeys(hits))


# ── `find_producers()` 的**已知假阴性**（实测 14/29）────────────────────────
# WHY 要把它**显式列出来**（而不是只让测试断言「命中非空」）:
#   写者常在**库模块**里、入口只 `import` 它 ⇒ 本判据**结构上看不见**（见 `find_producers`
#   的局限）。这不影响它的用途（审计 `NO_PRODUCER` 成员），但**禁止**把它当成「有生产者」的证明。
# ⚠ 这份清单把「看不见」变成**被审计过的事实**：`tests/test_no_producer_guard.py` 断言
#     「有生产者预期」的每张表 **== 扫描命中 ∪ 本清单**（**闭合式**）
#   ⇒ 少命中一张（判据退化）或多命中一张（判据变强）都会**红**，逼人显式更新；
#     清单成员**不随 `find_producers` 漂** —— 它来自源表的「判据层级」列（另一队员独立
#     查过写者 + invoker），不是我量的扫描输出。写者位置同取自那张表的生产者列。
PRODUCER_SCAN_FALSE_NEGATIVE = {
    "dragon_tiger_seat":            "写者 src/data/market/dragon_tiger.py:824（与 dragon_tiger 同模块）",
    "limitup_pool_daily":           "写者 limitup_pool.py ← pipeline.py:599",
    "limitup_pool_ths":             "写者 limitup_pool_ths.py ← pipeline.py:606",
    "environment_daily":            "写者 environment_encoder.write_daily ← pipeline.py:588",
    "exec_orders":                  "写者 execution_ledger.py ← execution_pipeline.py:274-313",
    "exec_repos":                   "同上（execution_ledger.py）",
    "observation_sentiment":        "写者 short_term_sentiment.py:285 ← web_server.py:1940",
    "observation_seal_quality":     "写者 short_term_sentiment.py:450 ← web_server.py:1941",
    "observation_daban_opportunity": "写者 short_term_sentiment.py:654 ← web_server.py:1942",
    "observation_plate_rank":       "写者 zzshare_semantic_collector.py",
    "observation_ths_hot":          "同上（zzshare_semantic_collector.py）",
    "observation_uplimit_reason":   "同上（zzshare_semantic_collector.py）",
    "observation_overseas_macro":   "写者 record_overseas_macro ← web_server.py:1842（入口只提**函数名**, 不提表名）",
    "observation_plate_boom":       "写者 zzshare_semantic_collector.py:251（EVENT_GATED, 但写者仍在校外）",
    # ── 2026-10-05 换源 (U16=B) 新增：旧 IOPV 表 ↔ 新 NAV 表对调带来的 ──
    # ⚠ 判据同上：扫描器**结构上看不见**（⛔ 不是「没有生产者」）—— 表名住在脚本的
    #   `TABLE = \"etf_premium_nav_daily\"` 变量里、SQL 由它拼（f-string），字面表名不出现在写语句里。
    #   写者与 invoker 是**读代码追到**的，非扫描输出。
    "etf_premium_nav_daily":        "写者 collect_etf_premium_nav.py ← evening_collect.bat:13（2026-10-05 起每日）",
    # ── 09-20 追验 `UNVERIFIED` 9 张时新增的 3 张（其余 6 张扫描器命中）──
    # ⚠ 这三张的调用链是**读代码追到的**（见 RULES 末段的注释），扫描器结构上看不见。
    # ⭐⭐ 2026-10-03 实测：其中 **2 张已落回「命中」，按本清单的语义必须移出** ——
    #   `attribution_stats` / `weakness_ranking_history` 的表在 `src/agent/attribution.py` 里
    #   有**字面 SQL 写语句**（`CREATE TABLE IF NOT EXISTS` + `DELETE FROM` + `INSERT INTO`，
    #   一表三处）⇒ 它们**不是**结构性假阴性 ⇒ 留在清单里就是「既命中又在清单里」。
    #   ⚠ **机制**（⛔ 别写成「被入口一跳拉起」—— 实测不是）：
    #     `_invoked_scripts` 读入口**原文**、正则取**带 `.py` 的字面路径** ⇒ 真正拉起它的是
    #     `web_server.py:559` 的**一句注释**里写了 `src/agent/attribution.py`。
    #     ⚠ 即：`attribution.py` 进③级靠的是**散文提及**（同类缺陷的**第三个实例**，
    #     在**另一个函数**里，⛔ 本次未修 —— 见下「F1」）。
    #   ⭐⭐ **本条判定依赖 F1**：若将来有人把 `_invoked_scripts` 也改成剥散文
    #     ⇒ 实测这两张表**命中归零**（2026-10-03 量过：`attribution_stats` 3→0、
    #     `weakness_ranking_history` 3→0）⇒ ⛔ 那时必须**先**给它们接一条**真**的边，
    #     ⛔ 不许直接登记回假阴性（那等于把「有生产者」说成「没有」= 永久豁免告警）。
    #   ⛔ 谁先变的不重要（实测：表名自 09-15 基线就有、本文件 09-22 只**减**命中）
    #   —— **清单过期就得更新**；`tests/test_no_producer_guard.py:99` 的闭合式断言
    #   当场把它标红，这正是那条断言存在的理由（它的报错文案逐字写着「清单过期, 请更新」）。
    #   ⚠ 当时记下的「残留」（⛔ 另一类）：`attribution.py:68` 的 **docstring 散文**同样算命中
    #   （表名 + 写关键词同现在一行）。剥注释那次（09-22）只治了 `#`
    #   ⇒ 那是同一类的**另一半**。
    #   ⭐ **2026-10-03 已修**（`_docstring_spans` + `_blank_spans`：按 AST 只抹**真 docstring**
    #   的 span，行号不动、三引号里的真 SQL 不碰）⇒ 上面「移出清单」的理由由
    #   「散文假命中」升级为「**该模块里确有字面写语句**」⇒ 结论不变、依据更硬。
    "llm_call_log":                 "写者 src/agent/orchestrator.py:477 ← `_run_daily_cycle_impl` ← post_market",
    # ── 2026-10-01 登记 4 张未分类表时新增（⚠ 被 tests/test_no_producer_guard.py 的
    #    闭合式断言当场逼出来的 —— 它逐字说「必须显式记录, 别用『改小预期』来掩盖」）──
    "llm_calls":                    "写者 src/agent/llm_client.py（每次 LLM 调用一行）"
                                    "；⚠ 与上面那张 `llm_call_log` **不是同一张表**（实测两张并存）"
                                    "；⭐ 2026-10-15 规则①收紧后它**不再命中** ⇒ 长期存在的"
                                    "「既命中又在清单里」矛盾由此消解（那是闭合断言变红的原因）",
    # ── ⭐ 2026-10-15 新增 2 张：规则① 收紧为**信用三态**后，它们的「有生产者」证据
    #    被如实判为**非真接线**（见 `_credit_state`）⇒ 按本清单语义**必须移入** ──────
    #   ⚠ 两张的**真写者都在**（⛔ 不是「没有生产者」，是**扫描器结构上看不见**）：
    "daily_briefings":              "写者 src/agent/briefing.py:511 `s.add(DailyBriefing(...))`"
                                    "（ORM 库模块；表名只在模型的 `__tablename__` 里）"
                                    "。⚠ 10-15 前规则①给的信用来自 web_server.py:514 的一条 **SELECT**（读语句）",
    "dragon_tiger":                 "写者 src/data/market/dragon_tiger.py（`fetch_dragon_tiger` 落库）"
                                    "。⚠ 10-15 前规则①给的信用来自 web_server.py:3801/3802 的"
                                    "**下标键 `tresult[\"dragon_tiger\"]` + print 日志**（散文）",
    "goal_ledger":                  "写者 goal_ledger.py:66，经 trading_daemon.py:1681 import 调用 —— "
                                    "入口只提**函数名**不提表名（同 observation_overseas_macro 那类）",
    # ── 2026-09-22 新增 3 张：剥掉注释命中后，它们**如实**变成假阴性 ──
    # WHY 才发现：规则①原本是「表名出现即算证据」，**连注释也算**。
    #   我在 web_server.py 写了一句注释含 `limitup_pool_daily` ⇒ 把一张**已知假阴性**
    #   变成「命中」⇒ 闭环测试变红。修法是让扫描器**忽略注释**（`_strip_comment`）。
    #   ⚠ 剥完注释后，下面这 3 张**在 scheduler/web_server 里的命中全为 0**
    #   （实测：含注释命中 6/2/1 ⇒ 剥后 0/0/0）⇒ 它们此前一直是**靠注释的假命中**
    #   在维持闭环 —— 判据原来在自我欺骗。现如实记录。
    #   ⚠ 写者粒度：**只核实到「哪个模块在写」，没核到精确行号** ⇒ 不编行号。
    "index_daily":                  "写者 post_market 采集链（pipeline 经 repo 层写 ⇒ 字面表名不入入口）",
    "observation_auction":          "写者 src/agent/auction_collector.py（入口只 import ⇒ 字面表名不出现）",
    "observation_factor_pnl":       "写者 src/agent/factor_pnl_tracker.py（同上）",
    # ── 2026-10-03 新增 1 张：剥掉 docstring 散文后，它**如实**变成假阴性 ──
    # ⚠ 与 09-22 那三张**同型**（那里剥的是 `#` 注释，这里剥的是 docstring）⇒ 同一个类。
    # ⭐ 实测（改前 3 处命中，**逐行读过，没有一处是写语句**）：
    #   ① `backfill_block_trade_2016.py:7` —— 表名是**函数名的子串**（`fetch_block_trades_direct`），
    #      ⚠ 连「表名出现了」都不算，纯属子串撞车；
    #   ② 同文件 `:8` —— 「跳过已覆盖日(block_trades 有该日数据)」，那是**读者的**语义；
    #   ③ `backfill_stock_daily_2016.py:11` —— 隔壁脚本的「避免阻塞并发的 block_trades 回补」注记。
    #   ⇒ 3/3 是散文 ⇒ 它们此前**一直靠散文的假命中**维持闭环（同 09-22 的「判据在自我欺骗」）。
    # ⭐ 真写者确实存在，只是**结构上看不见**（本清单的两大类之一）：
    #   `src/data/market/block_trade.py` 的 `fetch_block_trades_direct`（`:107` 附注）
    #   里有三引号 SQL `INSERT INTO block_trades`，而它是**库模块**，⛔ 不在①②③任何一级；
    #   链路 = 该函数 ← `block_trade_collect.py:13` ← **`evening_collect.bat:6`（只提脚本名）**
    #   ⚠ 即便走到一跳那一级也不命中：`block_trade_collect.py` 里表名只出现在
    #     **docstring**（「落库: block_trades 独立表」）与 `import` 行 ⇒ 无写关键词。
    "block_trades":                 "写者 src/data/market/block_trade.py 的 `fetch_block_trades_direct`"
                                    "（三引号 SQL，库模块）← block_trade_collect.py:13"
                                    " ← evening_collect.bat:6（入口只提**脚本名**）",
}

# ⚠ **写者的第三种形态（09-20 新增记录）：ORM**。
#   `daily_briefings` 的写者是 `briefing.py:364 save_briefing` → `s.add(DailyBriefing(...))`
#   —— 表名只出现在**模型定义** `models.py:737-738 __tablename__` 里，
#   既没有 SQL 字面量、也没有 `to_sql`，**任何基于 SQL 关键词的扫描都看不见它**。
#   （它恰好被 web_server.py:420 的一处**提及**命中 —— 那是巧合, 不是写者证据。）
#   ⇒ 与「写者在库模块里」并列为两大类结构性假阴性：**别把 `find_producers` 的输出
#     当作「有/无生产者」的判决**，它只是证据。


def audit_no_producer(members: list[str] | None = None,
                      root: Path | None = None) -> dict[str, list[str]]:
    """审计：**这些表**都不该在任何接线位置找到写者。

    → `{表名: [命中...]}`，**非空的那个就是坏的**（= 会被永久豁免 FAIL 的表）。
    `members` 默认 = `NO_PRODUCER` 当前的成员；**测试会喂别的集合进来** ——
    这就是 `tests/test_no_producer_guard.py` 的判据本体（喂靶：把已知有生产者的表
    塞进来，返回值**必须**非空；若它恒返回 `{}`，那这个守卫**永不为真**）。

    ⚠ **本函数只是证据，不是判决**（实测的假阴性，09-20）：写者常在**库模块**里
      （`src/data/market/dragon_tiger.py:407` 写 `dragon_tiger_seat`、
      `src/agent/zzshare_semantic_collector.py:251` 写 `observation_plate_boom`），
      入口只 `import` 它 ⇒ 这两个真生产者**0 命中**。故 0 命中**不等于**「无生产者」，
      本函数**不得**用于自动判某张表 FAIL；「名单外的新表」由下面 `sqlite_master`
      的**默认拒绝**兜（那是判据的正面，见 `evaluate` 的 UNCLASSIFIED 段）。
    """
    names = [t for t, _c, _w in NO_PRODUCER] if members is None else list(members)
    return {t: hits for t in names if (hits := find_producers(t, root))}


# ══ 默认拒绝：从 `sqlite_master` 枚举，而不是从我自己的名单枚举 ══════════════
# WHY（2026-09-20，本体缺陷）: 上面几个名单都是**手工维护的白名单**。不在名单上的表
#   **不产生任何输出** ⇒ **沉默与「正常」不可区分**。实测（09-20, 另一队员全库扫描 +
#   本次复核）: 100 张表 / 51 张「有日期列且非空」/ 本哨兵显式点名 13 张
#   ⇒ **38 张零覆盖**（`dragon_tiger_seat` 155 万行、`limitup_pool_mairui`（总账 A14
#   在盯）、zzshare 观察层、`northbound_flow`、`margin_trading`、`etf_premium_daily` …）。
#   ⇒ 只修 `valuation_baostock_daily` 那一行 = 单点修复，**下一张新表照样逃逸**。
#   ⇒ 判据的**形状**必须是「不在分类表里 ⇒ 报出来」，而不是「名单内部自洽」：
#     后者对名单外的新表**永远沉默**，等于把同一个坑重造一遍。
#   ⇒ 所以运行时**枚举数据库**：有日期列 + 非空 + 不在 CADENCE 里 ⇒ `UNCLASSIFIED`。
#
# ⚠ 第三条实测（09-20，我复核过）: `observation_overseas_macro` **整表只有 1 行**
#   （date=2026-09-12, collected_at=2026-09-12T14:51:09）。它有 DAILY 生产者，却
#   **从来没成功产出过第二次** —— 而单看 `lag` 你**分不清**「从没成功」/「刚上线」/
#   「事件驱动」。⇒ **是「枚举」把这类缺陷暴露出来，不是「lag」**：一张没人点名的表，
#   `lag` 再准也永远不会被算出来。这正是默认拒绝的立项理由。
#   ⚠ 但「枚举报出来」不等于「已定性」：38 张是**覆盖缺口**数，**不是**已确认缺陷数，
#     两者不许混（判据层级不同的行不能一起当结论用）。
DATE_COL_CANDIDATES = ("date", "trade_date", "day", "dt", "timestamp", "ts")


def _quote_ident(name: str) -> str:
    """把标识符安全地放进双引号（表名来自 sqlite_master，可能有怪字符）。"""
    return '"' + str(name).replace('"', '""') + '"'


def _table_date_col(conn, table: str) -> str | None:
    """这张表的日期列（按 `DATE_COL_CANDIDATES` 优先级）→ None = 没有日期列。"""
    try:
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({_quote_ident(table)})")]
    except sqlite3.Error:
        return None
    low = {str(c).lower(): c for c in cols}
    for cand in DATE_COL_CANDIDATES:
        if cand in low:
            return low[cand]
    return None


def _has_data(conn, table: str, col: str) -> bool:
    """表里有没有非 NULL 的日期（**读不到也算 True** ⇒ 会被报出来, 不静默丢）。"""
    try:
        return conn.execute(
            f"SELECT 1 FROM {_quote_ident(table)} "
            f"WHERE {_quote_ident(col)} IS NOT NULL LIMIT 1").fetchone() is not None
    except sqlite3.Error:
        return True                     # 读不到 ⇒ 当作「有」, 走 UNCLASSIFIED 被报出来


def dated_tables(conn) -> list[tuple[str, str]]:
    """全库「有日期列」的表（按表名排序）→ [(表名, 日期列)]。**不看分类表**。"""
    try:
        names = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    except sqlite3.Error:
        return []
    out = []
    for n in names:
        c = _table_date_col(conn, n)
        if c:
            out.append((n, c))
    return out


def _latest_backup() -> tuple[str | None, str]:
    """最新备份目录的日期 → (YYYY-MM-DD or None, 备注)。

    ⚠ **只认目录名**（`backup_data.py` 用 `datetime.now()` 命名），**不用 mtime**：
      实测 `20260908_153002` 等目录的 mtime 全是 `09-15 00:54`（被批量动过）
      ⇒ 用 mtime 会得出「所有备份都是 09-15」的错结论。
    """
    try:
        if not BACKUP_DIR.is_dir():
            return None, f"备份目录不存在: {BACKUP_DIR}"
        ds = []
        for e in BACKUP_DIR.iterdir():
            n = e.name
            if e.is_dir() and len(n) >= 15 and n[:8].isdigit() and n[8] == "_":
                try:
                    ds.append(datetime.strptime(n[:15], "%Y%m%d_%H%M%S").date())
                except ValueError:
                    continue
        if not ds:
            return None, "没有任何备份目录（或目录名格式变了）"
        return max(ds).isoformat(), f"最新 {max(ds).strftime('%Y-%m-%d')}"
    except OSError as e:
        return None, f"读备份目录失败: {e}"


def _norm(v) -> str | None:
    """把 `20260915` / `2026-09-15` / `2026-09-15 00:00:00` 统一成 `YYYY-MM-DD`。"""
    if v is None:
        return None
    s = str(v).strip()
    for fmt in ("%Y-%m-%d", "%Y%m%d", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d"):
        try:
            return datetime.strptime(s[:len(fmt) + 2].strip(), fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _max_date(conn, table: str, col: str) -> tuple[str | None, str]:
    """→ (最大日期 or None, 备注)。**读不到就返回 None**, 绝不静默当「正常」。"""
    try:
        row = conn.execute(f"SELECT MAX({col}) FROM {table}").fetchone()
    except sqlite3.Error as e:
        return None, f"读取失败: {e}"
    d = _norm(row[0] if row else None)
    return d, ("" if d else "表为空或无有效日期")


def _calendar(conn) -> list[str]:
    """已采集的交易日序列（降序）。取自 stock_daily —— 它就是我们掌握的交易日历。"""
    try:
        return [_norm(r[0]) for r in conn.execute(
            f"SELECT DISTINCT {CLOCK_COL} FROM {CLOCK_TABLE} ORDER BY {CLOCK_COL} DESC LIMIT 400")
            if _norm(r[0])]
    except sqlite3.Error:
        return []


def lag_td(cal: list[str], d: str | None) -> int | None:
    """d 落后时钟（cal[0]）几个**交易日**。d 不在序列里 ⇒ 数「比 d 晚的交易日个数」。"""
    if d is None or not cal:
        return None
    return sum(1 for x in cal if x > d)


def lag_cal(d: str | None, clock: str | None) -> int | None:
    if d is None or clock is None:
        return None
    return (date.fromisoformat(clock) - date.fromisoformat(d)).days


# ══ 完整性（**同日行数比**）闸 —— ⚠ 本哨兵原先【只比日期】，看不见「静默缺行」══════
# ⭐ 出处（账本 `W29`，逐字）：「`stock_daily_qfq` **正在静默缺行**，连续 3 个交易日、
#   缺口 ~4,840 只/日（≈68% 宇宙），而**新鲜度哨兵报 `lag=0`**」＋
#   「⭐ **哨兵为何看不见**：它只比**日期**（`lag=0`），**不比行数**」＋
#   「⚠ 本条**不闭**…**下一次同样中断还会再缺一次**」。
# ⭐ **2026-09-28 实测复发**（我量的，逐日对账）：`09-15~09-18` 比值 **99.8%**（正常）·
#   `09-21~09-24` **97.2~97.4%** · ⭐ **`09-28 = 2238/7090 = 31.6%`** —— 缺 4,852 只，
#   前缀 `300`×936 · `600`×747 · `688`×617 · `603`×616 …（**全排在 `159xxx` 之后**），
#   而 `ORDER BY code` 下**第 2238 个 = `159845`** ⇒ ⭐ 与 `W29` 记的中止点**同一签名**。
# ⚠ 早先我还比过**同日的父表**（`stock_daily_qfq` vs `stock_daily`）—— ⛔ **那个比法已废弃**：
#   它**不排 `16%`** ⇒ 常态比值 0.973 全靠阈值侥幸不响；权威用的是**排除 `16` 后的同日 JOIN**。
# ⚠ 适用边界（照抄先例 `src/analysis/short_term_sentiment.py:266` 的自我限定）：
#   只对**宇宙型**表成立（行数天然稳定）；对 `limitup_pool_ths` 那种
#   「家数本身日间从 20 波动到 780」的**不适用** ✓
# ⚠⚠ 2026-09-29 **去重说明（⛔ 这里曾经有一份【自造】的判据，已移除）**
#   ⭐ 我 09-28 夜里在这儿加过一个 `COMPLETENESS` 常量 + `completeness_ratio()`：
#     阈值 **0.95**、**不排除 `16%`** 前缀 ⇒ ⭐ **与仓库里已有的权威判据冲突且未校准**：
#   · 权威 = `scripts/_check_qfq_completeness.py`（阈值 **0.995**，实测标定；排 `16`；
#     自带 `_selftest()` 三格喂靶；逐字记着「**0.95 会把 2.7% 的【常态】当正常**」）
#   ⇒ ⭐ **故移除本处自造版，改为在 `evaluate()` 里【调用权威的 `check()`】** ✓
#   ⚠ 教训（已进记忆）：**加判据前先 `ls`+grep 该域有没有现成的**（[[work-style-list-domain-files-before-grep]]）
#     ＋ **阈值必须有标定**（[[work-style-instrument-calibration-first]]）✓


# ══ 源侧结构性滞后（**期望值**，⛔ 不是容差）════════════════════════════════════
# ⭐ 2026-10-17（用户授权 · 处方 ⑤ 的第二支）。为什么**不**把 `RULES` 里的容差从 0 改成 1：
#   · 容差（`tol`）回答的是「**允许迟几天**」——一个**我方可接受度**的参数；
#   · 本表回答的是「**源侧契约规定它应当在哪一天**」——一个**外部事实**。
#   ⇒ 二者数值上今天等价（都是「落后 ≤1 个交易日算正常」），但**语义不同**：写进 `tol`
#     会把「源的契约」伪装成「我的容忍」，下一个读代码的人无从判断该不该动它。
#   ⚠ 判据：读这一行的人应当能回答「**谁规定它该是 T-1**」——答案必须是**源侧**，不是我。
# ⭐ `etf_premium_nav_daily` 的四个独立观测（`docs/goal1-negverdict-audit-20261016.md §4.9`）：
#   ① 10-16 18:30 那次运行：落 1,593 行、**无一行 10-16**（1,552×10-15 + 41×10-14）；
#   ② 10-08 18:52 那次把 **09-30** 写进库（节后首个交易日 18:52，源最新 `asof` 仍是 09-30）；
#   ③ `audit-20261009/slice5-recon-20261009.md:25` 10-09 02:24 **实时取源** `asof=2026-10-08`；
#   ④ 10-17 实测 `MAX(date)=10-15` 而 `stock_daily MAX=10-16`。
#   ⇒ 且 `collect_etf_premium_nav.py:87-93` 写的是 `date = asof` ⇒ 「表尾 = 源侧 asof」。
# ⚠ 仍然是**双向**的：这张表只**减**期望滞后，⛔ 不放行任何「比期望更旧」的情形 ——
#   真停更（落后 ≥2 个交易日）**照样 FAIL**（实测见 `tests/test_freshness_sentinel.py` 的
#   `test_source_t1_expected_lag_*` 两格：T-1 ⇒ OK · 停更 3 天 ⇒ FAIL）。
SOURCE_EXPECT_LAG_TD = {
    "etf_premium_nav_daily": 1,   # 源侧契约：18:30 采集时点只发布到**上一交易日**
}


def evaluate(conn, clock_override: str | None = None) -> dict:
    cal = _calendar(conn)
    clock = clock_override or (cal[0] if cal else None)
    rows, fails = [], []

    def _add(name, col, got, lag, tol, sev, note, producer="", unit="td", cadence=""):
        rows.append({"table": name, "col": col, "max": got, "lag": lag,
                     "tol": tol, "severity": sev, "note": note, "producer": producer,
                     "unit": unit, "cadence": cadence})
        if sev == "FAIL":
            fails.append(name)

    for name, col, tol, why in RULES:
        # ⭐⭐ 2026-09-29：**让「后写者胜」真的生效** ——
        #   `CADENCE` 在模块加载时按 RULES → … → EVENT_GATED / UNVERIFIED 的顺序 update（后写者胜），
        #   ⚠ **而本循环原先【不读那个字典】** ⇒ 一张表若同时出现在 RULES 与某个后段档里，
        #   **会被处理【两次】**：本段判 FAIL、后段报 INFO ⇒ ⛔ `fails` 里照样有它、且输出里**两行** ✓
        #   ⇒ 故此处显式跳过「档位已被后段覆盖」的表 ✓（⚠ 今天实测爆炸半径 = **0 张**，是**防御性**的）
        if CADENCE.get(name, CADENCE_DAILY) != CADENCE_DAILY:
            continue
        got, err = _max_date(conn, name, col)
        # 滞后**按交易日数**（`cal` 里比 got 晚的交易日有几个）——
        # 不用日历日, 否则每个周一都会把「周一 vs 周五」报成滞后 3 天。
        lag = lag_td(cal, got)
        # ⭐ 2026-10-17：判决用的是「**相对源侧期望值**的落后量」（`lag - expect`），
        #   ⛔ 而 `lag` 字段仍报**原始交易日滞后**（那是事实，不因期望值而变）。
        #   无契约的表 `expect=0` ⇒ 与原行为**逐位相同**。
        expect = SOURCE_EXPECT_LAG_TD.get(name, 0)
        lag_eff = lag - expect if lag is not None else None
        if got is None:
            _add(name, col, None, None, tol, "NODATA", err or "无数据", why,
                 cadence=CADENCE_DAILY)
        elif lag is None:
            _add(name, col, got, None, tol, "NODATA", "无法计算滞后（交易日序列为空）", why,
                 cadence=CADENCE_DAILY)
        else:
            _note = "" if lag_eff <= tol else (
                f"落后 {lag} 个交易日 (容差 {tol})"
                + (f" —— 其中 {expect} 个是**源侧契约**期望的 T-{expect}"
                   f"（`SOURCE_EXPECT_LAG_TD`），相对期望仍落后 {lag_eff}" if expect else ""))
            _add(name, col, got, lag, tol, "OK" if lag_eff <= tol else "FAIL",
                 _note, why, cadence=CADENCE_DAILY)

    for name, col, why in NO_PRODUCER:
        got, err = _max_date(conn, name, col)
        lag = lag_td(cal, got)
        _add(name, col, got, lag, None, "NODATA" if got is None else "INFO",
             err or why, "(无每日生产者 · 设计如此)", "td", CADENCE_DORMANT)

    for name, col, tol, why in CALENDAR_RULES:
        got, err = _max_date(conn, name, col)
        lag = lag_cal(got, clock)
        # ⚠⚠ 2026-09-23 加：**源已到期 ⇒ 停更符合预期，不是 FAIL。**
        #   背景：`itick_daily` 的源 2026-09-19 到期（用户告知 + token 实测 401），
        #   而本规则对它的期望是「每日更新」⇒ **它会永久 FAIL** ⇒
        #   **一个永远为红的哨兵会把整份体检的可信度一起拉低**（假阳性比没有检查更坏）。
        #   ✅ **不删规则、也不静默转绿** —— 改发 `INFO` 并写明到期日与用户裁决；
        #      `_add` 只把 `FAIL` 收进 `fails` ⇒ 不入失败表，但**仍逐行可见**。
        _exp = _expired_source_note(name, got)
        if _exp:
            _add(name, col, got, lag, tol, "INFO", _exp, why,
                 unit="cal", cadence=CADENCE_CAL_DAILY)
        elif got is None:
            _add(name, col, None, None, tol, "NODATA", err or "无数据", why,
                 unit="cal", cadence=CADENCE_CAL_DAILY)
        else:
            _add(name, col, got, lag, tol, "OK" if lag <= tol else "FAIL",
                 "" if lag <= tol else f"落后 {lag} 日历日 (容差 {tol})", why,
                 unit="cal", cadence=CADENCE_CAL_DAILY)

    # ── 事件驱动（天然稀疏）: **只报事实, 永不 FAIL**（理由见 CADENCE 的 WHY）──
    for name, col, why in EVENT_GATED:
        got, err = _max_date(conn, name, col)
        lag = lag_td(cal, got)
        _add(name, col, got, lag, None, "NODATA" if got is None else "INFO",
             err or why, "(事件驱动 · 天然稀疏, lag 无判据意义)", "td", CADENCE_EVENT_GATED)

    for name, col, tol, why in PERIODIC:
        got, err = _max_date(conn, name, col)
        _add(name, col, got, lag_cal(got, clock), tol, "NODATA" if got is None else "INFO",
             err or why, "(周期表 · 只报事实)", "cal", CADENCE_PERIODIC)

    for name, col, why in NON_SENSOR:
        # ⚠ 2026-09-21：**本组不再跑 `_max_date`**（原来每张表做一次全表扫）。
        #   实测（2026-09-21 基线）：本组 6 张表占整个 `evaluate` 的
        #   **4201ms / 5019ms = 84%**，其中 stock_daily_qfq_2018_adj=1220ms、
        #   _tmp=1016ms、_adj=1038ms、_new=927ms（全是千万行的无索引表）。
        #   而本组 `tol=None`、severity 恒 INFO ⇒ **那个日期不参与任何判决**，只被打印。
        #   ⇒ 花 4.2 秒只为在输出里印一个**没有判据意义**的日期。
        #
        #   ⚠ **行不能删** —— 「这张表被显式排除」这件事本身必须可见，
        #     否则它就成了新的沉默洞（见本文件 docstring ② 的立场）。
        #     **删的是扫描，不是那一行。**
        #   ⚠ `max=None` 与「表为空」在字面上相同 ⇒ **note 必须写明「未扫描」**，
        #     否则读的人分不清「我没扫」和「扫了但没数据」。
        #   ⚠ `max=None` 与「表为空」在字面上相同 ⇒ **说明必须落在消费者能看见的字段上**。
        #     实测踩坑：第一版把「未扫描」只写进 `note`，而 `check_pending.py:168`
        #     打印的是 `producer`、**不打印 note** ⇒ 输出成了裸的 `max=None`，
        #     **正是我要避免的那种分不清**。⇒ 两个字段都写（note 给其它消费者，producer 给这张表）。
        _add(name, col, None, None, None, "INFO",
             f"（非传感器 · 显式排除 · **未扫描**）{why}",
             "(非传感器 · 显式排除 · 未扫描)", "td", CADENCE_NON_SENSOR)

    # `UNVERIFIED`: 只报事实（不判 FAIL），但**必须逐张列出**（不许变成新的沉默洞）
    unverified = []
    for name, col, why in UNVERIFIED:
        got, err = _max_date(conn, name, col)
        _add(name, col, got, lag_td(cal, got), None, "NODATA" if got is None else "INFO",
             err or why, "(未验 · 写者未查)", "td", CADENCE_UNVERIFIED)
        unverified.append(name)

    # ── ★ 默认拒绝：不在分类表里的「有日期列且非空」表 ⇒ UNCLASSIFIED ─────────
    # 这是本哨兵**判据的正面**（WHY 见 dated_tables 上方）：沉默必须是不可能的。
    unclassified, empty_dated = [], []
    for tname, tcol in dated_tables(conn):
        if tname in CADENCE:
            continue
        if not _has_data(conn, tname, tcol):
            empty_dated.append(f"{tname}({tcol})")
            continue
        got, err = _max_date(conn, tname, tcol)
        lag = lag_td(cal, got)
        _add(tname, tcol, got, lag, None, "UNCLASSIFIED",
             err or "不在分类表里 ⇒ 默认拒绝（cadence 与生产者**未判定**）",
             "**未分类** — 需判定 cadence + 生产者", "td", "")
        unclassified.append(tname)

    # ── ⭐① 完整性（同日行数比）闸：挡「日期对、行数缺」（W29）──────────────────
    # ⚠ 必要性：上面的 RULES 只比 `MAX(date)` ⇒ 「只写了 1/3 宇宙」时 `lag=0` 一切正常
    #   ⇒ ⭐ 静默缺行**在日期判据下不可见**（W29 逐字记过）。
    # ⭐⭐ 2026-09-29 **去重**：本块原先**自造**判据（阈值 0.95、不排 `16%`）——
    #   ⚠ 事后发现**仓库里早有一道权威判据** `scripts/_check_qfq_completeness.py`，它
    #     **把阈值标定到 0.995**（实测常态 0.9978~0.9983）并逐字记着
    #     「**0.95 会把 2.7% 的【常态】当正常，而它恰恰是本条要抓的那种缺口**」，
    #     且**自带三格喂靶的 `_selftest()`**（含「口径被破坏 ⇒ 0.973 ⇒ 必须红」那一格）。
    #   ⇒ ⭐ 我那道是**第 3 处同类判据 + 阈值未校准 + 连喂靶样本都选错**（用 0.99 当"好样本"）。
    #   ⭐ 修法（外部顾问的 `authority=1` 思想）：**本哨兵不再自造判据，改为【调用权威的 `check()`】** ——
    #     一处权威、一处消费 ⇒ ⛔ 不会出现「两个阈值各自漂移」✓
    #   ⚠ 方向说明：权威 = `_check_qfq_completeness.py`（有标定 + 有自证）；
    #     ⛔ 不要反过来把权威的常量抄一份进来 —— 那又是两处。
    try:
        import importlib.util as _ilu
        _p = Path(__file__).resolve().parent / "_check_qfq_completeness.py"
        _spec = _ilu.spec_from_file_location("_qfq_completeness_authority", _p)
        _mod = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_mod)
        # ⭐⭐ 2026-10-01：**把「调用者正在用的那个库」传下去** —— 权威默认会用【生产库】，
        #   而本哨兵是被传进一个 `conn` 的（测试传的是临时库）⇒ 不传就是**绕过它去读生产**。
        #   ⚠ 实测后果：`tests/test_freshness_sentinel.py::test_good_sample_is_silent`
        #     给它临时库、它却读生产 ⇒ 那条「好样本必须静默」的断言**随生产覆盖率红绿**，
        #     ⛔ 抓不到本分支的代码回归（且它会训出「这条红是正常的」这种读法）。
        try:
            _dl = conn.execute("PRAGMA database_list").fetchone()
            _db_path = _dl[2] if _dl else None
        except Exception:                              # noqa: BLE001
            _db_path = None
        _rows = _mod.check(days=1, db=_db_path)        # ⭐ 只用最近 1 个交易日（哨兵要的是「今天」）
        if not _rows:
            _add("stock_daily_qfq", "date", None, None, None, "NODATA",
                 "权威判据没返回行 ⇒ 判不了完整性", "authority: _check_qfq_completeness.py")
        else:
            _d, _hit, _tot, _ratio, _ok = _rows[0]
            if not _tot:
                # ⚠ ⛔ 下界：分母为 0 ⇒ **判不了**，⛔ 不许算通过（否则闸塌到 0 也全绿）
                _add("stock_daily_qfq", "date", _d, 0, None, "UNCLASSIFIED",
                     "权威判据分母为 0 ⇒ 比值无法判定（⛔ 不是通过）",
                     "authority: _check_qfq_completeness.py")
            else:
                _add("stock_daily_qfq", "date", _d, 0, None, "OK" if _ok else "FAIL",
                     "" if _ok else ("⭐ **同日只覆盖 %.2f%%**（%d/%d，缺 %d）⇒ 静默缺行"
                                     "（阈值 %.3f，⚠ 口径已排除 %s 前缀）"
                                     % (100 * _ratio, _hit, _tot, _tot - _hit,
                                        _mod.THRESHOLD, "/".join(_mod.EXCLUDE_PREFIXES))),
                     "authority: _check_qfq_completeness.py（含 _selftest 三格喂靶）")
    except Exception as _e:                       # noqa: BLE001
        # ⚠ 权威调不到 ⇒ **判不了**（⛔ 不许静默放过；也不许回退到我自己那个未校准的阈值）
        _add("stock_daily_qfq", "date", None, None, None, "UNCLASSIFIED",
             "权威判据调用失败（%s: %s）⇒ **判不了**（⛔ 不是通过）"
             % (type(_e).__name__, str(_e)[:60]),
             "authority: _check_qfq_completeness.py")

    # ── 非表检查：备份目录（见 BACKUP_TOL 上方的 WHY）─────────────────────
    # `clock_override` 存在时用它（供测试/回放），否则用**真实今天** ——
    # 备份是**日历日**产物（含周末照跑），不能拿「市场时钟」去量它。
    bo, bnote = _latest_backup()
    bclock = clock_override or date.today().isoformat()
    blag = lag_cal(bo, bclock)
    if bo is None:
        _add("backups/", "-", None, None, BACKUP_TOL, "NODATA", bnote,
             "backup_task.bat 15:30 每日", "cal")
    else:
        _add("backups/", "-", bo, blag, BACKUP_TOL,
             "OK" if (blag is not None and blag <= BACKUP_TOL) else "FAIL",
             "" if (blag is not None and blag <= BACKUP_TOL)
             else f"落后 {blag} 日历日 (容差 {BACKUP_TOL}) ⇒ **备份没在跑**"
                  f"（2026-09-19 实测曾静默漏掉 3 个交易日）",
             "backup_task.bat 15:30 每日", "cal")

    return {"clock": clock, "clock_source": CLOCK_TABLE if cal else "MISSING",
            "trading_days": len(cal), "rows": rows, "fails": fails,
            "nodata": [r["table"] for r in rows if r["severity"] == "NODATA"],
            "unclassified": unclassified, "empty_dated": empty_dated,
            "unverified": unverified,
            "dated_tables": len(dated_tables(conn)),
            "classified": len(CADENCE)}


def render(res: dict) -> str:
    L = ["=" * 78,
         f"🩺 数据新鲜度哨兵（只读）—— 市场时钟 = {res['clock']}"
         f"（取自 {res['clock_source']}；已采集 {res['trading_days']} 个交易日）",
         "=" * 78]
    n_un = len(res.get("unclassified") or [])
    unver = res.get("unverified") or []
    for r in res["rows"]:
        if r["severity"] == "UNCLASSIFIED" or r["cadence"] == CADENCE_UNVERIFIED:
            continue                     # 各自单独成节（否则几十行淹没主表）
        mark = {"OK": "✅", "FAIL": "❌", "INFO": "ℹ️ ", "NODATA": "⚠️ "}[r["severity"]]
        lag = "—" if r["lag"] is None else f"{r['lag']}{'日' if r['unit'] == 'cal' else 'td'}"
        cad = f" [{r['cadence']}]" if r.get("cadence") else ""
        L.append(f"  {mark} {r['table']:<26} max={str(r['max']):<12} lag={lag:<6} "
                 f"{r['producer']}{cad}")
        if r["note"]:
            L.append(f"       ↳ {r['note']}")
    # ── ★ 默认拒绝节：不在分类表里的表**必须**在这里露脸（沉默=缺陷本体）──
    if n_un:
        L.append("")
        L.append(f"❓ {n_un} 张「**有日期列且非空**」的表**不在分类表里** ⇒ 默认拒绝"
                 f"（不判 OK 也不判 FAIL，但**必须报出来**）：")
        for r in res["rows"]:
            if r["severity"] != "UNCLASSIFIED":
                continue
            L.append(f"     · {r['table']:<30} {r['col']:<11} max={str(r['max']):<12} "
                     f"lag={r['lag']}td")
        L.append(f"   ⇒ 这 {n_un} 张`cadence + 生产者`**未判定**；判完请登记进 "
                 f"RULES/EVENT_GATED/PERIODIC/NO_PRODUCER/NON_SENSOR/UNVERIFIED。"
                 f"（默认拒绝的 WHY 见 `dated_tables` 上方）")
    # ── `UNVERIFIED` 节：必须**显式计数 + 逐张列出**（否则它自己就是新的沉默洞）──
    if unver:
        L.append("")
        L.append(f"❔ {len(unver)} 张表**只知「哨兵此前没点名」、写者未查** ⇒ "
                 f"`UNVERIFIED`（不判 FAIL，但**逐张列出**，等验写者）：")
        for r in res["rows"]:
            if r["cadence"] != CADENCE_UNVERIFIED:
                continue
            L.append(f"     · {r['table']:<30} {r['col']:<11} max={str(r['max']):<12} "
                     f"lag={r['lag']}td  ← {r['note']}")
        L.append("   ⇒ 这批是「验证债」：**验过写者后**再决定进 DAILY / EVENT_GATED / DORMANT。")
    L.append("")
    if res["fails"]:
        L.append(f"❌ {len(res['fails'])} 张**有生产者**的表落后超容差: {', '.join(res['fails'])}")
    else:
        L.append("✅ 全部**有生产者**的表都在容差内")
    if res["nodata"]:
        L.append(f"⚠️ {len(res['nodata'])} 张表**读不到/无数据**（不报「正常」）: {', '.join(res['nodata'])}")
    if res.get("empty_dated"):
        L.append(f"ℹ️  另有 {len(res['empty_dated'])} 张**有日期列但整列为空**的表（不判）: "
                 f"{', '.join(res['empty_dated'])}")
    L.append(f"ℹ️  覆盖: 全库有日期列 {res.get('dated_tables')} 张 / 已分类 {res.get('classified')} 张"
             f" / 待判定 {n_un} 张。")
    L.append("ℹ️  `无每日生产者`/`事件驱动`/`非传感器` 的表停更是**设计如此**（见脚本 docstring ② 与 CADENCE）"
             "—— 停更不是缺陷，缺的是传感器。")
    return "\n".join(L)


def _push_fails(fails, notifier=None) -> bool:
    """⭐ 账本 `A130`：**只推 `fails`**（= 有生产者却落后超容差）。返回「推了没有」。

    ⭐ 抽成**纯函数**（不碰 DB、⛔ 不读库）—— ⚠ 为了能被**已知坏样本喂靶**（本仓规矩）✓

    ## ⛔ 三条硬边界（⚠ 都是本仓【已裁】或已记录的东西）

    1. ⛔ **不推空集** ⇒ ⭐ 「全部 OK 时【必须不推】」—— ⚠ 否则它就是新的**噪音源**
       （本仓实伤：假阳性会把告警训成噪音）✓
    2. ⛔ **只推 `fails`**，**不推**「无每日生产者 · 设计如此」那一类 —— ⚠ 本仓已裁：
       「把它做成阻断闸 = **把设计当缺陷**」（见 `check_pending.py` 那段）✓
    3. ⛔ **不改退出码、⛔ 不阻断**（同那条已裁的口径：要不要升级成阻断闸**归用户裁**）✓
    """
    fails = [f for f in (fails or []) if f]
    if not fails:
        return False
    try:
        if notifier is None:
            import os as _os
            import sys as _sys
            _root = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
            if _root not in _sys.path:      # ⚠ 本脚本自己【没有】把仓根放进 sys.path
                _sys.path.insert(0, _root)
            from src.utils.notify import get_notifier
            notifier = get_notifier()
        notifier.send("⚠ 数据新鲜度哨兵：有表落后超容差",
                      "**FAIL**（有生产者却落后）: %s\n⚠ 本推送只覆盖「有生产者」那一类；"
                      "「无每日生产者 · 设计如此」不在其中（账本 `A130`）✓" % " · ".join(fails))
        return True
    except Exception as _e:                 # ⚠ 不静默，⛔ 但绝不阻断（一个告警不该把被监控的弄挂）
        print(f"⚠ 哨兵告警推送失败（不影响本次判定）：{type(_e).__name__}: {_e}", file=sys.stderr)
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--clock", default="", help="覆盖市场时钟（YYYY-MM-DD），供测试/回放")
    ap.add_argument("--strict", action="store_true",
                    help="有 FAIL **或 UNCLASSIFIED** 则退出码 1（默认拒绝：未判定 ≠ 通过）")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--record-state", action="store_true",
                    help="把本次 FAIL 集写成下次的基准（⚠ 唯一会【落盘】的开关 —— "
                         "默认⛔不写，以守住本脚本 docstring 声明的「只读」）")
    # ⭐ 2026-10-01（账本 `A130`）：给「覆盖塌陷」一个**出口**。
    #   ⚠ 默认⛔**不推** —— 本脚本的契约是「**只读**」，多一个副作用就必须多一个开关 ✓
    #   ⭐ 只有【每天一次】的调用方（`restart_and_verify.py`）该传它：
    #     ⚠ `check_pending.py` 以 `exec_module` 导入本模块（SessionStart 通路）⇒
    #       若无条件推，**每次开会话都会推一遍** ✓
    ap.add_argument("--notify", action="store_true",
                    help="有 FAIL 时推一次飞书（⚠ 默认⛔不推；⭐ 只推 fails，⛔ 不推「设计如此」的停更）")
    a = ap.parse_args()

    if not Path(a.db).exists():
        # fail-loud（同 check_pending 铁律）: 读不到就报「无数据」, 不报「正常」
        print(f"[FAIL-LOUD] 数据库不存在: {a.db}", file=sys.stderr)
        return 2
    try:
        # timeout=30: 生产库有**长跑抢拉进程在写**（tqsdk 30h）, 没有 timeout 会
        # 在写锁上直接抛 "database is locked"（只读也会）。
        conn = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True, timeout=30)
    except sqlite3.Error as e:
        print(f"[FAIL-LOUD] 只读打开失败: {e}", file=sys.stderr)
        return 2

    res = evaluate(conn, a.clock or None)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(render(res))
    # ⭐⭐ 账本 `A130`（2026-10-01）：给「覆盖塌陷」一个**【出口】** ——
    #   ⚠ 本条的缺陷不是「测不出」（`fails` 一直测得准），⭐ 而是**那条信息最远只走到一个 `log` 文件** ✓
    #   ⭐ **只推 `fails`**（= **有生产者却落后超容差**）；⛔ **绝不推**「无每日生产者 · 设计如此」
    #     —— ⚠ 本仓**已裁**过这一条（`check_pending` 逐字：「把它做成阻断闸 = **把设计当缺陷**」）✓
    #   ⛔ **不改退出码、⛔ 不阻断**（同那条已裁的口径：要不要升级成阻断闸**归用户裁**）✓
    if a.notify:
        _push_fails(res.get("fails") or [])
    if res["nodata"]:
        return 2                       # 读不到 ⇒ fail-loud, 不当「正常」
    # --strict = 「**全库每一张有日期列的非空表都已被判定**」。UNCLASSIFIED 也让它红：
    #   「判不了」从来不是「通过」（同 .githooks/pre-commit 的决策表）。⚠ 代价：分类表
    #   补全之前 --strict 会一直是红的 —— 那是**待办清单**，不是判决；报告模式仍只报不判。
    if a.strict and (res["fails"] or res["unclassified"]):
        # ★ N8（2026-09-26）：**让退出码表达【变化量】，而不是【存在量】。**
        #   ⚠ 原行为：只要有任何 FAIL ⇒ **恒返回 1** ⇒ ⭐ 一旦某个 job 长期停摆，
        #     RC 就**永久卡在 1** ⇒ **新增的停摆不再产生任何机器信号**
        #     （「RC 从 1 变 1」）。
        #   ⇒ 分三档（⚠ `2` 已被「fail-loud」占用 ⇒ 新增档用 **3**）：
        #       0 = 无 FAIL · 1 = FAIL 集**与上次相同**（已知旧债）· 3 = FAIL 集**出现新增成员**
        #   ⭐ 这样「新增停摆」变成「RC 从 1 变 3」⇒ 调度器看得见。
        #   ⚠ 只在 `--strict` 下生效 —— 保持非 strict 的契约不变（那档一直是 0）。
        try:
            _prev = json.loads(Path(FAILSET_STATE).read_text(encoding="utf-8")) \
                if Path(FAILSET_STATE).exists() else None
        except Exception:
            _prev = None            # ⚠ 读不到 ⇒ 当作「无基准」（见下）
        _cur = sorted(set(res["fails"] or []) | set(res["unclassified"] or []))
        # ⚠ 无基准 ⇒ 本次的 FAIL **全部**算「新增」⇒ RC 3。
        #   ⭐ 这是 fail-loud 方向：⛔ 宁可第一次吵，也别把一次真停摆吞掉
        #     （同本文件 ③「读不到就报『无数据』，绝不报『正常』」）。
        # ⚠⚠ 2026-09-26 我自己的 bug（被回归锁当场抓住）：原先写的是 `set(_prev)`，
        #   而 `_prev` 是**整个 dict** ⇒ ⭐ 取到的是它的**键**（`{"fails"}`），
        #   于是差集**恒为全集** ⇒ 「新增」每次都报 ⇒ ⛔ **RC 恒 3，等于没修**。
        #   ⇒ 必须取 `_prev.get("fails", [])`。
        _prev_set = set(_prev.get("fails", [])) if isinstance(_prev, dict) else None
        _new = _cur if _prev_set is None else sorted(set(_cur) - _prev_set)
        # ⚠⚠ **2026-09-26 修正（我第一版违反了本文件自己的规矩）**：
        #   本脚本 docstring 首段逐字「⚠ 本脚本**只读**（`mode=ro`）—— **不做**写库接线」
        #   ⇒ ⭐ 我原先**无条件落盘**状态文件 = **违约**。
        #   ⚠ 后果不是抽象的：测试一跑就往真 `logs/` 写了文件（我实测到了）。
        #   ⇒ 改成**只在显式 `--record-state` 时写** —— ⭐ 默认仍是只读。
        #   ⭐ 「新增」的判定**只读**基准文件（读不违反只读）；**推进基准**是调用方的事。
        if a.record_state:
            try:
                Path(FAILSET_STATE).parent.mkdir(parents=True, exist_ok=True)
                Path(FAILSET_STATE).write_text(
                    json.dumps({"fails": _cur}, ensure_ascii=False), encoding="utf-8")
            except Exception as e:
                print(f"⚠ 哨兵状态写入失败（不影响本次判定）：{e}", file=sys.stderr)
        if _new:
            print(f"🔴 新增停摆 {len(_new)} 项（不在上次基准里）：{_new[:6]}",
                  file=sys.stderr)
            return 3
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
