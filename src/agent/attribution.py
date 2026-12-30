"""盘后归因分析 — 把「记录一句话」升级为「归因 → 累积 → 可行动」。

Piece 2 (V1): 识别「错过的大涨股」, 用确定性规则归因到四级 + 7 维度。
不依赖 LLM(防幻觉); Piece 4 才拿这里的确定性结果喂 LLM 写文字。

四级归因(点亮 observability-gap 的四个黑区):
  ① 已成交            — 今日有该股 BUY 成交(不算错过, 计 n_bought)
  ①b 已覆盖           — 已持有/已挂单(skip_already_positioned / skip_pending, 不算错过)
  ② 有信号被闸门拦     — pre_gate_signals 有 BUY 信号, gate_rejections verdict=reject(具体闸门)
  ②b 信号未进前3执行   — 有信号但无闸门记录也无成交(被 signals[:3] 截断)
  ③ 无信号            — 今日有行情但无 BUY 信号(信号/模型/数据维度, V3 再细分)
  ④ 宇宙外            — ST/退市/北交所(宇宙维度; ST/退市=正确排除, 北交=可能 bug 漏票)

涨幅分带(用户反馈: 中等涨幅 2-5% 也是「错过」, 不能只看 ≥5%):
  big    = change_pct >= 5%
  medium = 2% <= change_pct < 5%

7 维度: model / math / signal / data / universe / gate / market
V1 只填充 gate / signal / universe 三列(其余由卖飞/买错分析 Piece 2b 补充)。

按账户分离(用户反馈): portfolio 参数区分猎豹(main_paper)/鳄鱼(portfolio_2), 两账户
策略不同(鳄鱼有追涨过滤 #24~#28), 归因必须分开报, 不能合并。

2026-08-29 落地的关键约束(用户反馈 + 我挖的坑):
- 当日数据守卫: stock_daily 当日 close>0 行数必须 >1000 才归因(否则「无数据」误判「宇宙外」)。
- ST 判定用名字前缀(ST/*ST), 不用 stocks.is_st 列 —— 该列从不填充(0/None, 无 1)。
- continue 语义区分: gate_rejections.verdict 三值 skip_already_positioned/skip_pending 视为
  「已覆盖(非错过)」, skip_conflict 单列「跨账户冲突」, 只有 reject 才是真「被闸门拦」。
- 幸存者偏差: 只统计「错过的大涨股」会单边偏向放宽信号; 本模块同时统计「躲过的暴跌股」做对照。
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
from datetime import date
from typing import Optional

from src.utils.config_loader import get_data_dir
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# 涨幅分带阈值
BIG_GAIN_PCT = 5.0    # 大涨(头条口径)
MED_GAIN_PCT = 2.0    # 中等涨幅下限
MIN_AMOUNT = 100_000_000  # 1 亿(流动性下限, 排除小票)

# 当日数据完整度守卫: 低于此视为当日日线未入库(同 get_sector_leaders 的坑)
MIN_DAILY_ROWS = 1000

# 模式分类阈值
OPEN_GAP_RATIO = 1.03   # 竞价高开 ≥3%
CLOSE_GAIN_RATIO = 1.05  # 收盘涨 ≥5%
V_REV_DROP_RATIO = 0.97  # 盘中一度跌超 3%(low vs pre_close)
V_REV_UP_RATIO = 1.02    # 收盘涨 ≥2%

# Piece 3 累积短板排行: 指数衰减率。越小越看重近期(近期 spike 压过历史), 越大越平滑。
# 0.90 = 约 7 天前的权重衰减到 0.90^7≈0.48, 30 天前≈0.04。用户可调, 用回测验证稳定性。
DECAY_RATE = 0.90


def _connect(persist_db=None) -> sqlite3.Connection:
    """默认连**生产库**。`persist_db` 只给测试用：把**写**导向临时库。

    ⚠ 2026-09-18 加（外部状态探针实测发现）：5 个测试**每次 pytest 都在改写生产库**
    2026-08-28 的归因行（`DELETE` + `INSERT` attribution_stats / weakness_ranking_history）。
    断言本身是数据无关的不变量，但**副作用是真实的**：那些历史行从此反映的是
    「最后一次跑测试时的代码」，不再是 PIT 数据 —— 而本项目所有回测都依赖 PIT 正确性。
    读仍走生产（集成测试的本意就是读真实 08-28），**只把写导向临时库**。
    """
    db = persist_db or (get_data_dir() / "database" / "market_data.db")
    return sqlite3.connect(str(db), timeout=10)


def _connect_minute() -> sqlite3.Connection:
    return sqlite3.connect(str(get_data_dir() / "minute_bars.db"), timeout=10)


def _load_chg_at_1430(day: str, codes: list[str]) -> dict:
    """B1 时间窗口对齐: 取每只股 14:30 前最近分钟 bar 的 close(供区分「尾盘拉升」)。

    分钟线在独立库 minute_bars.db。live 表 minute_bars(timestamp='D HH:MM')优先,
    历史回填表 minute_bars_hist(day='D HH:MM:SS')兜底。SQLite 的 GROUP BY + MAX
    返回「最大 timestamp 那行的 close」(SQLite 文档保证的 bare-column 行为)。
    返回 {code: close_at_1430}。
    """
    if not codes:
        return {}
    qmarks = ",".join("?" * len(codes))
    mconn = _connect_minute()
    try:
        # 优先 live 表(含当日)
        rows = mconn.execute(
            f"SELECT code, close, MAX(timestamp) FROM minute_bars "
            f"WHERE code IN ({qmarks}) AND timestamp >= ? AND timestamp <= ? "
            f"GROUP BY code",
            (*codes, f"{day} 09:30", f"{day} 14:30"),
        ).fetchall()
        if not rows:
            # 历史兜底: minute_bars_hist(day 含秒)
            rows = mconn.execute(
                f"SELECT code, close, MAX(day) FROM minute_bars_hist "
                f"WHERE code IN ({qmarks}) AND day >= ? AND day <= ? "
                f"GROUP BY code",
                (*codes, f"{day} 09:30:00", f"{day} 14:30:59"),
            ).fetchall()
        return {str(r[0]): float(r[1]) for r in rows if r[0] and r[1]}
    except Exception as e:
        logger.warning("attribution: minute chg_1430 load failed: %s", e)
        return {}
    finally:
        mconn.close()


_UNATTRIBUTABLE_PATH = pathlib.Path(__file__).with_name("unattributable_days.json")


def unattributable_windows(target_date: str) -> list:
    """⭐ 返回该日【已知不可归因】的窗口（⚠ 读到就返回，⛔ 不抛 —— 归因不该因它挂掉）。

    出处 = `src/agent/unattributable_days.json`（⭐ 账本 `#139` 判据②要的那份**机器可读清单**）·
    ⚠ 粒度为**时间窗**，⛔ 不是「整天」（该文件 `_units_note` 逐字）。
    """
    try:
        data = json.loads(_UNATTRIBUTABLE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):                       # noqa: BLE001
        logger.warning("不可归因清单读不到/坏了 ⇒ ⚠ **本次按【没有清单】处理**（⛔ 这是降级，不是「没有不可归因日」）")
        return []
    return [w for w in (data.get("windows") or []) if w.get("date") == target_date]


def _has_complete_daily_data(conn: sqlite3.Connection, target_date: str) -> bool:
    """⭐ 该日能否参与归因 —— ⚠ 除「日线够不够」外，**还要看它是不是【已知不可归因】**。

    ⭐ 2026-09-30（账本 `#139` 判据②的消费方）：命中不可归因窗口 ⇒ 返回 `False`
      （⚠ 调用方 `:224`/`:385` 就会跳过该日）· ⭐ 并**出声**（⛔ 不静默跳过 ——
      本仓明训「静默失败与正常不可区分」）✓
    """
    hits = unattributable_windows(target_date)
    if hits:
        logger.warning(
            "归因跳过 %s：⚠ 该日有【已知不可归因】窗口 %s（出处 %s）⇒ 参与统计会把"
            "「被有意删掉的行」当成「本来就没有」",
            target_date,
            " · ".join("%s/%s(%s)" % (w.get("table"), w.get("like"), w.get("scope")) for w in hits),
            " · ".join(sorted({str(w.get("source")) for w in hits})),
        )
        return False
    n = conn.execute(
        "SELECT COUNT(*) FROM stock_daily WHERE date=? AND close>0",
        (target_date,),
    ).fetchone()[0]
    return n >= MIN_DAILY_ROWS


def _is_st_name(name: str) -> bool:
    """ST 判定用名字前缀(权威), 不用 stocks.is_st 列(从不填充)。"""
    if not name:
        return False
    return name.startswith("ST") or name.startswith("*ST") or name.startswith("SST")


def _is_beijing_exchange(code: str) -> bool:
    """北交所: 8xxxxx(83/87/88/92) 或 4xxxxx(43)。这些本该在宇宙但历史上靠 bug 排除。"""
    return len(code) == 6 and (code[0] in ("4", "8") or code[:2] == "92")


def _classify_pattern(open_: float, low: float, close: float, pre_close: float) -> str:
    """模式分类: 先跌后涨 / 竞价强势 / 通用大涨。"""
    if pre_close <= 0:
        return "generic"
    if low / pre_close <= V_REV_DROP_RATIO and close / pre_close >= V_REV_UP_RATIO:
        return "v_reversal"          # 盘中深跌尾盘拉回(动量信号结构性盲区)
    if open_ / pre_close >= OPEN_GAP_RATIO and close / pre_close >= CLOSE_GAIN_RATIO:
        return "open_gap_strong"     # 竞价高开全天强势(系统盘前无信号, 天然慢半拍)
    return "generic"


def _portfolio_id(conn: sqlite3.Connection, name: Optional[str]) -> Optional[int]:
    if not name:
        return None
    r = conn.execute("SELECT id FROM sim_portfolios WHERE name=?", (name,)).fetchone()
    return int(r[0]) if r else None


def _bought_symbols(conn: sqlite3.Connection, day: str, pid: Optional[int]) -> set:
    if pid is None:
        return set(r[0] for r in conn.execute(
            "SELECT DISTINCT symbol FROM sim_trades "
            "WHERE substr(executed_at,1,10)=? AND direction='BUY'", (day,)))
    return set(r[0] for r in conn.execute(
        "SELECT DISTINCT symbol FROM sim_trades "
        "WHERE substr(executed_at,1,10)=? AND direction='BUY' AND portfolio_id=?",
        (day, pid)))


def _signaled_symbols(conn: sqlite3.Connection, day: str, portfolio: Optional[str]) -> set:
    if portfolio:
        return set(r[0] for r in conn.execute(
            "SELECT DISTINCT symbol FROM pre_gate_signals "
            "WHERE date=? AND signal_type='BUY' AND portfolio=?", (day, portfolio)))
    return set(r[0] for r in conn.execute(
        "SELECT DISTINCT symbol FROM pre_gate_signals "
        "WHERE date=? AND signal_type='BUY'", (day,)))


def _gated_symbols(conn: sqlite3.Connection, day: str, portfolio: Optional[str]):
    """返回 (rejected, covered, conflicted) 三组, 区分 continue 语义(用户反馈第3条)。"""
    rejected: dict[str, list[str]] = {}
    covered: set[str] = set()
    conflicted: dict[str, list[str]] = {}
    if portfolio:
        rows = conn.execute(
            "SELECT DISTINCT symbol, gate, verdict FROM gate_rejections "
            "WHERE date=? AND signal_type='BUY' AND portfolio=?", (day, portfolio))
    else:
        rows = conn.execute(
            "SELECT DISTINCT symbol, gate, verdict FROM gate_rejections "
            "WHERE date=? AND signal_type='BUY'", (day,))
    for sym, gate, verdict in rows:
        if verdict == "reject":
            rejected.setdefault(sym, []).append(gate)
        elif verdict in ("skip_already_positioned", "skip_pending"):
            covered.add(sym)
        elif verdict == "skip_conflict":
            conflicted.setdefault(sym, []).append(gate)
    return rejected, covered, conflicted


def analyze_missed_winners(target_date: date, portfolio: Optional[str] = None,
                           persist_db=None) -> dict:
    """识别当日涨幅 ≥2% 但系统未买的股, 归因到四级 + 模式 + 相对板块超额。

    Args:
        target_date: 归因日。
        portfolio: None=合并双账户; "main_paper"=猎豹; "portfolio_2"=鳄鱼。

    Returns:
        dict: guarded / n_missed / n_big / n_medium / n_bought / n_covered /
              n_universe_excluded / patterns / by_dimension / by_gate / top_misses。
    """
    day = target_date.isoformat()
    empty = {
        "guarded": False, "n_missed": 0, "n_big": 0, "n_medium": 0,
        "n_bought": 0, "n_covered": 0, "n_universe_excluded": 0,
        "n_tail_spike": 0,
        "patterns": {}, "by_dimension": {}, "by_gate": {}, "by_execution": {},
        "top_misses": [],
    }
    try:
        conn = _connect()
    except Exception as e:
        logger.warning("attribution: db connect failed: %s", e)
        return empty

    try:
        if not _has_complete_daily_data(conn, day):
            logger.info("attribution: 当日日线未入库(<%d), 跳过归因", MIN_DAILY_ROWS)
            return empty

        pid = _portfolio_id(conn, portfolio)
        bought = _bought_symbols(conn, day, pid)
        signaled = _signaled_symbols(conn, day, portfolio)
        rejected, covered, conflicted = _gated_symbols(conn, day, portfolio)

        # 板块平均涨幅(申万一级), 供相对板块超额(账户无关)
        sector_avg: dict[str, float] = {}
        for sec, avg in conn.execute(
            "SELECT s.industry_sw_l1, AVG(sd.change_pct) FROM stock_daily sd "
            "JOIN stocks s ON s.code=sd.code "
            "WHERE sd.date=? AND sd.change_pct IS NOT NULL AND s.industry_sw_l1 IS NOT NULL "
            "GROUP BY s.industry_sw_l1",
            (day,),
        ):
            sector_avg[sec] = avg or 0.0

        # 大涨股池(含 ST/退市/北交, 用于区分「宇宙外正确排除」vs「真错过」)
        rows = conn.execute(
            "SELECT sd.code, s.name, sd.change_pct, sd.open, sd.low, sd.close, "
            "       sd.pre_close, s.is_st, s.delist_date, s.industry_sw_l1 "
            "FROM stock_daily sd JOIN stocks s ON s.code=sd.code "
            "WHERE sd.date=? AND sd.close>0 AND sd.pre_close>0 "
            "  AND sd.change_pct>=? AND sd.amount>=? "
            "ORDER BY sd.change_pct DESC",
            (day, MED_GAIN_PCT, MIN_AMOUNT),
        ).fetchall()
    except Exception as e:
        logger.warning("attribution: query failed: %s", e)
        conn.close()
        return empty

    # B1 时间窗口对齐: 14:30 时点涨幅(分钟线), 区分「尾盘拉升」非系统性错过
    gainer_codes = [str(r[0]) for r in rows]
    chg_1430_map = _load_chg_at_1430(day, gainer_codes)

    by_dimension: dict[str, int] = {}
    by_gate: dict[str, int] = {}
    by_execution: dict[str, int] = {}
    patterns: dict[str, int] = {}
    n_missed = 0
    n_big = 0
    n_medium = 0
    n_bought = 0
    n_covered = 0
    n_universe_excluded = 0
    n_tail_spike = 0
    top_misses: list[dict] = []

    for code, name, chg, open_, low, close, pre_close, is_st, delist_date, ind in rows:
        code = str(code)
        name = name or ""
        chg = float(chg or 0)
        pattern = _classify_pattern(float(open_ or 0), float(low or 0),
                                    float(close or 0), float(pre_close or 0))

        # ④ 宇宙外: ST(名字前缀) / 退市 / 北交所 → 不追涨(正确排除), 不计为「错过」
        if _is_st_name(name) or delist_date or _is_beijing_exchange(code):
            n_universe_excluded += 1
            continue

        # ① 已成交
        if code in bought:
            n_bought += 1
            continue

        # ①b 已覆盖(已持有/已挂单)
        if code in covered:
            n_covered += 1
            continue

        # 相对板块超额
        excess = chg - (sector_avg.get(ind, 0.0) if ind else 0.0)

        # ② / ②b / ③ 归因
        # 高#1 修: ②b「截断/跨账户冲突」不是闸门拒绝, 单列 execution 维度;
        # by_gate 只留 verdict=reject 的真闸门拦截。
        #
        # #61 修(09-18): **先判闸门** —— `signaled` 取自 `pre_gate_signals`, 而被生死簿
        # 拦掉的 BUY **不在**该表里(实测 09-07~09-16 猎豹 836/836 全不在)。若先判
        # `code in signaled`, 这些单会落进最后的 `else: 无信号`, 把「被闸门拦」误报成
        # 「没信号」—— 实测 8 天 gate=0 / execution=0 / signal=4928(100%), 两根分支全是死代码,
        # 学习层因此连续 3 周给出相反建议(「放松买入阈值」, 实际该查闸门)并被喂给 LLM。
        if code in rejected:
            detail = "+".join(rejected[code])
            dim = "gate"
            by_gate[detail] = by_gate.get(detail, 0) + 1
        elif code in signaled:
            detail = "跨账户冲突(对冲保护)" if code in conflicted else "信号未进前3执行(截断)"
            dim = "execution"
            by_execution[detail] = by_execution.get(detail, 0) + 1
        else:
            dim = "signal"  # V3 再细分为 model/data/timing
            detail = "无信号"

        by_dimension[dim] = by_dimension.get(dim, 0) + 1
        patterns[pattern] = patterns.get(pattern, 0) + 1
        n_missed += 1
        if chg >= BIG_GAIN_PCT:
            n_big += 1
        else:
            n_medium += 1

        # B1 尾盘拉升判定: 14:30 时点涨幅 < 2%(收盘才 ≥2%) → 尾盘拉升, 非系统性错过
        close_1430 = chg_1430_map.get(code)
        chg_1430 = None
        tail_spike = False
        if close_1430 and pre_close:
            chg_1430 = round((float(close_1430) / float(pre_close) - 1.0) * 100.0, 1)
            tail_spike = chg_1430 < MED_GAIN_PCT
        if tail_spike:
            n_tail_spike += 1

        top_misses.append({
            "symbol": code, "name": name, "chg": round(chg, 1),
            "chg_1430": chg_1430, "tail_spike": tail_spike,
            "pattern": pattern, "dimension": dim, "detail": detail,
            "excess_vs_sector": round(excess, 1),
        })

    conn.close()
    top_misses = top_misses[:15]  # 简报只列前 15(按 chg desc, 实践上都是 big)

    # 落库 attribution_stats(DELETE 当日 + INSERT 幂等, 供 Piece 3 累积短板排行)
    try:
        _persist_stats(day, portfolio, by_dimension, patterns, by_gate, by_execution,
                       n_universe_excluded, n_covered, n_big, n_medium, n_missed,
                       persist_db=persist_db)
    except Exception as e:
        logger.warning("attribution: persist stats failed: %s", e)

    return {
        "guarded": True,
        "n_missed": n_missed,
        "n_big": n_big,
        "n_medium": n_medium,
        "n_bought": n_bought,
        "n_covered": n_covered,
        "n_universe_excluded": n_universe_excluded,
        "n_tail_spike": n_tail_spike,
        "patterns": patterns,
        "by_dimension": by_dimension,
        "by_gate": by_gate,
        "by_execution": by_execution,
        "top_misses": top_misses,
    }


def analyze_avoided_losers(target_date: date, portfolio: Optional[str] = None) -> dict:
    """识别「躲过的暴跌股」, 做幸存者偏差对照(只统计大涨会单边偏向放宽信号)。"""
    day = target_date.isoformat()
    empty = {"guarded": False, "n_losers": 0, "n_bought_losers": 0, "n_avoided": 0}
    try:
        conn = _connect()
    except Exception as e:
        logger.warning("attribution: db connect failed (losers): %s", e)
        return empty
    try:
        if not _has_complete_daily_data(conn, day):
            return empty
        pid = _portfolio_id(conn, portfolio)
        bought = _bought_symbols(conn, day, pid)
        rows = conn.execute(
            "SELECT sd.code, s.name, s.delist_date "
            "FROM stock_daily sd JOIN stocks s ON s.code=sd.code "
            "WHERE sd.date=? AND sd.close>0 AND sd.pre_close>0 "
            "  AND sd.change_pct<=? AND sd.amount>=?",
            (day, -BIG_GAIN_PCT, MIN_AMOUNT),
        ).fetchall()
    except Exception as e:
        logger.warning("attribution: losers query failed: %s", e)
        conn.close()
        return empty

    n_bought = 0
    n_losers = 0
    for code, name, delist_date in rows:
        code = str(code)
        if _is_st_name(name or "") or delist_date or _is_beijing_exchange(code):
            continue
        n_losers += 1
        if code in bought:
            n_bought += 1
    conn.close()
    return {
        "guarded": True,
        "n_losers": n_losers,
        "n_bought_losers": n_bought,
        "n_avoided": n_losers - n_bought,
    }


# ---------------------------------------------------------------------------
# B2 短板→建议映射层: 把归因计数映射成可行动建议, 驱动信号/闸门参数调整
# ---------------------------------------------------------------------------

_GATE_HINTS: dict[str, str] = {
    "chase_filter": "追涨过滤器: 核对多日动量/逆势反弹阈值是否过严",
    "industry_concentration": "行业集中度上限: 单一板块过热时错失其他板块机会",
    "max_single": "单票仓位上限: 资金利用率瓶颈",
    "invested_limit": "总投资上限: 满仓后新信号被拦",
    "goal_ledger": "Goal账本(止盈/风控): 检查是否过于保守",
    "insufficient_cash": "现金不足: 属资金分配而非信号问题",
    "blacklist": "黑名单: 检查是否误杀",
    "conflicting_order": "跨账户冲突: 对冲保护, 非错过",
}

_EXECUTION_HINTS: dict[str, str] = {
    "信号未进前3执行(截断)": "top-3 执行上限截断(每次只执行前3信号, 尾部信号永不成交)",
    "跨账户冲突(对冲保护)": "跨账户冲突对冲保护(信号被对冲规则移除, 非错过)",
}

_PATTERN_HINTS: dict[str, str] = {
    "v_reversal": "盘中深跌尾盘拉回是动量信号的结构性盲区 → 考虑加逆势反弹/低吸信号",
    "open_gap_strong": "竞价高开全天强势是系统慢半拍(盘前无信号) → 考虑加竞价高开信号",
}


def suggest_actions(result: dict) -> list[dict]:
    """B2 短板→建议映射: 把归因计数映射成可行动建议, 驱动信号/闸门参数调整。

    确定性规则(不依赖 LLM)。返回 list[dict], 每项 {weakness, suggestion, priority, evidence}。
    priority: high/medium/low; evidence = 触发建议的具体数字(供人工/LLM 复核)。
    """
    actions: list[dict] = []
    n_missed = result.get("n_missed", 0) or 0
    if n_missed == 0:
        return actions
    by_dim = result.get("by_dimension", {})
    n_signal = by_dim.get("signal", 0)
    n_gate = by_dim.get("gate", 0)
    n_exec = by_dim.get("execution", 0)
    patterns = result.get("patterns", {})
    by_gate = result.get("by_gate", {})
    by_exec = result.get("by_execution", {})
    n_tail = result.get("n_tail_spike", 0)

    # 1. 无信号是最大漏损(结构性: 模型/信号源缺失, 而非闸门太严)
    if n_signal >= n_missed * 0.6:
        sub = [
            _PATTERN_HINTS[p]
            for p, cnt in patterns.items() if p in _PATTERN_HINTS and cnt >= 5
        ]
        actions.append({
            "weakness": "无信号占大头",
            "suggestion": "无信号占比过高 → 优先查动量买入阈值是否过严, 或缺失信号源"
                          + (("; " + "; ".join(sub)) if sub else ""),
            "priority": "high",
            "evidence": f"无信号 {n_signal}/{n_missed}",
        })

    # 2a. 信号被闸门拦截(verdict=reject, 真闸门)
    if n_gate > 0:
        top_gate = max(by_gate.items(), key=lambda kv: kv[1])[0] if by_gate else ""
        hint = _GATE_HINTS.get(top_gate, f"核对「{top_gate}」参数是否过严")
        actions.append({
            "weakness": "信号被闸门拦",
            "suggestion": f"gate 维度 {n_gate} 只, 最大项「{top_gate}」→ {hint}",
            "priority": "high" if n_gate >= n_missed * 0.5 else "medium",
            "evidence": f"gate {n_gate}/{n_missed}, top={top_gate}({by_gate.get(top_gate)})",
        })

    # 2b. 信号未执行(截断/跨账户冲突, 执行层而非闸门)
    if n_exec > 0:
        top_exec = max(by_exec.items(), key=lambda kv: kv[1])[0] if by_exec else ""
        hint = _EXECUTION_HINTS.get(top_exec, f"核对「{top_exec}」")
        actions.append({
            "weakness": "信号未执行(截断/冲突)",
            "suggestion": f"execution 维度 {n_exec} 只, 最大项「{top_exec}」→ {hint}",
            "priority": "high" if n_exec >= n_missed * 0.5 else "medium",
            "evidence": f"execution {n_exec}/{n_missed}, top={top_exec}({by_exec.get(top_exec)})",
        })

    # 3. 尾盘拉升(非系统性错过, 反幸存者偏差)
    if n_tail >= n_missed * 0.2:
        actions.append({
            "weakness": "尾盘拉升占比高",
            "suggestion": f"尾盘拉升 {n_tail} 只(14:30 前未到 +2%), 属非系统性错过, 勿据此放宽信号",
            "priority": "low",
            "evidence": f"tail_spike {n_tail}/{n_missed}",
        })

    return actions


def _persist_stats(day: str, portfolio: Optional[str], by_dimension: dict, patterns: dict,
                   by_gate: dict, by_execution: dict, n_universe_excluded: int,
                   n_covered: int, n_big: int, n_medium: int, n_missed: int,
                   persist_db=None) -> None:
    """落库当日归因计数(DELETE 当日 + INSERT 幂等), 供 Piece 3 读最近 N 天做短板排行。

    账户分离: portfolio 并入 detail 维度无关, 而是单独 scenario 前缀(如
    missed_winner.main_paper / missed_winner.portfolio_2), 或空=合并。
    gate 维度 detail 存**原始闸门名**(与 gate_rejections.gate 同规范), 不加 "gate." 前缀。
    """
    acct = portfolio or "all"
    conn = _connect(persist_db)
    try:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS attribution_stats ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT,"
            "date TEXT NOT NULL,"
            "dimension TEXT NOT NULL,"
            "scenario TEXT NOT NULL,"
            "detail TEXT NOT NULL DEFAULT '',"
            "count INTEGER NOT NULL DEFAULT 1,"
            "UNIQUE(date, dimension, scenario, detail))"
        )
        # 用 scenario 编码账户: missed_winner.<acct>(acct=all/main_paper/portfolio_2)
        sc = f"missed_winner.{acct}"
        conn.execute("DELETE FROM attribution_stats WHERE date=? AND scenario=?", (day, sc))
        insert = (
            "INSERT INTO attribution_stats (date, dimension, scenario, detail, count) "
            "VALUES(?,?,?,?,?)"
        )
        rows = []
        for dim, cnt in by_dimension.items():
            rows.append((day, dim, sc, "", cnt))
        for pat, cnt in patterns.items():
            # ⭐ 2026-10-06（账本 `215`）：`patterns` 是**形态**分区（对每只卖飞股各加 1），
            #   与 `by_dimension` 的**原因**分区是**同一批卖飞股的两个不同总体**
            #   —— 实测 2026-09-30：`by_dimension['signal']`=464（只有「无信号」那一支）
            #   而 `patterns` 合计=529（整个卖飞集）⇒ 两者原本都写在 `dimension='signal'`
            #   下 ⇒ **同一个标签里混了两个总体**（读者按 dim 聚合就会把 464 和 529 相加）。
            #   ⇒ 形态分区改用**它自己的 dimension 名**（读者对历史行做归一，见
            #   `cumulative_weaknesses`）。
            rows.append((day, "pattern", sc, f"pattern.{pat}", cnt))
        for gate, cnt in by_gate.items():
            rows.append((day, "gate", sc, gate, cnt))
        for exe, cnt in by_execution.items():
            rows.append((day, "execution", sc, exe, cnt))
        if n_universe_excluded:
            rows.append((day, "universe", sc, "excluded_gainer", n_universe_excluded))
        if n_covered:
            rows.append((day, "_covered", sc, "", n_covered))
        if n_big:
            rows.append((day, "_band", sc, "big", n_big))
        if n_medium:
            rows.append((day, "_band", sc, "medium", n_medium))
        if n_missed:
            rows.append((day, "_total", sc, "", n_missed))
        if rows:
            conn.executemany(insert, rows)
            conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Piece 3 累积短板排行: 读 attribution_stats 最近 N 天, 指数衰减 + confidence 降权
# ---------------------------------------------------------------------------

_WEAK_LABELS: dict[tuple[str, str], str] = {
    ("signal", ""): "无信号(模型/信号源缺失)",
    # ⭐ 2026-10-06（账本 `215`）：形态分区有自己的 dimension 名 `pattern`；
    #   ⚠ 旧键 `("signal", "pattern.x")` **不删** —— 历史库里的老行仍是那个形状，
    #   任何按老形状直接调 `_weak_label` 的调用者仍要拿到中文标签（见 `_weak_label` 的兜底）。
    ("pattern", "pattern.v_reversal"): "先跌后涨v_reversal(动量盲区)",
    ("pattern", "pattern.open_gap_strong"): "竞价高开open_gap_strong(盘前慢半拍)",
    ("signal", "pattern.v_reversal"): "先跌后涨v_reversal(动量盲区)",
    ("signal", "pattern.open_gap_strong"): "竞价高开open_gap_strong(盘前慢半拍)",
    ("gate", ""): "被闸门拦(合计)",
    ("execution", "信号未进前3执行(截断)"): "top-3执行上限截断(尾部信号永不成交)",
    ("execution", "跨账户冲突(对冲保护)"): "跨账户冲突(对冲保护)",
}


def _weak_label(dimension: str, detail: str) -> str:
    key = (dimension, detail)
    if key in _WEAK_LABELS:
        return _WEAK_LABELS[key]
    if dimension == "gate":
        return f"闸门:{detail}"  # detail 已是原始闸门名(与 gate_rejections.gate 同规范)
    if dimension == "execution":
        return f"执行:{detail}"
    if detail.startswith("pattern."):
        # ⚠ 兜底：**老行**（`dimension='signal'` + `pattern.*`）与新行（`dimension='pattern'`）
        #   都落在这里 ⇒ 两代数据的标签逐字相同（⛔ 不让口径切换改变对外文案）。
        return f"模式:{detail[len('pattern.'):]}"
    return f"{dimension}:{detail or '合计'}"


def cumulative_weaknesses(target_date: date, days: int = 7, acct: str = "main_paper",
                          decay: float = DECAY_RATE, db=None) -> list[dict]:
    """Piece 3: 累积短板排行。读 attribution_stats 最近 `days` 天, 指数衰减加权,
    按 confidence 降权排序。

    分数定义:
      decayed_count = Σ count[d] * decay^age[d]   (age = 距 target_date 的天数, 越近越重)
      consistency   = days_seen / days_available   (出现天数 / 有归因数据的天数)
      score         = decayed_count * consistency  (confidence 降权: 一次性 spike 被压)

    只排「短板」维度(signal/pattern/gate/execution), 排除记账维度(_band/_total/_covered/universe)、
    gate/execution 合计(detail='', 与具体闸门/执行项重复)、pattern.generic(残差不可行动)。

    ⭐ 2026-10-06（账本 `215`）：`pattern` 是**形态**分区(对每只卖飞股各 +1)，与
    `signal` 的**原因**分区是**同一批卖飞股的两个不同总体**（实测 2026-09-30：
    `signal` 合计 464 = 只有「无信号」那一支；形态合计 529 = 整个卖飞集）。
    原本两者都写在 `dimension='signal'` 下 ⇒ 按 dim 聚合会把两个总体相加。
    ⇒ 写端改用 `dimension='pattern'`；读端把**历史行**（老形状）归一后再分桶，
    两代数据对外标签逐字相同（`_weak_label` 的 `pattern.` 兜底）。

    7/30 天双排行由 days=7 / days=30 两次调用实现, 见 rank_weaknesses。

    Returns:
        list[dict] 按 score 降序, 每项 {weak, dimension, detail, score, decayed_count,
        days_seen, consistency, recent_count}。
    """
    from datetime import timedelta

    acct = acct or "all"
    sc = f"missed_winner.{acct}"
    start = (target_date - timedelta(days=days - 1)).isoformat()
    end = target_date.isoformat()

    conn = _connect(db)
    try:
        rows = conn.execute(
            "SELECT date, dimension, detail, count FROM attribution_stats "
            "WHERE scenario=? AND date BETWEEN ? AND ?",
            (sc, start, end),
        ).fetchall()
    except Exception as e:
        logger.warning("attribution: cumulative_weaknesses query failed: %s", e)
        rows = []
    finally:
        conn.close()

    if not rows:
        return []

    # 只留可行动的短板桶: signal 总(无信号) + 形态分区(去 generic) + gate 具体闸门(去合计)
    # + execution(截断/跨账户冲突)。gate detail 已是原始闸门名, 不再带 "gate." 前缀。
    kept = []
    for d, dim, detail, cnt in rows:
        # ⭐ 2026-10-06（账本 `215`）**读侧归一**：老行把形态分区写在 `dimension='signal'`
        #   下（与「无信号」那个**不同总体**撞在同一标签）⇒ 这里把**历史行**归一成
        #   `pattern` 后再分桶，⛔ 不动库、⛔ 不改老行的明文（只改读法）。
        if dim == "signal" and isinstance(detail, str) and detail.startswith("pattern."):
            dim = "pattern"
        if dim == "signal" and detail == "":
            kept.append((d, dim, detail, cnt))
        elif dim == "pattern" and detail in (
                "pattern.v_reversal", "pattern.open_gap_strong"):
            kept.append((d, dim, detail, cnt))
        elif dim == "gate" and detail != "":
            kept.append((d, dim, detail, cnt))
        elif dim == "execution" and detail != "":
            kept.append((d, dim, detail, cnt))
    rows = kept
    if not rows:
        return []

    days_available = len({r[0] for r in rows})
    buckets: dict[tuple[str, str], dict] = {}
    for d, dim, detail, cnt in rows:
        age = (target_date - date.fromisoformat(d)).days
        w = decay ** age
        b = buckets.setdefault((dim, detail), {"decayed": 0.0, "days": set(), "recent": 0})
        b["decayed"] += (cnt or 0) * w
        b["days"].add(d)
        if d == end:
            b["recent"] = cnt or 0

    out = []
    for (dim, detail), b in buckets.items():
        days_seen = len(b["days"])
        consistency = days_seen / max(1, days_available)
        out.append({
            "weak": _weak_label(dim, detail),
            "dimension": dim,
            "detail": detail,
            "score": round(b["decayed"] * consistency, 2),
            "decayed_count": round(b["decayed"], 2),
            "days_seen": days_seen,
            "consistency": round(consistency, 3),
            "recent_count": b["recent"],
        })
    out.sort(key=lambda x: x["score"], reverse=True)
    return out


def rank_weaknesses(target_date: date, acct: str = "main_paper") -> dict:
    """Piece 3 双排行: 7 天与 30 天各一份(供简报/LLM 合成)。"""
    return {
        "7d": cumulative_weaknesses(target_date, days=7, acct=acct),
        "30d": cumulative_weaknesses(target_date, days=30, acct=acct),
    }


def snapshot_ranking(target_date: date, acct: str = "main_paper", days: int = 7,
                     top_n: int = 10, persist_db=None) -> int:
    """Piece 3 排名历史快照: 把每日累积短板排行前 top_n 写入历史表, 供「看趋势」。

    现 B5 只把榜首一条写进 agent_memories(无历史), 本函数补一张可跨日查询的排名表,
    避免「今天榜首是什么」随记忆漂移丢失。DELETE 当日 + INSERT 幂等。返回写入行数。
    """
    ranking = cumulative_weaknesses(target_date, days=days, acct=acct)[:top_n]
    acct = acct or "all"
    day = target_date.isoformat()
    conn = _connect(persist_db)
    try:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS weakness_ranking_history ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT,"
            "date TEXT NOT NULL,"
            "acct TEXT NOT NULL,"
            "rank INTEGER NOT NULL,"
            "weak TEXT NOT NULL,"
            "dimension TEXT NOT NULL,"
            "detail TEXT NOT NULL DEFAULT '',"
            "score REAL,"
            "UNIQUE(date, acct, rank))"
        )
        conn.execute(
            "DELETE FROM weakness_ranking_history WHERE date=? AND acct=?", (day, acct))
        if ranking:
            conn.executemany(
                "INSERT INTO weakness_ranking_history "
                "(date, acct, rank, weak, dimension, detail, score) VALUES(?,?,?,?,?,?,?)",
                [(day, acct, i + 1, e["weak"], e["dimension"], e["detail"], e["score"])
                 for i, e in enumerate(ranking)],
            )
            conn.commit()
    finally:
        conn.close()
    return len(ranking)


# ---------------------------------------------------------------------------
# Piece 4 LLM 合成: 确定性归因结果喂 LLM 写文字(不让 LLM 凭空归因)
# ---------------------------------------------------------------------------

_REVIEW_SYSTEM = (
    "你是A股纸面交易系统的复盘助手。下面是已由确定性规则计算好的归因数据, "
    "不是让你重新分析, 你的唯一任务是用自然语言把它总结成复盘结论。"
    "严格规则: (1) 只用给定数字, 禁止编造或补充任何未提供的数字/原因; "
    "(2) 不评价具体个股, 不预测市场走势; (3) 3-5 句中文, 结尾一句可行动的下一步; "
    "(4) 某账户数据缺失就跳过该账户, 不要凭空补。"
)


def _build_review_context(target_date: date, attribution: dict) -> str:
    """把确定性归因结果压成一段纯数字上下文(供 LLM, 防幻觉: 只喂数字不喂原始行情)。"""
    parts = []
    for acct, label in (("main_paper", "猎豹"), ("portfolio_2", "鳄鱼")):
        w = attribution.get(acct)
        if not w or not w.get("guarded"):
            continue
        losers = w.get("losers", {}) or {}
        top7 = cumulative_weaknesses(target_date, days=7, acct=acct)
        top7_str = top7[0]["weak"] if top7 else "无"
        acts = suggest_actions(w)
        act_str = acts[0]["suggestion"] if acts else "无"
        parts.append(
            f"{label}({acct}): 错过 {w['n_missed']} 只"
            f"(大涨 {w['n_big']}/中等 {w['n_medium']}/尾盘拉升 {w['n_tail_spike']}), "
            f"无信号 {w['by_dimension'].get('signal', 0)} / "
            f"被闸门拦 {w['by_dimension'].get('gate', 0)} / "
            f"未执行 {w['by_dimension'].get('execution', 0)}; "
            f"躲过暴跌 {losers.get('n_avoided', 0)}; "
            f"累计短板7日: {top7_str}; 建议: {act_str}"
        )
    return "\n".join(parts)


def _deterministic_template(target_date: date, attribution: dict) -> str:
    """确定性模板兜底(LLM 失败或数字校验不过时): 纯拼真实数字, 不可能编造。"""
    lines = [f"交易日 {target_date} 盘后归因:"]
    for acct, label in (("main_paper", "猎豹"), ("portfolio_2", "鳄鱼")):
        w = attribution.get(acct)
        if not w or not w.get("guarded"):
            continue
        losers = w.get("losers", {}) or {}
        lines.append(
            f"{label}: 错过 {w['n_missed']} 只(大涨 {w['n_big']} / 中等 {w['n_medium']} / "
            f"尾盘拉升 {w['n_tail_spike']}); "
            f"无信号 {w['by_dimension'].get('signal', 0)}, "
            f"被闸门拦 {w['by_dimension'].get('gate', 0)}, "
            f"未执行 {w['by_dimension'].get('execution', 0)}; "
            f"躲过暴跌 {losers.get('n_avoided', 0)}。"
        )
    return "\n".join(lines)


def _validate_review(text: str, data_block: str, target_date: date) -> bool:
    """数字校验兜底(用户反馈: LLM 输出可能编数字, 偏差过大时回退模板)。

    规则: 输出里 >=100 的整数必须来自归因上下文真值(或年份), 否则判为幻觉。
    阈值取 100 是为了避开「14:30」「top-3」「7日」「百分比」这类小数字与日期(月/日),
    只抓「凭空捏造的大计数」—— 那才是最有杀伤力的幻觉。
    """
    import re

    if not text or len(text.strip()) < 10:
        return False
    allowed = {int(m) for m in re.findall(r"\d+", data_block)}
    allowed.add(target_date.year)
    for m in re.findall(r"\d+", text):
        if int(m) >= 100 and int(m) not in allowed:
            return False
    return True


def synthesize_review(target_date: date, attribution: dict, llm) -> str:
    """Piece 4: 确定性归因结果喂 LLM 写复盘文字(不让 LLM 凭空归因)。

    Args:
        target_date: 归因日。
        attribution: {acct: analyze_missed_winners 结果 + 'losers' 键} 的字典。
        llm: 已注入的 LLM 客户端(有 .chat(prompt=, system=, ...) 方法), 便于测试用 mock。

    Returns:
        中文复盘结论文本。LLM 失败或数字校验不过(幻觉)时回退到确定性模板(仍非空),
        保证复盘结论永远可用且不编数字。
    """
    data_block = _build_review_context(target_date, attribution)
    if not data_block:
        return ""
    prompt = f"交易日 {target_date}。归因数据:\n{data_block}\n\n请写复盘结论。"
    try:
        text = llm.chat(prompt=prompt, system=_REVIEW_SYSTEM, max_tokens=600, temperature=0.3,
                        task="attribution")   # 账本 A131：落 llm_calls.task（⛔ 不改路由/模型/成本）
    except Exception as e:
        logger.warning("attribution: synthesize_review LLM failed: %s", e)
        text = ""
    if not text or not _validate_review(text, data_block, target_date):
        if text:
            logger.warning("attribution: LLM 输出数字校验失败(疑似幻觉), 回退确定性模板")
        return _deterministic_template(target_date, attribution)
    return text
