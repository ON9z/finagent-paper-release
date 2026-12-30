# mairui 正式调度方案（高风险项 · 2026-09-17）

> 触发：用户标 **「高风险：来源不明，24h 内建立正式调度」**。
> 背景：`limitup_pool_mairui` 表内 **1,281 天（2020-01-02 → 2026-09-16）**，
> 但**全仓无回补脚本、无调度、无执行日志** —— 数据靠**手动/对话层操作**，不可复现。

## 一、现状（实测）

| 项 | 值 |
|---|---|
| 采集脚本 | `src/data/market/limitup_pool_mairui.py`（**存在且可用**）|
| 调度 | **无** —— `*.bat` / `*.ps1` / `scheduler.py` **零引用** |
| 唯一引用 | `scripts/data_source_registry.py`（**登记**，非调用）|
| 额度 | **500 次/天**（免费档），`--limit 400` 默认留余量 |
| 历史 | 1,281 天，**月分布均匀**（2020-01:16天 / 02:20 / 03:22 …）→ 非一次性批量 |
| **结论** | **来源不明**（licence 09-14 到位，1,281 天 ÷ 500/日 ⇒ 至少 3 天）|

## 二、为什么必须调度（三个理由）

1. **不可复现**：无脚本/无日志 ⇒ 换机器/重装后无法重建这条链路
2. **T+1 会漏**：脚本 `end = now - 1day`（涨停池 T+1 定稿）⇒ **每天必须跑一次**才不断档
3. **数据价值明确**：封单资金 `zj` 是 **#295 排板成交率**的关键维度，且是**唯一**能回 2020 的源

## 三、方案（推荐 A：挂 scheduler 事件）

### 3.1 为什么挂 scheduler 而不是 schtasks

| | scheduler 事件 | schtasks |
|---|---|---|
| 交易日判断 | ✅ 内置 `_TRADING_DAY_EVENTS` | ❌ 需自己写守卫 |
| 状态可观测 | ✅ `_last_status` → `/api/health` | ❌ 只能看日志 |
| 与重活协调 | ✅ 可纳入 #136 的重活互斥（将来） | ❌ 与 scheduler 互不知情（**#136 的根因**）|
| 幂等续跑 | ✅ 脚本自带 `_fetched_dates()` 跳过已采 | 同 |

**→ 挂 scheduler**，且**不**再加一个 schtasks（避免加重 #136）。

### 3.2 具体改动

```python
# src/agent/scheduler.py — SCHEDULE 表新增一条
("mairui_ztgc", time(18, 40), "mairui涨停池(T+1)"),
# 进 _TRADING_DAY_EVENTS（依赖当日收盘数据，非交易日跳过）

# src/web_server.py — 新增 handler（照抄 factor_pnl 的 subprocess 隔离范式）
elif event_name == "mairui_ztgc":
    import subprocess
    r = subprocess.run([py, "-m", "src.data.market.limitup_pool_mairui", "--days", "3"],
                       cwd=str(Path(__file__).parent.parent),
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=600)
    # --days 3 是**容错**：漏跑一天也能补回来；脚本自身幂等跳过已采
```

**为什么 18:40**：排在 `qfq_daily`(16:30~) 与 `zzshare_semantic`(18:30) 之后，
**且不与 post_market 争**（post_market 15:05~17:5x）。`--days 3` 保证断档自愈。

### 3.3 额度核算

- 每天 1 次调度 × `--days 3` ⇒ 最坏 3 次请求/天（已采的会跳过，通常 1 次）
- 上限 500/天 ⇒ **占用 <1%** ✓
- ⚠️ **500/天的其余额度目前全闲置** —— mairui 还有**跌停池 / 资金流 / 因子库 / 竞价**等端点未开发
  （见记忆 `finagent-mairui-source`）→ **另立 backlog**

## 四、验收

1. 手动跑一次 `python -m src.data.market.limitup_pool_mairui --days 3` → 应输出「无待采日期」或补少量
2. 挂上后**次日**查 `/api/scheduler` 的 `events_status.mairui_ztgc == "ok"`
3. 次日 `SELECT MAX(trade_date) FROM limitup_pool_mairui` 应 = 前一日（T+1）

## 五、待人工确认

- **1,281 天究竟谁采的**：licence 09-14 到位 + 500/日 ⇒ 至少 3 天。**无日志可证**。
  → 若用户记得是某次人工批量，请补一行记录；**无论来源如何，本调度都要加**。
- mairui 其余端点是否值得接（尤其**跌停池**与**竞价**，现有源覆盖如何）→ 待评估。
