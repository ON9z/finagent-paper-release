"""记忆内容正确性每日审计 — 查「写进去的东西是不是真的」。

背景(2026-08-27 审计): 记忆库的**结构**一直是健康的(0 幽灵日期/0 空内容/0 指纹缺失/
0 embedding 缺失), 但内容大面积失真 —— 成交漏记 57%、板块记的是昨天的数据却贴今日戳
(22 条错 12 条, 从 08-21 起天天复现)、信号准确率是同义反复的假 100%。
**这些错误写入成功、结构完整、时间新鲜, 原有的结构检查一条都查不出来。**

故本模块只做一件事: 拿记忆内容去和**真实数据源**对账。每项检查必须能回答
「这条记忆说的和 sim_trades / stock_daily 里的事实一致吗」。

设计红线:
  - **不许假绿**。无法核验(当日行情未入库/无成交)一律 ``skipped``, 不算 ``ok``。
  - 每项检查独立 try/except, 单项炸不影响其余, 但异常要显式记 ``error`` 而非静默吞掉。
  - 只读, 绝不自动删记忆 —— 删除是破坏性操作, 交给人看过报告再决定。

用法::

    python -m src.agent.memory_auditor              # 审计今天
    python -m src.agent.memory_auditor 2026-08-27   # 审计指定日
"""

from __future__ import annotations

import datetime
import json
import os
import re
import sqlite3
from typing import Optional

try:
    from src.utils.config_loader import get_data_dir
    _DATA_DIR = str(get_data_dir())
except Exception:  # pragma: no cover - 配置不可用时退回硬编码
    _DATA_DIR = r"<EXCLUDED_DATA_ROOT>"

MEMORY_DB = os.path.join(_DATA_DIR, "database", "agent_memory.db")
MARKET_DB = os.path.join(_DATA_DIR, "database", "market_data.db")

OK, WARN, FAIL, SKIP = "ok", "warn", "fail", "skipped"

# ── T+N 回填判据的对齐常数（⭐ 2026-10-06 账本 `214`）────────────────────────────
# ⚠ 必须与【生产者】同形，否则审计器量的是它自己的口径：
#   `AgentMemory.backfill_tn_outcomes(horizon_days=3)` 的默认值 ⇒ `_TN_HORIZON`
#   它的扫描窗口 = `date >= today - (horizon_days + 14)` ⇒ `+ _TN_SCAN_SLACK`
#   到期就绪 = 第 h 个交易日收盘（用日历日粗对齐，见设计文档裁过的 `+ h + 7`）
#   ⇒ `_TN_WINDOW_SLACK`
_TN_HORIZON = 3
_TN_SCAN_SLACK = 14
_TN_WINDOW_SLACK = 7

# ⚠⚠ **可观测性阈值，⛔ 不是判据**（2026-09-26 加，见 `check_accuracy_metric`）。
#
#   `check_accuracy_metric` 从「准确率」里抽出所有 `n=<int>`，`max(n) < THIN_N`
#   且**内容里带百分比**时 ⇒ 出 `WARN`，⛔ **不改 PASS/FAIL**。
#
#   ## 为什么它是 WARN 而不是 FAIL —— 这不是随手定的
#   ⭐ **因为「多小的 n 算不可信」是一个【校准】决定，不是一句话能定的**，
#   而 `has_failure` 只认 `FAIL`/`error` ⇒ 把它做成 FAIL 会**静默改变审计的判决**。
#   ⭐ 取 `5` 的依据只是**可观测性**：比率的 2σ 误差上界 ≈ `1/√n`
#   （n=2 → ±71pp · n=5 → ±45pp · n=15 → ±26pp）⇒ **n<5 时这个比率几乎没有分辨力**，
#   值得在人看报告时被标出来。⚠ **实测数据里真的有 `n=2`**（见下），所以它**可达**。
#   ⛔ **把它升级成 FAIL 需要单独裁决**（属校准域；本仓已有 `A101` 同族待裁）。
THIN_N = 5


class MemoryAuditor:
    """逐项把记忆内容与真实数据源对账。"""

    def __init__(self, memory_db: str = MEMORY_DB, market_db: str = MARKET_DB):
        self.memory_db = memory_db
        self.market_db = market_db

    # ── 内部工具 ────────────────────────────────────────────────────────

    def _mem(self) -> sqlite3.Connection:
        return sqlite3.connect(self.memory_db)

    def _mkt(self) -> sqlite3.Connection:
        return sqlite3.connect(self.market_db)

    def _sector_rank(self, day: str) -> list[tuple[str, float]]:
        """当日申万一级行业等权涨跌排名。当日行情未入库(<=1000 行)返回 []。

        口径必须与 ``KnowledgeGraph.get_sector_leaders()`` 逐字一致(原始均值、±20% 剔除
        涨跌停、cnt>=5), 否则会把「写对了的板块记忆」误判成时点错误。09-14 实锤: 机械设备
        raw +0.8946% 真排第 3, 但旧口径 ``ROUND(AVG,1)`` 把 0.8946 和 银行 0.8779 都压成
        0.9 假并列 → 银行靠 tiebreak 排第 3 → 误报 #2507; 09-03 领跌 #2306 同源(综合/纺织服饰/
        农林牧渔本是对的, 被 round 后的假并列排挤)。故这里与生产者一致用 raw 均值排序。
        """
        with self._mkt() as conn:
            n = conn.execute(
                "SELECT COUNT(*) FROM stock_daily WHERE date=? AND close>0", (day,)
            ).fetchone()[0]
            if n <= 1000:
                return []
            return conn.execute(
                """SELECT s.industry_sw_l1, AVG(sd.change_pct) as avg_chg
                   FROM stock_daily sd JOIN stocks s ON s.code = sd.code
                   WHERE sd.date = ? AND sd.close > 0
                     AND s.industry_sw_l1 IS NOT NULL AND s.industry_sw_l1 != '待分类'
                     AND sd.change_pct > -20 AND sd.change_pct < 20
                   GROUP BY s.industry_sw_l1 HAVING COUNT(*) >= 5
                   ORDER BY avg_chg DESC""",
                (day,),
            ).fetchall()

    def _prev_trading_day(self, day: str) -> Optional[str]:
        with self._mkt() as conn:
            r = conn.execute(
                "SELECT date FROM stock_daily WHERE close>0 AND date<? "
                "GROUP BY date HAVING COUNT(*)>1000 ORDER BY date DESC LIMIT 1",
                (day,),
            ).fetchone()
        return r[0] if r else None

    # ── 各项检查 ────────────────────────────────────────────────────────

    def check_trades_vs_memory(self, day: str) -> dict:
        """成交↔记忆对账: 当日每笔成交都该有且只有一条 trade_decision 记忆。

        08-27 实测 7 笔成交只留下 3 条记忆 —— 去重指纹是 "{方向}:{代码}", 分批入场的
        后续批次和另一个账户的同向操作会被静默合并掉。
        """
        with self._mkt() as conn:
            trades = conn.execute(
                "SELECT COUNT(*) FROM sim_trades WHERE executed_at LIKE ?", (day + "%",)
            ).fetchone()[0]
        with self._mem() as conn:
            mems = conn.execute(
                "SELECT COUNT(*) FROM agent_memories "
                "WHERE category='trade_decision' AND date=? AND outcome='executed'",
                (day,),
            ).fetchone()[0]
        if trades == 0:
            return {"status": SKIP, "detail": "当日无成交, 无从对账", "trades": 0, "memories": mems}
        if mems == trades:
            return {"status": OK, "detail": f"成交 {trades} 笔 = 记忆 {mems} 条", "trades": trades, "memories": mems}
        return {
            "status": FAIL,
            "detail": f"成交 {trades} 笔但只有 {mems} 条记忆, 漏记 {trades - mems} 笔"
                      f"({(trades - mems) / trades:.0%})——检查 dedup_key 是否带账户+order_id",
            "trades": trades, "memories": mems,
        }

    def check_sector_memory_date(self, day: str) -> dict:
        """板块记忆时点: 内容必须匹配**当日**行情, 不能是上一交易日的。

        根因(已修): get_sector_leaders() 默认返回「最近完整交易日」, 盘后 15:05 调用时
        当日行情尚未入库 → 拿到昨天的排名, 却被写成 date=今天 的记忆。
        """
        today_rank = self._sector_rank(day)
        if not today_rank:
            return {"status": SKIP, "detail": f"{day} 当日行情未入库, 无法核验板块记忆"}
        prev = self._prev_trading_day(day)
        prev_rank = self._sector_rank(prev) if prev else []

        with self._mem() as conn:
            rows = conn.execute(
                "SELECT id, content FROM agent_memories WHERE date=? "
                "AND (content LIKE '领涨板块%' OR content LIKE '领跌板块%')",
                (day,),
            ).fetchall()
        if not rows:
            return {"status": SKIP, "detail": "当日无板块记忆"}

        bad = []
        for mem_id, content in rows:
            names = re.findall(r"([\u4e00-\u9fa5]+?)[+-]\d", content)
            if not names:
                continue
            is_up = content.startswith("领涨")
            expect_today = {x[0] for x in (today_rank[:3] if is_up else today_rank[-3:])}
            if set(names) == expect_today:
                continue
            expect_prev = {x[0] for x in (prev_rank[:3] if is_up else prev_rank[-3:])} if prev_rank else set()
            why = f"= {prev} 的排名" if set(names) == expect_prev else "与任何一天都对不上"
            bad.append(f"#{mem_id} {names} {why}(当日应为 {sorted(expect_today)})")

        if not bad:
            return {"status": OK, "detail": f"{len(rows)} 条板块记忆全部匹配当日行情"}
        return {
            "status": FAIL,
            "detail": f"{len(bad)}/{len(rows)} 条板块记忆时点错误: " + "; ".join(bad[:4]),
            "bad_ids": [int(b.split()[0][1:]) for b in bad],
        }

    def check_accuracy_metric(self, day: str) -> dict:
        """信号准确率口径: 必须带样本量 n=, 且不能是无样本的 100%。

        旧口径用「生成信号的当日涨跌」判信号对错 → 对动量信号恒真 → 恒为 100%。
        新口径走 T+N 真实收益且必须标 n=。此检查防它复活。

        ⚠⚠ **2026-09-26 补：第二条判据「不能是无样本的 100%」原本【从未实现】**
        —— 旧代码只判 `"n=" not in c`（**子串是否存在**），
        ⛔ **`n=` 后面那个数字从来没被读过** ⇒ ⭐ **`买入100%(n=0)` 与
        `买入50%(n=2)` 都会通过**，而这正是 docstring 说要防的东西。
        ⭐ 与账本 `#158` 同形（「兑现一条注释描述过、代码里却从未存在的 guard」）。
        ⚠ 本例的尖锐处：**docstring 那句字面瞄准的串，生产者其实从不输出**
        （它写的是「无样本(n=0)」，**不带百分比**）⇒ 照字面补会造一条**空满足**的判据。
        ⇒ 所以本条补的是**类**（「有百分比却没有可用样本量」），⛔ 不是那个字面串。
        """
        with self._mem() as conn:
            rows = conn.execute(
                "SELECT id, content FROM agent_memories WHERE date=? "
                "AND content LIKE '%信号准确率%'",
                (day,),
            ).fetchall()
        if not rows:
            return {"status": SKIP, "detail": "当日无信号准确率记忆(样本不足时本就不写)"}

        bad: list[str] = []
        thin: list[str] = []
        for i, c in rows:
            ns = [int(x) for x in re.findall(r"n\s*=\s*(\d+)", c)]
            has_pct = "%" in c
            if not ns:
                # 判据 ①（原有）：整条**没有任何** n= ⇒ 无法判断样本量
                bad.append(f"#{i} {c[:60]}")
                continue
            if has_pct and max(ns) == 0:
                # 判据 ②（**本次补上**，docstring 第二条的【类】）：
                # 报了百分比，而所有样本量都是 0 ⇒ 无样本的比率
                bad.append(f"#{i} 报了百分比但样本量全为 0: {c[:60]}")
                continue
            if has_pct and max(ns) < THIN_N:
                # ⚠ 只是**可观测性**：不改判决（见 THIN_N 的定义处）
                thin.append(f"#{i} n={max(ns)}")

        if bad:
            return {"status": FAIL,
                    "detail": "出现无样本量/无样本却报比率的准确率记忆(同义反复假指标复活?): "
                              + "; ".join(bad)}
        detail = f"{len(rows)} 条准确率记忆均带样本量"
        if thin:
            return {"status": WARN,
                    "detail": detail + f"；⚠ {len(thin)} 条样本量偏低(<{THIN_N})，比率分辨力弱: "
                                       + "; ".join(thin)}
        return {"status": OK, "detail": detail}

    def check_breadth_scope(self, day: str) -> dict:
        """市场广度口径: 号称「市场广度」的数字必须对得上全市场真实值。

        旧实现拿 48 只硬编码大盘股算, 却写成「市场广度」(实测 54% vs 真实 63.4%)。
        """
        with self._mkt() as conn:
            row = conn.execute(
                "SELECT COUNT(*), SUM(CASE WHEN change_pct>0 THEN 1 ELSE 0 END) "
                "FROM stock_daily WHERE date=? AND close>0 AND change_pct IS NOT NULL",
                (day,),
            ).fetchone()
        if not row or not row[0] or row[0] <= 1000:
            return {"status": SKIP, "detail": "当日行情未入库, 无法核验广度"}
        real = (row[1] or 0) / row[0]

        with self._mem() as conn:
            rows = conn.execute(
                "SELECT id, content FROM agent_memories WHERE date=? AND content LIKE '市场广度%'",
                (day,),
            ).fetchall()
        if not rows:
            return {"status": SKIP, "detail": "当日无「市场广度」记忆"}
        bad = []
        for mem_id, content in rows:
            m = re.search(r"(\d+)%", content)
            if not m:
                continue
            claimed = int(m.group(1)) / 100
            if abs(claimed - real) > 0.05:  # 5pp 容差
                bad.append(f"#{mem_id} 声称 {claimed:.0%} 实际 {real:.0%}")
        if bad:
            return {"status": FAIL,
                    "detail": "「市场广度」与全市场真实值不符(是不是又用样本股算的?): "
                              + "; ".join(bad)}
        return {"status": OK, "detail": f"广度口径正确(真实 {real:.0%})"}

    def check_phantom_symbols(self, day: str) -> dict:
        """幽灵记忆: 当日成交记忆提到的 symbol 必须真的在 sim_trades 里。"""
        with self._mem() as conn:
            rows = conn.execute(
                "SELECT id, content FROM agent_memories "
                "WHERE category='trade_decision' AND date=? AND outcome='executed'",
                (day,),
            ).fetchall()
        if not rows:
            return {"status": SKIP, "detail": "当日无成交记忆"}
        with self._mkt() as conn:
            real = {r[0] for r in conn.execute(
                "SELECT DISTINCT symbol FROM sim_trades WHERE executed_at LIKE ?",
                (day + "%",))}
        if not real:
            return {"status": FAIL,
                    "detail": f"有 {len(rows)} 条成交记忆但当日 sim_trades 为空(全是幽灵)"}
        bad = []
        for mem_id, content in rows:
            m = re.search(r"\b(\d{6})\b", content)
            if m and m.group(1) not in real:
                bad.append(f"#{mem_id} {m.group(1)}")
        if bad:
            return {"status": FAIL, "detail": "记忆提到未发生的成交: " + "; ".join(bad)}
        return {"status": OK, "detail": f"{len(rows)} 条成交记忆的标的全部真实存在"}

    def check_tn_backfill(self, day: str) -> dict:
        """T+N 到期未回填: 到期却没回填 = 学习闭环断链, 准确率会失真。

        ⚠ 判据必须与【生产者】`AgentMemory.backfill_tn_outcomes` 逐字对齐 ——
        否则本检查报的是「审计器自己的口径」，而不是「回填真的漏了」。
        ⭐ 前例（记忆库 `finagent-memory-auditor-false-positive.md` 已查）：同文件
        `_sector_rank` 因「审计器口径 ≠ 生产者口径」**2/2 = 100% 假阳性**，
        已接受的修法 = 「**改与生产者逐字一致**」。

        ⭐⭐ 2026-10-06（账本 `214`）修了两处**与生产者不一致**：
        ① **总体**：原来扫 `WHERE category='trade_decision'`（**无日期窗口**），
           而生产者只扫 `date >= today-(h+14)` ⇒ 掉出窗口的旧记录**永远回填不上**，
           却**永久计入 overdue** ⇒ 本检查给的那句「手动补跑」对它**结构上够不着**。
           ⇒ 现在窗口与生产者同形，并把窗口外的条数**单独报出**（`outside_window`，⛔ 不混进 overdue）。
        ② **到期基准**：原来只判 `check_date <= today`，而生产者要的是【第 h 个交易日收盘】；
           `check_date` 由 `reflector` 写成 `signal_date + h` **日历日** ⇒ 实测 24 条带
           `check_date` 者里 **15 条（62.5%）**落在非交易日，判据**按构造就会提前报警**
           （2026-10-06 现场：`check_date=2026-10-03`，而 10-01…10-07 全休市）。
           ⇒ 设计文档已明文裁过（`docs/audit-staleness-20260925/deepseek-a111-shape-20260929.md:89`
           逐字「回填到期条件应是 `check_date + horizon + 7 <= today`，**不能只判 `check_date > today`**」）
           ⇒ 现在用**同一形状**（`check_date + h + _TN_WINDOW_SLACK <= asof`）。

        ⚠ **边界（必要不充分，⛔ 不假装完备）**：`+ h + 7` 是**日历日**上的粗对齐，
        ⛔ 不是真交易日历 ⇒ 连假（如国庆 8 天）时真结算日可能更晚，本检查**仍可能早报**。
        ⚠ 它只给 `WARN`，⛔ 从不给 `FAIL`（提前/多报不是事故，漏报才是）；
        ⇒ 要判「回填真的坏了」看 `AgentMemory.backfill_tn_outcomes()` 的返回值，⛔ 不看本检查。
        ⚠ 保留原有的 `min(day, 今天)`：审计未来日期时若直接用 day, 会把「那天才到期」
        的信号误报成「已逾期未回填」(自测发现: 审 08-28 时 5 笔 08-28 到期的被误标)。
        ⚠ `outside_window` 那组**只报不判**：它们是 `A111` 家族的**无声**缺陷（`context` 缺失、
        掉出窗口），本检查对它们**无处方** ⇒ 归入 detail 让人看，⛔ 不冒充 overdue。
        """
        h = _TN_HORIZON
        today = datetime.date.today().isoformat()
        asof = min(day, today)
        cutoff = (datetime.date.fromisoformat(asof)
                  - datetime.timedelta(days=h + _TN_SCAN_SLACK)).isoformat()
        overdue = 0
        outside_window = 0
        with self._mem() as conn:
            rows = conn.execute(
                "SELECT date, context FROM agent_memories "
                "WHERE category='trade_decision'"
            ).fetchall()
        for rec_date, ctx_raw in rows:
            try:
                ctx = json.loads(ctx_raw) if isinstance(ctx_raw, str) else (ctx_raw or {})
            except Exception:
                continue
            if not isinstance(ctx, dict):
                continue
            cd = ctx.get("check_date")
            if not cd or ctx.get("tn_backfilled"):
                continue
            # ① 总体：掉出生产者扫描窗口的 ⇒ 生产者**够不着**，单独计，⛔ 不算 overdue
            if str(rec_date or "") < cutoff:
                outside_window += 1
                continue
            # ② 到期基准：check_date + h + slack <= asof（设计文档逐字形状）
            try:
                due = (datetime.date.fromisoformat(cd)
                       + datetime.timedelta(days=h + _TN_WINDOW_SLACK)).isoformat()
            except Exception:
                continue
            if due <= asof:
                overdue += 1
        if overdue:
            detail = (f"{overdue} 笔已到期未回填 —— 手动补跑 "
                      f"AgentMemory().backfill_tn_outcomes({h})")
            if outside_window:
                detail += (f"（另有 {outside_window} 笔落在回填窗口之外, "
                           f"生产者够不着 —— ⛔ 非本检查可治）")
            return {"status": WARN, "detail": detail,
                    "overdue": overdue, "outside_window": outside_window}
        detail = "无到期未回填"
        if outside_window:
            detail += (f"（另有 {outside_window} 笔落在回填窗口之外, "
                       f"生产者够不着 —— ⛔ 非本检查可治）")
        return {"status": OK, "detail": detail,
                "overdue": 0, "outside_window": outside_window}

    def check_contradictions(self, day: str) -> dict:
        """同日自相矛盾: 同一天不该有两条内容冲突的板块记忆。

        08-27 实测 15:05 写「电子领跌」、16:55 写「电子领涨」并存 —— 一天跑两轮、
        基于不同时点数据, 两条都留在库里。
        """
        with self._mem() as conn:
            rows = conn.execute(
                "SELECT content FROM agent_memories WHERE date=? AND content LIKE '领涨板块%'",
                (day,),
            ).fetchall()
        if len(rows) <= 1:
            return {"status": OK, "detail": f"当日 {len(rows)} 条领涨板块记忆, 无冲突可能"}
        sets = [frozenset(re.findall(r"([\u4e00-\u9fa5]+?)[+-]\d", r[0])) for r in rows]
        if len(set(sets)) > 1:
            return {"status": FAIL,
                    "detail": f"同日 {len(rows)} 条领涨板块记忆内容不一致: "
                              + " vs ".join(str(sorted(s)) for s in set(sets))}
        return {"status": OK, "detail": f"同日 {len(rows)} 条领涨板块记忆内容一致"}

    # ── 主入口 ──────────────────────────────────────────────────────────

    def audit(self, day: Optional[str] = None) -> dict:
        """跑全部检查, 返回 {day, checks, summary}。异常显式记 error, 不静默吞。"""
        day = day or datetime.date.today().isoformat()
        checks = {}
        for name, fn in [
            ("成交↔记忆对账", self.check_trades_vs_memory),
            ("板块记忆时点", self.check_sector_memory_date),
            ("信号准确率口径", self.check_accuracy_metric),
            ("市场广度口径", self.check_breadth_scope),
            ("幽灵成交记忆", self.check_phantom_symbols),
            ("T+N回填时效", self.check_tn_backfill),
            ("同日自相矛盾", self.check_contradictions),
        ]:
            try:
                checks[name] = fn(day)
            except Exception as e:
                checks[name] = {"status": "error", "detail": f"{type(e).__name__}: {e}"}

        counts = {}
        for c in checks.values():
            counts[c["status"]] = counts.get(c["status"], 0) + 1
        return {
            "day": day,
            "checks": checks,
            "summary": counts,
            "has_failure": any(c["status"] in (FAIL, "error") for c in checks.values()),
        }

    def format_report(self, result: dict) -> str:
        icon = {OK: "✅", WARN: "⚠️", FAIL: "❌", SKIP: "⏭️", "error": "💥"}
        lines = [f"记忆内容审计 {result['day']}"]
        for name, c in result["checks"].items():
            lines.append(f"  {icon.get(c['status'], '?')} {name}: {c['detail']}")
        s = result["summary"]
        lines.append("  小结: " + ", ".join(f"{k}={v}" for k, v in sorted(s.items())))
        return "\n".join(lines)


def run_daily_audit(day: Optional[str] = None, log_path: Optional[str] = None) -> dict:
    """供 scheduler 调用: 跑审计 + 落盘日志。返回审计结果。"""
    auditor = MemoryAuditor()
    result = auditor.audit(day)
    report = auditor.format_report(result)
    path = log_path or os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "memory_audit.log")
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]\n")
            f.write(report + "\n\n")
    except Exception:
        pass
    return result


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    _day = sys.argv[1] if len(sys.argv) > 1 else None
    _res = MemoryAuditor().audit(_day)
    print(MemoryAuditor().format_report(_res))
    sys.exit(1 if _res["has_failure"] else 0)
