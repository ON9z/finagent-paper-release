"""异步订单队列 — 动态限价单 + 分批入场 + 信号后验证。

核心: pending_orders 持久化队列, daemon 每个 tick 撮合满足条件的订单。

三项重构:
  1. 动态限价单: 挂限价单(现价*(1-0.3%*P)), 价格回落成交 → 折价买入
  2. 分批入场: 拆3笔, 分时(0/2/4分钟)执行 → 均价建仓
  3. 信号后验证: 次日开盘验证, 跌0.5%止损(⚠️ 遵守T+1, 当天买入不能当天卖)

合规约束:
  - T+1: 当天买入的股票当天不能卖(信号后验证只能次日执行)
  - 交易时段: 只在 9:30-11:30 / 13:00-15:00 撮合
  - 涨跌停: 撮合前检查涨跌停

Usage:
    from src.simulation.async_orders import AsyncOrderManager
    aom = AsyncOrderManager()
    aom.place_limit_order("600519", 100, 1800.0, "main_paper", confidence=0.8)
    aom.place_batch_orders("000858", 300, "main_paper")
    aom.process_pending(quotes)  # daemon 每个 tick 调用
"""

import json
import sqlite3, threading
from datetime import datetime, time as dt_time, timedelta
from typing import Optional

from src.utils.logging_config import get_logger
from src.utils.st_filter import is_st_name   # ⭐ 总账 #201：ST 判定单一事实源

logger = get_logger(__name__)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# ⚠ 撮合失败的**有界重试**上限（见 `_handle_exec_failure` 的 docstring）。
#   ⚠ 设成 `1` 即恢复「异常 ⇒ 立刻终态 failed」的字面语义（用户 #4 验收原文的写法）。
MAX_ORDER_RETRIES = 3

# ⭐ 总账 `126`（S6 片 · 2026-10-07 第四次解冻授权 · 账本修法逐字「在 AsyncOrderManager 内做
#   **有年龄上限**的保留策略并配一个计数告警」）：`failed` 终态此前**没有任何回收路径**
#   ⇒ 会单调累积（准则 13：只做准入、没有回收的守卫会单调累积 —— 且它每一秒都看起来在工作）。
#   ⇒ 保留策略：`failed` 行**年龄超过此天数**由 `purge_failed_orders()` 回收；
#      `failed` 累积数超过 `FAILED_WARN_THRESHOLD` 时 `get_pending_stats()` 出**计数告警**。
#   ⚠ **只对 `failed` 生效**：`pending` 是活的（⛔ 不可删）· `filled`/`cancelled` **不在此列**
#      （正常终态、且可能被下游消费 —— ⛔ 未经「谁在靠它活」普查不得顺手删，准则 17）。
#   ⚠ 截止时刻用 `datetime.now()`（与写者 `created_at` **同一个钟、同一种 isoformat**），
#      ⛔ 不用 SQLite `datetime('now')`（那是 **UTC**，而写入是本地钟 ⇒ 差 8 小时，准则 32）。
FAILED_RETENTION_DAYS = 30
FAILED_WARN_THRESHOLD = 50


class AsyncOrderManager:
    """异步订单队列管理器 — pending 订单持久化 + 定时撮合。"""

    def __init__(self):
        self._lock = threading.Lock()
        self._init_table()

    def _init_table(self):
        conn = sqlite3.connect(DB, timeout=30)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS pending_orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                direction TEXT NOT NULL,       -- BUY/SELL
                quantity INTEGER NOT NULL,
                limit_price REAL,              -- 限价(NULL=市价)
                order_type TEXT NOT NULL,      -- 'limit'/'batch'/'verify'
                status TEXT NOT NULL DEFAULT 'pending',  -- pending/filled/cancelled/failed
                portfolio TEXT NOT NULL,
                confidence REAL DEFAULT 0.5,
                created_at TEXT NOT NULL,
                execute_at TEXT,               -- 分批入场的触发时间
                parent_id INTEGER,             -- 分批入场的父订单ID
                notes TEXT
            )
        """)
        # 迁移: 老表补 signal_id / strategy_name 列(信号追溯链, 幂等)
        # 迁移: 老表补 retry_count(有界重试计数, 幂等) —— 见 `_handle_exec_failure`
        # ⚠⚠ 2026-09-27（账本 `W52` 的 ②，原话「`except: pass` 改成**带类型的告警**」）——
        #   原来这三处逐字都是 `except Exception: pass`，它把**两种东西**一起吞了：
        #     · ⭐ **意料之中**：列已存在 ⇒ ALTER 必抛 `duplicate column` ⇒ **那是幂等的正常路径**；
        #     · ⛔ **真错误**：库被锁 / 磁盘满 / 表不存在 ⇒ ⚠ **抛的是同一类 `OperationalError`**
        #       ⇒ 旧写法下这三种**一声不响**（本仓 `work-style-wired-but-never-seen` 同族：
        #         它每一秒都看起来在工作）。
        #   ⇒ ⭐ 收窄成「**只吞 duplicate column**」，其余走 `logger.warning`。
        #   ⛔ **本改动只会多报、不会多抛**：非预期异常**仍然不 raise** ——
        #     `_init_table` 是在 `__init__` 里跑的，抛出去会让**整个下单器构造不出来**
        #     （⚠ 那比静默更坏，⛔ 不能拿「响亮失败」当借口改这个契约）。
        for _ddl in (
            "ALTER TABLE pending_orders ADD COLUMN signal_id INTEGER",
            "ALTER TABLE pending_orders ADD COLUMN strategy_name TEXT",
            "ALTER TABLE pending_orders ADD COLUMN retry_count INTEGER NOT NULL DEFAULT 0",
        ):
            try:
                conn.execute(_ddl)
            except sqlite3.OperationalError as _e:
                if "duplicate column" not in str(_e).lower():
                    logger.warning("pending_orders 迁移失败(非「列已存在」): %s | %s", _ddl, _e)
            except Exception as _e:   # ⛔ 非 OperationalError —— 也不 raise，但要留下痕迹
                logger.warning("pending_orders 迁移异常: %s | %s", _ddl, _e)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_po_status ON pending_orders(status)")
        conn.commit()
        conn.close()

    # ============================================================
    # 挂单方法
    # ============================================================

    def place_limit_order(self, symbol: str, quantity: int, limit_price: float,
                          portfolio: str = "main_paper", confidence: float = 0.5,
                          direction: str = "BUY", notes: str = "",
                          signal_id: Optional[int] = None,
                          strategy_name: str = "") -> int:
        """动态限价单: 挂限价单, 价格回落到限价才成交。返回订单ID。"""
        conn = sqlite3.connect(DB, timeout=30)
        cur = conn.execute("""
            INSERT INTO pending_orders(symbol, direction, quantity, limit_price,
                                       order_type, status, portfolio, confidence,
                                       created_at, notes, signal_id, strategy_name)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
        """, (symbol, direction, quantity, limit_price, "limit", "pending",
              portfolio, confidence, datetime.now().isoformat(), notes,
              signal_id, strategy_name))
        oid = cur.lastrowid
        conn.commit()
        conn.close()
        logger.info("限价单挂单 %s: %s %d股 @%.2f", oid, symbol, quantity, limit_price)
        return oid

    def place_batch_orders(self, symbol: str, quantity: int,
                           portfolio: str = "main_paper",
                           batch_count: int = 3, interval_minutes: int = 2,
                           signal_id: Optional[int] = None,
                           strategy_name: str = "") -> list[int]:
        """分批入场: 拆 N 笔, 每 interval_minutes 分钟执行一笔。返回订单ID列表。"""
        from datetime import timedelta
        # ⚠ 原实现 batch_qty = max(100, (quantity//batch_count//100)*100) 后每批都下这个数,
        #   只有 quantity 恰为 batch_count*100 的倍数时总量才对得上。实测:
        #     请求 500 → 3×100=300 (丢200)   请求 800 → 3×200=600 (丢200)
        #     请求 1000 → 3×300=900 (丢100)  请求 250 → 3×100=300 (**超买50**)
        #   仓位模型算出的敞口与实际建仓静默不一致, 而三笔单都 FILLED、日志也正常。
        # 修法: 先把总量对齐整百(A股最小单位), 再按手数分配, 余数补给前几批,
        #   保证 sum(每批) == 对齐后的总量; 宁可少买不可超买, 故用 // 向下取整。
        _total_lots = max(1, quantity // 100)          # 总手数(向下取整, 绝不超买)
        _base, _rem = divmod(_total_lots, batch_count)
        batch_qtys = [(_base + (1 if i < _rem else 0)) * 100 for i in range(batch_count)]
        # 手数不够分到每一批时(如 200 股拆 3 笔), 空批直接不发单, 而不是硬凑 100 股
        batch_qtys = [q for q in batch_qtys if q >= 100]
        if not batch_qtys:
            return []
        now = datetime.now()
        ids = []
        conn = sqlite3.connect(DB, timeout=30)
        _n = len(batch_qtys)
        for i, _bq in enumerate(batch_qtys):
            execute_at = (now + timedelta(minutes=i * interval_minutes)).isoformat()
            cur = conn.execute("""
                INSERT INTO pending_orders(symbol, direction, quantity, limit_price,
                                           order_type, status, portfolio, confidence,
                                           created_at, execute_at, notes,
                                           signal_id, strategy_name)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (symbol, "BUY", _bq, None, "batch", "pending",
                  portfolio, 0.5, now.isoformat(), execute_at,
                  f"分批{i+1}/{_n}", signal_id, strategy_name))
            ids.append(cur.lastrowid)
        conn.commit()
        conn.close()
        logger.info("分批挂单 %s: %d笔 %s 合计%d股(请求%d)",
                    symbol, _n, batch_qtys, sum(batch_qtys), quantity)
        return ids

    def place_verify_order(self, symbol: str, quantity: int, buy_price: float,
                           portfolio: str = "main_paper") -> int:
        """信号后验证: 次日开盘验证, 跌0.5%则止损卖出。返回订单ID。

        ⚠️ T+1 合规: 当天买入不能当天卖, 所以 verify 订单 execute_at 设为次日。
        """
        from datetime import timedelta
        execute_at = (datetime.now() + timedelta(days=1)).isoformat()
        stop_price = round(buy_price * 0.995, 2)  # 跌0.5%止损
        conn = sqlite3.connect(DB, timeout=30)
        cur = conn.execute("""
            INSERT INTO pending_orders(symbol, direction, quantity, limit_price,
                                       order_type, status, portfolio, confidence,
                                       created_at, execute_at, notes)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)
        """, (symbol, "SELL", quantity, stop_price, "verify", "pending",
              portfolio, 0.5, datetime.now().isoformat(), execute_at,
              f"信号后验证: 买入价{buy_price}, 止损{stop_price}"))
        oid = cur.lastrowid
        conn.commit()
        conn.close()
        return oid

    def place_t3_order(self, symbol: str, quantity: int, limit_price: float,
                       portfolio: str = "main_paper", execute_at: str = None,
                       notes: str = "") -> int:
        """T+3波段单: 次日开盘(execute_at)后限价买入。返回订单ID。

        纪律化波段: T日盘后选股, 挂次日 9:30 限价单, 开盘后价格匹配才成交。
        """
        if execute_at is None:
            from datetime import timedelta
            execute_at = (datetime.now() + timedelta(days=1)).replace(
                hour=9, minute=30, second=0, microsecond=0).isoformat()
        conn = sqlite3.connect(DB, timeout=30)
        cur = conn.execute("""
            INSERT INTO pending_orders(symbol, direction, quantity, limit_price,
                                       order_type, status, portfolio, confidence,
                                       created_at, execute_at, notes)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)
        """, (symbol, "BUY", quantity, limit_price, "t3_band", "pending",
              portfolio, 0.6, datetime.now().isoformat(), execute_at, notes))
        oid = cur.lastrowid
        conn.commit()
        conn.close()
        logger.info("T+3挂单 %s: %s %d股 @%.2f 次日开盘", oid, symbol, quantity, limit_price)
        return oid

    # ============================================================
    # 撮合方法
    # ============================================================

    def process_pending(self, quotes_df) -> dict:
        """每个 tick 撮合 pending 订单。quotes_df 是当前行情。

        撮合规则:
          - limit 单: 当前价 <= limit_price 且 BUY → 成交
          - batch 单: 当前时间 >= execute_at → 成交
          - verify 单: 次日 + 当前价 <= limit_price(止损价) → 止损卖出

        返回 {"filled": n, "cancelled": n, "failed": n}
        ⚠ `failed` 是 #4（2026-09-25 用户裁决）新增的**终态**：异常不再"静默留在 pending 等下一轮"。
        """
        if not self._is_trading_time():
            return {"filled": 0, "cancelled": 0, "failed": 0}

        conn = sqlite3.connect(DB, timeout=30)
        conn.row_factory = sqlite3.Row      # ⭐ 配合下文的按列名取值（见该处长注释）
        pending = conn.execute(
            "SELECT * FROM pending_orders WHERE status='pending' ORDER BY created_at"
        ).fetchall()
        _ids = [o["id"] for o in pending]
        filled = 0

        for order in pending:
            # ⚠⚠ **按列名取值，⛔ 不用位置解包**（2026-09-25 实伤）：
            #   原实现是 `SELECT *` + 15 个位置变量。我给表加 `retry_count`（ALTER 迁移）后
            #   `SELECT *` 变 **16 列** ⇒ `ValueError: too many values to unpack (expected 15)`
            #   ⇒ ⭐ **且生产上必然命中**：`pending_orders` 老表已存在 ⇒ 迁移的 ALTER 会成功
            #   ⇒ daemon 下一 tick 直接抛。⚠ 位置解包让**任何**未来的加列都变成线上崩溃，
            #   而错误只在"列数变了"时出现 ⇒ 按名取值才是稳的。
            oid = order["id"]
            symbol = order["symbol"]
            direction = order["direction"]
            qty = order["quantity"]
            limit_price = order["limit_price"]
            otype = order["order_type"]
            portfolio = order["portfolio"]
            execute_at = order["execute_at"]
            notes = order["notes"]
            signal_id = order["signal_id"]
            strategy_name = order["strategy_name"]

            if otype == "limit":
                # 动态限价单: 价格回落成交
                price = self._get_price(quotes_df, symbol)
                if price is not None and direction == "BUY" and price <= limit_price:
                    if self._execute_order(conn, oid, symbol, direction, qty, price, portfolio,
                                           notes, signal_id, strategy_name):
                        filled += 1
            elif otype == "batch":
                # 分批入场: 到时间成交
                if execute_at and datetime.now().isoformat() >= execute_at:
                    price = self._get_price(quotes_df, symbol)
                    if price is not None:
                        if self._execute_order(conn, oid, symbol, direction, qty, price, portfolio,
                                               notes, signal_id, strategy_name):
                            filled += 1
            elif otype == "verify":
                # 信号后验证: 次日 + 跌到止损价 → 卖出
                if execute_at and datetime.now().isoformat() >= execute_at:
                    price = self._get_price(quotes_df, symbol)
                    if price is not None and direction == "SELL" and price <= limit_price:
                        if self._execute_order(conn, oid, symbol, direction, qty, price, portfolio,
                                               notes, signal_id, strategy_name):
                            filled += 1
            elif otype == "t3_band":
                # T+3波段: 次日开盘(execute_at)后限价买入
                if execute_at and datetime.now().isoformat() >= execute_at:
                    price = self._get_price(quotes_df, symbol)
                    if price is not None and direction == "BUY" and price <= limit_price:
                        if self._execute_order(conn, oid, symbol, direction, qty, price, portfolio,
                                               notes, signal_id, strategy_name):
                            filled += 1

        conn.commit()
        # ⭐ 计数**以库为准**（⛔ 不靠返回值累加）—— 本轮处理过的 id 的最终状态分布。
        #    ⚠ 这样 filled/failed/cancelled 与 `pending_orders` 表**不可能不一致**；
        #      且它顺带成为一句自检：`filled` 逐单计数若与库里的 filled 数不等，就说明
        #      "某个出口没写状态 / 状态被别的路径改了"（⚠ 只告警，⛔ 不抛 —— 别打断 daemon 的 tick）。
        #    ⚠ `IN` 参数上限：SQLite ≥3.32 为 32766（本机 3.50.4）；pending 实际是 O(10) 量级。
        counts: dict = {}
        if _ids:
            try:
                counts = dict(conn.execute(
                    "SELECT status, COUNT(*) FROM pending_orders WHERE id IN (%s) GROUP BY status"
                    % ",".join("?" * len(_ids)), _ids).fetchall())
            except Exception as e:
                logger.warning("异步订单状态统计失败: %s", e)
        conn.close()
        if filled > 0:
            logger.info("异步订单撮合: %d 笔成交", filled)
        if counts and counts.get("filled", 0) != filled:
            logger.warning("异步订单计数不一致: 逐单 filled=%d, 库内 filled=%d —— 查是否有出口未写状态",
                           filled, counts.get("filled", 0))
        return {"filled": filled, "cancelled": counts.get("cancelled", 0),
                "failed": counts.get("failed", 0)}

    @staticmethod
    def _circuit_ok(symbol: str, price: float, direction: str) -> bool:
        """涨跌停校验: 涨停禁买/跌停禁卖。返回是否可成交。"""
        try:
            import sqlite3 as _sql
            from src.simulation.constraints import _detect_market_from_symbol, check_price_limit, check_circuit_breaker
            c = _sql.connect(DB, timeout=30)
            # 查 pre_close(前收盘)而非 close(今日价), 否则涨跌停基准错误; ST 用名字前缀判
            r = c.execute("SELECT pre_close FROM stock_daily WHERE code=? AND pre_close>0 ORDER BY date DESC LIMIT 1", (symbol,)).fetchone()
            _st = c.execute("SELECT name FROM stocks WHERE code=?", (symbol,)).fetchone()
            c.close()
            prev_close = float(r[0]) if r else 0
            is_st_val = 1 if _st and is_st_name(_st[0]) else 0
            if prev_close <= 0:
                return True
            market = _detect_market_from_symbol(symbol)
            limits = check_price_limit(symbol, price, prev_close, market, is_st_val)
            ok, _ = check_circuit_breaker(limits.get("is_limit_up", False), limits.get("is_limit_down", False), direction)
            return ok
        except Exception:
            return True

    def _execute_order(self, conn, oid, symbol, direction, qty, price, portfolio, notes,
                       signal_id=None, strategy_name="") -> bool:
        """执行订单(调用 PaperBroker), 并更新状态为 filled。

        ⚠⚠ **T6 修复（2026-09-24 用户拍板）：返回【是否真的成交】**，⛔ 不再无返回值。
        原实现的 3 条路径（涨跌停跳过 / 持仓不足取消 / `except` 吞异常）**都是 `return` 无值**，
        而调用方 `process_pending` 在调用后**无条件 `filled += 1`** ⇒ ⭐ **虚报成交**
        （实测形态：`PaperBroker.place_order` 因写锁冲突抛异常被 `:323` 吞掉，`filled` 照加）。
        ⚠ **未修的另一半**：`:297` 的 `PaperPortfolio` 会**另开一个连接**，而外层 `conn` 的写事务
        （由上一单的 `UPDATE pending_orders` 打开、直到 `:249` 才 commit）**还攥着** ⇒ **自伤写锁**
        ⇒ 那是**事务边界**问题，与本函数的返回值无关 ⇒ **单独处置**（见账本 `T6` 行的残余）。

        ⚠⚠ **#4 修复（2026-09-25 用户裁决「订单事务」）—— 上一条"单独处置"就在这里做**：
        **判据：`commit()` 的位置 = 写锁持有时长**（记忆 `work-style-long-txn-across-io-starves-writers`）。
        旧实现把事务攒到整轮末尾 `:249` 才提交 ⇒ 两宗罪：
          ① **自伤写锁**：下一单的 `PaperPortfolio`（第二条连接）抢不到写锁 ⇒ 等超时后抛异常；
          ② ⭐ **`filled` 写入可能永久丢失**（更重）：那笔 `UPDATE` 未提交，而**真实成交**由
             `PaperBroker` 在**它自己的连接**上已提交 ⇒ 进程若在 `:249` 前死掉，
             `pending_orders.status` 仍是 `pending` ⇒ **下一轮重复撮合 ⇒ 重复下单**。
        ⇒ 修法：**每一单在自己的写动作之后立即 `commit()`**（三个出口全覆盖）。
        ⚠⚠ **准则 17（半个修复）警戒**：只在 `status='filled'` 那一句后面加 commit **不够** ——
        成功路径随后还会 `_place_verify_after_fill` **再 INSERT 一笔**，那会**重新打开**写事务
        ⇒ 下一单照样撞锁。⇒ 所以 commit 必须在**返回之前**，覆盖最后一个写动作。

        ⚠ **异常 ⇒ 有界重试，用尽才落终态 `failed`**（先留 `pending` 重试 `MAX_ORDER_RETRIES` 次），
        ⛔ 不再"静默无限留在 pending 等下一轮"、也⛔ 不再"一次异常就判死"——
        理由（含为什么**不做**瞬时/永久的类型白名单）见 `_handle_exec_failure` 的 docstring。
        ⚠ **写库只记异常【类型名】，⛔ 不写异常消息**（消息可能回显带 key 的 URL 等，而 DB 比日志更永久；
        完整消息仍进 `logger.warning` 的日志）—— 见用户凭证规则。
        ⚠ **成交之后的附属动作失败 ⛔ 不许改状态**（就地 try，见下面 `_place_verify_after_fill` 处的长注释）。
        """
        if not self._circuit_ok(symbol, price, direction):
            logger.info("异步订单 %s 跳过 %s: 涨跌停无法成交", oid, symbol)
            return False  # ⚠ 留在 pending：涨跌停是**行情状态**，价格变了就该再试（⛔ 不是终态）
        # SELL 前检查持仓是否仍存在且可卖: 防止隔夜跳空止损/auto_prune 等
        # 其它路径已卖出后, 残留的 verify 单重复卖出(报 Insufficient shares)
        if direction == "SELL":
            row = conn.execute(
                "SELECT pos.available_qty FROM sim_positions pos "
                "JOIN sim_portfolios p ON pos.portfolio_id=p.id "
                "WHERE pos.symbol=? AND p.name=?", (symbol, portfolio)).fetchone()
            if not row or float(row[0]) < qty:
                conn.execute("UPDATE pending_orders SET status='cancelled' WHERE id=?", (oid,))
                self._commit_release(conn, oid)
                logger.info("异步订单 %s 取消 %s: 持仓不足(已被其它路径卖出)", oid, symbol)
                return False
        traded_ok = False   # ⭐ 「券商已确认成交」旗标（见下面置位处与 except 分支）
        try:
            from src.simulation.portfolio import PaperPortfolio
            from src.simulation.paper_broker import PaperBroker
            with PaperPortfolio(use_sqlite3=True, name=portfolio) as pf:
                broker = PaperBroker(pf)
                # verify/止损类 SELL 打 STOP_LOSS 标记(用于后续止损归因)
                otype = "STOP_LOSS" if (direction == "SELL" and "止损" in (notes or "")) else "LIMIT"
                # signal_id 建立「信号→订单→成交」追溯链; strategy_name(字符串)并入 notes,
                # strategy_id(INTEGER FK)保持 None(无策略主键映射, 与同步路径一致)。
                _notes = f"async_{notes or ''}"
                if strategy_name:
                    _notes = f"async_{notes or ''} [{strategy_name}]"
                if direction == "BUY":
                    result = broker.place_order(symbol=symbol, direction="BUY",
                        quantity=qty, limit_price=price, order_type="LIMIT",
                        notes=_notes, signal_id=signal_id)
                else:
                    result = broker.place_order(symbol=symbol, direction="SELL",
                        quantity=qty, limit_price=price, order_type=otype,
                        notes=_notes, signal_id=signal_id)
                if result and result.get("success"):
                    # ⭐ **券商已确认成交** ⇒ 从这一刻起，⛔ 任何异常都不许把订单判成 `failed`
                    #   （`failed` 是**唯一**不再阻塞重入的状态，见下面 except 分支的长注释）。
                    #   ⚠ 它必须在 `UPDATE status='filled'` **之前**置位：若那句 UPDATE 自己抛了，
                    #   成交也已经发生 ⇒ 仍要走"保状态=filled"的分支，⛔ 不是重试/判死那条。
                    traded_ok = True
                    conn.execute("UPDATE pending_orders SET status='filled' WHERE id=?", (oid,))
                    # ── 成交写 trade_decision 记忆(原因+信号源) ──
                    self._record_trade_memory(symbol, direction, qty, price, portfolio,
                                              notes, signal_id, strategy_name,
                                              async_order_id=oid)
                    # ── 信号后验证: BUY 成交后, 挂次日止损验证单(遵守T+1) ──
                    if direction == "BUY":
                        # ⚠⚠ **必须就地 try**（2026-09-25 自查出的自伤）：本函数的 `except` 罩住**整块**，
                        #   而这里在 `place_order` **已成交之后** ⇒ 若补挂止损单抛异常，会被外层 except
                        #   把订单判成 `failed` —— ⭐ **而 `failed` 恰恰是【不再阻塞重入】的那个状态**
                        #   （`trading_daemon._has_pending_buy` 只认 `status='pending'`）⇒
                        #   **成交了的仓被判 failed ⇒ 信号可再次建仓 ⇒ 重复持仓**。
                        #   ⛔ 那比"留着 pending"更坏。⇒ 成交后的一切附属动作失败，只告警，⛔ 不改状态。
                        try:
                            self._place_verify_after_fill(conn, symbol, qty, price, portfolio)
                        except Exception as e2:
                            logger.warning(
                                "⚠⚠ 异步订单 %s(%s) 已成交, 但补挂 verify 止损单失败 ⇒ **该仓位当前没有止损单**: %s",
                                oid, symbol, e2)
                    # ⭐ 必须在【最后一个写动作】之后、返回之前提交（见 docstring 准则 17 段）
                    self._commit_release(conn, oid)
                    return True
        except Exception as e:
            logger.warning("异步订单执行失败 %s: %s", oid, e)
            if traded_ok:
                # ⚠⚠ **成交已确认** ⇒ 状态必须是 `filled`（⛔ 绝不许判 `failed`/重试）
                #   理由：`trading_daemon._has_pending_buy`（`trading_daemon.py:2615`）只认
                #   `status='pending'` ⇒ 把一个**已成交**的仓判 `failed` 会**放行重入 ⇒ 重复建仓**；
                #   而重试则会**再下一次单 ⇒ 双重成交**。两条都比"状态写不进去"更坏。
                #   ⇒ 这里只做一件事：把 `filled` 补写进去；连它都失败就**响亮告警**（⛔ 不静默）。
                try:
                    conn.execute("UPDATE pending_orders SET status='filled' WHERE id=?", (oid,))
                    conn.commit()
                except Exception as e3:
                    logger.warning(
                        "⚠⚠ 异步订单 %s 已成交, 但状态写不进去(库里可能仍是 pending ⇒ **可能重复下单**): %s",
                        oid, e3)
                return True     # ⭐ 对调用方**如实**：本单成交了（⛔ 不许少报）
            self._handle_exec_failure(conn, oid, e)
            return False
        return False  # ⚠ 业务拒绝（如资金不足）：留在 pending，下轮再评估（⛔ 不是终态）

    @staticmethod
    def _commit_release(conn, oid) -> None:
        """⭐ 提交本单的写事务 ⇒ **释放写锁**（下一单的 `PaperPortfolio` 才抢得到）。

        ⚠ 提交失败**不得**再抛 —— 否则异常会冲出 `_execute_order` 打断整轮撮合
        （⚠ 而本轮其余订单本来是好的 ⇒ 一个坏单拖垮一整轮）。失败只告警。
        """
        try:
            conn.commit()
        except Exception as e:
            logger.warning("异步订单 %s 提交失败(写锁可能未释放): %s", oid, e)

    def _handle_exec_failure(self, conn, oid, err) -> bool:
        """撮合失败 ⇒ **有界重试**，用尽才落终态 `failed`。返回是否已终态。

        ⚠⚠ **为什么不是「异常 ⇒ 立刻 `failed`」**（本项第一版就是那样，现已被本条取代）：
        照「看见过的那一次失败」造的终态守卫只在**那一个**方向上有效（准则 18）——
        异常里既有**永久性**的（代码/契约错），也有**瞬时**的（DB 忙、网络抖动、抢锁超时），
        而「立刻终态」对**瞬时**那一半**失明**：一次 DB 忙就**永久误杀**一张合法订单，
        且此后每轮都不再重试（看起来一切正常）。
        ⚠ 修法**刻意不做**「瞬时 / 永久」的**类型白名单** —— 白名单是
        「对名单外的**永远沉默**」的形状（记忆 `work-style-guard-shape-default-deny`），
        必然漏类，而漏掉的那一类会被静默当成永久错。
        ⇒ 改成**默认重试**（**类别无关、无名单**）：任何异常都重试到上限 ——
          永久错只是多占 N 个 tick，瞬时错能自愈。⭐ **默认重试 > 白名单分类**。
        ⚠ 上限可调：`MAX_ORDER_RETRIES = 1` 即恢复「异常立刻终态」的字面语义。
        ⚠ **只写异常【类型名】**（⛔ 不写消息 —— DB 比日志永久，消息可能回显凭据类 URL）。
        ⚠ 用 `COALESCE(notes,'')`：SQLite 里 `NULL || 'x'` 结果是 **NULL**（会把原有 notes 抹成空）。
        ⚠ 本方法自身失败也不得再抛（否则一个坏单打断整轮撮合）。
        """
        try:
            row = conn.execute(
                "SELECT COALESCE(retry_count,0) FROM pending_orders WHERE id=?", (oid,)).fetchone()
            n = int(row[0]) + 1 if row else 1
            if n < MAX_ORDER_RETRIES:
                conn.execute(
                    "UPDATE pending_orders SET retry_count=?, notes=COALESCE(notes,'')||? WHERE id=?",
                    (n, f" [第{n}次失败:{type(err).__name__},待重试]", oid))
                conn.commit()
                logger.warning("异步订单 %s 第 %d/%d 次失败 ⇒ 留 pending 待重试: %s",
                               oid, n, MAX_ORDER_RETRIES, err)
                return False
            conn.execute(
                "UPDATE pending_orders SET status='failed', retry_count=?, "
                "notes=COALESCE(notes,'')||? WHERE id=?",
                (n, f" [失败:{type(err).__name__},已重试{n}次]", oid))
            conn.commit()
            logger.warning("异步订单 %s 重试 %d 次仍失败 ⇒ 终态 failed: %s", oid, n, err)
            return True
        except Exception as e:
            logger.warning("异步订单 %s 的失败处理本身出错: %s", oid, e)
            return False

    @staticmethod
    def _record_trade_memory(symbol, direction, qty, price, portfolio, notes,
                             signal_id, strategy_name, async_order_id=None):
        """成交后写 trade_decision 记忆(原因 + 信号源), 失败静默不阻断撮合。

        与 daemon._record_trade_memory 同源(AgentMemory.smart_remember),
        让学习系统能看到异步订单(限价/分批)的成交, 而非只盯同步路径。

        08-27 修: 必须传 ``dedup_key``。默认指纹是 ``"{方向}:{代码}"``, 按
        (类别,日期,指纹) 去重 —— 分批入场把一个信号拆成 3 笔、指纹完全相同, 后两笔
        被静默合并进第一笔(实测 300771 三笔只留下"分批1/3")。用 ``async_order_id``
        (pending_orders 主键, 每笔唯一)作锚点, 既保每笔独立又对重复撮合幂等。
        """
        try:
            from datetime import date as _date
            from src.agent.memory import AgentMemory
            is_etf = symbol[0] in ("1", "5") and len(symbol) == 6
            tag = "[ETF]" if is_etf else ""
            strat = strategy_name or "async"
            acct = f"[{portfolio}]" if portfolio else ""
            content = (f"{tag}{acct}{direction} {symbol} {strat} | 价格:{price:.2f} 量:{qty}"
                       f" | {notes or ''}")
            key = (f"async:{portfolio}:{async_order_id}" if async_order_id
                   else f"async:{portfolio}:{direction}:{symbol}:{signal_id}")
            AgentMemory().smart_remember(
                category="trade_decision",
                content=content[:300],
                # ⚠⚠ 2026-09-29（账本 `A111`）：**异步成交侧同样必须带 `context`** ——
                #   它与 `trading_daemon._record_trade_memory` 是**同源的两个写者**，
                #   两边都缺 ⇒ 那 62 行 `context=None` ⇒ `backfill_tn_outcomes` 第一道守卫就丢。
                #   ⭐ 本处**比同步侧多一样东西**：`signal_id` **就在这里**（同步侧没有）⇒
                #   一并写进 `source_signal_id`，供将来「成交↔信号」追溯（⚠ 按外部复核：
                #   **只做追溯/去重，⛔ 不参与 T+N 锚**）。⭐ 锚仍取**成交日**（入场时刻）。
                #   ⛔ `record_origin="execution"` 见同步侧的长注释：**不带它 = 静默双计**。
                context=json.dumps({
                    "symbol": symbol,
                    "direction": direction,
                    "signal_date": str(_date.today()),     # ⭐ 锚 = 成交日（入场时刻）
                    "check_date": str(_date.today()),
                    "execution_date": str(_date.today()),
                    "record_origin": "execution",
                    "anchor": "fill",
                    "source_order_id": async_order_id,
                    "source_signal_id": signal_id,
                }, ensure_ascii=False),
                outcome="executed",
                importance=0.55,
                date=str(_date.today()),
                dedup_key=key,
            )
        except Exception as e:
            logger.debug("trade_decision 记忆写入失败 %s: %s", symbol, e)

    def _place_verify_after_fill(self, conn, symbol, qty, price, portfolio):
        """BUY 成交后, 挂次日开盘验证止损单(跌0.5%止损)。"""
        from datetime import timedelta
        execute_at = (datetime.now() + timedelta(days=1)).isoformat()
        stop_price = round(price * 0.995, 2)  # 跌0.5%止损
        conn.execute("""
            INSERT INTO pending_orders(symbol, direction, quantity, limit_price,
                                       order_type, status, portfolio, confidence,
                                       created_at, execute_at, notes)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)
        """, (symbol, "SELL", qty, stop_price, "verify", "pending",
              portfolio, 0.5, datetime.now().isoformat(), execute_at,
              f"信号后验证止损: 买入价{price:.2f}, 止损{stop_price:.2f}"))

    # ============================================================
    # 工具方法
    # ============================================================

    @staticmethod
    def _get_price(quotes_df, symbol: str) -> Optional[float]:
        """从行情 DataFrame 取价格。"""
        if quotes_df is None or len(quotes_df) == 0:
            return None
        try:
            match = quotes_df[quotes_df["code"].astype(str).str.zfill(6) == symbol.zfill(6)]
            if len(match) > 0:
                return float(match.iloc[0]["price"])
        except Exception:
            pass
        return None

    @staticmethod
    def _is_trading_time() -> bool:
        """只在交易时段撮合(遵守A股规则)。"""
        now = datetime.now().time()
        morning = dt_time(9, 30) <= now <= dt_time(11, 30)
        afternoon = dt_time(13, 0) <= now <= dt_time(15, 0)
        return morning or afternoon

    def get_pending_stats(self) -> dict:
        """挂单统计。⚠ 返回值**新增**键 `failed_orders`（既有的 `pending_orders` 不变）。

        ⭐ 总账 `126`：`failed` 终态此前只写不入账 ⇒ 「累积了多少」**没有任何地方看得见**。
        这里把 `failed` 计数暴露出来，超过 `FAILED_WARN_THRESHOLD` 时出**计数告警**。
        ⚠ 用 `SUM(status='x')`（SQLite 里布尔求和），⛔ 不另开两次连接（准则 32：一次量、一处出）。
        """
        conn = sqlite3.connect(DB, timeout=30)
        try:
            row = conn.execute(
                "SELECT SUM(status='pending'), SUM(status='failed') FROM pending_orders"
            ).fetchone()
        finally:
            conn.close()
        n = int((row[0] if row else 0) or 0)
        n_failed = int((row[1] if row else 0) or 0)
        if n_failed > FAILED_WARN_THRESHOLD:
            logger.warning(
                "异步订单 failed 终态累积 %d 笔（阈值 %d）⇒ 需关注；超龄行由 purge_failed_orders 回收",
                n_failed, FAILED_WARN_THRESHOLD)
        return {"pending_orders": n, "failed_orders": n_failed}

    def purge_failed_orders(self, older_than_days: int = FAILED_RETENTION_DAYS) -> int:
        """回收**年龄超过 `older_than_days`** 的 `failed` 终态行，返回删除行数。

        ⭐ 这是总账 `126` 的**回收侧**（准则 13）。⛔ 只删 `status='failed'`：
          `pending` 是活的（每次撮合都靠它）· `filled`/`cancelled` 是正常终态、可能有下游。
        ⚠ 截止值用 `datetime.now()`（与写者 `created_at` 同一钟同一 isoformat ⇒ 字典序可比、
          准则 32），⛔ 不用 `datetime('now')`（UTC，差 8 小时）。
        ⚠ **绝不抛**：本仓的 `_init_table`/`process_pending_auto` 契约是「坏单不打断整轮」
          ⇒ 自吞异常并留 `logger.warning` 痕迹（与 `_handle_exec_failure` 同契约）。
        """
        try:
            cutoff = (datetime.now() - timedelta(days=int(older_than_days))).isoformat()
            conn = sqlite3.connect(DB, timeout=30)
            try:
                cur = conn.execute(
                    "DELETE FROM pending_orders WHERE status='failed' AND created_at < ?",
                    (cutoff,))
                n = int(cur.rowcount or 0)
                conn.commit()
            finally:
                conn.close()
            if n:
                logger.info("异步订单保留策略: 回收 %d 笔超龄(>%d天)的 failed 终态行",
                            n, older_than_days)
            return n
        except Exception as e:
            logger.warning("failed 终态回收失败（本次跳过，不影响撮合）: %s", e)
            return 0

    def _maybe_purge_failed(self) -> None:
        """每【自然日】至多跑一次 `purge_failed_orders`（⚠ 幂等节流，⛔ 不每 tick 扫表）。"""
        today = datetime.now().date().isoformat()
        if getattr(self, "_last_purge_day", None) == today:
            return
        self._last_purge_day = today
        self.purge_failed_orders()

    def process_pending_auto(self) -> dict:
        """自动拉取 pending 订单股票的行情, 然后撮合。daemon 每个 tick 调用。"""
        try:
            # ⭐ 总账 126：回收侧每【自然日】一次 —— ⚠ 必须【早于】下面的空 pending 早退，
            #   否则「一笔挂单都没有」时（正是 failed 可能累积的时候）永远轮不到它。
            self._maybe_purge_failed()
            pending = self.get_pending_stats()
            if pending["pending_orders"] == 0:
                return {"filled": 0, "cancelled": 0, "failed": 0}

            # 拉取 pending 订单涉及的股票
            conn = sqlite3.connect(DB, timeout=30)
            symbols = [r[0] for r in conn.execute(
                "SELECT DISTINCT symbol FROM pending_orders WHERE status='pending'").fetchall()]
            conn.close()

            from src.data.sources.sina_client import SinaClient
            sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
            quotes = sc.get_stock_quotes(symbols[:50])
            return self.process_pending(quotes)
        except Exception as e:
            logger.debug("异步订单撮合: %s", e)
            return {"filled": 0, "cancelled": 0, "failed": 0}
