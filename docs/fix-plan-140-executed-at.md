# #140 修复方案 —— `executed_at` 日期钉为 `target_date`（**纯文档，未改任何代码**）

> 触发：用户要求「先看 diff、确认 `target_date` 来源、写 diff（不执行）、加测试」。
> 本文是**方案 + diff**，**不含任何已落地的改动**。

---

## 0. 先纠正我自己：「4 处」是估算，`executed_at` 写入点实际有 **10 个**

穷举（`grep -n executed_at src/`）：

| # | 位置 | 路径 | 时间来源 |
|---|---|---|---|
| 1 | `portfolio.py:448` | sqlite3 `execute_buy` INSERT | `now = _dt.datetime.now().isoformat()`（L423） |
| 2 | `portfolio.py:581` | **ORM** `execute_buy` `executed_at=now` | `now = datetime.now()`（L502） |
| 3 | `portfolio.py:610` | 返回 dict（同一次调用） | 同上 |
| 4 | `portfolio.py:658` | sqlite3 `execute_sell` INSERT | `now = _dt.datetime.now().isoformat()`（L644） |
| 5 | `portfolio.py:779` | **ORM** `execute_sell` | `now = datetime.now()`（L718） |
| 6 | `portfolio.py:810` | 返回 dict | 同上 |
| 7 | `paper_broker.py:433` | `_fill_order` `filled_at=datetime.now()` | 硬编码 `datetime.now()` |
| 8 | `trading_daemon.py:2363` | 跳空止损 raw INSERT | `now = _dt.now().isoformat()`（L2350） |
| 9 | `trading_daemon.py:2497` | T+3 退出 raw INSERT | 需确认 |
| 10 | `trading_daemon.py:2693` | 止损/止盈 raw INSERT | `now = dt.now().isoformat()`（L2679） |

**⇒ 但不能全都改** —— 必须**先确定 08-13 00:05（B 类）走的是哪条链**。

---

## 1. 路径判定：B 类走 **ORM path**（有 pending 队列）

`paper_broker.py`：
```
62:  if not getattr(portfolio, '_use_sqlite3', False):
64:      self._order_repo = OrderRepo(portfolio._session)      # ORM path → 有 pending 队列
66:      self._order_repo = None                               # sqlite path → 无队列
270: # sqlite3 direct path: orders execute immediately in place_order, no pending queue
271: if self._order_repo is None:
272:     return {"processed": 0, "filled": 0, ...}             # ← sqlite path 直接返回
```

**实测事实**：order 713/723 的 `placed_at`(08-12 14:30/14:45) **≠** `filled_at`(08-13 00:05)
⇒ **存在「挂单 → 后填」的过程** ⇒ **`_order_repo is not None`** ⇒ **ORM path**。

**完整链路**：
```
orchestrator.process_pending_orders(target_date, price_map)          # 3 处调用
  → paper_broker.process_pending_orders(trade_date, ...)             # L245
      → L321  self._fill_order(order.id, fill_price, order.quantity) # ← 无 trade_date
          → L433  filled_at = datetime.now()                         # ★ 时间戳源 1
      → L394  self._execute_order(order, fill_price, qty)            # ← 无 trade_date
          → L400  portfolio.execute_buy(...) / L413 execute_sell(...)
              → portfolio.py:502  now = datetime.now()               # ★ 时间戳源 2
              → portfolio.py:581  executed_at = now                  # ★ 落库
```

**⇒ 只需改 2 个时间戳源 + 把 `trade_date` 透传下去。**
**⇒ daemon 的 3 处 raw INSERT（2363/2497/2693）不在这条链上**（A/C 类可能来自那里，**需各自单独确认**）。

---

## 2. `target_date` 来源确认（3 个调用点）

| 调用点 | 传入变量 | 来源 |
|---|---|---|
| `orchestrator.py:1457` | `target_date` | SAFE MODE 减仓路径（**C 类 08-25 19:21 出自此处**） |
| `orchestrator.py:1707` | `target_date` | 盘后主流程 |
| `orchestrator.py:1803` | `target_date` | portfolio_2 盘后 |
| `trading_daemon.py:1698` | `today` | 盘中（sqlite path，**立即成交，不经此链**） |

**⇒ 三处 `target_date` 都是「当日交易日」，正是我们要钉的日期。** ✅

---

## 3. Diff（**草案，未执行**）

### 3.1 `paper_broker.py` — `_fill_order` 加 `trade_date`

```diff
-    def _fill_order(self, order_id: int, fill_price: float, fill_qty: int):
-        """Mark order as FILLED."""
+    def _fill_order(self, order_id: int, fill_price: float, fill_qty: int,
+                    trade_date: date | None = None):
+        """Mark order as FILLED.
+
+        #140: filled_at 的**日期部分**必须钉为 trade_date —— 撮合可能发生在
+        post_market 时段(实测最晚 19:21, 甚至跨午夜到次日 00:05), 用 datetime.now()
+        会让成交时间戳落到非交易时段/次日, 导致 num_trades_today 按 executed_at 的
+        日期统计时归属日错位、日频现金对账错配。时刻部分仍取 now()。
+        """
+        _now = datetime.now()
+        if trade_date is not None:
+            _now = datetime.combine(trade_date, _now.time())
         self._order_repo.update_status(
             order_id, "FILLED",
             fill_price=fill_price,
             filled_qty=fill_qty,
-            filled_at=datetime.now(),
+            filled_at=_now,
         )
```

### 3.2 `paper_broker.py` — `_execute_order` 透传

```diff
-    def _execute_order(self, order, fill_price: float, qty: int):
+    def _execute_order(self, order, fill_price: float, qty: int,
+                       trade_date: date | None = None):
+        _now = datetime.now()
+        if trade_date is not None:
+            _now = datetime.combine(trade_date, _now.time())
         ...
             return self.portfolio.execute_buy(
                 symbol=order.symbol, price=fill_price, quantity=qty,
+                executed_at=_now,
                 ...)
             return self.portfolio.execute_sell(
                 symbol=order.symbol, price=fill_price, quantity=qty,
+                executed_at=_now,
                 ...)
```

### 3.3 `paper_broker.py:321` — 传参

```diff
-                    self._fill_order(order.id, fill_price, order.quantity)
+                    self._fill_order(order.id, fill_price, order.quantity, trade_date)
```
（`_execute_order` 调用处同样加 `trade_date=trade_date`）

### 3.4 `portfolio.py` — `execute_buy` / `execute_sell` 加可选参数

```diff
-    def execute_buy(self, symbol, price, quantity, ...):
+    def execute_buy(self, symbol, price, quantity, ..., executed_at=None):
         ...
-        now = datetime.now()
+        now = executed_at or datetime.now()          # L502
```
```diff
-    def execute_sell(self, symbol, price, quantity, ...):
+    def execute_sell(self, symbol, price, quantity, ..., executed_at=None):
         ...
-        now = datetime.now()
+        now = executed_at or datetime.now()          # L718
```

**⇒ 默认 `None` ⇒ 行为完全不变**（向后兼容，all existing callers unaffected）✅

### 3.5 影响面
- **改动文件**：`paper_broker.py`（3 处）、`portfolio.py`（2 处）
- **调用点改动**：`paper_broker.py` 内部 3 处（`_fill_order` ×1、`_execute_order` ×2 分支）
- **外部调用者**：**零改动**（新参数有默认值）
- **sqlite3 path**：**完全不受影响**（其 `_order_repo is None`，L272 直接返回）

---

## 4. 测试方案（新增，硬判据）

**`tests/test_executed_at_date_pinning.py`**：

1. **核心**：构造 `trade_date=D`、`now()` 落在 D+1 凌晨 → 断言落库的 `executed_at` 的**日期 == D**（旧代码在 D+1，**该测试必须在旧代码上失败**）
2. **时刻保留**：断言 `executed_at` 的**时刻部分 == now() 的时刻**（只改日期，不改时间）
3. **向后兼容**：`execute_buy(..., executed_at=None)` → 行为与旧版一致（`executed_at ≈ now()`）
4. **边界**：`trade_date=None` → 不抛异常、退化为 `now()`

---

## 5. 历史 7 笔是否迁移 —— **建议 B（不迁移）+ 标注**

### 方案对比

| 方案 | 收益 | 成本/风险 |
|---|---|---|
| **A 迁移**（改 7 笔 `executed_at` 的日期） | 08-12 日频对账归零（已验证） | ① **改写历史成交记录**（审计上更糟）；② **`sim_daily_snapshots.num_trades_today` 不会重算** ⇒ 迁移后仍不一致；③ 不可逆 |
| **B 不迁移 + 标注**（推荐） | 无副作用 | 需在对比/对账脚本加「已知错位日」清单 |
| **C 部分迁移** | — | 规则难以自洽 |

**⇒ 建议 B**。理由：迁移**修不好** `num_trades_today`（那是快照字段，重算=改历史快照，代价更大），
而**标注**能达到同等的可读性，且不动历史数据。

### 7 笔清单（供标注）

| id | portfolio | symbol | direction | executed_at（现状） | 归属日（修正后） |
|---|---|---|---|---|---|
| 5 | 1 | 600036 | BUY | 2026-07-28 15:05 | 2026-07-28（同时段，无需改） |
| 6 | 1 | 600036 | BUY | 2026-07-28 16:10 | 2026-07-28 |
| 7 | 1 | 600036 | BUY | 2026-07-28 16:13 | 2026-07-28 |
| 8 | 1 | 000001 | BUY | 2026-07-28 16:40 | 2026-07-28 |
| 176 | 2 | 000063 | BUY | **2026-08-13 00:05** | **2026-08-12** ← 唯一跨日 |
| 177 | 2 | 000063 | BUY | **2026-08-13 00:05** | **2026-08-12** ← 唯一跨日 |
| 178 | 2 | 000063 | BUY | **2026-08-13 00:05** | **2026-08-12** ← 唯一跨日 |
| 325 | 2 | 513310 | SELL | 2026-08-25 19:21 | 2026-08-25（同时段） |

**⇒ 真正跨日的只有 3 笔（id 176/177/178），A/C 类的 4 笔只是「非交易时段」而非「跨日」。**
**⇒ 标注成本极低（3 笔），迁移收益也低 ⇒ B 更划算。**
