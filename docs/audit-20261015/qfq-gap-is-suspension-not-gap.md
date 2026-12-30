# qfq「真缺口 9」= 停牌股假阴性（结案 · 2026-10-15）

> 目标 ①（复核全部否定结论）：本条是「缺口/失败」类否定结论中**忽略了一个维度（是否停牌）**的实例。
> 结案：**真缺口 = 0 · 失败 = 0**（9 只全为停牌股，其 qfq 无行是源侧正确行为）。

## 1. 主张（claim）

`scripts/_qfq_gap_rerun.py` 复量报「2026-10-14 缺 9 个 code ⛔」，`backfill_qfq_daily.backfill()`
报「失败 9 只」。**两者都是假阴性**：这 9 只是**停牌（volume=0）股**，`stock_daily_qfq` 里
没有它们的近端行**不是缺口**，而是数据源（baostock）**只出成交日**的必然结果。

9 只 = `000016 002388 002717 002731 300773 301314 600293 600825 688496`。

## 2. 证据（三条独立通路，均 2026-10-15 00:08~00:10 实测）

1. **集合恒等**：2026-10-14 全市场 `volume=0` 恰 **9** 只，且**正是**缺 qfq 的那 9 只
   （交集 9/9 · 补集 0）。对照票 `000001/600519/000002/300750` volume 正常（10⁷~10⁸）。
2. **逐只端点对齐**：每只票 `stock_daily_qfq` 的 `MAX(date)` **正好等于**它 `volume>0` 的最后一天
   （例：002717 qfq→10-12、10-13/14 volume=0；002388 qfq→09-30、其后 volume=0）。
3. **源侧复核（准则 07 换通路）**：同一 `get_qfq_daily`，无缺口票返回**到 20261014**；
   这 9 只只返回**边界那一行**、`002731` 源侧直接「无前复权数据」。
   ⇒ 源是新的，⛔ 不是采集/网络故障。

## 3. 为什么会被记成「失败」（记账缺陷 —— ⭐ **已修**，落点见 §5-③）

- `backfill_qfq_daily.py:209-211`：`df` 非空但 `INSERT OR IGNORE` 全部命中已存在行 ⇒ `added=0`；
  `nd` 只数「非 None 的**空** df」⇒ 也 =0 ⇒ 落进 `:261` **else ⇒ `failed.append(code)`**。
  （对照：真空 df 走 `:254` 记 `no_data`，⛔ 不算失败 —— 停牌这第三种形状**未被覆盖**。）
- `_qfq_gap_rerun.py` 的 `_missing` / `_gap_counts`：按 `stock_daily` 的日期 LEFT JOIN `stock_daily_qfq`
  ⇒ **期望 qfq 在每个 stock_daily 日都有行** —— 与「qfq 由 baostock 成交日构建」的口径**不一致**。

⭐ 这是**两个口径**：`stock_daily_qfq` 的构建口径（成交日）≠ 缺口检查的消费口径（全 stock_daily 日）。

## 4. 可复跑判据（做完 = 下面这条 SELECT 返回 0）

⚠ **域必须与量具 `_qfq_gap_rerun._missing` 逐字一致**：`close>0` **且** `code NOT LIKE '16%'`
（`EXCLUDE_PREFIXES=("16",)`，排 160xxx/161xxx/162xxx 的 LOF/基金 —— 它们本就无 qfq）。
⛔ 漏掉这两条会把 **179** 只 LOF 误算成缺口（我初稿就犯了，当场跑数抓出）。

```sql
-- 「缺 qfq 的 code」全部都有 volume=0（即：没有【非停牌】的缺 qfq code）
SELECT COUNT(*) FROM (
  SELECT s.code FROM stock_daily s
  LEFT JOIN stock_daily_qfq q ON q.code = s.code AND q.date = s.date
  WHERE s.date = (SELECT MAX(date) FROM stock_daily)
    AND s.close > 0 AND s.code NOT LIKE '16%'   -- ← 量具的域
    AND q.code IS NULL                          -- 缺 qfq
    AND s.volume > 0                            -- 但当日有成交 ⇒ 真缺口
);
-- 实测 2026-10-15 00:11：= 0（同域下 分母 6918 / 命中 6909 / 缺 9，与工具逐字对上）
```

⚠ 反向（防止判据恒真 · 准则 05/06）：把 `s.volume > 0` 去掉，同域返回 **9**
⇒ 判据**两个方向都动**（0 vs 9），⛔ 不是恒真。

## 5. 裁决（✅ 用户 2026-10-15 逐字：「判据加「停牌日不算缺口」」）—— 选 **(a)**

⭐ **(a) 已在【判据的全部落点】落地**（准则 23 枚举；⛔ 不是只改一处）：

| # | 落点 | 改动 | 验证 |
|---|---|---|---|
| ① | `scripts/_qfq_gap_rerun.py` `_missing` / `_gap_counts` | SQL 加 `AND s.volume > 0` | selftest 3/3（含停牌负样本）· dry-run 缺 **9 → 0** |
| ② | `scripts/_check_qfq_completeness.py`（SessionStart + commit 闸） | `where` 加 `AND s.volume > 0` | 近 10 日 **0.9978~0.9987 → 逐日 1.0000**，FAIL 0/10 |
| ③ | `backfill_qfq_daily.py` `backfill()` 的 `failed` 桶 | `_fill` 返 `had_error` ⇒ 新增 `covered` 桶（⛔ **不查 volume**，夹具表无该列） | 新用例 + 喂靶 |
| 锁 | `tests/test_qfq_completeness_sql_equivalence.py` | 基准**显式**加 `volume>0` + 夹具加列与停牌负样本 | 6/6（含新增双向用例） |
| 锁 | `tests/test_qfq_nodata_not_retried.py` | 新增 ④（成功但无新行 ⇒ ⛔ 不进 `failed`） | 全过 |
| 锁 | `tests/test_freshness_sentinel.py` | 夹具 `stock_daily` 加 `volume` 列 + 停牌负样本 | 全过 |

⭐ **喂靶证据（准则 10，均为实跑）**：
- 闸的子句：拿掉 `volume>0` 的临时副本 → 新用例**变红** ✅
- backfill 的分流：`covered.append`→`failed.append` 的临时副本 → 逐字复现旧实伤
  `失败 1 只: ['160613']` ⇒ 新用例**变红** ✅

⚠ **反向风险已量**（判据会不会恒真 / 会不会变盲）：`stock_daily.volume IS NULL` **全表 0 / 12,797,295**；
闸阈值仍 `0.995` ⇒ 仍**缺 ≥35 行必红**（`6909×0.005`）⇒ ⛔ 不是恒绿，灵敏度未被削。

⛔ **(b)（停牌日按前收盘结转）未做** —— 它改**生产表语义** ⇒ 不在本次授权面内。

## 6. 影响面（改前后的对照）

生产路径的 qfq 回补走 `backfill_qfq_daily.backfill()`（scheduler 16:30），**只写 qfq 表**；
改动前：`failed` 桶混入停牌股 ⇒ 调度器日志**日日**写「失败 9 只」（⛔ 不污染数据：
`INSERT OR IGNORE` 幂等）。
改动后：它们进**单独一桶** `covered`（= 抓取成功但无新行 = 停牌股 / 已覆盖），
日志不再谎报失败，**且这个数本身可见**（⛔ 不与 `skipped` 合并 —— 合并会让「跳过」说不清）。
