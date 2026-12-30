# DeepSeek 咨询（2026-10-07）：A97 回补该用哪个源

- 时间：2026-10-07 18:05:26
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，3899 字符

---

# Q1 主裁决：用新浪 lscjfb

**结论：用新浪 lscjfb 覆盖这 18,147 行。你的理由成立，但真正硬的那条你没写出来。**

硬依据不是「一致性 > 对齐」，而是：**这一列的定义就是新浪**。`store()` 逐字是 `r0_net/amount*100`（新浪四级口径），窗口内 312/312 逐列精确匹配，685,540 行同源。用东财覆盖 = 在这列里插入第二种定义，而该列**没有定义元数据**，插入后不可见。这比「数值略有差异」严重一档。

## 你漏掉的反向理由（按杀伤力排）

1. **还有第二个写者活着**（最要紧，且与换源无关）。这 18,147 行的形状是「全 0 / 整百分点」，而 `backfill_money_flow_sina.py` 只产出 DECIMAL。说明存在另一条写入路径仍在产坏值。不定位它，这次覆盖完，下一轮同一天还会再产一批。先跑这个再动手：
```sql
SELECT date, count(*) AS bad FROM money_flow_daily
WHERE date>='2026-05-01' AND main_net IS NOT NULL AND caliber<>'DECIMAL'
GROUP BY date ORDER BY date;
```
坏值在某一天后突然出现 → 一次 batch 残留；均匀铺满 104 天 → 有活跃写者。

2. 「下游期望东财定义」——不成立，但有一个必须先确认的前提：`date<'2026-05-01` 的存量是否也已被 --clear 统一为新浪。若是，模型的历史训练集一直是新浪，改回东财才是制造漂移；若否，窗口边界本来就有一个更早的断点，你这次怎么修都不改变它。

3. 东财 push2his 的阈值定义与新浪不同（(C) 明文：600519 主力 -19.1% vs -13.9%）。把 18,147 行对齐东财后，它们与同窗口其余 685,540 行**不可比**，而这正是 (C) 说「没有任何现存闸能看见」的状态。

## 用户那句「从东财重取」怎么处理

**直接按新浪执行，不回去点名。** 依据：仓内规矩（能推出唯一答案就不许问）+ (C) 的 2026-09-02 既有裁决已把「源 = 新浪 lscjfb」定为该列定义。用户原话里「从东财重取」点名源、「维持要回补」只提动作，两者互斥；可推出的唯一解是「源标签写错，意图是修好这列」。在 commit / 工单写明一行即可：

> 源按 2026-09-02 裁决取新浪 lscjfb；用户口头「东财」按标签笔误处理。依据：facts A/B/C。

## 一行验证（改完后与外部复算表 join，差异计数 = 0）

```sql
SELECT count(*) FROM money_flow_daily m JOIN money_flow_sina_recompute s USING(symbol,date)
WHERE m.date>='2026-05-01'
  AND (abs(m.main_net-s.main_net)>0.005 OR abs(m.super_large-s.super_large)>0.005
    OR abs(m.large-s.large)>0.005 OR abs(m.medium-s.medium)>0.005 OR abs(m.small-s.small)>0.005);
```
期望 0（容差 0.005 因发布方保留两位小数）。**诚实说明：单表 SQL 判不了源归属**——`main_net = super_large + large` 在新浪和东财定义下都恒成立，只能当自洽闸，判源必须靠这张外部复算表。

# Q2：选 (b)

**(a) 的致命伤不是精度，是错层。** 这 5,999 行缺的是 `stock_daily` 的分母，用 money_flow 的手段去补，会把 `stock_daily` 的覆盖缺口**永久洗白**——今后没人知道它缺这 5,999 个 (code,date)。第二个伤：一列两种分母定义，且误差与 amount 量级相关（000004 为 6e-9，600519 为 8.6e-4），在因子层表现为与个股市值相关的伪信息，比噪声更坏。

(c) 打标记要改现有表 DDL，且不解决上面的污染，只是让它可见——而 (b) 用 NULL + 缺口登记同样能拿到可见性。

## (b) 的落地形状：三层保险

1. **数据层**：该 5,999 行五列**置 NULL，不置 0**。`0` = 无净流入（合法值），`NULL` = 无数据。现在坏值的根源就是两者混用。
2. **判口径的纯函数**：把 NULL 归第三态 `MISSING`（既不归 DECIMAL，也不归「整百分点」）。捞漏谓词随之退化为 `main_net IS NOT NULL AND caliber<>'DECIMAL'` → **恒 0 行，下一轮捞不出来**。这就是「不会被当成遗漏」的机制保证。
3. **登记层**：gap 视图 / 表记录 `(symbol, date, 'no_amount_in_stock_daily', first_seen)`。把问题退回它真正的层。

## 一行验证

```sql
SELECT count(*) FILTER (WHERE main_net IS NOT NULL AND caliber<>'DECIMAL') AS 残留坏值,
       count(*) FILTER (WHERE main_net IS NULL)                          AS 已知缺口
FROM money_flow_daily WHERE date>='2026-05-01';
```
期望 `(0, 5999)`。

**唯一需要等 dry-run 的地方**：不是 Q1/Q2 的裁决，而是 (b) 的规模。你要看的是「(有分母 ∩ 新浪端点有返回)」的交集——你小样本 120 只里只有 15 行可写，说明 12,148 里可能只有一小部分真能补上。若真实可补数 << 12,148，剩下那批要并入「新浪无返回」类，与 5,999 合并登记。这个数出来再定，**不要提前猜**。

# Q3：必须对照，不豁免

**「方向单调」不成立。** 坏值不是单一形状（全 0 + 整百分点混杂）；全 0 是把票从「有资金流」按到截面上接近中位数的位置，方向随机，不是单调阶跃。且坏值大概率成簇（15/51 前缀 ETF、停牌股集中在特定交易日），成簇 = 截面级系统性缺失，不能当散点噪声处理。

## 形状：改前快照 → 改后比「向未受影响样本靠拢」

1. 改前：`CREATE TABLE mf_snapshot_20261007 AS SELECT symbol,date,main_net,super_large,large,medium,small FROM money_flow_daily;`（70 万行，秒级）
2. 固化受影响集合 `affected(symbol,date)` = 这 18,147 行。
3. 用同一份因子代码跑两次（live 与 snapshot），得到两个 104 长度的日度截面 IC 序列。

## 一行判据（方向性，不需要显著性）

```sql
WITH a AS (SELECT * FROM affected)
SELECT
  avg(f_live.expo) FILTER (WHERE a.symbol IS NOT NULL) AS 受影响_改后,
  avg(f_snap.expo) FILTER (WHERE a.symbol IS NOT NULL) AS 受影响_改前,
  avg(f_live.expo) FILTER (WHERE a.symbol IS NULL)     AS 未受影响_改后
FROM factor_live f_live JOIN factor_snap f_snap USING(symbol,date)
LEFT JOIN a USING(symbol,date)
WHERE f_live.date >= '2026-05-01';
```

**判据：`|受影响_改后 − 未受影响_改后| < |受影响_改前 − 未受影响_改后|`。**
成立 → 覆盖的方向与量纲都对，放行。不成立 → 停，受影响样本被推得更偏，多半是分母或定义错，回查 Q1/Q2。

## 第二条一行（判坏值是成簇还是散点，决定对照的力度）

```sql
SELECT date, count(*) AS bad FROM money_flow_daily
WHERE date>='2026-05-01' AND main_net IS NOT NULL AND caliber<>'DECIMAL'
GROUP BY date ORDER BY bad DESC LIMIT 5;
```

top5 日期占坏值大头 → 成簇，上面的 IC 对照必做且逐日看；均匀铺满 104 天 → 仍做，但预期 IC 变化低于噪声，跑一次即可。
