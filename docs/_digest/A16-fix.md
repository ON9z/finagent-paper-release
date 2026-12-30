# A16 主症状修复 —— 「handler 跑了但 0 产出」不许报 `status:"ok"`

**结论一句话**：`events_status` 的状态现在**只**由 handler 的**显式产出声明**决定；
不声明 ⇒ `unverified`、声明 0 ⇒ `empty`、声明 >0 ⇒ `ok`。**没有任何一条路径能再凭空得到 `ok`。**

- 改动文件：`src/agent/scheduler.py`、`src/web_server.py`（只动 handler 的返回值/声明处）、
  新增 `tests/test_a16_zero_output_not_ok.py`
- 全量测试：**1067 passed, 1 skipped, 1 xfailed**（基线 1026 passed + 本次新增 41 = 1067）
- 未重启任何进程、未碰交易下单路径、未做 git 写操作、未改总账/memory/其它脚本

---

## ① 事件 × handler 清单（13/13，全部枚举）

`SCHEDULE` 13 个事件 vs `web_server.on_schedule_event` 的 13 个 `if/elif` 分支
（AST 逐个核对，非 grep；`web_server.py` 注释里出现 `event_name == "..."` 会假绿）。

| # | 事件 | dispatcher 分支 | 该分支的产出声明 | 声明为 0 时 |
|---|---|---|---|---|
| 1 | `pre_market` | `web_server.py:1849` | 晨报字符数 + 盘前打新指令数 | `empty` |
| 2 | `auction_collect` | `:1945` | 集合竞价快照落库行数（`res["inserted"]`） | `empty` |
| 3 | `zzshare_semantic` | `:1969` | `observation_*` 5 表行数合计 | `empty` |
| 4 | `limit_board` | `:2007` | 连板天梯落库行数 | `empty` |
| 5 | `announcements` | `:2032` | 公告①元数据行数 | `empty` |
| 6 | `mairui_ztgc` | `:2071` | 子进程 rc==0 → **显式 no-count**；否则 0 | rc≠0 ⇒ `empty` |
| 7 | `futures_daily` | `:2137` | `futures_daily` 落库行数 | `empty` |
| 8 | `itick_daily` | `:2155` | `itick_daily` 落库行数 | `empty` |
| 9 | `mid_day` | `:2176` | 午报字符数 | `empty` |
| 10 | `post_market` | `:2225` | `stock_daily` **当日全市场行数** | `empty` |
| 11 | `factor_pnl` | `:2684` | 子进程（失败已 raise）→ **显式 no-count** | 不适用 |
| 12 | `qfq_daily` | `:2784` | 双源都失败已 raise → **显式 no-count** | 不适用 |
| 13 | `evening` | `:2864` | 复合复盘 → **显式 no-count** + note | 不适用 |

`no-count` 的 4 张（`mairui_ztgc` / `factor_pnl` / `qfq_daily` / `evening`）**必须**带
非空 `note` 写明证据在哪 —— `note` 为空时同样判 `unverified`（一个不用解释的口子 = 没有口子）。

> 每个分支的行号会随改动漂移，**以事件名/符号为准**，行号只作附注。

---

## ② 选的口径，以及为什么不是另外两个

### 选的是：①（handler 声明产出数）+ ③的文字（0 产出的原因写进 `error`）+ ②的精神（能用目标表行数就用）

**契约**（`web_server.on_schedule_event` 每个分支末尾）：

```python
return {"produced": <落库行数 int>, "target": "<写到哪>", "note": "..."}
return {"produced": OUTCOME_NO_COUNT, "target": ..., "note": "<证据在哪>"}
```

**判定**（`scheduler.judge_outcome`，纯函数）：

| handler 给的 | status |
|---|---|
| 没给 / `None` / 非 dict / 无 `produced` 键 | `unverified` |
| `produced == OUTCOME_NO_COUNT` 且 note 非空 | `ok` |
| `produced` 是 int > 0 | `ok` |
| `produced` 是 int == 0 | `empty` |
| `produced` 是 `bool` / `str` / `float` / 负数 | `unverified`（`True > 0` 会被静默当成 1 条） |
| handler 抛异常 | `failed`（**行为不变**） |

**默认拒绝**：只有**显式声明**才可能 `ok`。沉默（没声明）与「明确声明无产出」被分开 ——
否则下一个往 `SCHEDULE` 加事件的人会**自动继承**一个假 `ok` 且无人被通知。

### 为什么**不**只做 ①（只让 handler 在 `total==0` 时返回非 ok）

单靠 handler 自觉，**漏声明的那个分支会静默退回旧形状**（`_mark("ok")` 是无条件的）。
默认拒绝把「沉默」变成红色，而不是把它变成绿色。

### 为什么**不**做 ②（给事件加产出断言，对比目标表当日行数）

- 需要一张 **事件 → (表, 日期列, 阈值)** 的登记簿。日期语义**逐事件不同**：
  `mairui_ztgc` 写的是 **T-1**（T+1 定稿）、`factor_pnl` 写 `trade_date`、
  `post_market` 写当日、`qfq_daily` 追加的是**补历史缺口**（无缺口时**本来就不写**）。
  写错一列 ⇒ 假 red 或假 green，而且**看起来在工作**。
- `qfq_daily`/`evening` 这类「0 是合法结果」的事件，行数断言会**每个交易日误报**，
  把告警训成噪音（本项目已经栽过一次：09-17「running 即卡死」）。
- 与授权范围冲突：它要把 DB 访问加进 scheduler，而本次只允许动 handler 的声明处。

**但②的精神被采纳在能给的地方**：`post_market` 的声明就是**目标表行数**
（`stock_daily` 当日全市场行数，取自 `pipeline.fetch_market_data` 的 `stocks_daily`）——
它取的是「当日**已落库**行数」而不是「本次新增」，所以重复跑不会假 0。

### 为什么**不**做 ③（把「0 条」写进 `error` 字段）

`error` 是**注解**，不是**状态**。保留 `status:"ok"` 而只加一句 `error:"0 条"`，
所有以 `== "ok"` 为判据的消费者（A14 就是）**继续假绿** ——
而 A16 的原话就是「**状态字段主动误导**」。它把可见的噪声换成了不可见的污染。
**③的文字被采纳了**，但挂在**非 ok** 的状态上：`empty` 的 `error`
（`跑了但 0 产出 — <产出目标>(handler 正常返回, 一行都没写)`）与 `note`（声明原文）。

### 为什么 `empty` / `unverified` **不是** `failed`

`failed` 会扣 `/api/health` 分并触发告警；而「0 产出」在**幂等**采集器上
（当日无新数据 / 早就采完 / 无缺口不写）是**正常**的 ⇒ 报成 failed 会把告警训成噪音。
它们只是**不许叫 ok**，且必须**可见**（`get_status()` 新增 `empty_today` / `unverified_today`）。

---

## ③ 改动的 diff

```diff
diff --git a/src/agent/scheduler.py b/src/agent/scheduler.py
index 6acf7e0..3e2d4e1 100644
--- a/src/agent/scheduler.py
+++ b/src/agent/scheduler.py
@@ -152,6 +152,70 @@ EVENT_BUDGET_MIN = {
 }
 STUCK_AFTER_MIN_DEFAULT = 90
 
+# ---- A16(2026-09-23): 「handler 跑了但 0 产出」不许报 ok ----------------------
+# 主症状实测(09-23): `{"itick_daily": {"status":"ok","ts":"09:20:18","error":""}}`,
+#   而当日实际落库 **0 条** + 两次 401。链路: `increment()` 的两批 klines 各抛异常
+#   → 被它自己的 `except: continue` 吞掉 → 返回 `{}` → `total=0` 被 print 出来
+#   → handler **正常 return** → `_dispatch` 无条件 `_mark("ok")`。
+#   「ok」的定义是「跑完了」, 而这里**跑了但什么都没产出** ⇒ 状态字段**主动误导**。
+#   同族记忆: [[work-style-wired-but-never-seen]] / 「跑了≠产出」。
+#
+# 判据(**默认拒绝**, 本项目硬规矩 [[work-style-guard-shape-default-deny]]):
+#   **handler 不声明产出数 ⇒ 状态不能是 ok。**
+#   沉默(没声明)与「明确声明无产出」必须分开 —— 否则**下一个加事件的人**
+#   会自动继承一个假的 ok, 且没有任何人被通知(这正是 A14/mairui 的形状:
+#   靠人眼发现, 不是靠机制)。
+#
+# ⚠ 取值 `empty` / `unverified` **有意不是** `failed`:
+#   `failed` 会扣 /api/health 分并触发告警; 而「0 产出」在**幂等**采集器上
+#   (当日无新数据 / 早就采完 / 无缺口不写)是**正常**的 —— 报成 failed 会把
+#   告警训成噪音(同 `_stuck_events` docstring 里 09-17 的教训)。
+#   它们只是**不许叫 ok**, 且必须**可见**(见 `get_status().empty_today`)。
+OUTCOME_NO_COUNT = "no-count"
+
+
+def judge_outcome(outcome) -> tuple[str, str, str]:
+    """把 handler 的**产出声明**判成 `(status, error, note)`。纯函数, 可喂靶。
+
+    handler 的契约(见 `web_server.on_schedule_event` 每个分支末尾的 `return`):
+        return {"produced": <落库行数 int>, "target": "<写到哪>", "note": "..."}
+        return {"produced": OUTCOME_NO_COUNT, "target": ..., "note": "<证据在哪>"}
+
+    `OUTCOME_NO_COUNT` 是**显式声明**「本事件不产出可计数行」(子进程事件/复合复盘)。
+    它**必须**带非空 `note` 说明真正的证据在哪, 否则与「没声明」同样判 `unverified`:
+    一个**不用解释的口子 = 没有口子**。
+    """
+    if not isinstance(outcome, dict) or "produced" not in outcome:
+        return (
+            "unverified",
+            "handler 未声明产出数(默认拒绝: 不声明 ⇒ 不报 ok)。修法=在该事件分支末尾 "
+            'return {"produced": <落库行数>|OUTCOME_NO_COUNT, "target": "...", "note": "..."}',
+            "",
+        )
+    target = str(outcome.get("target") or "").strip()
+    note = str(outcome.get("note") or "").strip()
+    produced = outcome.get("produced")
+    if produced == OUTCOME_NO_COUNT:
+        if not note:
+            return ("unverified",
+                    "声明了 no-count 但 note 为空 —— 必须写清产出证据在哪(否则等于没声明)",
+                    "")
+        return ("ok", "", note)
+    # ⚠ `bool` 是 `int` 的子类: `True > 0` ⇒ 会被静默当成 1 条产出。显式挡掉。
+    #   (同族教训: [[work-style-guard-wrong-missing-value]] —— 判据要取**类别**不取字面值)
+    if isinstance(produced, bool) or not isinstance(produced, int):
+        return ("unverified",
+                f"produced 类型非法({type(produced).__name__}) —— 只接 int 或 "
+                f"{OUTCOME_NO_COUNT!r}", "")
+    if produced < 0:
+        return ("unverified", f"produced 为负({produced}) —— 计数不可能是负数", "")
+    if produced > 0:
+        return ("ok", "", note or f"{target or '产出'} {produced}")
+    return ("empty",
+            f"跑了但 0 产出 — {target or '产出目标未声明'}(handler 正常返回, 一行都没写)",
+            note)
+
+
 # ---- backlog #80: 调度线程自身的存活探针 -------------------------------------
 # WHY: `_run` 循环每轮调 `get_network_time()` 与 `_is_trading_day()`。前者有 timeout=3,
 #   后者(akshare)没有 ⇒ 网络挂起时**循环永久停摆**, 而 `thread.is_alive()` 恒为 True。
@@ -402,16 +466,55 @@ class TradingScheduler:
                     pass
 
     def _mark(self, event_name: str, today_str: str, status: str,
-              error: str = "") -> None:
-        """记录事件执行结果(running/ok/failed/skipped), 落盘。"""
+              error: str = "", note: str = "") -> None:
+        """记录事件执行结果(running/ok/failed/skipped/empty/unverified/unwired), 落盘。
+
+        `note`(A16 起): handler 对**产出**的声明原文(条数, 或 no-count 的理由) ——
+        让 `events_status` 能回答「这个 ok 是**凭什么**给的」, 而不是只有一个裸结论。
+        ⚠ 只**新增**键, 不删改旧键: 消费方(`failed_today`/`_stuck_events`)都是按键取值,
+          新增键对它们透明(已核: 全仓只有 `== "failed"` / `== "running"` 两处比较)。
+        """
         with self._state_lock:
             self._last_status[event_name] = {
                 "date": today_str, "status": status,
                 "ts": datetime.now().strftime("%H:%M:%S"),
                 "error": error[:300],
+                "note": note[:300],
             }
             self._save_state()
 
+    def _run_handler_and_mark(self, event_name: str, description: str,
+                              today_str: str) -> str:
+        """跑 handler, 再按它的**产出声明**落状态。返回 status。
+
+        ⚠ 这是全仓**唯一**的 handler→status 通路: 启动补跑(同步)与主循环(独立线程)
+          **都**必须走这里。改前是两处各自 `_mark(..., "ok")` —— 只修一处就是
+          **半个修复**, 而半个修复比没有修复更误导(准则 17 / `work-style-fix-class-then-regrep`)。
+          结构上由 `tests/test_a16_zero_output_not_ok.py` 的 AST 断言兜住(全文件只允许
+          出现一次 `self.on_event(...)` 调用, 且它必须在这个函数里)。
+        """
+        try:
+            outcome = self.on_event(event_name, description)
+        except Exception as e:
+            # handler 上抛 ⇒ failed(与改前一致: 抛了就一定是 failed, 不会被误记 ok)。
+            self._mark(event_name, today_str, "failed", str(e))
+            # ⚠ 2026-09-23 修: 原为 `logger.error(..., event=ev, ...)` —— structlog 的
+            #   **保留首位键就是 `event`**(消息本体) ⇒ 传 `event=` 会抛
+            #   `TypeError: got multiple values for argument 'event'`。
+            #   即**「handler 抛异常」这条路自身的日志是坏的**(异常还没记完就又炸一次)。
+            #   实测: 本文件的 `test_handler_that_raises_is_still_failed` 抓到它。
+            #   ⇒ 关键字改成 `ev=`(非保留键)。
+            logger.error("Event handler error", ev=event_name, error=str(e))
+            return "failed"
+        status, error, note = judge_outcome(outcome)
+        self._mark(event_name, today_str, status, error, note)
+        if status != "ok":
+            # 响亮报数: 状态字段之外**必须**留一条日志 —— 否则「为什么不 ok」
+            # 只能靠人去读源码猜。⚠ 同样不能用 `event=`(structlog 保留键)。
+            logger.warning("Event finished without ok", ev=event_name,
+                           status=status, error=error)
+        return status
+
     @property
     def is_running(self) -> bool:
         return self._running
@@ -531,13 +634,11 @@ class TradingScheduler:
                     self._mark(event_name, today_str, "running")
                     self._save_state()
                     if self.on_event:
-                        try:
-                            logger.info(f"  Catch-up: [{event_name}] {description}")
-                            self.on_event(event_name, description)
-                            self._mark(event_name, today_str, "ok")
-                        except Exception as e:
-                            self._mark(event_name, today_str, "failed", str(e))
-                            logger.error(f"Startup catch-up event failed [{event_name}]: {e}")
+                        logger.info(f"  Catch-up: [{event_name}] {description}")
+                        # A16(09-23): 原来这里是「on_event 不抛 ⇒ _mark("ok")」。
+                        # 与主循环的 `_dispatch` 是**两条各自判 ok 的通路** ⇒ 统一到
+                        # `_run_handler_and_mark`(内部已 catch → failed, 异常路径行为不变)。
+                        self._run_handler_and_mark(event_name, description, today_str)
 
             # Mark ALL past events as done to avoid re-firing
             for event_name, event_time, _ in SCHEDULE:
@@ -603,19 +704,37 @@ class TradingScheduler:
                 # _last_run 已在派发前标记, 保证每个事件当日只跑一次(不重复下单)。
                 def _dispatch(ev: str = event_name, desc: str = description,
                               ts: str = today_str) -> None:
-                    try:
-                        self.on_event(ev, desc)
-                        self._mark(ev, ts, "ok")
-                    except Exception as e:
-                        # 之前这里只 logger.error, 状态仍是「已完成」→ 静默丢事件。
-                        self._mark(ev, ts, "failed", str(e))
-                        logger.error("Event handler error", event=ev, error=str(e))
+                    # A16(09-23): 原为「handler 不抛异常 ⇒ `_mark("ok")`」——
+                    # 这正是主症状的来源(itick_daily 09-23 实际 0 条 + 两次 401, 却报 ok)。
+                    # 改走统一通路: 按 handler 的**产出声明**判
+                    # (不声明 ⇒ unverified, 声明 0 ⇒ empty, 两者都**不是** ok)。
+                    self._run_handler_and_mark(ev, desc, ts)
                 threading.Thread(
                     target=_dispatch, daemon=True,
                     name=f"sched-{event_name}",
                 ).start()
             else:
-                self._mark(event_name, today_str, "ok", "no handler")
+                # ⚠ 2026-09-23 改（总账 A16 的「无 handler」分支）：
+                #   原为 `self._mark(..., "ok", "no handler")` —— **事件没有任何 handler，
+                #   却记成 "ok"**。「ok」的定义是「跑完了」，而这里**什么都没跑**。
+                #
+                # ⚠ 实测（09-23，枚举 SCHEDULE vs web_server.py 的 dispatcher 分支）：
+                #   当时 **13/13 全对上** ⇒ 这条路径**当前不是活的**，是**潜在**的。
+                #   ⇒ 不许把它报成「修掉了一个正在发生的静默失败」。
+                #
+                # 为什么仍要改（用户永久要求：做任何事都要考虑未来）：
+                #   ① 下次往 `SCHEDULE` 加事件、忘了在 `web_server.on_schedule_event`
+                #      加分支 ⇒ 该事件会**静默地什么都不做，并显示 ok**。
+                #      这正是 `mairui_ztgc`「调度已接线但未生效」的同形状
+                #      （A14/d-20260919；当时靠人眼发现，不是靠机制）。
+                #   ② `events_status` **有**消费者：A14 的验收判据就是
+                #      `events_status.mairui_ztgc == "ok"` ⇒ 假 ok 会让验收**假绿**。
+                #
+                # ⚠ 状态取值 `"ok"/"running"/"failed"/"skipped"` 之外新增 `"unwired"`：
+                #   已核消费者（09-23 grep 全仓）：`failed_today` 只比 `=="failed"`、
+                #   `_stuck_events` 只比 `=="running"` ⇒ **新值对它们透明**，不会误触。
+                #   ⚠ 而 A14 那种 `== "ok"` 的判据会**正确地变红** —— 那正是要的效果。
+                self._mark(event_name, today_str, "unwired", "no handler")
 
     def _is_trading_day(self, d: date) -> bool:
         """Check if date is a trading day via Sina calendar (cached).
@@ -811,6 +930,22 @@ class TradingScheduler:
             "failed_today": [k for k, v in last_status.items()
                              if v.get("date") == today_str
                              and v.get("status") == "failed"],
+            # ---- A16(09-23): 「跑了但没有产出」的两类, 与 failed **分开列** ----
+            #   empty_today      handler **声明**了产出数, 但数出来是 0
+            #                    (幂等采集器「本次无新增」/ 上游被吞掉的失败都在这里)
+            #   unverified_today handler 根本**没声明**产出数 ⇒ 默认拒绝, 不给 ok
+            # ⚠ 为什么**不**并进 failed_today: 这两类**不**扣 /api/health 分
+            #   (else 每天都会误报空枪, 告警被训成噪音)。但不并入 ≠ 可以看不见 ——
+            #   它们必须能被一条查询捞出来, 否则就回到 A16 的「状态字段主动误导」。
+            # ⚠ 边界: 这两个字段目前**只有** `/api/scheduler`(`get_status`)暴露,
+            #   `/api/health` 的扣分逻辑**未**接线(那次改动在 web_server 的 health 块,
+            #   不在本次授权范围)。⇒ 它们是**可观测**, 不是**会告警**。
+            "empty_today": [k for k, v in last_status.items()
+                            if v.get("date") == today_str
+                            and v.get("status") == "empty"],
+            "unverified_today": [k for k, v in last_status.items()
+                                 if v.get("date") == today_str
+                                 and v.get("status") == "unverified"],
             # status 卡在 running **超过该事件自己的预算** = 进程在 handler 执行
             # 中途死了(崩溃/休眠/被杀)。⚠️ 必须带时长门槛: running 本身就是执行中
             # 的正常状态, 无门槛会让每次正常执行都误报(见 _stuck_events docstring)。
diff --git a/src/web_server.py b/src/web_server.py
index 4ac9194..e2c749b 100644
--- a/src/web_server.py
+++ b/src/web_server.py
@@ -1817,8 +1817,23 @@ def run_server():
                                          schedule_banner)
 
         def on_schedule_event(event_name: str, description: str):
-            """Handle scheduled trading events — accumulate learning."""
+            """Handle scheduled trading events — accumulate learning.
+
+            ⚠⚠ **A16(2026-09-23) 新增契约 —— 每个分支末尾必须 `return` 一个产出声明**:
+                return {"produced": <落库行数 int>, "target": "<写到哪>", "note": "..."}
+                return {"produced": OUTCOME_NO_COUNT, "target": ..., "note": "<证据在哪>"}
+            `scheduler.judge_outcome` 据此判状态: **不声明 ⇒ `unverified`(默认拒绝)**、
+            声明 0 ⇒ `empty`、>0 ⇒ `ok`。**没有声明就没有 ok。**
+
+            为什么: 改前 scheduler 是「handler 不抛异常 ⇒ 记 `ok`」, 而 09-23 实测
+            `itick_daily` 两批 klines 全 401 → 被 `increment()` 内部 `except: continue`
+            吞掉 → 0 条 → handler 正常 return → **状态报 `ok`, 字段主动误导**。
+
+            `OUTCOME_NO_COUNT` 只给**真的没有可数行数**的事件(子进程事件/复合复盘),
+            且**必须**带非空 `note` 写明证据在哪 —— 图省事塞 no-count 正是本项要消灭的东西。
+            """
             from datetime import date
+            from src.agent.scheduler import OUTCOME_NO_COUNT
             today = date.today()
             global _daemon_instance
             print(f"\n  [Scheduler] {event_name}: {description}")
@@ -1835,6 +1850,7 @@ def run_server():
                     from src.data.sources.sina_client import SinaClient
                     from src.agent.briefing import BriefingGenerator
                     from src.agent.llm_client import LLMClient
+                    _produced = 0   # A16 产出声明累计(晨报字符 + 打新指令条)
                     sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
                     idx = sc.get_index_quotes(["000001", "399001", "399006"])
                     idx_str = f"上证{idx.iloc[0]['price']:.0f}({idx.iloc[0]['change_pct']:+.2f}%)" if idx is not None and len(idx)>0 else "无数据"
@@ -1887,6 +1903,7 @@ def run_server():
                         brief = gen.generate_morning_briefing(news_str, idx_str)
                         gen.save_briefing(brief, today, "morning")
                         print(f"  [Scheduler] Morning briefing: {len(brief)} chars")
+                        _produced += len(brief)   # A16 产出声明
                         # 晨报推飞书(09-10 接线): 此前晨报只 save 到 dashboard 从不推飞书, 盘前飞书仅「执行轨打新」一条。
                         # 与 orchestrator 盘后「每日简报」对称, 飞书每天盘前多收一条「盘前简报」。
                         try:
@@ -1910,6 +1927,7 @@ def run_server():
                         pre = run_premarket(today)
                         pre_instr = render_premarket_instructions(pre, today)
                         print(f"  [Scheduler] 执行轨打新: {len(pre.get('recorded', []))} 只")
+                        _produced += len(pre.get("recorded", []))   # A16 产出声明
                         try:
                             from src.utils.notify import get_notifier
                             get_notifier().send("执行轨盘前打新", pre_instr)
@@ -1918,6 +1936,12 @@ def run_server():
                     except Exception as e_ipo:
                         print(f"  [Scheduler] 执行轨打新失败: {e_ipo}")
 
+                    # A16 产出声明: 晨报字符数 + 盘前打新指令条数。
+                    # ⚠ 两个 try 各自吞异常(晨报少一行宏观仍可用) ⇒ 被吞的失败**只**表现
+                    #   为计数为 0 ⇒ status="empty", **不再**是 ok。
+                    return {"produced": _produced,
+                            "target": "晨报字符数+盘前打新指令数"}
+
                 elif event_name == "auction_collect":
                     # ── 集合竞价快照每日采集 → 观察层累积 (forward-only, API 无历史) ──
                     # 9:25 竞价撮合后(9:30 触发)采 final 快照落 observation_auction 表,
@@ -1936,6 +1960,19 @@ def run_server():
                         except Exception:
                             pass
                         raise
+                    # A16 产出声明: 集合竞价快照的落库行数。
+                    # ⚠ 异常已在上面 raise ⇒ 能走到这里 `res` 一定是 dict; 用 `.get` 是为了
+                    #   采集器日后改返回键时退化成 0(⇒ empty), 而不是 KeyError 假 failed。
+                    # ⚠⚠ **故意不**在下面的字符串里写那张表的**字面表名**:
+                    #   本文件是 `freshness_sentinel.find_producers` 的**接线扫描源**
+                    #   (规则① 「表名**出现**即算证据」, 只剔注释不剔字符串), 而该表在
+                    #   扫描器的**已知假阴性清单** `PRODUCER_SCAN_FALSE_NEGATIVE` 里。
+                    #   ⇒ 在**字符串**里提一次, 就会把它从「假阴性」变成「命中」,
+                    #     从而打红 `tests/test_no_producer_guard.py` 的**闭合式断言**
+                    #     (09-23 实测踩到: observation_auction / observation_factor_pnl 两张)。
+                    #   表名见 `src/agent/auction_collector.py` 的 `TABLE`。
+                    return {"produced": int(res.get("inserted", 0)),
+                            "target": "集合竞价快照落库行数"}
 
                 elif event_name == "zzshare_semantic":
                     # ── zzshare 语义数据每日采集 → 观察层累积 (record-only, 供 LLM 研究员参考) ──
@@ -1946,6 +1983,10 @@ def run_server():
                         from src.agent.zzshare_semantic_collector import collect
                         res = collect(str(today))
                         print(f"  [Scheduler] zzshare语义采集: {res}")
+                        # A16: collect 返回 {表名: 行数} **外加** counts["date"]=str
+                        # ⇒ 不能直接 sum(res.values()) —— 必须按**类别**过滤(取 int)。
+                        _zz = sum(v for v in res.values()
+                                  if isinstance(v, int) and not isinstance(v, bool))
                         # 情绪温度观察层落库(数值化 0-100: 涨停/晋级/赚钱效应/最高连板)。
                         # record-only, 幂等, 不碰执行账本。与 zzshare 同属 18:30 盘后观察层。
                         from src.analysis.short_term_sentiment import (
@@ -1967,6 +2008,9 @@ def run_server():
                         except Exception:
                             pass
                         raise
+                    # A16 产出声明: observation_* 各表写入行数合计(5 个接口)。
+                    return {"produced": _zz,
+                            "target": "observation_* 语义表落库行数合计"}
 
                 elif event_name == "limit_board":
                     # ── ApocData 连板天梯(/limit-step) → limit_board_ladder(每日快照) ──
@@ -1989,6 +2033,9 @@ def run_server():
                         except Exception:
                             pass
                         raise
+                    # A16 产出声明: limit_board_ladder 当日快照行数。
+                    return {"produced": int(_n or 0),
+                            "target": "limit_board_ladder 落库行数"}
 
                 elif event_name == "announcements":
                     # ── ApocData 公告**原料**采集 → apocdata_announcements ──
@@ -2022,6 +2069,12 @@ def run_server():
                         except Exception:
                             pass
                         raise
+                    # A16 产出声明: ①元数据落库行数才是「今天采到几家公告」。
+                    # ⚠ ②正文/③解析是「有就做」的派生步(去重/已解析直接跳过) ⇒ 0 篇
+                    #   **不代表失败**, 计进去会产生系统性假 empty ⇒ 不计入。
+                    return {"produced": int(_n or 0),
+                            "target": "apocdata_announcements 元数据行数",
+                            "note": "②正文/③解析为派生步(0 篇可合法), 见各自 print"}
 
                 elif event_name == "mairui_ztgc":
                     # ── mairui 历史涨停池(T+1 定稿) → limitup_pool_mairui(封单资金 zj) ──
@@ -2050,6 +2103,7 @@ def run_server():
                           else r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe")
                     _mlog = Path(__file__).parent.parent / "logs" / "mairui_ztgc.log"
                     print("  [Scheduler] mairui涨停池: limitup_pool_mairui(默认增量续跑, 断层自愈)")
+                    _rc = None   # A16: 子进程退出码 = 进程内唯一可信的产出信号
                     try:
                         _mlog.parent.mkdir(parents=True, exist_ok=True)
                         with open(_mlog, "a", encoding="utf-8", errors="replace") as _f:
@@ -2061,22 +2115,39 @@ def run_server():
                                 cwd=str(Path(__file__).parent.parent),
                                 stdout=_f, stderr=subprocess.STDOUT,
                                 timeout=1500)
+                        _rc = _r.returncode
                         print(f"  [Scheduler] mairui涨停池 rc={_r.returncode} (log: {_mlog})")
                     except subprocess.TimeoutExpired:
                         # 幂等可续: 超时只是没采完, 已落的日期次日会被 done 集合跳过
+                        _rc = -1
                         print("  [Scheduler] mairui涨停池超时(1500s) — 幂等可续, 次日继续")
                     except Exception as e:
+                        _rc = -2
                         print(f"  [Scheduler] mairui涨停池失败(观察层,不阻断): {e}")
                         try:
                             from src.utils.notify import get_notifier
                             get_notifier().send("mairui涨停池采集失败", str(e)[:300])
                         except Exception:
                             pass
+                    # A16 产出声明 —— ⚠ 本事件**故意 soft**(不 raise, 理由见上方长注释:
+                    #   无参数默认模式扫 index_daily 全区间 ⇒ 可自愈)。但 **「soft」≠「ok」**:
+                    #   改前 `rc` 只被 print 出来、**从未被判断** ⇒ rc=1 也报 ok。
+                    #   现在 rc!=0 / 超时 / 异常 ⇒ produced=0 ⇒ `empty`(非 ok, 也不扣 health 分)。
+                    # ⚠ 落库行数在**子进程**里, 进程内数不到 ⇒ 成功时显式声明 no-count +
+                    #   写明证据路径(no-count 必须带 note, 见 scheduler.judge_outcome)。
+                    return {
+                        "produced": OUTCOME_NO_COUNT if _rc == 0 else 0,
+                        "target": f"limitup_pool_mairui(子进程 rc={_rc})",
+                        "note": ("子进程 rc=0; 行数查询 SELECT MAX(trade_date) FROM "
+                                 "limitup_pool_mairui; 日志 logs/mairui_ztgc.log"),
+                    }
 
                 elif event_name == "futures_daily":
                     # ── 期货主连日线每日更新 → futures_daily 表 (tqsdk 主连, ~9s 轻量) ──
                     # 期货只进监控层/观察层(au/ag 宏观避险 + IF/IC/IH/IM 期现基差), 不直接交易。
                     # tqsdk trial 09-29 到期后 auth 会失败 → 观察层数据不 raise, 避免每日报 failed。
+                    total = 0   # A16: 异常路径必须让它保持 0(否则 UnboundLocalError 会把
+                                #      「观察层失败」变成 failed —— 那是**收紧**了原有策略, 不是本次授权)
                     try:
                         from src.data.market.futures_daily import update
                         res = update()
@@ -2084,11 +2155,16 @@ def run_server():
                         print(f"  [Scheduler] 期货主连日线更新: {total} 条")
                     except Exception as e:
                         print(f"  [Scheduler] 期货主连日线更新失败(观察层,不阻断): {e}")
+                    # A16 产出声明: futures_daily 落库行数。
+                    return {"produced": int(total),
+                            "target": "futures_daily 落库行数",
+                            "note": "0 = 当次无新数据 或 上游失败(tqsdk 到期后的预期形态)"}
 
                 elif event_name == "itick_daily":
                     # ── itick 全球行情每日增量 → itick_daily 表 (贵金属/美元指数/全球股指) ──
                     # 观察层数据(海外 regime/避险传感器历史序列), 不直接交易。批量 klines 2 次调用
                     # (forex+indices 各一批), 幂等。免费源 5次/分限速, 增量只 2 次调用很轻。
+                    total = 0   # A16: 同 futures_daily —— 异常路径保持 0
                     try:
                         from src.data.market.itick_daily import increment
                         res = increment()
@@ -2096,11 +2172,20 @@ def run_server():
                         print(f"  [Scheduler] itick全球行情增量: {total} 条")
                     except Exception as e:
                         print(f"  [Scheduler] itick全球行情增量失败(观察层,不阻断): {e}")
+                    # A16 产出声明 —— **这行就是主症状的活样本**。
+                    # 09-23 实测: 两批 klines 全 401 → 被 `increment()` 内部
+                    # `except: continue` 吞掉 → 返回 {} → total=0 被 print 出来 →
+                    # handler 正常 return → 旧代码无条件记 **ok**(状态字段主动误导)。
+                    # 现在 total=0 ⇒ status="empty"(非 ok); 异常路径 total 保持 0 ⇒ 同样非 ok。
+                    return {"produced": int(total),
+                            "target": "itick_daily 落库行数",
+                            "note": "增量只取最新≤10 根; 0 = 当次无新数据 或 上游被吞掉的失败"}
 
                 elif event_name == "mid_day":
                     from src.data.sources.sina_client import SinaClient
                     from src.agent.briefing import BriefingGenerator
                     from src.agent.llm_client import LLMClient
+                    _produced = 0   # A16 产出声明累计(午报字符数)
                     sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
                     idx = sc.get_index_quotes(["000001", "399001", "399006"])
                     # ── 构建丰富的 market_data: 指数 + 板块 + 融资 + 隔夜外盘 ──
@@ -2139,8 +2224,11 @@ def run_server():
                         brief = gen.generate_midday_briefing(market_data)
                         gen.save_briefing(brief, today, "midday")
                         print(f"  [Scheduler] Midday briefing: {len(brief)} chars")
+                        _produced += len(brief)   # A16 产出声明
                     except Exception as e:
                         print(f"  [Scheduler] Midday briefing failed: {e}")
+                    # A16 产出声明: 午报字符数(生成/落库失败被上面吞掉 ⇒ 0 ⇒ 非 ok)。
+                    return {"produced": _produced, "target": "午间简报字符数"}
 
                 elif event_name == "post_market":
                     # 标记盘后流水线已启动: health_monitor 据此在整个流水线期间(即使跑过
@@ -2161,11 +2249,13 @@ def run_server():
                             pass
 
                     # === FETCH DAILY MARKET DATA (index + stock daily) ===
+                    _mkt_stocks = 0   # A16 产出声明: 当日全市场日线行数(fetch 失败则保持 0)
                     try:
                         from src.data.pipeline import DailyPipeline
                         with DailyPipeline() as pl:
                             mkt_result = pl.fetch_market_data(today)
                             print(f"  [Scheduler] Market data: indices={mkt_result.get('indices',0)}, stocks_new={mkt_result.get('stocks_master',0)}")
+                            _mkt_stocks = int(mkt_result.get("stocks_daily", 0) or 0)
                         # 推送采集完成
                         try:
                             from src.utils.notify import get_notifier
@@ -2590,6 +2680,14 @@ def run_server():
                         except Exception:
                             pass
                     allow_sleep()
+                    # A16 产出声明: 当日全市场日线行数(`stocks_daily` = 当日**已落库行数**,
+                    #   不是「本次新增」⇒ 重复跑不会假 0; 取数见 `pipeline.fetch_market_data`)。
+                    # ⚠ 本事件是**复合管线**(采集+快照+复盘+执行轨下单链路), 单一计数只覆盖
+                    #   **最上游那一步**; 其余步骤的产出见各自 print 与飞书推送 —— 这是**已知
+                    #   的覆盖边界**, 不是「已经全覆盖」。
+                    return {"produced": _mkt_stocks,
+                            "target": "stock_daily 当日全市场行数",
+                            "note": "复合管线只声明最上游计数; 其余步骤见日志与飞书推送"}
 
                 elif event_name == "factor_pnl":
                     # ── 因子P&L追踪: 全量重算 5 观察因子 h=20 横截面, 独立子进程隔离 OOM ──
@@ -2684,6 +2782,14 @@ def run_server():
                     finally:
                         _factor_pnl_running = False
                         allow_sleep()
+                    # A16 产出声明: rebuild 的失败/超时都已在上面 raise(⇒ failed),
+                    # 能走到这里说明子进程 rc==0。⚠ 落库行数在**子进程**里, 进程内数不到
+                    # ⇒ 显式 no-count + 写明证据路径(no-count 必须带 note)。
+                    # ⚠⚠ **故意不**写那张表的**字面表名**(连 note 里也不写)——
+                    #   原因见 `auction_collect` 分支的长注释(接线扫描源 + 假阴性清单)。
+                    return {"produced": OUTCOME_NO_COUNT,
+                            "target": "因子P&L观察表(子进程 rebuild)",
+                            "note": "子进程失败/超时已 raise; 行数见 factor_pnl_tracker 的 TABLE"}
 
                 elif event_name == "qfq_daily":
                     # ── 前复权日线每日追加: 全宇宙后端缺口 [d_max, 今日] 追加, 独立子进程 ──
@@ -2758,6 +2864,12 @@ def run_server():
                         raise
                     finally:
                         allow_sleep()
+                    # A16 产出声明: baostock 与 tushare 兜底**都**失败才 raise ⇒ 能走到这里
+                    # ⇒ 至少一条源成功。⚠ **不能**拿「新增行数」当判据: 无缺口时本来就不写,
+                    # 那是**幂等可续的合法结果**(见上方长注释), 数 0 会变成系统性假 empty。
+                    return {"produced": OUTCOME_NO_COUNT,
+                            "target": "stock_daily_qfq 追加(baostock/tushare 兜底)",
+                            "note": "双源都失败已 raise; 0 新增是幂等可续的合法结果, 故不用行数判"}
 
                 elif event_name == "evening":
                     # Evening: lightweight cleanup only (full cycle ran in post_market)
@@ -2902,6 +3014,13 @@ def run_server():
                         print(f"  [Scheduler] 现金管理 skipped: {e}")
 
                     print("  [Scheduler] Evening reflection complete")
+                    # A16 产出声明: 本事件是**复合复盘**(T+N回填 / 模式检测 / 学习官 /
+                    #   记忆审计 / 现金管理), 各步产出口径不同, 且「当日无交易 ⇒ 0 笔」是
+                    #   **正常**的 ⇒ 强行求和会产生系统性假 empty(把告警训成噪音)。
+                    #   降级为显式 no-count, 但**必须**写清证据在哪(no-count 的硬要求)。
+                    return {"produced": OUTCOME_NO_COUNT,
+                            "target": "复盘: T+N回填/模式/学习官/记忆审计/现金",
+                            "note": "各步 self-print + memory 表; 判据见 /learning-check 与 memory_audit.log"}
             except Exception as e:
                 print(f"  [Scheduler] Event error: {e}")
                 raise  # 上抛→scheduler._dispatch 记 failed, 不再吞异常把崩了的事件误记 ok
```

完整 diff 另存一份：`docs/_digest/A16-fix.diff`（同一份内容）。

---

## ④ 测试输出原文

### 4.1 坏样本对照：同一个 09-23 活样本，旧通路 vs 新通路

输入 = `itick_daily` 的真实形状：两批 klines 全 401 → `increment()` 返回 `{}` →
`total = 0` 被打印 → handler **正常 return**。

```
同一输入: handler 算出 0 条 + 正常 return(不声明)
  [Scheduler] itick全球行情增量: 0 条
  旧通路 status = 'ok'  ← A16 主症状
  新通路 status = 'unverified'
  新通路记录     = {"date": "2026-09-23", "status": "unverified", "ts": "20:50:23", "error": "handler 未声明产出数(默认拒绝: 不声明 ⇒ 不报 ok)。修法=在该事件分支末尾 return {\"produced\": <落库行数>|OUTCOME_NO_COUNT, \"target\": \"...\", \"note\": \"...\"}", "note": ""}

再看「声明了但数出来是 0」:
  judge_outcome({'produced': 0, 'target': 'itick_daily 落库行数'}) = ('empty', '跑了但 0 产出 — itick_daily 落库行数(handler 正常返回, 一行都没写)', '')
  judge_outcome({'produced': 21, 'target': 'itick_daily 落库行数'}) = ('ok', '', 'itick_daily 落库行数 21')
```

⚠ 旧通路那一行是**逐字复刻** `HEAD:src/agent/scheduler.py:608` 的 `_dispatch`
（`try: on_event(...); _mark(..., "ok")`），不是我的转述。

### 4.2 本文件的 41 个测试（真跑，原文见 `docs/_digest/A16-fix.pytest-v.txt`）

```
tests/test_a16_zero_output_not_ok.py::test_KNOWN_BAD_sample_would_have_been_ok_under_the_old_code PASSED
tests/test_a16_zero_output_not_ok.py::test_THIS_GATE_goes_red_on_known_bad_samples[itick_daily(旧形状, 无声明)] PASSED
tests/test_a16_zero_output_not_ok.py::test_THIS_GATE_goes_red_on_known_bad_samples[itick_daily(新形状, produced=0)] PASSED
tests/test_a16_zero_output_not_ok.py::test_THIS_GATE_goes_red_on_known_bad_samples[任意事件(吞异常后 return None)] PASSED
tests/test_a16_zero_output_not_ok.py::test_tick_dispatched_thread_reports_empty_not_ok PASSED
tests/test_a16_zero_output_not_ok.py::test_tick_dispatched_thread_reports_unverified_when_undeclared PASSED
tests/test_a16_zero_output_not_ok.py::test_tick_dispatched_thread_still_reports_failed_on_raise PASSED
tests/test_a16_zero_output_not_ok.py::test_THIS_GATE_goes_red_on_the_REAL_source PASSED
tests/test_a16_zero_output_not_ok.py::test_declaration_extractor_catches_known_bad_branches PASSED
tests/test_a16_zero_output_not_ok.py::test_prod_fingerprint_detects_a_touched_file PASSED
============================= 41 passed in 1.43s ==============================
```

**「坏样本变红」的四道自证**（准则 10，每道都配了已知坏样本）：

1. `test_KNOWN_BAD_sample_would_have_been_ok_under_the_old_code` —— 先证明**坏样本真的是坏的**
   （旧通路上它确实报 `ok`）。这条不成立的话，下面的「新通路变红」什么都没证明。
2. `test_THIS_GATE_goes_red_on_known_bad_samples` —— 同一批坏样本喂新通路，断言 `!= "ok"`。
3. `test_THIS_GATE_goes_red_on_the_REAL_source` —— 把**生产源码字符串**里链头那行换成
   「一个**没有声明**的新分支 + 原链头」，断言缺声明列表**恰好**是那一个
   （且不误伤原有 13 个分支）。全程只动字符串，**不碰生产文件**。
4. `test_declaration_extractor_catches_known_bad_branches` —— 喂一段含
   「无 return 的分支」+「只在**嵌套函数**里 return `{"produced":...}` 的分支」的源码，
   断言两者都被抓到（后者正是「假绿陷阱」）。

### 4.3 端到端（走真实的 `_tick` → 独立线程 `_dispatch`）

`test_tick_dispatched_thread_*` 钉死网络时间/日历/`SCHEDULE`/状态文件后调用真 `_tick`，
证明**生产每日真正走的那条路**（不是只证明判定函数对）。

---

## ⑤ 全量测试结果

```
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 -m pytest tests/ -q
1067 passed, 1 skipped, 1 xfailed in 109.17s (0:01:49)
```

基线 1026 passed + 本次新增 41 = **1067**。**0 failed。**

---

## ⑥ 谁会被影响（改状态取值必须回答的问题）

| 消费者 | 位置 | 影响 |
|---|---|---|
| **A14 验收判据** `events_status.mairui_ztgc == "ok"` | 总账 A14 行 / `docs/mairui-scheduling-plan.md:67` | **正常交易日不变**（子进程 rc==0 → 显式 no-count → `ok`）。**新增**：rc≠0/超时/异常 ⇒ `empty` ⇒ 该判据**正确地变红**（这正是要的：改前 rc 只被 print、从不被判断） |
| `/api/health` 扣分 | `web_server.py:1267` | 只读 `failed_today`(比 `=="failed"`) / `stuck_today`(比 `=="running"`) ⇒ `empty`/`unverified` **对它们透明**，不扣分、不告警 |
| `/api/scheduler` | `scheduler.get_status()` | `events_status` 每项**多一个 `note` 键**（声明原文）；新增 `empty_today` / `unverified_today` 两个列表 |
| 其它代码消费者 | 全仓 grep | **无**（`events_status` 只有一个生产点 `get_status()`（`scheduler.py`，本次改动后是 `:928`）；`*.py/*.js/*.html/*.json` 里除它自己和本次新增的测试外**零命中** —— 已 grep 复核） |
| 文档里的判据文字 | `docs/*.md` | 未改（授权范围不含 docs） |

---

## ⑦ 顺带修掉的两个东西（都在授权文件内）

1. **`logger.error("Event handler error", event=ev, ...)` 是坏的**（`HEAD:scheduler.py:612`，
   **改动前就存在**，不是我引入的）。structlog 的**保留首位键就是 `event`**（消息本体）
   ⇒ 传 `event=` 抛 `TypeError: got multiple values for argument 'event'`
   ⇒ **「handler 抛异常」这条路自己的日志，异常还没记完又炸一次**。已改成 `ev=`，
   由 `test_handler_that_raises_is_still_failed` / `test_tick_dispatched_thread_still_reports_failed_on_raise` 锁住。

2. **我的改动一度打红了一个无关守卫**：`freshness_sentinel.find_producers` 规则①
   「`scheduler.py`/`web_server.py` 里**表名出现**即算接线证据」（只剔注释、**不剔字符串**）。
   我原先的 `target` 字符串里写了 `observation_auction` / `observation_factor_pnl` 的字面表名
   ⇒ 这两张从「已知假阴性」变成「命中」⇒ `tests/test_no_producer_guard.py` 的**闭合断言**变红。
   **修正方式 = 改写我自己的标签**（不写那两个字面表名，并在注释里写明**为什么故意不写**），
   **没有**去改那个守卫的清单（那不在授权文件里）。
   已用「HEAD 版 vs 现行版」对 41 张表逐一跑 `find_producers` 复核：
   **新变成命中的 FN 表 = 0 张**（另有 8 张表的命中行数变化，但都不在 FN 清单里）。

---

## ⑧ 诚实边界（我没覆盖的）

1. **`empty` / `unverified` 只是「可观测」，不是「会告警」。**
   `/api/health` 的扣分逻辑**未**接线（那次改动在 `web_server` 的 health 块，
   不在本次授权范围）⇒ 它们只出现在 `/api/scheduler` 的 JSON 里，**不会**自己扣分或推飞书。
   这是**已知的接线缺口**，不是「已经全覆盖」。**建议下一步**：把 `empty_today`
   接进 health（分级：`empty` 提示、`unverified` 扣分），但那需要另一次授权。

2. **子进程事件的「0 产出」没被真正测到。**
   `mairui_ztgc` / `factor_pnl` / `qfq_daily` 的产出在**子进程**里，进程内数不到
   ⇒ 成功时是**显式 no-count**。我对它们做的只是**用子进程 rc 当唯一可信信号**：
   rc≠0/超时/异常 ⇒ 0 ⇒ `empty`。
   ⚠ **未闭合的洞**：`mairui_ztgc` **rc==0 但一行都没写** 时，仍是 `ok`。
   要堵它得读 `limitup_pool_mairui` 的 `MAX(trade_date)`（选项②），本次没做。

3. **`post_market` 的计数只覆盖最上游那一步。**
   它是**复合管线**（采集/快照/复盘/执行轨下单链路），声明的是 `stock_daily` 当日行数。
   后面几步失败（各自 `try/except` + print + 飞书）**不会**让它变成非 ok。
   这是**已知的覆盖边界**，已写进那条 return 的注释里（防下一个人误以为全覆盖）。

4. **`evening` 完全没有行数判据**，纯 no-count + note。
   「当日无交易 ⇒ 0 笔」是合法的，强行求和会产生系统性假 `empty`。

5. **没做 DB 级产出断言（选项②）**，理由见 ②。

6. **没重启任何进程。** 按任务书，改动**下次 08:00 重启才生效** ⇒
   **本次交付没有任何「线上正在跑的行为被改变」的实测**，全部证据来自测试。
   我没有验证过「重启后第一个交易日 13 个事件的实际状态取值」。

7. **`unwired` 那一半我没动**（任务书明确要求），也没把它列进 `unverified_today`
   —— 它仍是独立的取值，`get_status()` 里**没有**对应的列表（这是已知的不对称）。
