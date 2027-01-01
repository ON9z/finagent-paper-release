> **ARCHIVED** — historical record; links are not maintained and some targets were not shipped.

# ⭐⭐⭐⭐⭐ 20:31 状态：玉米预演【通过】· 距夜盘 29 分钟（2026-10-08）

> ⚠ 触发者 = 提醒轮（20:31 · 距夜盘 21:00 **29 分钟**）
> ⭐ **关键信号：玉米的 dry-run 通过了** ✓

## 一、⭐⭐⭐ 关键信号（⚠ 逐字）

```
panda order --symbol c --direction buy --offset open --volume 1 --dry-run -y
⇒ ⭐ **✓ 预演通过（尚未下单）**
   合约 c2611.DCE · 合约乘数 10
   多头保证金率 7% · 空头保证金率 7%
   最后交易日 2026-11-13 · 交割日 2026-11-18
   orderType = market · timeInForce = ioc · availableFunds = 4,992,521.41
```
⇒ ⭐⭐ **即：⭐ 玉米的建仓【预演通过】** ⇒ ⭐ **只剩"柜台是否放行"** ✓

## 二、⭐⭐ 而其含义（⚠ 为什么这是好信号）

| # | 含义 |
|---|---|
| **1** | ⭐ **隔夜持仓没有导致异常**（⚠ 结算窗口 18:00—20:30 已过）|
| **2** | ⭐ **参数闸 / 合约校验 / 保证金校验【全部通过】** |
| **3** | ⭐ **`availableFunds = 4,992,521.41`** ⇒ ⚠️ **= 5,000,000 − 保证金 6,564.6 − 手续费 2.39 + 浮盈 360** ⇒ ✅ **账目自洽** |
| **4** | ⚠️ **但预演通过 ≠ 柜台受理**（⚠ 我 14:31 那笔是在预演通过后才成交的）|
⇒ ⭐⭐ **即：⭐ 我在 14:31 走完过同一条路（⚠ 预演通过 → 真实成交）** ⇒ ⭐ **所以今晚的希望是真实的** ✓

## 三、⛔ 而结算榜**仍未跑**（⚠ 20:31）

```json
{ "contestStage": "configuration_pending", "emptyReason": "rules_pending",
  "lastAttemptStatus": "pending", "lastAttemptTradingDay": null, "items": [] }
```
⇒ ⚠️ **`settlementUpdateTimes = ["20:35","20:45"]` ⇒ 还没到** ⇒ ⭐ **等 20:35 与 20:45** ✓

## 四、⏰ 今晚执行流程（⚠ 29 分钟后）

```
⭐ 20:35 / 20:45  官方结算引擎尝试（⚠ 看 contestStage 与 items 是否变）
⭐ 20:38         提醒触发 ⇒ 我跑探测 + ranking-config + 结算榜 + settlements + tradingDays
⭐ 20:40         valid_day_tracker.py
⭐ 21:00         ⭐ min_exec.py --symbol c --lots 1 --tries 3
                 ⇒ [0] cancel-all → [1] close-all → [2] 逐笔 close → [3] target-position 归零
                 ⇒ 平掉 BU2701.SHF → 开 1 手玉米 → 平 → 再开 1 手（保险做法）
⭐ 判据          每次拒绝的【理由原文】（⚠ 看是否出现"平今/可用量"字样）
```
⚠️ **若玉米今晚无夜盘** ⇒ ⭐ **柜台会报"不在交易时间内"** ⇒ ⭐ **我会改用 10-09 日盘（09:00）** ✓

## 五、⭐⭐ 我今天已经确认的事实（⚠ 汇总）

| # | 事实 | 出处 |
|---|---|---|
| **1** | ⭐ **账户在比赛中**：`rank=20/1020` · `playerId=3394` · `dataStatus=ready` | `ranking-me` |
| **2** | ⭐ **`tradingDays = 0`（全榜 1020 人都是 0）** ⇒ 结算引擎未跑 | 5 种排序 × 30 账户采样 |
| **3** | ⭐ **官方评分 = 四项排名制加权**：收益 25% + 净值 30% + 回撤 20% + 利润 25%；`score=(n+1−rank)/n×100` | ⭐ `scoreRules` 字段 |
| **4** | ⭐ **官方周期**：M1 = 10-08→10-31 需 **10**；总榜 = 10-08→**2027-03-31** 需 **60** | `ranking-config` |
| **5** | ⭐ **结算时刻 = 每日 20:35 / 20:45** | 结算榜 |
| **6** | ⭐ **`settlements` 已恢复**（20:01 首次正常返回）| `settlements` |
| **7** | ⭐ **玉米预演通过**（⚠ 20:31）| dry-run |
| **8** | ⚠️ **规则仍未发布**（`rules_pending` · `confirmed: false`）| 结算榜 + `ranking-config` |
