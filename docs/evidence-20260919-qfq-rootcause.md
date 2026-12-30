# stock_daily_qfq 跨代码污染 —— 根因、复现、修复方案

**立案日期**: 2026-09-19 · **取证时刻**: 2026-09-19 14:55 (本地)
**库**: `<EXCLUDED_DATA_ROOT>/database/market_data.db`（全程 `mode=ro` 只读，未写入任何生产数据）
**前序**: 记忆 `finagent-qfq-crosscode-corruption`（2026-09-19 06:33）判定「根因未明，需单独立案」。本文结案。

---

## 0. 结论摘要

| 项 | 结论 |
|---|---|
| **根因** | **baostock 单例 socket 的「响应错位」(response desync)**：`socketutil.send_msg()` 无任何「请求↔响应」配对机制，某次 `recv()` 抛异常时异常被吞、返回 `None`，而**该响应未读走的字节仍留在内核 socket 缓冲区**；下一次为**另一只代码**发的请求会先把这条残留响应整个读走并返回 ⇒ **「请求 000668 拿到 000665 的响应」**。调用方 `_query()` 只看 `error_code`（残留响应是合法成功响应，`error_code=='0'`），且**从不校验响应自带的 `rs.code`** ⇒ 全程静默。 |
| **触发条件** | baostock 服务端**响应迟到**（08-30 起的降级期）导致 `recv()` 撞 30s `setdefaulttimeout` 超时；`backfill_qfq_daily._fill()` 的**重试**（sleep 5s 后同码再查）恰好让「迟到的响应」落进缓冲区，成为**下一只代码**的答案。 |
| **复现** | `logs/_probe_qfq_crosscode_rootcause.py` —— 用**真库 baostock 代码** + 脚本化假 socket，**离线、确定性**复现。输出 `RESULT: REPRODUCED`。 |
| **波及行数** | **2,504 行** = 2,485（2022-07-21~2024-08-08 带，5 对）+ 19（2026-09-09，002910~002930 窗口） |
| **修复推荐** | **(a) 用同盘 tushare 临时表 `stock_daily_qfq_2018_tmp` 就地 UPDATE 那 9 个价格/量列** —— **不需要联外网**，且**已证明与受害自身 qfq 基准同基准**（拼接处 r 差 ≤0.0022%）。09-09 那 19 行改用 (b')（邻日 r 恒为 1 ⇒ qfq=raw）。 |

**⛔ 本文与配套探针均未修改任何生产数据；未修改任何源码。**

---

## 1. 先纠正前序记忆里的一条错误推断

前序记忆写：「偏移量不恒为 +1（665→668 差 3）⇒ 指向『在**已排序的可交易代码列表**上做了一次下标偏移一位』」。

**这条推断是错的。** 用 `rowid`（= 插入顺序，SQLite 行号表）还原写入批次后可见：

- 污染行的 `rowid` 是**连续**的，且**紧跟在源代码区块之后**：
  - `000665` 块 = rowid `3103704..3104202`（499 行）
  - `000668` 块 = rowid `3104203..3104701`（499 行）← **紧接着**，逐字段全等
  - `000669` 块 = rowid `3104702..3105200`（数据正确）
- 「差 3 / 差 2」只是**中间那些代码本来就不在这一批里**（它们无缺口、被可续逻辑跳过）造成的**视觉间距**，不是下标偏移量。

**正确表述：受害者 = 写入循环里紧邻的下一个代码。** 这与「响应错位滞后一条」完全吻合，也解释了为什么 5 对里 `000559→000560`、`000778→000779`、`002900→002901` 是相邻码号。

---

## 2. 根因：举证链

### 2.1 定位写者（先排除 tushare 三条路径）

`stock_daily_qfq` 的 6 个写入点（`grep -rn "INTO stock_daily_qfq\|UPDATE stock_daily_qfq"`）里，**价格列精度**是决定性指纹：

| 表/行 | open | close | 精度 |
|---|---|---|---|
| `stock_daily_qfq` 000559 2022-07-25（**污染带内**） | `5.77672011` | `5.5903743` | **不 round** |
| `stock_daily_qfq_2018_tmp`（tushare 路径）000559 同日 | `5.7767` | `5.5904` | `round(...,4)` |
| `stock_daily_qfq_new`（tushare 路径）000559 同日 | `5.7767` | `5.5904` | `round(...,4)` |
| `stock_daily_qfq` 000559 **2024-09-02**（16:30 baostock 日常追加） | `4.33813024` | `4.33813024` | **不 round** |

- 三条 tushare 路径（`backfill_qfq_tushare.py` / `backfill_qfq_2018.py` / `backfill_qfq_universe.py`）**全部** `round(x, 4)`。
- `src/data/sources/baostock_client.py:_query()` 对 OHLCV **只 `float()`，不 round**（只 round `change_pct`/`turnover`）。
- 污染带的值**不 round** ⇒ 写者是 **baostock 路径 `backfill_qfq_daily.py`**。

**旁证（三条独立）**
1. **750 天分块边界**：`_fill()` 用 `chunk_days=750`。污染带 = `2022-07-21..2024-08-08`，而 `2022-07-20 + 750d = 2024-08-08/09` ⇒ 正好是 `_fill(code, target_start, d_min)` 的**第一块**（`target_start=2022-07-20`，查询含 07-20 但该行已存在被 `INSERT OR IGNORE` 跳过 ⇒ 新增首行 = 07-21）。
2. **区块形状**：每个 code 一段**连续 rowid**、按 code 升序、彼此首尾相接 —— 正是 `for i, code in enumerate(codes)` 里每只一次 `_fill()` 的顺序。
3. **规模**：该批 **1,234 只**（≈ 全市场 6,859 只的 **18%**），与项目记忆 `finagent-qfq-4yr-backfill` 载明的「4 年回补跑到 ~20% 时 baostock 宕机」吻合（该条为**文档性旁证**，非本次实测）。

被排除的候选（各有实测反证）：

| 候选 | 排除依据 |
|---|---|
| `backfill_qfq_tushare.py --commit` | 其临时表 `stock_daily_qfq_new` 里 **000668 的值是正确的自己那份**（2022-07-25 close=`12.1927` ≠ 000665 的 `7.45`）⇒ 它没产生错位；且它 `round(...,4)`，与污染带精度不符。 |
| `backfill_qfq_2018.py` | 同上（`round(...,4)`；且 `stock_daily_qfq_2018_tmp` 对 5 只受害 code **全 499 行都是正确自己那份**）。 |
| `backfill_qfq_universe.py` | ① `round(...,4)`；② 只处理「qfq 里完全不存在的 code」，而 5 只受害 code 早就存在；③ 窗口终点是 `today`，不会停在 2024-08-08。 |
| 「已排序可交易代码列表 +1 下标」 | §1：rowid 证明是**批次内相邻**，非码号下标；中间码号缺失只是「无缺口被跳过」。 |
| `baostock_client._read_guarded` 守护线程超时 | `ResultData.next()` 对 ≤2000 行的结果**不做任何 socket I/O**（`data` 已在 `send_msg` 阶段整段解析进内存），故 60s 读护栏在这条路径上不参与；真正超时发生在 `send_msg()` 的 `recv()`。**但** `_read_guarded` 的设计缺陷（超时后弃线程仍持有 socket）是同族风险，见 §5。 |

### 2.2 机制（读库源码 + 离线复现）

`baostock/util/socketutil.py::send_msg()`：

```python
default_socket.send(bytes(msg, encoding='utf-8'))
receive = b""
while True:
    recv = default_socket.recv(8192)      # ← defaulttimeout=30s（本仓库模块顶层设的）
    receive += recv
    if receive[-13:] == b"<![CDATA[]]>\n":  # ← 唯一的「读完」判据：缓冲区尾部哨兵
        break
...
except Exception as ex:
    print(ex); print("接收数据异常，请稍后再试。")   # ← 吞掉 socket.timeout，**返回 None**
```

三条要害：
1. **协议里没有任何请求↔响应配对字段**（无 request id）。唯一判据是「累积缓冲区尾部 == 哨兵」。
2. **异常被吞、`send_msg` 返回 `None`，但已到达内核缓冲区的字节不会被读走、也不会被丢弃**（socket 是模块级单例 `context.default_socket`，这里既不 close 也不 flush）。
3. `ResultData` **确实**带着真实身份 `data.code`（`history.py:` `data.code = body_arr[7]`），**但仓库 `_query()` 从不校验它**。

`baostock_client._query()`：
```python
if rs.error_code != "0":
    ...
    _record_failure(); return pd.DataFrame(columns=_DAILY_COLS)   # ← 只看 error_code
```
`backfill_qfq_daily._fill()`：
```python
for attempt in range(retries):
    df = get_qfq_daily(code, cs, ce)
    if df is not None and len(df): break
    time.sleep(5 * (attempt + 1))        # ← 重试：给了「迟到响应」落进缓冲区的窗口
...
rows = [(code, ...) for _, r in df.iterrows()]
#        ↑ 循环变量（000668，正确）        ↑ df（其实是 000665 的整条响应）
```

**时间线（一次错位事件）**
1. 请求 `000665`（首次）→ `recv()` 30s 超时 → `send_msg` 返回 `None` → `error_code=10002007` → `_query` 返回空 ⇒ **失败**。
2. `_fill` sleep 5s 后**重试 `000665`** → 此时第 1 次请求的响应已到达缓冲区 → 被读走 → **拿到的是 000665 自己的数据**（延时用上，恰好正确）。
3. 但**第 2 次请求 `000665` 的响应**随后到达，**没人读**，滞留在缓冲区。
4. 下一条请求（`000668`）→ 先读到滞留的那条 → `error_code=='0'`、`data.code=='sz.000665'` ⇒ **把 000665 的整段行情写成 000668 的**。
5. 之后 `000668` 自己的响应又滞留 → 理论上会继续链下去（见 §3 两个事件的差别）。

**为什么 `INSERT OR IGNORE` 让错值永久留存**：错值先落库，之后 tushare 路径（正确的值）因 `INSERT OR IGNORE` 被全部跳过 —— 实测 `stock_daily_qfq_new` 对受害 code 的正确值 497/497 行**全部**与主表不同，即**都没写进去**。

### 2.3 最小复现（离线、确定性）

```
C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe -X utf8 logs/_probe_qfq_crosscode_rootcause.py
```
用**真 `baostock.util.socketutil.send_msg` + 真 `query_history_k_data_plus`**，只把 `context.default_socket` 换成一个脚本化的假 socket（第一次 `recv()` 抛 `socket.timeout`，之后吐出滞留响应）。**无网络、无生产库写入**。实测输出：

```
第 1 次调用: 请求 sz.000665 —— recv 抛 socket.timeout(模拟服务端迟到)
  服务端返回的 error_code   = '10002007'          ← 与记忆里 baostock 降级期的报错码一致
第 2 次调用: 请求 sz.000668 —— 但缓冲区里还压着 000665 的那条响应
  我请求的代码                     = 'sz.000668'
  服务端返回的 error_code          = '0'   ← 成功!
  响应里自带的 code (rs2.code)     = 'sz.000665'  ← 真实身份是 000665
  rs2.data[0]  = ['2022-07-21','7.67','7.96','7.66','7.79','7.67','60950499','477653633.36','1.56','5.37','1']
  RESULT: REPRODUCED
```

注意 `rs2.data[0]` 的 `7.79 / 60950499` —— 与主表里 `qfq(000668) 2022-07-21` 的污染值**逐字段一致**。

---

## 3. 两次事件的形状差异（同一机制，不同表现）

| | 事件 1：2022-07-21~2024-08-08 带 | 事件 2：2026-09-09 |
|---|---|---|
| 写者/场景 | `backfill_qfq_daily.py --days 1500` 前端缺口回补（每码 1 个 750 天块 ≈ 499 行） | 16:30 日常追加（每码 1 行） |
| 响应体大小 | ~30 KB（**>8192B，需多次 `recv`**） | 数百字节（**单次 `recv`，读完即 break**） |
| 受污染形态 | **5 处孤立对**（每处 1 个受害码） | **1 条 19 码链**（002910→…→002930 连续错位一格） |
| 为何如此 | 大响应需要多次 `recv`，一次读跨界就会把「滞留响应 + 下一条响应」一起读进缓冲区（尾部判据直到第二条读完才命中）⇒ **滞后被消化、立即重同步** ⇒ 只错 1 只 | 小响应单次 `recv` 就命中哨兵 ⇒ 滞后**保持 1 条**，一路链下去；直到某次读跨界才重同步（实测在 002930→002931 处断链） |
| 受影响 | 5 码 / 2,485 行 | 19 码 / 19 行（窗口恰为 `002910..002930`） |
| 实测行数 | 499×4 + 489 = **2,485** | **19** |

事件 2 的实测（`2026-09-09`，全表 6,863 码逐码核对 `qfq(code) == raw(prev_code)`）：
```
total codes 6863   shifted 19
shift window: 002910 .. 002930
 002908 7.22 4415698.0 OK
 002909 8.61 148845933.0 OK        ← 源（自己正确）
 002910 8.61 148845933.0 SHIFT     ← 受害，装的是 002909
 002911 10.97 27577327.0 SHIFT     ← 装的是 002910
 ...（002912…002930 同形）...
 002931 43.21 4013999.0 OK         ← 链在此断掉、重同步
```

---

## 4. 修复方案与推荐

### 4.1 (a) 用同盘 tushare 临时表就地 UPDATE —— **推荐**

**关键发现：不需要联外网。** `stock_daily_qfq_2018_tmp`（tushare `daily`+`adj_factor`+`daily_basic` 本地算，2016 起）对**全部 5 只受害 code 的整段 499 行**都存着**正确的「自己那份」**：

| 受害 | 主表（污染） | `2018_tmp`（正确） | `raw`(stock_daily) |
|---|---|---|---|
| 000668 @2022-07-21 | `7.79` / vol 60,950,499 | **`12.1033`** / vol 2,183,300 | `12.19` / 2,183,300 |
| 000668 @2024-08-08 | `3.53` / 7,374,963 | **`6.4438`** / 1,973,300 | `6.49` / 1,973,300 |

覆盖度实测：5 只受害 × `2022-07-21..2024-08-08` = `2018_tmp` **499/499 行齐全**（`new` 只有 497 行，缺 07-21/22）。

**操作定义（执行者照此做）**
```sql
-- 单事务; 只改被污染的 9 列, 不动 total_mv/circ_mv/pe_ttm/pb(那 4 列本来就是对的)
UPDATE stock_daily_qfq AS t SET
  open       = (SELECT s.open       FROM stock_daily_qfq_2018_tmp s WHERE s.code=t.code AND s.date=t.date),
  high       = (SELECT s.high       FROM stock_daily_qfq_2018_tmp s WHERE s.code=t.code AND s.date=t.date),
  low        = (SELECT s.low        FROM stock_daily_qfq_2018_tmp s WHERE s.code=t.code AND s.date=t.date),
  close      = (SELECT s.close      FROM stock_daily_qfq_2018_tmp s WHERE s.code=t.code AND s.date=t.date),
  pre_close  = (SELECT s.pre_close  FROM stock_daily_qfq_2018_tmp s WHERE s.code=t.code AND s.date=t.date),
  volume     = (SELECT s.volume     FROM stock_daily_qfq_2018_tmp s WHERE s.code=t.code AND s.date=t.date),
  amount     = (SELECT s.amount     FROM stock_daily_qfq_2018_tmp s WHERE s.code=t.code AND s.date=t.date),
  change_pct = (SELECT s.change_pct FROM stock_daily_qfq_2018_tmp s WHERE s.code=t.code AND s.date=t.date),
  turnover   = (SELECT s.turnover   FROM stock_daily_qfq_2018_tmp s WHERE s.code=t.code AND s.date=t.date)
WHERE t.code IN ('000668','000779','002436','002901','000560')
  AND t.date BETWEEN '2022-07-21' AND '2024-08-08';
```
- **DELETE 范围**：**不 DELETE**。用 UPDATE 而非 DELETE+INSERT，因为 `DELETE + INSERT` 会在「临时表无估值列」时把 4 个估值列置 NULL（`backfill_qfq_tushare.py:217` 已记载过这个坑），且 UPDATE 的爆炸半径最小（只碰已知的 2,485 行 × 9 列）。
- **受影响行数**：预期 **2,485**（`000560` 是 489 行，其余 4 只各 499）。
- **幂等键**：`(code, date)` —— 该表 `PRIMARY KEY (code, date)`，重跑写同样的值，天然幂等。
- **回滚**：执行前把受影响行**改前**的 9 列+键 dump 到 `<EXCLUDED_DATA_ROOT>/scratch/qfq_victim_backup_20260919.csv`，回滚 = 用同一 UPDATE 脚本喂该 CSV。另按既有备份流程整库备份一次。

**09-09 那 19 行**：两张临时表**都没有** 09-09 的行（实测 0/19），改用 (b')：
`002910` 相邻日 `2026-09-08` / `2026-09-10` 的 `qfq == raw` 完全相等（k=1，窗口内无除权）⇒ 正确值就是 `raw`：`close=10.97 / volume=27577327 / amount=306108329.7`。脚本须**逐码校验邻日 r==1** 再套用（不可盲目）。

### 4.2 (b) 本地推算 `qfq = raw × r` —— **按原描述不成立；须用 (b')**

实测 5 只受害 code（`logs/_probe_qfq_repair_equiv.py`），格式 = 「水平值比例 spread(应≈0) / **日收益最大绝对偏差**」：

| 受害 | (b) 常数 r | **(b') 逐日 adj** | r(块前邻日) | r(块后邻日) |
|---|---|---|---|---|
| 000668 | 9.32e-05 / 8.90e-05 | **1.69e-05 / 1.62e-05** | 0.99288601 | 0.99290100 |
| 000779 | **1.34e-02 / 1.32e-02** ⚠ | **1.55e-05 / 1.42e-05** | 0.97311027 | 0.98629100 |
| 002436 | **9.46e-03 / 5.28e-03** ⚠ | **1.06e-05 / 9.31e-06** | 0.98725229 | 0.99662800 |
| 002901 | **9.35e-03 / 9.08e-03** ⚠ | **3.89e-06 / 3.74e-06** | 0.96556649 | 0.97466000 |
| 000560 | 9.04e-05 / 7.87e-05 | **3.38e-05 / 2.93e-05** | 1.00007634 | 1.00000000 |

**结论**：
- 原描述的 (b)（**取一个**相邻有效日的 `r`，认为 r 是阶梯函数）**在 3/5 只上会错 0.9%~1.3%** —— 因为**除权日落在污染块内部**（`000779` 的 r 从 0.97311 跳到 0.98629、`002436` 0.98725→0.99663、`002901` 0.96557→0.97466）。**只取一个邻日的 r 会把块内那次除权整段抹平。**
- **(b') = `qfq = raw × adj_factor(t)/adj_factor(基准日)`（逐日，带阶梯）** 与 (a) 等价到 **1e-5 量级**，残差可完全归因于 (a) 的 4 位小数 rounding ⇒ **(b') 可作为 (a) 的独立复核**（两条互不相同的推算给出同一答案）。
- (b') 的基准日必须**对齐到受害自身邻行的基准**（脚本用块后邻日的 adj 作基准），否则水平值会整体差一个常数。

### 4.3 (a) 的拼接连续性（必答：会不会造出假跳空）

用 (a) 修完后，块首/块尾的隐含 `r=qfq/raw` 必须与受害**自己**的邻行连续：

| 受害 | 块前邻日 r | (a) 块首 r | 差 | (a) 块末 r | 块后邻日 r | 差 |
|---|---|---|---|---|---|---|
| 000668 | 0.99288601 | 0.99288761 | **0.00016%** | 0.99288136 | 0.99290100 | **0.00198%** |
| 000779 | 0.97311027 | 0.97310940 | **0.00009%** | 0.98626935 | 0.98629100 | **0.00220%** |
| 002436 | 0.98725229 | 0.98725555 | **0.00033%** | 0.99662500 | 0.99662800 | **0.00030%** |
| 002901 | 0.96556649 | 0.96556684 | **0.00004%** | 0.97467827 | 0.97466000 | **0.00187%** |
| 000560 | 1.00007634 | 1.00007663 | **0.00003%** | 1.00000000 | 1.00000000 | **0.00000%** |

⇒ **(a) 的 qfq 基准与受害自身邻行同基准**（差 ≤0.0022% = ≤0.22 bp，纯属 (a) 的 4 位小数 rounding），**拼接不会造出跳空**。

### 4.4 推荐

> **先 (a)**（同盘 `stock_daily_qfq_2018_tmp` 就地 UPDATE，不联网、不 DELETE、幂等、可回滚），
> **再跑 (b') 作独立复核**（两法结果应在 1e-5 内一致；不一致的行拒绝落地并人工看）。
> 09-09 的 19 行用 `r==1 ⇒ qfq=raw`（同样先逐码校验邻日 r）。
> **修完用 §5 的检测器回归：期望 `stock_daily_qfq` 冲突组归零。**

---

## 5. 顺带：其它表的同型污染普查（同一检测器）

检测器 = 「同一天内两个不同 code 的 `(close, volume)` 完全相同」（真实市场不可能巧合）。**注意：必须用「全字段二次核对」把巧合剔掉**（见下）。

| 表 | (date,close,volume) 冲突组 | 不同 code 对 | 判定 |
|---|---|---|---|
| `stock_daily_qfq` | 5（本次立案） | 5 | **有污染**（5 对，2,485 行）+ 09-09 的 19 码 |
| `stock_daily`（不复权） | **54** | **11** | **有污染，但只有 1 对是真的**：`000748` 与 `000829` 在 **44 天里逐字段（open/high/low/close/volume/amount）完全相同**，落在两段连续区间 `2016-03-10..2016-04-15` 与 `2016-09-29..2016-10-31`（与 2022-2024 事件**同形**：连续日期块、整行复制）。**谁是源/谁是受害本次未定**（两者 2016 年的序列各自看都自洽；`000748` 全历史仅 152 行且首行正是 2016-03-10 ⇒ 可疑，但判方向需另查 2016 回补批次）。其余 4 对（`000421/600683`、`000892/600981`、`300798/603227`、`600980/603159`）与 6 对 ETF（`510170/512640`、`511830/511960`、`511910/511960`、`511830/511920`、`511670/511950`、`511670/511910` —— 价格恒 100.0、成交量为整手）经全字段核对 **0 命中** ⇒ **真实市场的巧合**，非污染。 |
| `stock_daily_qfq_2018_tmp` | **0** | 0 | 干净（⇒ 可作修复源） |
| `stock_daily_qfq_new` | **0** | 0 | 干净 |
| `valuation_daily` | **0**（按 `date+price+pe_ttm+pb+mcap_yi+turnover_pct` 全数值列分组） | 0 | 干净 |

**待独立立项**：`stock_daily` 的 `000748 / 000829`（2016 年，44 天全字段相同）。它与本次是**同一类**（跨代码整块复制）但**不同窗口、不同写者**（2016 历史由 `backfill_stock_daily_2016.py` 在 2026-09-02 回补，同为 baostock 源、同为 `get_stock_daily()` 逐码循环 ⇒ **高度怀疑同一 socket 错位机制**，但该批的失败/重试结构尚未核对，**未坐实，勿下结论**）。

---

## 6. 代码侧防复发（建议，未实施）

**⛔ 本次未改任何源码。** 建议按优先级：

1. **`src/data/sources/baostock_client.py::_query()` 成功后校验身份**（最高价值，一处收口）：
   `ResultData.code` 携带真实代码（`history.py` 里 `data.code = body_arr[7]`，形如 `sz.000665`）。
   若 `rs.code != _market_symbol(code)` ⇒ 判为**错位响应**：丢弃、`_record_failure()`、**并 `_reset_session()`**（置 `_session=None`，下次调用重新登录 → 旧 socket 被关 → 内核缓冲区的滞留字节随之丢弃）。
   > 这一条能把「静默写错值」变成「硬失败」，是唯一能**根除**该类污染的守卫。
2. **失败即重置 socket**：`_query()` 的 `rs.error_code != "0"` 分支当前只 `_record_failure()`、**不重置会话**，于是**中毒的 socket 继续服役**。该分支应同样 `_reset_session()`。
3. **回归哨兵**：把「同日两 code 的 `(close,volume)` 全等且**全字段**全等」做成体检项（`coverage_report.py` 或 `scripts/freshness_sentinel.py` 旁挂），期望 0 组；这是**廉价且决定性**的检测器（前序记忆里那个「复权比值单日尖峰」检测器会**严重低估**：它对本次只报 106 行，实际 2,504 行）。
4. `_read_guarded` 超时弃线程时应确保会话被重置（当前靠异常路径 `_record_failure()`，但没有关 socket）。与第 1、2 条合并处理即可。

---

## 7. 本次改动的文件

| 文件 | 性质 |
|---|---|
| `docs/evidence-20260919-qfq-rootcause.md` | 本文（取证记录） |
| `logs/_probe_qfq_crosscode_rootcause.py` | 最小复现探针（离线、只读、无网络） |
| `logs/_probe_qfq_repair_equiv.py` | (a)/(b) 等价性与拼接连续性探针（只读） |

**未修改任何源码 / 测试 / 生产数据。** 因未改源码，未跑 `pytest` 基线（无可比对象）；如需可在执行 §4.1 前另行存档。
