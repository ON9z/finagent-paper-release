# -*- coding: utf-8 -*-
"""长跑抢拉/回补 存活哨兵（只读）—— 「进程死在半路、没人知道」必须由脚本说出来。

存在理由（2026-09-19，今天三次实测「死了/空转无人知」）:
  ① itick 抢拉: token 401 之后**空转** —— 日志在刷 `0 根`, DB 58.6 分钟没写一条。靠人工比对才发现。
  ② tqsdk 分钟线抢拉: 死在 `[6/79]`, 日志 mtime 冻结 **45.4h**, 无 traceback、无收尾行。
     实证: `scripts/_min_run2.out.log` 末行 `[6/79] sc ... (已耗时 29.5min)`,
     mtime 2026-09-17 15:28:15（查证时刻 2026-09-19 13:04, 冻结 45.6h）。
  ③ `scripts/_*.log` 等其它长跑日志 —— 见下面 JOBS 表逐条列出。

⚠ 本脚本**只读**（两个库都 `mode=ro`）。**不做**任何重启/写库动作:
  「进程死了」不等于「应该自动拉起」—— 自动重启是**行为变更**, 归用户裁。这里只报告。

════════════════════ 判活口径（这决定了它是传感器还是噪声源）════════════════════
**主信号 = 产物是否推进（DB 的 MAX(marker)），不是日志 mtime。** 三条依据:

  a) 记忆 `env-tasklist-unreliable` 09-19 实测: itick 抢拉 PID 12768 命令行**没有 `-u`**,
     其日志 mtime 停滞 49 分钟（会被误判「卡住」），而库实测 `itick_daily.MAX(collected_at)`
     = 00:51:52（**2 秒前刚写完**）⇒ stdout 重定向到文件时**块缓冲**, 日志可落后现实数十分钟。
  b) `scripts/_pull_all_futures_minute.log` 是**多轮 append** 的: 同一文件里既有 09-17
     死在 6/79 的那轮, 也有 09-19 正在跑的那轮 ⇒ 只看 mtime 会得出完全错误的结论。
  c) 记忆同条铁律: 「想判活, 最可靠的是查该任务的**落盘产物** —— 产物在动 = 活着」。

**日志用于两件事, 都不是判活**: ① 提供**完成证据**（`完成:` 收尾行）; ② 报告里给人看的旁证。

三种 kind（**分类依据是「这个 job 本来该不该继续动」, 不是「它现在动没动」**）:
  · `td`      有每日生产者, 按**交易日**判滞后（容差 tol 个交易日）。
              ⚠ 日历日口径会让每个周一误报「滞后 3 天」（同 `freshness_sentinel` 的教训）。
  · `cal`     可续跑的重活, 按**小时**判停更（容差 tol 小时）。job 收尾会打 `完成:` 行。
  · `dormant` **一次性**批量回补, 无持续生产者（**设计如此**）—— 只报事实, **绝不判 FAIL**。
              实证: `_backfill_progress` 7184 行里 6858 行 `last_date=2026-09-07`,
              `updated_at` 全落在 2026-09-07 21:09 → 09-08 03:18 ⇒ 是**跑完的一次性批量**,
              不是「死了的抢拉」。判它 FAIL 就是 `freshness_sentinel` docstring ② 警告的
              「把设计当缺陷」, 哨兵第一天就变噪声源。

**四档严重度**:
  · `DONE`      日志尾部命中完成标记 ⇒ 收尾了, 停更是**终态**, 永远不 FAIL。
  · `OK`        marker 在容差内。
  · `STALLED`   marker 超容差 **且该 job 声明了完成标记**（脚本自己会打 `完成:`）却没打出来
                ⇒ 「这一轮没跑完」= **确定的缺陷**（② 的 6/79 就是这一档）。
  · `STALE?`    marker 超容差 **且未声明完成标记** ⇒ 只报事实, 不判缺陷（宁可漏报不误报）。
  · `NODATA`    库/表/列读不到 ⇒ **fail-loud**: 退出码 2, 绝不报「正常」。

完成标记只在**日志最后 DONE_TAIL 条非空行**里找 —— 因为日志跨轮 append,
翻遍全文会把上一轮的 `完成:` 当成这一轮的（正是 (b) 那个坑）。

用法:
    python scripts/longrun_sentinel.py                  # 报告（人读）
    python scripts/longrun_sentinel.py --strict         # 有 STALLED 则退出码 1
    python scripts/longrun_sentinel.py --json
    python scripts/longrun_sentinel.py --now 2026-09-19T13:00:00 --root <tmp>   # 供测试/回放
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MARKET_DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
MINUTE_DB = "<EXCLUDED_DATA_ROOT>/minute_bars.db"

# 交易日序列的来源（同 freshness_sentinel：它就是我们已采集到的交易日历）
CLOCK_TABLE, CLOCK_COL = "stock_daily", "date"

# 只在最后 N 条**非空**行里找完成标记（跨轮 append 的坑，见 docstring）
DONE_TAIL = 3

# ── job 表 ────────────────────────────────────────────────────────────────────
# 每条: name / kind / db / table / col / tol / script / logs / done / intent
#   kind='td'       tol = 容许落后的**交易日**数
#   kind='cal'      tol = 容许停更的**小时**数
#   kind='dormant'  tol 忽略; 只报事实, 永不 FAIL
#   done            [(相对路径, 正则)] —— 任一命中 ⇒ DONE（路径相对 --root）
JOBS = [
    # ── td: 有每日生产者, 按交易日判 ─────────────────────────────────────────
    # ⚠ 2026-10-16 删: td 一律不带 `done=`。`done` 的两个消费者都在 `cal` 分支内
    #   (DONE 短路 `elif done and j["kind"] == "cal"` · `definite = bool(j.get("done"))`),
    #   ⇒ 对 td 是**死配置**: 一个 td job 永远拿不到 severity=DONE。
    #   ⚠ 它唯一的活效果是报告行 `↳ 完成标记命中` —— 那行**不代表收尾**
    #   (曾是假警报来源: docs/AUTONOMOUS-BRIEF-20260926.md:2497 引它当证据),
    #   删掉即消除该误读面。td 判活一律走 lag(交易日差), ⛔ 不看完成标记。
    dict(name="mairui_ztgc", kind="td", db="market", table="limitup_pool_mairui",
         col="trade_date", tol=1, script="src/data/market/limitup_pool_mairui.py",
         logs=["logs/mairui_ztgc.log"],
         intent="scheduler mairui_ztgc @18:40（09-19 接入; 此前零调度 → 348 交易日断层）"),
    dict(name="futures_daily", kind="td", db="market", table="futures_daily",
         col="trade_date", tol=1, script="scripts/pull_all_futures.py",
         logs=["scripts/_pull_all_futures.log"],
         intent="scheduler futures_daily @16:00 + scripts/pull_all_futures.py 手动扩品种"),

    # ── cal: 可续跑的重活, 按小时判 ─────────────────────────────────────────
    dict(name="futures_minute", kind="cal", db="minute", table="futures_minute",
         col="collected_at", tol=12, script="scripts/pull_all_futures_minute.py",
         marker_recent=50000,
         logs=["scripts/_pull_all_futures_minute.log"],
         done=[("scripts/_pull_all_futures_minute.log", r"完成: \d+ 根")],
         intent="全品种期货分钟线抢拉（88 品种, 逐品种断点续跑, ~5min/品种）"),
    # ⚠ 2026-09-20 修: 原 tol=26h —— **结构性错了 6 倍**。实测该 marker 的真实推进节奏是
    # **周度 ~168h, 不是每日** ⇒ 每周约 6.4 天处于假 STALLED（并因此把 --strict 的 rc 钉死）。
    # 根因(backfill_money_flow_sina.py:191-193): `todo = symbols - done`, 而周六
    #   weekend_pipeline STEP 0 跑的是 `--clear-progress`(先 DELETE 进度表再全量重写)
    #   ⇒ **工作日 backfill_idle 跑 no-arg 时 todo=0 ⇒ 循环根本不进 ⇒ marker 不推进**
    #   (`store()` 里那行进度写入虽是无条件的, 但根本执行不到)。
    # 实测证据(三条独立): ① _sina_mf_progress 6891 行 updated_at **全部** = 2026-09-19;
    #   ② 工作日 09-14..09-18 无任何推进; ③ backfill_idle.log 工作日那次 **1.1 分钟**/rc=0
    #   (正好是 load_amount_map() 的耗时 = 空转铁证), 全量那次 123.5 分钟。
    # tol=180h 的依据是**实测间隔, 不是设计值**: STEP0 完成→下次完成 =
    #   167.6h / 168.7h / 168.0h ⇒ **实测最长 168.7h**, 留 ~11h 余量。
    #   4/4 个周六全跑(08-29/09-05/09-12/09-19 均 09:00:0x), Task Scheduler
    #   NumberOfMissedRuns=0, StartWhenAvailable=True(关机也会补跑)。
    #   ⇒ 真漏掉一整个周六 ⇒ gap≈336h > 180h ⇒ STALLED（正确: 漏一周就该报）。
    # 去掉 done 的理由: 原两条标记**都不可靠** ——
    #   ① `完成: done=` 是**死正则**(在 backfill_money_flow_sina.log 里 0 次命中,
    #      真实文案是 `完成: 本次落库 N 行`);
    #   ② `STEP 0: backfill OK` 只在 pipeline **恰好在 STEP 0 之后被打断**时才落进
    #      日志尾部 ⇒ 会 **DONE 短路盖住之后漏跑的那一周** —— 正是本类缺陷的形状。
    #   改用 regular_producer 保住「超容差即确定缺陷」的语义, 但不给它永久标记。
    dict(name="money_flow_sina", kind="cal", db="market", table="_sina_mf_progress",
         col="updated_at", tol=180, script="backfill_money_flow_sina.py",
         logs=["backfill_money_flow_sina.log", "weekend_pipeline.log"],
         regular_producer=True,
         intent="backfill_idle 工作日 19:30(空转: 无新码) + weekend_pipeline STEP 0 周六全量(唯一推进路径)"),
    # ⚠ 2026-09-20 修: 原盯 `_concept_board_progress.updated_at`, tol=26h, 挂终态 done
    # `("concept_board_ths.log", r"完成: 概念=")` ⇒ 长期显示 [DONE] 停更=184.1h。
    # **只读实测后判定: 不是停摆, 是哨兵盯错了表。**
    #   · 真产物每天在动: `concept_member_snapshot` 09-13→09-19 逐日 ~900 行;
    #     `_concept_snapshot_state.last_snapshot_date` 09-13→09-19 **每天推进**。
    #   · 根因(collect_concept_boards_ths.py:293-301): `_concept_board_progress` 只在
    #     **不带 `--snapshot`** 的 else 分支才写, 而每日唯一调用者
    #     (`concept_board_daily.bat:8`) **恒带 `--snapshot`** ⇒ 这张表**按设计不再被写**。
    #   · 另核「选/写口径错配」(更大的嫌疑): **不存在**。两分支各取自己的游标
    #     (snapshot 分支 :246-247 取 `_concept_snapshot_state` 按最旧优先 —— 这才是
    #      「~19 天一轮」的真正来源: 是「某概念多久被刷一次」, **不是 marker 多久动一次**)。
    # ⇒ 改用真游标 `_concept_snapshot_state.last_snapshot_date`, 并**去掉 done**
    #   (每日真产物、无终态; 也**不需要 pending** —— 轮转永远「未完成」, pending 恒>0 会永久假阳性)。
    # ⚠ `tol=50h`: marker 是**日期**型, `_norm_ts("2026-09-19")`=当日 00:00 ⇒ 正常运转时
    #   age 恒 ~24-48h(23:30 跑完写当日日期, 下次跑前达 ~47.5h) ⇒ **沿用 26h 必假阳性**。
    #   50h = 47.5h 留余量, 且「漏跑一次就报」(日频 job 的正确松紧)。
    #   注意: **别把 tol 放大到 ~456h**(19 天) —— 那会容许连停 18 天才报, 比 26h 坏得多。
    dict(name="concept_boards_ths", kind="cal", db="market", table="_concept_snapshot_state",
         col="last_snapshot_date", tol=50, script="collect_concept_boards_ths.py",
         logs=["concept_board_ths.log"],
         regular_producer=True,
         intent="FinAgent_ConceptBoard 每日 23:30（每次滚 20 个概念, ~19 天覆盖全 375）"),
    dict(name="fund_holdings", kind="cal", db="market", table="_fund_holdings_progress",
         col="updated_at", tol=26, script="backfill_fund_holdings_2016.py",
         logs=["fh_hybrid_10yr.log"],
         # ⚠ 2026-09-20 修: 原为 `done=[("fh_hybrid_10yr.log", r"完成: \d+ 行")]`。
         # 那是**终态**完成标记, 而本 job 的 `intent` 自己写着「每日 19:30 由
         # backfill_idle.py 拉起」= **周期性**(`funds` 会持续新增, 新股票型基金一出现
         # 就有待办)。旧标记命中的是**上一批**收尾日志 ⇒ severity 恒为 DONE ⇒
         # **永远不 FAIL** ⇒ 把「有新活却写不进去」永久盖住 ——
         # 正是 2026-09-20 全库扫出的那个缺陷(`backfill_fund_holdings_2016.py:214`
         # 位置式 INSERT vs 活表 4 列)的**唯一告警通路**被自己掐掉了。
         # 但不能**裸删**: 实测 `pending=0`(股票型池 1122 只全部已完成) ⇒ 裸删会
         # 让 marker 天然冻结被判 STALLED = **永久假阳性**。⇒ 改用 `pending`:
         # 没活时判 OK(挡假阳性), 有活却推不动时判 STALLED(挡假阴性)。
         pending=("SELECT COUNT(*) FROM funds WHERE fund_type='股票型' "
                  "AND code NOT IN (SELECT fund_code FROM _fund_holdings_progress)"),
         intent="backfill_idle.py 每日 19:30 拉起（股票型 1122 只; 混合型 9573 由 fh_hybrid 走）"),
    dict(name="market_cap", kind="cal", db="market", table="_market_cap_progress",
         col="updated_at", tol=26, script="scripts/backfill_market_cap.py",
         logs=[],
         done=[],   # 由 qfq_daily handler 直接 subprocess 调, 输出进 web_server stdout, 无日志文件
         intent="scheduler qfq_daily handler 内（估值 total_mv/pe_ttm 补齐）"),

    # ── dormant: 一次性批量, 无持续生产者（设计如此）────────────────────────
    dict(name="minute_bars_sina", kind="dormant", db="minute", table="_backfill_progress",
         col="updated_at", tol=None, script="scripts/backfill_minute.py",
         logs=[], done=[],
         intent="一次性批量（7184 只, 时间戳全在 09-07 21:09→09-08 03:18）; 无持续生产者"),
]


def _norm_ts(v) -> datetime | None:
    """把 `2026-09-19T12:25:18.75` / `2026-09-19 12:25:18` / `20260919` 解析成 datetime。"""
    if v is None:
        return None
    s = str(v).strip()
    if not s:
        return None
    s2 = s.replace("T", " ").split(".")[0]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y%m%d %H:%M:%S", "%Y%m%d"):
        try:
            return datetime.strptime(s2[:len(fmt) + 2].strip(), fmt)
        except ValueError:
            continue
    return None


def _marker(conn, table: str, col: str, recent: int | None = None) -> tuple[object, str]:
    """→ (MAX(col) 原值, 备注)。读不到就返回 (None, 原因), 绝不静默当「正常」。

    `recent=N` ⇒ 改成 `MAX(col) FROM (最后 N 行 by rowid)`（**只读，快 2 万倍**）。

    ⚠ 2026-09-20 加，为什么需要它：`MAX(collected_at) FROM futures_minute`（**5663 万行、该列无索引**）
    实测 **19.5–21 s** —— 而本哨兵**其余 7 个 job 全部 ≤ 0.08 s**。这条查询**一条就吃掉了
    `check_pending.py` 的 20 s hook 预算** ⇒ **`longrun_sentinel` 整段从未被注入过**
    （实测分段时间戳：freshness 段结束 4.2s → 长跑段标题 24.8s → hook 20s 超时）。
    **⇒ 一个哨兵「接了线但从未被人看见」，与它要防的「死了无人知」是同一个病。**

    **为什么替换是安全的（不是权宜）**：
    - 语义上要的**正是**「数据最后一次是什么时候到的」⇒ 最后写入的行的 `col` 就是答案。
    - 假设 = 该表**追加写**且 `col` 随写入顺序单调。**违反时**（有人补写了更旧的行）
      取到的是**更旧**的值 ⇒ 哨兵报 **STALE** ⇒ **fail-loud，不是 fail-silent** ✓
    - `LIMIT 1` 已实测与全局 MAX 相等；这里用 N 留余量（正常写入突发不会把最新行挤出窗口）。
    """
    try:
        if recent:
            row = conn.execute(
                f"SELECT MAX({col}) FROM (SELECT {col} FROM {table} "
                f"ORDER BY rowid DESC LIMIT ?)", (int(recent),)).fetchone()
        else:
            row = conn.execute(f"SELECT MAX({col}) FROM {table}").fetchone()
    except sqlite3.Error as e:
        return None, f"读取失败: {e}"
    v = row[0] if row else None
    return v, ("" if v is not None else "表为空或无值")


def _calendar(conn, limit: int = 400) -> list[str]:
    """已采集的交易日序列（降序）。取自 stock_daily —— 它就是我们掌握的交易日历。"""
    try:
        rows = conn.execute(
            f"SELECT DISTINCT {CLOCK_COL} FROM {CLOCK_TABLE} "
            f"ORDER BY {CLOCK_COL} DESC LIMIT ?", (limit,)).fetchall()
    except sqlite3.Error:
        return []
    out = []
    for (d,) in rows:
        t = _norm_ts(d)
        if t:
            out.append(t.date().isoformat())
    return out


def _tail_lines(path: Path, n: int = DONE_TAIL) -> list[str]:
    """最后 n 条**非空**行。大日志只读尾部 64KB（本函数只用于找收尾标记）。"""
    try:
        size = path.stat().st_size
        with open(path, "rb") as f:
            if size > 65536:
                f.seek(size - 65536)
                f.readline()             # 丢掉可能被截断的半行
            raw = f.read()
        text = raw.decode("utf-8", errors="replace")
    except Exception:
        return []
    return [ln.strip() for ln in text.splitlines() if ln.strip()][-n:]


def _log_age_h(path: Path, now: datetime) -> float | None:
    try:
        return (now - datetime.fromtimestamp(path.stat().st_mtime)).total_seconds() / 3600
    except Exception:
        return None


def evaluate(conns: dict, root: Path, now: datetime | None = None) -> dict:
    now = now or datetime.now()
    cal = _calendar(conns["market"])
    clock = cal[0] if cal else None
    rows, stalled, stale_unknown, nodata = [], [], [], []

    for j in JOBS:
        conn = conns.get(j["db"])
        raw, err = (None, "库未打开") if conn is None else _marker(conn, j["table"], j["col"], j.get("marker_recent"))
        ts = _norm_ts(raw)
        # 相对自己的日志最近的 mtime（只报告, 不判活）
        log_paths = [root / p for p in j["logs"]]
        log_ages = [a for a in (_log_age_h(p, now) for p in log_paths) if a is not None]
        log_age = min(log_ages) if log_ages else None

        done_hits = []
        for rel, pat in j.get("done", []):
            tail = _tail_lines(root / rel)
            if any(re.search(pat, ln) for ln in tail):
                done_hits.append(rel)
        done = bool(done_hits)

        # 待办数（可选的第三种判活输入, 见 JOBS 里 `pending` 的说明）。
        # 有些 job 的 marker **只在有活干时推进**: 没活时冻结合理,
        # 单看 lag 会把「闲」误判成「卡」(假阳性), 而看日志完成标记又会把
        # 「有活却写不进去」误判成「收尾了」(假阴性)。pending 同时挡住这两种误判。
        pending_n = None
        if j.get("pending") is not None and conn is not None:
            try:
                pending_n = int(conn.execute(j["pending"]).fetchone()[0])
            except Exception:
                pending_n = None   # 查不出 ⇒ 不据此短路, 退回原判据(fail-safe, 不静默放行)

        r = dict(name=j["name"], kind=j["kind"], table=j["table"], col=j["col"],
                 marker=str(raw) if raw is not None else None, tol=j["tol"],
                 tol_unit="td" if j["kind"] == "td" else ("h" if j["kind"] == "cal" else "—"),
                 intent=j["intent"], script=j["script"], logs=j["logs"],
                 log_age_h=None if log_age is None else round(log_age, 2),
                 done=done, done_hits=done_hits, pending=pending_n,
                 lag=None, lag_unit=None, note=err)

        if raw is None:
            r["severity"] = "NODATA"
            nodata.append(j["name"])
        elif j["kind"] == "dormant":
            r["severity"] = "DORMANT"      # 报告事实, 永不 FAIL（见 docstring）
            r["lag"] = None if ts is None else round((now - ts).total_seconds() / 3600, 1)
            r["lag_unit"] = "h"
        elif done and j["kind"] == "cal":
            # 收尾标记优先于滞后 —— **只对 `cal`(可续跑重活)成立**: 这类 job 收尾后
            # 停更是**终态**。td(每日生产者)绝不能用它短路: 一个 09-17 的旧 `完成:`
            # 会把「今天该跑却没跑」整个盖住 = 假阴性 —— 那正是本哨兵要抓的东西。
            r["severity"] = "DONE"
            if ts is not None:
                r["lag"] = round((now - ts).total_seconds() / 3600, 1)
                r["lag_unit"] = "h"
        elif j["kind"] == "td":
            if ts is None or not cal:
                r["severity"] = "NODATA"
                nodata.append(j["name"])
            else:
                d = ts.date().isoformat()
                lag = sum(1 for x in cal if x > d)
                r["lag"], r["lag_unit"] = lag, "td"
                r["severity"] = "OK" if lag <= j["tol"] else "STALLED"
        elif j["kind"] == "cal":
            if ts is None:
                r["severity"] = "NODATA"
                nodata.append(j["name"])
            elif pending_n == 0:
                # **无待办 ⇒ marker 冻结合理**, 不是缺陷(挡假阳性)。
                # 与 `done` 的区别: 这里判的是「此刻没活」, 是**动态实测** ——
                # 一旦有新活出现(pending>0), 下次就跑下面的正常判活, 不会像
                # 终态完成标记那样**永久**盖住后续失败。
                r["lag"], r["lag_unit"] = round((now - ts).total_seconds() / 3600, 2), "h"
                r["severity"] = "OK"
                r["note"] = "无待办(pending=0), marker 冻结属预期"
            else:
                age = (now - ts).total_seconds() / 3600
                r["lag"], r["lag_unit"] = round(age, 2), "h"
                if age <= j["tol"]:
                    r["severity"] = "OK"
                else:
                    # 判成**确定**缺陷(STALLED, 会被 --strict 抓) 的三种依据:
                    #   ① 声明了完成标记却打不出来 ⇒ 这一轮没跑完;
                    #   ② 实测**有待办**(pending>0) 却推不动 marker ⇒ 有活却写不进去;
                    #   ③ 显式声明 `regular_producer` ⇒ 该 marker **本来就该按自己的
                    #      节奏推进**(每日/每周皆可), 推不动即停摆。容差按**小时**算,
                    #      不用 td 的交易日口径(那只对「跟交易日绑定」的产物成立)。
                    # 三者都没有 ⇒ 只能报事实(STALE?), 不武断判缺陷。
                    definite = (bool(j.get("done")) or (pending_n is not None)
                                or bool(j.get("regular_producer")))
                    r["severity"] = "STALLED" if definite else "STALE?"
        else:
            r["severity"] = "NODATA"
            nodata.append(j["name"])

        if r["severity"] == "STALLED":
            stalled.append(j["name"])
        elif r["severity"] == "STALE?":
            stale_unknown.append(j["name"])
        rows.append(r)

    return {"now": now.isoformat(timespec="seconds"), "clock": clock,
            "clock_source": CLOCK_TABLE if cal else "MISSING",
            "trading_days": len(cal), "rows": rows, "stalled": stalled,
            "stale_unknown": stale_unknown, "nodata": nodata,
            "done": [r["name"] for r in rows if r["severity"] == "DONE"]}


_MARK = {"OK": "OK  ", "DONE": "DONE", "STALLED": "!!ST", "STALE?": "??  ",
         "DORMANT": "--  ", "NODATA": "NODA"}


def render(res: dict) -> str:
    L = ["=" * 78,
         f"🏃 长跑抢拉/回补 存活哨兵（只读）—— now={res['now']} "
         f"市场时钟={res['clock']}（{res['trading_days']} 交易日）",
         "=" * 78,
         "判活主信号 = **产物 MAX(marker) 是否推进**；日志 mtime 只报告、不判活",
         "（块缓冲会让日志假停滞：09-19 itick 日志停 49min 而库 2 秒前刚写）", ""]
    for r in res["rows"]:
        lag = "—" if r["lag"] is None else f"{r['lag']}{r['lag_unit']}"
        la = "—" if r["log_age_h"] is None else f"{r['log_age_h']}h"
        L.append(f"  [{_MARK[r['severity']]}] {r['name']:<19} {r['table']}.{r['col']}")
        tol = "无（不判）" if r["tol"] is None else f"{r['tol']}{r['tol_unit']}"
        L.append(f"          marker={str(r['marker']):<28} 停更={lag:<10} "
                 f"容差={tol}  日志mtime={la}")
        L.append(f"          ↳ {r['intent']}")
        if r.get("pending") is not None:
            L.append(f"          ↳ 实测待办 pending={r['pending']}"
                     f"（0=此刻没活, marker 冻结合理; >0=有活却没推进 ⇒ 判缺陷）")
        if r["done"]:
            L.append(f"          ↳ 完成标记命中: {', '.join(r['done_hits'])}")
        if r["note"]:
            L.append(f"          ↳ ⚠ {r['note']}")
    L.append("")
    L.append(f"!!ST {len(res['stalled'])} 个**确定的**中途停摆: "
             f"{', '.join(res['stalled']) if res['stalled'] else '无'}")
    L.append(f"??   {len(res['stale_unknown'])} 个停更但**无完成标记可判**（只报事实, 不判缺陷）: "
             f"{', '.join(res['stale_unknown']) if res['stale_unknown'] else '无'}")
    L.append(f"NODA {len(res['nodata'])} 个读不到（fail-loud, 不报「正常」）: "
             f"{', '.join(res['nodata']) if res['nodata'] else '无'}")
    L.append(f"DONE {len(res['done'])} 个已收尾（停更是终态）: "
             f"{', '.join(res['done']) if res['done'] else '无'}")
    L.append("")
    L.append("ℹ️  本哨兵**只报告, 不重启** —— 自动拉起进程是行为变更, 归用户裁。")
    return "\n".join(L)


def _open(db: str):
    if not Path(db).exists():
        return None
    try:
        return sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    except sqlite3.Error:
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--market-db", default=MARKET_DB)
    ap.add_argument("--minute-db", default=MINUTE_DB)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent),
                    help="仓库根（日志相对此路径解析），供测试/回放")
    ap.add_argument("--now", default="", help="覆盖当前时刻（ISO8601），供测试/回放")
    ap.add_argument("--strict", action="store_true", help="有 STALLED 则退出码 1")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    conns = {}
    for key, path in (("market", a.market_db), ("minute", a.minute_db)):
        c = _open(path)
        if c is None:
            # fail-loud（同 check_pending/freshness_sentinel 铁律）:
            # 读不到就报「无数据」, 绝不报「正常」。
            print(f"[FAIL-LOUD] 打不开数据库({key}): {path}", file=sys.stderr)
            return 2
        conns[key] = c

    now = _norm_ts(a.now) if a.now else None
    res = evaluate(conns, Path(a.root), now)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(render(res))
    if res["nodata"]:
        return 2                       # 读不到 ⇒ fail-loud
    return 1 if (a.strict and res["stalled"]) else 0


if __name__ == "__main__":
    sys.exit(main())
