"""执行账本 (ExecutionLedger) — 执行轨的极简确定性账本引擎。09-05 用户定稿。

为什么不是 PaperBroker 的克隆:
  研究轨靠「信号触发」交易, 执行轨靠「日历触发」交易。执行轨只做确定性动作
  (打新/逆回购/红利底仓/现金管理), 不需要因子/策略/投票/LLM。用研究系统的
  复杂度做执行验证是又一次「第10层基础设施」浪费 (见 [[finagent-real-trading-gap]])。

本模块是字段极简、约束硬断言的账本:
  现金(可用) + 冻结(打新冻结/逆回购未到期) + 持仓(股数/可卖股数/成本) + 委托记录。

设计三原则 (用户 09-05 定稿):
  1. 模拟真实券商账户的全部确定性约束, 作为硬断言 —— 违反即 REJECTED 报错。
  2. 时间驱动(日历), 非事件驱动(信号)。
  3. 输出「可人工复制的真金指令」日报 —— 未来合规通道可直接复用同一套指令。

A股规则 (合规铁律, 逐条):
  - 整手: 主板/创业板 100 股整数倍; 科创板 688 最低 200 股后 **1 股递增**;
    北交所 8/4/9 最低 100 股后 **1 股递增**。单一事实源 = ``constraints.get_board_lot_rule``。
    ⚠ 2026-11-07 账本 `957`: 原文写「简化按 200 整数倍, 实际可 1 股递增」—— 那个简化已撤,
    因为它的代价是实测出来的两道: (a) 688/北交所下单股数被砍到整百 (432 组里 36.3% 不同,
    中位少买 4.1%、最多少买 66.5%), (b) ``record_fill(BUY)`` 会把券商**合法**成交
    (688 的 350 股 / 北交所的 150 股) 硬拒 ⇒ 记不进账。
  - T+1: 当日买入当日不可卖(available_qty); 卖出资金 T 日可用(可再买入/逆回购),
    T+1 才可取(执行账本永不提现, 故「可取」不建模, 单一 cash(可用)+frozen 即可)。
  - 税费: 复用 fee_calculator(佣金0.025%min5 + 印花税0.05%仅卖 + 过户费0.001%沪深)。
  - 除权除息: 复用 corporate_action.fetch_implemented_dividends(分红入现金/送转调股数);
    现金分红按持股时长征股息红利差别化税(≤1月20% / 1月-1年10% / >1年0%)。
  - 逆回购: 到期日精确到自然日(由调用方传入 maturity); 起点 沪深统一 1000 元(已核对,
    上交所 2022-05-16 起由 10 万降至 1000)。
  - 打新: 沪深=市值配售(不冻结) / 北交所=全额冻结资金 (Phase 2)。
  - 涨跌停: 买入价≥涨停价买不进 / 卖出价≤跌停价卖不出 (复用 constraints, 前收取 stock_daily)。

用法:
  python -m src.simulation.execution_ledger --init-cash 500000   # 建账(幂等)+日报
  python -m src.simulation.execution_ledger --report             # 日报+对账
  python -m src.simulation.execution_ledger --reset              # 清空重来(测试)
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import date

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.simulation.fee_calculator import calculate_total_fee
from src.simulation.constraints import (
    _detect_market_from_symbol, check_price_limit, check_circuit_breaker,
    check_board_lot, get_board_lot_rule,
)
from src.utils.logging_config import get_logger
from src.utils.st_filter import is_st_name   # ⭐ 总账 #201：ST 判定单一事实源

logger = get_logger(__name__)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ACCOUNT_NAME = "execution_track"
DEFAULT_INIT_CASH = 500_000.0


def board_lot_qty(symbol: str, budget: float, price: float) -> float:
    """把「预算 / 价格」折成**合法**可下单股数（⛔ 不透支、⛔ 不返回非法手数）。

    规则取自 ``constraints.get_board_lot_rule``（单一事实源）：
      688 ⇒ (最低 200, 递增 1) · 北交所 8/4/9 ⇒ (最低 100, 递增 1) · 主板/创业板 ⇒ (最低 100, 递增 100)。
    不足最低股数 ⇒ 返回 0.0（调用方据此早退，**不是**按 0 股下单）。

    ⚠ 2026-11-07 账本 `957`：本函数取代前身 ``_lot_size(symbol) -> int``（688⇒200 / 其余⇒100，
    被调用点当成「整数倍」用）。那个形状与交易所不符 —— 688 与北交所都是 1 股递增 ——
    于是把可买股数砍到整百（影子对比 432 组：36.3% 不同，全在 688 59% / 北交所 57%，主板 0%）。
    ⛔ 同时把这条公式从两处调用点收回到一处（准则 32：量到的那份必须是写下的那份）。
    """
    # ⛔ 不兜底成 (100,100)：那样 688/北交所会被悄悄按主板规则下单（正是本条要修的病）。
    #    符号非 str 时由 get_board_lot_rule 自己响亮抛错（前身 `_lot_size` 用 str() 强制转换）。
    mn, inc = get_board_lot_rule(str(symbol))
    if price is None or float(price) <= 0 or float(budget) <= 0:
        return 0.0
    qty = int(float(budget) / float(price) / inc) * inc
    return float(qty) if qty >= mn else 0.0


def _iso(ymd: str) -> str:
    ymd = str(ymd).strip()
    if len(ymd) == 8 and ymd.isdigit():
        return f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}"
    return ymd


class LedgerValidationError(ValueError):
    """⚠ **参数非法**（用户 2026-09-25 裁决 #1）—— ⛔ 与「业务拒绝」分开。

    ⚠ **它继承 `ValueError`** ⇒ 既满足裁决的字面要求，又让**已有的 `except ValueError`**
    （若有）继续接得住 —— 收窄契约时不该把老接法一刀切断。
    ⚠ 用途边界：**调用方传进来的数是【编程错误】**（如 `price<=0`、买非整手）才抛；
    **业务结果**（T+1 不可卖 / 资金不足 / 涨跌停）**仍 `return {"ok": False}`**。
    ⚠ **边界必须 catch 并转成失败**（否则一条坏参数会崩掉整条再平衡链）——
    见 `execution_pipeline.py` 与 `panic_rebalance.py` 的调用点。
    """


def _bad_price(price, action: str) -> str | None:
    """⚠ **T12 修复（2026-09-24 用户拍板）**：价格必须 > 0。返回原因串或 None。

    ## 为什么（本模块自己声明的原则）
    模块头 `:11-13` 的**设计三原则（用户 09-05 定稿）**第 1 条逐字：
    「**模拟真实券商账户的全部确定性约束, 作为硬断言 —— 违反即 REJECTED 报错**」。
    ⚠ **而在此之前有 4 个动作不过滤价格** —— `buy` / `sell` / `record_fill` / `record_ipo_win`。

    ## 实测后果（缺陷本体）
    `buy("600519", qty=1_000_000, price=0)` ⇒ `amount = 0` ⇒ `fee = calculate_total_fee(0, …)`
    取**佣金下限 5** ⇒ `total = 5` ⇒ ⭐ **「¥5 买了 100 万股」**（`avg_cost ≈ 0.000005`）。
    ⚠ `_check_price_limit` **拦不住它**（它只判「买入价 ≥ 涨停价买不进」），
    而 `record_fill` 那条路更是显式传 `check_limit=False`（`:350`）⇒ **完全无保护**。

    ## 现状（未触发，⛔ 别读成"不是缺陷"）
    实测 `exec_orders` 28 行里 `price<=0` 的 = **0** ⇒ 至今没发生过（调用方都传了正价）
    ⇒ 这是**被调用方习惯挡着的未来路径**，⚠ 与 `C5`/`T1`/`A61④` 同族（准则 20）。
    """
    try:
        p = float(price)
    except (TypeError, ValueError):
        return f"{action}: 价格不可解析: {price!r}"
    if not (p > 0):          # ⚠ 故意写成 not(p>0)：与 NaN 的关系明确（NaN ⇒ 拒）
        return f"{action}: 价格必须 > 0, 得 {price!r}"
    return None


def _dividend_tax_rate(first_buy: str | None, ex_date: str) -> float:
    """股息红利差别化税率(财税[2015]101号): 持股≤1月 20% / 1月-1年 10% / >1年 0%。

    持股期限 = 买入日 → 除息日。纸面简化: 卖出时的多退少补、换股后持股期重算
    (本账本 _first_buy_date 取历史 MIN, 卖光再买不重算)均不建模, 文档化。"""
    if not first_buy or first_buy >= ex_date:
        return 0.0  # 无买入日 / 除权后才买入(无分红权) → 不税
    try:
        days = (date.fromisoformat(ex_date) - date.fromisoformat(first_buy)).days
    except ValueError:
        return 0.0
    if days <= 30:
        return 0.20
    if days <= 365:
        return 0.10
    return 0.0


def _init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS exec_account (
            id INTEGER PRIMARY KEY,
            name TEXT UNIQUE NOT NULL,
            initial_cash REAL NOT NULL,
            cash REAL NOT NULL,          -- 可用资金(可买/逆回购)
            frozen REAL NOT NULL DEFAULT 0,  -- 冻结(逆回购未到期 + 北交所打新)
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS exec_positions (
            account_id INTEGER NOT NULL,
            symbol TEXT NOT NULL,
            qty REAL NOT NULL DEFAULT 0,           -- 总持股
            available_qty REAL NOT NULL DEFAULT 0, -- 今日可卖(T+1)
            avg_cost REAL NOT NULL DEFAULT 0,
            PRIMARY KEY (account_id, symbol)
        );
        CREATE TABLE IF NOT EXISTS exec_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id INTEGER NOT NULL,
            ts TEXT NOT NULL,           -- 交易日 ISO
            action TEXT NOT NULL,       -- BUY/SELL/REPO/REPO_REDEEM/DIVIDEND/SPLIT/IPO
            symbol TEXT,
            qty REAL,
            price REAL,
            fee REAL NOT NULL DEFAULT 0,
            cash_delta REAL NOT NULL DEFAULT 0,    -- 现金净变动(对账重放用)
            frozen_delta REAL NOT NULL DEFAULT 0,  -- 冻结净变动(对账重放用)
            status TEXT NOT NULL,       -- FILLED / REJECTED
            note TEXT
        );
        CREATE TABLE IF NOT EXISTS exec_repos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id INTEGER NOT NULL,
            ts TEXT NOT NULL,
            symbol TEXT NOT NULL,
            amount REAL NOT NULL,
            rate REAL NOT NULL,         -- 年化 %
            days INTEGER NOT NULL,
            maturity TEXT NOT NULL,     -- 到期自然日 ISO
            redeemed INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS exec_events (  -- 幂等: 打新 每日每品种一次
            account_id INTEGER NOT NULL,
            event_date TEXT NOT NULL,
            event_type TEXT NOT NULL,   -- IPO
            symbol TEXT NOT NULL DEFAULT '',
            PRIMARY KEY (account_id, event_date, event_type, symbol)
        );
        CREATE TABLE IF NOT EXISTS exec_dividend_state (  -- 幂等: 分红送转 (登记日持股 + 两标记)
            account_id INTEGER NOT NULL,
            symbol TEXT NOT NULL,
            end_date TEXT NOT NULL,
            shares_before REAL NOT NULL,    -- 登记日持股(送转前), 现金/送转都按此
            split_done INTEGER NOT NULL DEFAULT 0,
            dividend_done INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (account_id, symbol, end_date)
        );
        CREATE TABLE IF NOT EXISTS exec_nav (  -- 配置引擎峰值回撤跟踪: 每次月末再平衡记一笔 NAV
            account_id INTEGER NOT NULL,
            ts TEXT NOT NULL,
            nav REAL NOT NULL,
            PRIMARY KEY (account_id, ts)
        );
        CREATE TABLE IF NOT EXISTS exec_fills (  -- 实盘真实成交(Track B): 纸面信号价 vs 真实成交价 + 真实费用分解
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id INTEGER NOT NULL,
            ts TEXT NOT NULL,
            action TEXT NOT NULL,          -- BUY/SELL
            symbol TEXT NOT NULL,
            qty REAL NOT NULL,
            signal_price REAL,             -- 纸面/信号价(限价参考), 可为空
            fill_price REAL NOT NULL,      -- 真实成交价
            slippage_bps REAL,             -- (fill-signal)/signal*1e4; BUY>0/SELL<0 = 劣于信号价
            commission REAL NOT NULL DEFAULT 0,
            stamp_tax REAL NOT NULL DEFAULT 0,
            transfer_fee REAL NOT NULL DEFAULT 0,
            note TEXT
        );
    """)


class ExecutionLedger:
    """执行账本引擎。每个实例绑定一个账户名, 所有状态落在 exec_* 表。

    对账不变量: cash == initial_cash + Σ cash_delta; frozen == Σ frozen_delta
    (对全部 FILLED 委托)。任何代码路径若动了 cash/frozen 却不记对应 delta,
    reconcile() 会报错 —— 这就是「每笔成交价/数量/税费/资金变动全部断言」的落地。
    """

    def __init__(self, name: str = ACCOUNT_NAME, init_cash: float = DEFAULT_INIT_CASH):
        self.name = name
        self.init_cash = init_cash

    # -- 基础设施 -------------------------------------------------------------
    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(DB)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=5000")
        _init_schema(conn)
        return conn

    def _ensure_account(self, conn: sqlite3.Connection) -> sqlite3.Row:
        row = conn.execute("SELECT * FROM exec_account WHERE name=?", (self.name,)).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO exec_account(name, initial_cash, cash, frozen, created_at) "
                "VALUES(?,?,?,0,?)",
                (self.name, self.init_cash, self.init_cash, date.today().isoformat()))
            conn.commit()
            row = conn.execute("SELECT * FROM exec_account WHERE name=?", (self.name,)).fetchone()
        return row

    def _pos(self, conn: sqlite3.Connection, symbol: str) -> sqlite3.Row | None:
        return conn.execute(
            "SELECT * FROM exec_positions WHERE account_id=? AND symbol=?",
            (self._ensure_account(conn)["id"], symbol)).fetchone()

    def _first_buy_date(self, conn: sqlite3.Connection, symbol: str) -> str | None:
        row = conn.execute(
            "SELECT MIN(ts) FROM exec_orders WHERE account_id=? AND symbol=? "
            "AND action='BUY' AND status='FILLED'",
            (self._ensure_account(conn)["id"], symbol)).fetchone()
        return row[0] if row and row[0] else None

    def _prev_close(self, conn: sqlite3.Connection, symbol: str, ts: str) -> float | None:
        """前一交易日收盘价(未复权) — 涨跌停断言基准。取 < ts 的最近一个 close>0 行。"""
        row = conn.execute(
            "SELECT close FROM stock_daily WHERE code=? AND date<? AND close>0 "
            "ORDER BY date DESC LIMIT 1", (symbol, ts)).fetchone()
        return float(row[0]) if row and row[0] else None

    def _is_st(self, conn: sqlite3.Connection, symbol: str) -> int:
        row = conn.execute("SELECT name FROM stocks WHERE code=?", (symbol,)).fetchone()
        return 1 if row and is_st_name(row[0]) else 0

    def _check_price_limit(self, conn: sqlite3.Connection, symbol: str, price: float,
                           ts: str, direction: str) -> str | None:
        """涨跌停硬断言: 买入价≥涨停价买不进 / 卖出价≤跌停价卖不出。缺前收数据返回 None(跳过, 不误拒)。"""
        pc = self._prev_close(conn, symbol, ts)
        if not pc or pc <= 0:
            return None
        market = _detect_market_from_symbol(symbol)
        is_st = self._is_st(conn, symbol)
        info = check_price_limit(symbol, price, pc, market, is_st)
        allowed, reason = check_circuit_breaker(
            info["is_limit_up"], info["is_limit_down"], direction)
        return None if allowed else reason

    # -- 核心动作 -------------------------------------------------------------
    def buy(self, symbol: str, qty: float, price: float, ts: str,
            *, fee_override: dict | None = None, check_limit: bool = True) -> dict:
        """买入股票。硬断言: 整手 + 资金充足。当日买入不可卖(available_qty 不变)。

        fee_override: 实盘真实费用 {"total": ...}(Track B 手动跟单), 缺省走 fee_calculator 模型费率。
        check_limit: 是否做涨跌停硬断言。实盘记账(record_fill)传 False —— 真实成交价已由
        券商在涨跌停内撮合, 模型前收数据过期反而会误拒真实成交。
        """
        conn = self._conn()
        try:
            acct = self._ensure_account(conn)
            pid = acct["id"]
            qty = float(qty)
            # ⚠⚠ **T12（用户 2026-09-25 逐条给定）：入口的【参数非法】抛 `ValueError`** ——
            #   ⚠ 与「业务拒绝」（资金不足/涨跌停/无持仓，**仍 `return {"ok": False}`**）**分开**：
            #   参数非法是**编程错误**（上游算出 `price<=0`），该**响亮**；业务结果该**可预期**。
            #   ⚠ **代价（已报）**：`execution_pipeline.py:286`/`:148` 都是 `**r` / `r["ok"]` 用法，
            #     且 `panic_rebalance.py` **零 except** ⇒ 真出现参数非法时它们会崩 ——
            #     ⭐ **这正是"响亮失败"**（与 `A10` 的 B 方案同取向），⛔ 不是回归。
            #   ⚠ **手数非法不在本次清单里** ⇒ 保持 `return`（⛔ 不擅自扩大范围）。
            if qty <= 0:
                raise LedgerValidationError(f"buy: qty 必须 > 0, 得 {qty!r}")
            # ⚠ 2026-11-07 账本 `957`：改为按板块规则判定（688=200起1股递增 / 北交所=100起1股递增 /
            #   主板=100整数倍），单一事实源 = `constraints.check_board_lot`。
            #   ⛔ 旧式 `qty % _lot_size(symbol) != 0` 会把 688 的 350 股、北交所的 150 股判非法 ——
            #   那是**券商合法成交**（`record_fill(BUY)` 走这里），会被硬拒、记不进账。
            #   ⚠ 但「必须是整数股」这一条不变（旧式对 350.7 同样拒绝）⇒ 先夹死非整数，再判手数。
            if qty != float(int(qty)):
                raise LedgerValidationError(f"buy: qty 必须为整数股, 得 {qty!r}")
            _lot_ok, _ = check_board_lot(qty, symbol=symbol)
            if not _lot_ok:
                # ⚠ 裁决 #1：**买非整手也抛**（⛔ 原来 return ⇒ 静默跳过）
                _mn, _inc = get_board_lot_rule(str(symbol))
                raise LedgerValidationError(
                    f"buy: {symbol} 买入须为 {_mn} 股起、{_inc} 股递增(整手), 得 {qty}")
            price = float(price)
            _bp = _bad_price(price, "BUY")
            if _bp:
                raise LedgerValidationError(_bp)
            # 涨跌停硬断言: 买入价 ≥ 涨停价 买不进(涨停板排队无成交)。缺前收数据跳过。
            if check_limit:
                reason = self._check_price_limit(conn, symbol, price, ts, "BUY")
                if reason:
                    return {"ok": False, "reason": reason}
            amount = round(price * qty, 2)
            if fee_override is not None:
                fee = {"total": float(fee_override.get("total", 0.0))}
            else:
                fee = calculate_total_fee(amount, symbol, "BUY")
            total = round(amount + fee["total"], 2)
            if total > acct["cash"]:
                return {"ok": False, "reason": f"资金不足: 需 {total:.2f}, 可用 {acct['cash']:.2f}"}
            pos = self._pos(conn, symbol)
            old_qty = float(pos["qty"]) if pos else 0.0
            old_cost = float(pos["avg_cost"]) if pos else 0.0
            new_qty = old_qty + qty
            new_cost = round((old_qty * old_cost + amount + fee["total"]) / new_qty, 4)
            # 可用现金扣减; available_qty 不加(当日买入不可卖)
            conn.execute("UPDATE exec_account SET cash=cash-? WHERE id=?", (total, pid))
            conn.execute(
                "INSERT INTO exec_positions(account_id, symbol, qty, available_qty, avg_cost) "
                "VALUES(?,?,?,?,?) ON CONFLICT(account_id, symbol) DO UPDATE SET "
                "qty=excluded.qty, avg_cost=excluded.avg_cost",
                (pid, symbol, new_qty, float(pos["available_qty"]) if pos else 0.0, new_cost))
            conn.execute(
                "INSERT INTO exec_orders(account_id, ts, action, symbol, qty, price, fee, "
                "cash_delta, frozen_delta, status, note) VALUES(?,?,?,?,?,?,?,?,0,'FILLED',?)",
                (pid, ts, "BUY", symbol, qty, price, fee["total"], -total, ""))
            conn.commit()
            return {"ok": True, "symbol": symbol, "qty": qty, "price": price,
                    "fee": fee["total"], "total": total}
        finally:
            conn.close()

    def sell(self, symbol: str, qty: float, price: float, ts: str,
             *, fee_override: dict | None = None, check_limit: bool = True) -> dict:
        """卖出股票。硬断言: 可卖数量(T+1)。卖出允许零股(送转产物一次性卖出)。

        fee_override: 实盘真实费用 {"total": ...}(Track B 手动跟单), 缺省走 fee_calculator 模型费率。
        check_limit: 是否做涨跌停硬断言。实盘记账(record_fill)传 False —— 真实成交价已由
        券商在涨跌停内撮合, 模型前收数据过期反而会误拒真实成交。
        """
        conn = self._conn()
        try:
            acct = self._ensure_account(conn)
            pid = acct["id"]
            pos = self._pos(conn, symbol)
            if pos is None or float(pos["qty"]) <= 0:
                return {"ok": False, "reason": f"无持仓: {symbol}"}
            qty = float(qty)
            avail = float(pos["available_qty"])
            if qty <= 0:
                # ⚠ 裁决 #1：qty<=0 是【参数非法】⇒ 抛（原来是与 T+1 混在一条 return 里）
                raise LedgerValidationError(f"sell: qty 必须 > 0, 得 {qty!r}")
            if qty > avail:
                # ⚠ 超过可卖是【业务拒绝】⇒ 仍 return（⛔ 与参数非法分开）
                return {"ok": False, "reason": f"T+1违规: {symbol} 可卖 {avail}, 请求 {qty}"}
            price = float(price)
            _bp = _bad_price(price, "SELL")
            if _bp:
                # ⚠ T12 同类：`sell` 的【参数非法】与 `buy` 同契约 ⇒ 同样抛（准则 17 半个修复）
                raise LedgerValidationError(_bp)
            # 涨跌停硬断言: 卖出价 ≤ 跌停价 卖不出(跌停板无买盘)。缺前收数据跳过。
            if check_limit:
                reason = self._check_price_limit(conn, symbol, price, ts, "SELL")
                if reason:
                    return {"ok": False, "reason": reason}
            amount = round(price * qty, 2)
            if fee_override is not None:
                fee = {"total": float(fee_override.get("total", 0.0))}
            else:
                fee = calculate_total_fee(amount, symbol, "SELL")
            net = round(amount - fee["total"], 2)
            new_qty = float(pos["qty"]) - qty
            new_avail = avail - qty
            conn.execute("UPDATE exec_account SET cash=cash+? WHERE id=?", (net, pid))
            if new_qty <= 0:
                conn.execute("DELETE FROM exec_positions WHERE account_id=? AND symbol=?",
                             (pid, symbol))
            else:
                conn.execute(
                    "UPDATE exec_positions SET qty=?, available_qty=? WHERE account_id=? AND symbol=?",
                    (new_qty, new_avail, pid, symbol))
            conn.execute(
                "INSERT INTO exec_orders(account_id, ts, action, symbol, qty, price, fee, "
                "cash_delta, frozen_delta, status, note) VALUES(?,?,?,?,?,?,?,?,0,'FILLED',?)",
                (pid, ts, "SELL", symbol, qty, price, fee["total"], net, ""))
            conn.commit()
            return {"ok": True, "symbol": symbol, "qty": qty, "price": price,
                    "fee": fee["total"], "net": net}
        finally:
            conn.close()

    def record_fill(self, action: str, symbol: str, qty: float, fill_price: float,
                    ts: str, *, signal_price: float | None = None,
                    commission: float = 0.0, stamp_tax: float = 0.0,
                    transfer_fee: float = 0.0, note: str = "") -> dict:
        """实盘真实成交记账 (Track B 半自动): 先走 buy/sell 做现金/持仓簿记(费用按真实),
        再写 exec_fills 拆解「信号价 vs 成交价滑点 + 真实佣金/印花/过户」。

        手动跟单流程: 用户按真金指令在券商成交后, 把真实成交价/费用录进来。
        注意: 走 buy/sell 时 check_limit=False —— 真实成交价已由券商撮合在涨跌停内,
        不做模型前收数据的涨跌停硬断言(前收过期会误拒真实成交)。
        """
        action = str(action).upper()
        fee = {"total": round(commission + stamp_tax + transfer_fee, 2)}
        if action == "BUY":
            r = self.buy(symbol, qty, fill_price, ts, fee_override=fee, check_limit=False)
        elif action == "SELL":
            r = self.sell(symbol, qty, fill_price, ts, fee_override=fee, check_limit=False)
        else:
            return {"ok": False, "reason": f"record_fill 只支持 BUY/SELL, 得 {action}"}
        if not r.get("ok"):
            return r
        slippage = None
        if signal_price is not None and float(signal_price) > 0:
            slippage = round((float(fill_price) - float(signal_price)) / float(signal_price) * 1e4, 2)
        conn = self._conn()
        try:
            pid = self._ensure_account(conn)["id"]
            conn.execute(
                "INSERT INTO exec_fills(account_id, ts, action, symbol, qty, signal_price, "
                "fill_price, slippage_bps, commission, stamp_tax, transfer_fee, note) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (pid, ts, action, symbol, qty, signal_price, fill_price, slippage,
                 commission, stamp_tax, transfer_fee, note))
            conn.commit()
        finally:
            conn.close()
        r["slippage_bps"] = slippage
        return r

    def repo(self, symbol: str, amount: float, rate: float, days: int, maturity: str,
             ts: str) -> dict:
        """逆回购: 冻结 amount, 到期(maturity 自然日)回现金+利息。起点 1000 元(沪深统一)。"""
        conn = self._conn()
        try:
            acct = self._ensure_account(conn)
            pid = acct["id"]
            amount = float(amount)
            if amount <= 0 or amount > acct["cash"]:
                return {"ok": False, "reason": f"逆回购资金不足: 需 {amount:.0f}, 可用 {acct['cash']:.0f}"}
            if amount % 1000 != 0:
                return {"ok": False, "reason": f"逆回购起点 1000 元整数倍: 得 {amount:.0f}"}
            conn.execute("UPDATE exec_account SET cash=cash-?, frozen=frozen+? WHERE id=?",
                         (amount, amount, pid))
            conn.execute(
                "INSERT INTO exec_orders(account_id, ts, action, symbol, qty, price, fee, "
                "cash_delta, frozen_delta, status, note) VALUES(?,?,?,?,?,?,0,?,?,'FILLED',?)",
                (pid, ts, "REPO", symbol, amount, rate, -amount, amount,
                 f"{days}天 年化{rate}% 到期{maturity}"))
            conn.execute(
                "INSERT INTO exec_repos(account_id, ts, symbol, amount, rate, days, maturity) "
                "VALUES(?,?,?,?,?,?,?)",
                (pid, ts, symbol, amount, rate, days, maturity))
            conn.commit()
            return {"ok": True, "symbol": symbol, "amount": amount, "rate": rate,
                    "maturity": maturity}
        finally:
            conn.close()

    def redeem_repos(self, asof: str) -> list[dict]:
        """兑付到期逆回购: 到期日 <= asof 的未兑付品种, 冻结释放 + 本金利息回现金。"""
        conn = self._conn()
        try:
            acct = self._ensure_account(conn)
            pid = acct["id"]
            due = conn.execute(
                "SELECT * FROM exec_repos WHERE account_id=? AND redeemed=0 AND maturity<=?",
                (pid, asof)).fetchall()
            out = []
            for r in due:
                interest = round(r["amount"] * r["rate"] / 100.0 * r["days"] / 365.0, 2)
                total = round(r["amount"] + interest, 2)
                conn.execute("UPDATE exec_account SET cash=cash+?, frozen=frozen-? WHERE id=?",
                             (total, r["amount"], pid))
                conn.execute("UPDATE exec_repos SET redeemed=1 WHERE id=?", (r["id"],))
                conn.execute(
                    "INSERT INTO exec_orders(account_id, ts, action, symbol, qty, price, fee, "
                    "cash_delta, frozen_delta, status, note) VALUES(?,?,?,?,?,?,0,?,?,'FILLED',?)",
                    (pid, asof, "REPO_REDEEM", r["symbol"], r["amount"], r["rate"],
                     total, -r["amount"], f"本金{r['amount']:.2f}+利息{interest:.2f}"))
                out.append({"symbol": r["symbol"], "amount": r["amount"], "interest": interest})
            conn.commit()
            return out
        finally:
            conn.close()

    def record_ipo(self, ts: str, items: list[dict]) -> list[dict]:
        """记录打新申购(市值配售, 不冻结资金)。纯动作记录, 现金/冻结零变动。幂等。

        北交所现金申购已由 ipo_reminder 跳过(FinAgent 不做), 故执行账本只记沪深
        市值配售的「打/谨慎」动作, 不冻结任何资金。items 需含 quota(申购股数, 已按
        市值额度×申购上限折算)、exp_win(期望中签股数)、exp_pay(期望缴款); 无 quota
        时回退 limit_amount(万股)×10000。中签缴款+上市走 record_ipo_win(不自动触发)。
        """
        conn = self._conn()
        try:
            acct = self._ensure_account(conn)
            pid = acct["id"]
            out = []
            for it in items:
                code = str(it.get("ts_code", "")).split(".")[0]
                done = conn.execute(
                    "SELECT 1 FROM exec_events WHERE account_id=? AND event_date=? "
                    "AND event_type='IPO' AND symbol=?", (pid, ts, code)).fetchone()
                if done:
                    continue
                quota = float(it.get("quota") or 0)
                if quota <= 0:  # 回退: 未折算时按 limit_amount(万股)×10000
                    quota = float(it.get("limit_amount") or 0) * 10000
                exp_win = float(it.get("exp_win") or 0)
                exp_pay = float(it.get("exp_pay") or 0)
                conn.execute(
                    "INSERT INTO exec_orders(account_id, ts, action, symbol, qty, price, fee, "
                    "cash_delta, frozen_delta, status, note) VALUES(?,?,?,?,?,?,0,0,0,'FILLED',?)",
                    (pid, ts, "IPO", code, quota, it.get("price") or 0,
                     f"{it.get('name')}({it.get('board')}) 申购{quota:.0f}股 "
                     f"期望中签{exp_win:.2f}股 备缴款¥{exp_pay:.0f} 建议{it.get('action')}"))
                conn.execute(
                    "INSERT OR REPLACE INTO exec_events(account_id, event_date, event_type, symbol) "
                    "VALUES(?,?,?,?)", (pid, ts, "IPO", code))
                out.append({"symbol": code, "name": it.get("name"), "board": it.get("board"),
                            "action": it.get("action"), "quota": quota,
                            "exp_win": exp_win, "exp_pay": exp_pay})
            conn.commit()
            return out
        finally:
            conn.close()

    def record_ipo_win(self, symbol: str, qty: float, price: float, ts: str) -> dict:
        """中签缴款 + 上市入账(未来合规通道触发, 默认不自动)。

        中签是彩票, 日常流水线不触发; 由未来真实中签数据(券商推送/人工)驱动。简化:
        缴款扣现金 + 上市股票到账(可卖, 打新中签股上市首日即可卖)在同一 ts 一次记,
        不拆缴款日(T+2)与上市日(数周后)。硬断言: 缴款资金充足。
        """
        conn = self._conn()
        try:
            acct = self._ensure_account(conn)
            pid = acct["id"]
            qty = float(qty)
            if qty <= 0:
                # ⚠ 裁决 #1 三动作统一。⚠ 中签股数可非整手 ⇒ ⛔ 此处【不查手数】
                raise LedgerValidationError(f"record_ipo_win: qty 必须 > 0, 得 {qty!r}")
            price = float(price)
            _bp = _bad_price(price, "IPO_WIN")
            if _bp:
                # ⚠ T12 同类：第三个动作同契约（同上）
                raise LedgerValidationError(_bp)
            cost = round(price * qty, 2)
            if cost > acct["cash"]:
                return {"ok": False,
                        "reason": f"缴款资金不足: 需 {cost:.2f}, 可用 {acct['cash']:.2f}"}
            pos = self._pos(conn, symbol)
            old_qty = float(pos["qty"]) if pos else 0.0
            old_avail = float(pos["available_qty"]) if pos else 0.0
            old_cost = float(pos["avg_cost"]) if pos else 0.0
            new_qty = old_qty + qty
            new_cost = round((old_qty * old_cost + cost) / new_qty, 4) if new_qty else 0.0
            conn.execute("UPDATE exec_account SET cash=cash-? WHERE id=?", (cost, pid))
            conn.execute(
                "INSERT INTO exec_positions(account_id, symbol, qty, available_qty, avg_cost) "
                "VALUES(?,?,?,?,?) ON CONFLICT(account_id, symbol) DO UPDATE SET "
                "qty=excluded.qty, available_qty=excluded.available_qty, avg_cost=excluded.avg_cost",
                (pid, symbol, new_qty, old_avail + qty, new_cost))
            conn.execute(
                "INSERT INTO exec_orders(account_id, ts, action, symbol, qty, price, fee, "
                "cash_delta, frozen_delta, status, note) VALUES(?,?,?,?,?,?,0,?,0,'FILLED',?)",
                (pid, ts, "IPO_WIN", symbol, qty, price, -cost,
                 f"中签缴款{price}×{qty} + 上市入账(可卖)"))
            conn.commit()
            return {"ok": True, "symbol": symbol, "qty": qty, "price": price, "cost": cost}
        finally:
            conn.close()

    def apply_dividends(self, asof: str) -> list[dict]:
        """分红送转入账(复用 corporate_action 的 tushare 拉取/解析)。幂等。

        送转按 ex_date(除权除息日)调整股数/成本; 现金按 pay_date(派息日)到账, 金额按
        「登记日持股(送转前)」计 —— 两者常跨多日(送转先、现金后), 故登记日持股必须
        持久化在 exec_dividend_state.shares_before, 否则第二次调用时 qty 已送转、现金基数错。
        见 [[finagent-corporate-action]]。
        """
        from src.simulation.corporate_action import fetch_implemented_dividends
        conn = self._conn()
        try:
            acct = self._ensure_account(conn)
            pid = acct["id"]
            positions = conn.execute(
                "SELECT symbol, qty, available_qty, avg_cost FROM exec_positions "
                "WHERE account_id=? AND qty>0", (pid,)).fetchall()
            out = []
            for pos in positions:
                sym = pos["symbol"]
                qty = float(pos["qty"])
                avail = float(pos["available_qty"])
                avg_cost = float(pos["avg_cost"])
                first_buy = self._first_buy_date(conn, sym)
                for ev in fetch_implemented_dividends(sym):  # 已按 ex_date 升序
                    if first_buy and first_buy > ev["record_date"]:
                        continue  # 除权后才买入, 无分红权
                    if ev["record_date"] > asof:
                        continue  # 登记日未到, 登记日持股尚不可知; 不提前固化 shares_before
                    qty_pre = qty  # 运行股数(= 登记日持股快照)

                    # 幂等标记 + 首次持久化登记日持股
                    conn.execute(
                        "INSERT OR IGNORE INTO exec_dividend_state(account_id, symbol, end_date, shares_before) "
                        "VALUES(?,?,?,?)", (pid, sym, ev["end_date"], qty_pre))
                    st = conn.execute(
                        "SELECT split_done, dividend_done, shares_before FROM exec_dividend_state "
                        "WHERE account_id=? AND symbol=? AND end_date=?",
                        (pid, sym, ev["end_date"])).fetchone()
                    rec_qty = st["shares_before"]  # 登记日持股(送转前)

                    # 送转(ex_date 到账)
                    if ev["stk_div"] > 0 and ev["ex_date"] <= asof and not st["split_done"]:
                        new_qty = round(rec_qty * (1.0 + ev["stk_div"]))
                        new_avail = round(avail * (1.0 + ev["stk_div"]))
                        new_cost = round(avg_cost * rec_qty / new_qty, 4) if new_qty > 0 else avg_cost
                        conn.execute(
                            "UPDATE exec_positions SET qty=?, available_qty=?, avg_cost=? "
                            "WHERE account_id=? AND symbol=?",
                            (new_qty, new_avail, new_cost, pid, sym))
                        conn.execute(
                            "INSERT INTO exec_orders(account_id, ts, action, symbol, qty, price, fee, "
                            "cash_delta, frozen_delta, status, note) VALUES(?,?,?,?,?,0,0,0,0,'FILLED',?)",
                            (pid, ev["ex_date"], "SPLIT", sym, new_qty,
                             f"送转{ev['stk_div']} {rec_qty}->{new_qty}"))
                        conn.execute(
                            "UPDATE exec_dividend_state SET split_done=1 "
                            "WHERE account_id=? AND symbol=? AND end_date=?",
                            (pid, sym, ev["end_date"]))
                        qty, avail, avg_cost = new_qty, new_avail, new_cost
                        out.append({"symbol": sym, "kind": "SPLIT", "ex_date": ev["ex_date"],
                                    "cash": 0.0, "stk_div": ev["stk_div"],
                                    "shares": f"{rec_qty}->{new_qty}"})

                    # 现金(pay_date 到账, 按登记日持股 rec_qty, 扣股息红利差别化税)
                    if ev["cash_div"] > 0 and ev["pay_date"] <= asof and not st["dividend_done"]:
                        gross = round(ev["cash_div"] * rec_qty, 2)
                        tax_rate = _dividend_tax_rate(first_buy, ev["ex_date"])
                        tax = round(gross * tax_rate, 2)
                        net = round(gross - tax, 2)
                        conn.execute("UPDATE exec_account SET cash=cash+? WHERE id=?",
                                     (net, pid))
                        conn.execute(
                            "INSERT INTO exec_orders(account_id, ts, action, symbol, qty, price, fee, "
                            "cash_delta, frozen_delta, status, note) VALUES(?,?,?,?,?,0,0,?,0,'FILLED',?)",
                            (pid, ev["pay_date"], "DIVIDEND", sym, ev["cash_div"], net,
                             f"每股派现{ev['cash_div']} 派息{ev['pay_date']} 红利税{tax_rate:.0%}={tax:.2f}"))
                        conn.execute(
                            "UPDATE exec_dividend_state SET dividend_done=1 "
                            "WHERE account_id=? AND symbol=? AND end_date=?",
                            (pid, sym, ev["end_date"]))
                        out.append({"symbol": sym, "kind": "DIVIDEND", "ex_date": ev["pay_date"],
                                    "cash": net, "tax": tax, "stk_div": 0.0,
                                    "shares": f"{rec_qty}"})
            conn.commit()
            return out
        finally:
            conn.close()

    def settle(self, asof: str) -> dict:
        """盘后结算: 分红送转 → 逆回购兑付 → T+1 可卖股数滚动。

        ⚠ **T11 修复（2026-09-24 用户拍板）**：滚动**只作用于「`asof` 当日没有 BUY 成交」的持仓**。
        原实现是 `UPDATE exec_positions SET available_qty=qty WHERE account_id=?` —— **无条件、无日期**
        ⇒ ⭐ **同日 `buy()` + `settle(asof=同一天)` ⇒ `available_qty=qty` ⇒ 当日即可卖** ——
        ⛔ 直接违反本模块头 `:18` 自己声明的硬断言「**T+1: 当日买入当日不可卖(`available_qty`)**」。
        ⇒ 修法按 `asof` 判：今天买的**不滚**（T+1 到次日才滚），其余照旧滚。

        ⚠ 为什么这是**正确的盘后语义**：`execution_pipeline.run_postmarket` 在**收盘后**以 `asof=当天` 调用
        ⇒ 当天买的次日才可卖 ✔（T+1）；而 `asof` 为后一日时，前一日买的 `ts` 不等于 `asof` ⇒ 照常滚 ✔。

        ⚠⚠ **T11 二次修复（2026-09-25 用户裁决「逐笔」）—— 上面那版【按 symbol 跳】过严**：
        只要该 symbol 当天**有任何一笔** BUY，整个 symbol 的滚动就被跳过 ⇒ 连着两天买同一只票时，
        **先买的那笔永远解不了锁**。实测可达的严重形态：**每天都加仓 ⇒ `available_qty` 永远停在
        最初那一次的值（常为 0）⇒ 持仓 300 股一股都卖不掉** —— 而 `settle()` 每天都「正常跑完、
        无异常」，⭐ 与「单向守卫每一秒都看起来在工作」同族（准则 18）。
        ⇒ 改成**逐笔**：只锁 `trade_date >= asof` 的那几笔，其余按 `qty` 解出来。

        ⚠ **实现口径（与用户口述 `pending_buys[symbol][trade_date]` 数据形状的偏差，已报）**：
        用户给的是**语义**（「只移 `trade_date < current` 入 `available`」），此处**不新增状态列**，
        而是从 `exec_orders`（已有的 append-only 流水）现算 —— 同一语义，且 `settle()` 退化成
        **订单历史的纯函数**（与 `reconcile()` 的重放口径同源），⛔ 不制造第二个真相源去和流水对不上。
        ⇒ 两类记录**必须**排除，否则会把别的入账一起抹掉（准则 15：修一个故障会拆掉一条你没看见的路径）：
          · `action='IPO_WIN'` —— 中签股上市首日**即可卖**，它给的是 available，不是"被锁的 lot"；
          · `status='REJECTED'` —— 废单从未成交，⛔ 不许拿它锁股数。
        ⚠ **符号用 `>=` 而非 `=`**：正常盘后 `asof=当天` 时两者等价；用 `>=` 是为了**乱序重放**也单调安全
        （以某个**历史日**为 `asof` 调用时，晚于该日的成交不会被误判成"已解禁"）。
        ⚠ **已知残漏（未修，⛔ 不在本轮范围）**：若以早于历次 `settle` 的 `asof` 重放，
        `apply_dividends` 的幂等标记已置位 ⇒ 不会重发分红；本行只保证 `available_qty` 方向单调。
        """
        divs = self.apply_dividends(asof)
        repos = self.redeem_repos(asof)
        conn = self._conn()
        try:
            pid = self._ensure_account(conn)["id"]
            # ⚠ `ts` 既可能是 `YYYY-MM-DD`（pipeline/CLI 传 asof.isoformat()）也可能是
            #   `YYYY-MM-DD HH:MM:SS`（手工/测试）⇒ 用 substr 取日期部分再比。
            # ⚠⚠ **逐笔**（见 docstring「T11 二次修复」）：`available_qty = qty − 当日及以后的买入量`。
            #   `exec_positions` 在 UPDATE 里必须**带表名**引用（子查询里的 `o` 是另一个表，
            #   裸 `account_id` 会有歧义）；`MAX(0,·)` 防 `qty` 被卖出压低后出负数。
            conn.execute(
                "UPDATE exec_positions SET available_qty = MAX(0, qty - COALESCE(("
                "  SELECT SUM(o.qty) FROM exec_orders o"
                "  WHERE o.account_id = exec_positions.account_id"
                "    AND o.symbol = exec_positions.symbol"
                "    AND o.action = 'BUY' AND o.status = 'FILLED'"
                "    AND substr(o.ts, 1, 10) >= ?), 0))"
                " WHERE account_id = ?",
                (str(asof)[:10], pid))
            conn.commit()
        finally:
            conn.close()
        return {"dividends": divs, "repos": repos}

    # -- 对账 -----------------------------------------------------------------
    def reconcile(self) -> dict:
        """重放委托流水, 断言现金/冻结守恒。返回 errors + ok。"""
        conn = self._conn()
        try:
            acct = self._ensure_account(conn)
            pid = acct["id"]
            errors: list[str] = []
            # 守恒重放
            cash = acct["initial_cash"]
            frozen = 0.0
            for o in conn.execute(
                    "SELECT * FROM exec_orders WHERE account_id=? AND status='FILLED' ORDER BY id",
                    (pid,)).fetchall():
                cash += o["cash_delta"]
                frozen += o["frozen_delta"]
            if abs(cash - acct["cash"]) > 0.01:
                errors.append(f"现金不守恒: 重放 {cash:.2f} != 账面 {acct['cash']:.2f}")
            if abs(frozen - acct["frozen"]) > 0.01:
                errors.append(f"冻结不守恒: 重放 {frozen:.2f} != 账面 {acct['frozen']:.2f}")
            if acct["cash"] < -0.01:
                errors.append(f"现金透支: {acct['cash']:.2f}")
            if acct["frozen"] < -0.01:
                errors.append(f"冻结为负: {acct['frozen']:.2f}")
            for p in conn.execute("SELECT * FROM exec_positions WHERE account_id=?", (pid,)).fetchall():
                if p["available_qty"] > p["qty"] + 0.01:
                    errors.append(f"{p['symbol']} 可卖 {p['available_qty']} > 总持股 {p['qty']}")
                if p["qty"] < 0 or p["avg_cost"] < 0:
                    errors.append(f"{p['symbol']} 负持仓/负成本")
            return {"ok": not errors, "errors": errors, "cash": acct["cash"],
                    "frozen": acct["frozen"]}
        finally:
            conn.close()

    def report(self) -> str:
        conn = self._conn()
        try:
            acct = self._ensure_account(conn)
            pid = acct["id"]
            lines = [f"执行账本 {self.name}  ({date.today().isoformat()})"]
            lines.append(f"  可用现金  ¥{acct['cash']:,.2f}")
            lines.append(f"  冻结      ¥{acct['frozen']:,.2f}  (逆回购未到期/打新)")
            lines.append(f"  初始本金  ¥{acct['initial_cash']:,.0f}")
            pos = conn.execute("SELECT * FROM exec_positions WHERE account_id=? AND qty>0",
                               (pid,)).fetchall()
            lines.append(f"  持仓 {len(pos)} 只:")
            for p in pos:
                lines.append(f"    · {p['symbol']}  {p['qty']:.0f}股(可卖{p['available_qty']:.0f})  "
                             f"成本¥{p['avg_cost']:.3f}")
            rec = self.reconcile()
            tag = "PASS" if rec["ok"] else "FAIL"
            lines.append(f"  对账 [{tag}]")
            for e in rec["errors"]:
                lines.append(f"    ! {e}")
            return "\n".join(lines)
        finally:
            conn.close()

    def snapshot(self) -> dict:
        """结构化快照: cash/frozen/positions/open_repos。供流水线/日报读取。"""
        conn = self._conn()
        try:
            acct = self._ensure_account(conn)
            pid = acct["id"]
            pos = conn.execute(
                "SELECT symbol, qty, available_qty, avg_cost FROM exec_positions "
                "WHERE account_id=? AND qty>0", (pid,)).fetchall()
            repos = conn.execute(
                "SELECT symbol, amount, rate, days, maturity FROM exec_repos "
                "WHERE account_id=? AND redeemed=0", (pid,)).fetchall()
            return {
                "cash": acct["cash"], "frozen": acct["frozen"],
                "initial_cash": acct["initial_cash"],
                "positions": [dict(p) for p in pos],
                "open_repos": [dict(r) for r in repos],
            }
        finally:
            conn.close()

    def record_nav(self, ts: str, nav: float) -> None:
        """记录一笔 NAV(配置引擎峰值回撤跟踪, 月末再平衡时调用)。幂等(同日覆盖)。"""
        conn = self._conn()
        try:
            pid = self._ensure_account(conn)["id"]
            conn.execute("INSERT OR REPLACE INTO exec_nav(account_id, ts, nav) VALUES(?,?,?)",
                         (pid, ts, float(nav)))
            conn.commit()
        finally:
            conn.close()

    def peak_nav(self) -> float | None:
        """历史峰值 NAV(无记录返回 None, 供调用方以当前 NAV 播种)。"""
        conn = self._conn()
        try:
            pid = self._ensure_account(conn)["id"]
            r = conn.execute("SELECT MAX(nav) FROM exec_nav WHERE account_id=?", (pid,)).fetchone()
            return float(r[0]) if r and r[0] is not None else None
        finally:
            conn.close()

    def slippage_report(self) -> dict:
        """真实滑点/费用汇总 (Track B): 从 exec_fills 聚合, 反哺成本模型。

        关键: 滑点符号 BUY>0/SELL<0 = 劣于信号价(有符号)。若直接对有符号 bps 求均值,
        买贵(BUY 正)与卖贱(SELL 负)会互相抵消 → 误读为「无滑点」。故:
          avg_slippage_bps        = 平均 |滑点| (执行成本, 对比成本模型对称滑点常数用)
          avg_signed_slippage_bps = 有符号均值 (方向偏倚: 是否系统性买贵/卖贱)
        返回 n / avg_slippage_bps / avg_signed_slippage_bps / 总佣金 / 总印花 / 总过户 /
        总成交额 / 逐笔。
        """
        conn = self._conn()
        try:
            pid = self._ensure_account(conn)["id"]
            rows = conn.execute(
                "SELECT ts, action, symbol, qty, signal_price, fill_price, slippage_bps, "
                "commission, stamp_tax, transfer_fee, note FROM exec_fills "
                "WHERE account_id=? ORDER BY ts, id", (pid,)).fetchall()
        finally:
            conn.close()
        fills = [dict(r) for r in rows]
        slips = [f["slippage_bps"] for f in fills if f["slippage_bps"] is not None]
        return {
            "n": len(fills),
            "avg_slippage_bps": round(sum(abs(s) for s in slips) / len(slips), 2) if slips else None,
            "avg_signed_slippage_bps": round(sum(slips) / len(slips), 2) if slips else None,
            "total_commission": round(sum(f["commission"] for f in fills), 2),
            "total_stamp_tax": round(sum(f["stamp_tax"] for f in fills), 2),
            "total_transfer_fee": round(sum(f["transfer_fee"] for f in fills), 2),
            "total_amount": round(sum((f["fill_price"] or 0) * (f["qty"] or 0) for f in fills), 2),
            "fills": fills,
        }

    def reset(self) -> None:
        conn = self._conn()
        try:
            acct = self._ensure_account(conn)
            pid = acct["id"]
            for t in ("exec_positions", "exec_orders", "exec_repos", "exec_events",
                      "exec_dividend_state", "exec_nav", "exec_fills"):
                conn.execute(f"DELETE FROM {t} WHERE account_id=?", (pid,))
            conn.execute("UPDATE exec_account SET cash=?, frozen=0 WHERE id=?",
                         (acct["initial_cash"], pid))
            conn.commit()
        finally:
            conn.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--account", default=ACCOUNT_NAME)
    ap.add_argument("--init-cash", type=float, default=DEFAULT_INIT_CASH)
    ap.add_argument("--report", action="store_true", help="打印日报+对账")
    ap.add_argument("--reset", action="store_true", help="清空重来(测试)")
    args = ap.parse_args()
    led = ExecutionLedger(args.account, args.init_cash)
    if args.reset:
        led.reset()
        print(f"[reset] {args.account} 已清零")
    if args.report or not args.reset:
        print(led.report())


if __name__ == "__main__":
    main()
