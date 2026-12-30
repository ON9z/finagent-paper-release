# `backup_task.bat` 注释存档 —— 为什么某些行是这样

> **存在理由**：`backup_task.bat` 必须保持**纯 ASCII**（原因见下），所以原先写在该文件里的
> 中文技术注释**移到这里保存**，不删除。`.bat` 里保留一行英文摘要 + 指向本文件的指针。
> 建档时刻：**2026-09-19**（A6 / P0-1 联合调查）。

---

## 0. ⚠ 为什么 `.bat` 不能有中文（2026-09-19 实测根因）

`cmd.exe` 用 **OEM 代码页**（中文 Windows = **GBK/936**）解析 `.bat`。
若文件被存成 **UTF-8**，中文注释的字节在 GBK 视角下是非法序列，**会吞掉紧随其后的 ASCII 字符**。

实测证据（09-19）：

```
backup_task.bat  3415 字节   前 3 字节 b'@ec' (无 BOM)
  按 gbk   解码: ❌ 'gbk' codec can't decode byte 0xae in position 490
  按 utf-8 解码: ✅
backup_log.txt 里: "'cho' 不是内部或外部命令"    ← echo 的 `e` 被前一个多字节序列吃掉
```

**后果**：备份链自 **2026-09-18 15:30** 起失败，`FinAgent_Backup` 任务 `LastTaskResult=255`，
`backups/` 最后目录停在 `20260916_153001`，`backup_log.txt` 的 `关键备份` marker 最后一条
是 **2026-09-16 15:30:01**（共 32 条）。根因文件 mtime = **2026-09-17 23:49:40**（那次编辑）。

**⇒ 规矩：以后编辑本 `.bat`，一律只写 ASCII；中文说明写进本文件。**
（同族记忆：`powershell-gbk-gotcha`、`env-*`。方向相反 —— 这次是把 UTF-8 写进按 GBK 消费的文件。）

---

## 1. `#97` 融券余额假性归零（09-17 修，对应原 `.bat` 第 11–15 行）

原 `.bat` 跑 `margin_collect.py` → `MarginFetcher`（东财 `RPTA_RZRQ_LSHJ`）：
- 该源**无融券字段**；
- 旧代码**硬编码 `short_balance=0.0`** 且 `INSERT` **不含 `total_balance`**
  ⇒ **把「未知」写成了「零」**；
- **造成 09-02 ~ 09-15 十天融券余额假性归零。**

改法：改用 **akshare 全历史单次调用** `macro_china_market_margin_sh` / `_sz`：
- 字段齐全（融券余额 / 融资融券余额）；
- 幂等 `INSERT OR REPLACE`；
- 一次调用、无 per-date 循环、无封禁风险。

`margin_collect.py` **保留在盘但不再调度**。

---

## 2. `qfq` 双写点（09-19 删，对应原 `.bat` 第 24 / 26 行）

原 `.bat:26` 在交易日的 `if "%IS_TRADE%"=="1"` 块里跑：

```
backfill_qfq_daily.py --days 30
```

而 **`src/web_server.py:1557`**（scheduler 的 `qfq_daily` handler）跑**同一个脚本**、
写**同一张表** `stock_daily_qfq`。

**两条流水线互不知情**：
- `.bat` 由 **schtasks** 调度，**完全在 scheduler 之外**，读不到 scheduler 的进程内布尔旗标
  （`_post_market_running` / `_factor_pnl_running`）；
- 双方**无任何跨进程锁**。

⇒ 同写 `market_data.db`（WAL，**全库单写锁**）时会互相抢锁，产生
`database is locked`（**P0-1**）。实测 09-16 **18:30:22–18:32:40** 有 **5 个 scheduler 侧写者
全部自报 locked**（`factor_pnl` / `qfq baostock` / `record_sentiment` / `seal_quality` / `daban`）；
WAL 同一时刻只有一个写者 ⇒ **持锁者不可能同时是报错者** ⇒ 持有者在 scheduler 之外。

**处置**：**删掉 `.bat:26` 这一行**，`qfq` 改由 **scheduler 单边负责**。
（备选：新增 `src/utils/job_lock.py` 跨进程命名互斥体、两侧同时接 —— 但单侧加 = 没加。）

**⚠ 两者必须一起修**：备份链一恢复（即 `.bat` 重新跑起来），这个双写点就会**立刻复发**。
所以本次是「修编码 + 删双写行」**同一提交**。

**判据**：修完后 `schtasks /query /tn FinAgent_Backup /fo LIST /v` 的 `上次结果` = **0**，
且 `<EXCLUDED_DATA_ROOT>/backups/` 次日出现新目录。

证据全文：`docs/evidence-20260919-p01.md`（P0-1）· `docs/evidence-20260919-a6.md` §8（备份根因）。

---

## 3. 其余行（原样保留，仅翻译）

- **第 18 行** 交易日守卫：周末/节假日 baostock 服务端不可用 ⇒ 非交易日跳过 baostock 各步。
- **第 24 行** baostock 增量（P0–P3）：估值交叉核对 + 5 分钟历史回补。
- **第 28 行** 成交额补全：新浪 kline 无 `turnover` ⇒ 从 baostock 回补（**分数制** scale）。
- **第 31 行** 宏观数据（月度）：每月 **1 号**采集。
- **第 38 行** 周度全量备份：每周 **周五**（含 `minute_bars` + `VACUUM`）。


---

## 4. 日常备份调用**从第 17 行搬到了链尾**（2026-09-22）

> ⚠️ §3 里那些「第 N 行」引用**自本次搬迁起全部过期**（又加了 ~13 行）。
>    引用请改用**符号名**（`t3_daily.py` / `DayOfWeek` 门 / `backup_data.py --all`），
>    这与 `CLAUDE.md`「cite 符号名，行号只作附注」是同一条规矩。

### 事实（全部实测）

| 项 | 09-20 | 09-21 |
|---|---|---|
| `backup_data.py` 起 | 15:30:01 | 15:30:05 |
| `market_data.db` 备份件落盘 | **15:32:37** | **19:41:15** |
| 耗时 | **~2.5 分钟** | **~4 小时 11 分** |
| 该日日志里 `2026-09-XX` 出现次数 | 3（资金流 / 估值 / 备份） | **1（只有备份自己的表头）** |

- 任务上限 `ExecutionTimeLimit = PT2H`；`LastTaskResult = 267014` = `SCHED_S_TASK_TERMINATED`。
- 全日志 28,051 行里 **`全量备份` 零出现** ⇒ 周五那条 `--all` **从未被执行过**；
  10/10 manifest 全记 `skipped (large, use --all)`。

### 机制（⚠️ 相关性 + 假设，**不是已证实的因果**）

`_copy_sqlite` 走 **SQLite 在线 backup API**，对**正在被写**的 `market_data.db` 拷贝时
会因源被改动而反复重来。09-20 15:30 备份时 **tqsdk 抢拉进程尚未启动（它 15:57 才起）**
⇒ 2.5 分钟完成；09-21 同一时刻 tqsdk 已独占写锁 ⇒ 拷贝爬行 4 小时 11 分。

**我没做过「关掉 tqsdk 再拷一次」的对照实验。**
可证伪预测：**tqsdk 重启（带提交粒度修复）后，同一份拷贝应回到分钟级。**
核对方式 = 新备份目录里 `market_data.db` 的 mtime 减去目录创建时刻。

### 后果（这才是真问题）

bat **顺序执行**，第 17 行卡住 ⇒ **第 18–92 行全部不执行**：
三个 `data_integrity_sentinel`、`collect_money_flow`、`backfill_margin_2016`、
`collect_valuation`、`collect_valuation_baostock`、`backfill_minute_history`、
`backfill_turnover`、`t3_daily`、以及**周五的 `--all`**。
⇒ 09-21 那天这些**一个都没跑**，且**没有任何告警**。

### 修法（已落地）

日常 `backup_data.py` 移到**链尾**（`t3_daily.py` 之后、周五块之前）。两条理由：
① 慢拷贝再也饿不死它上面的采集与体检；② 备份**更晚做 ⇒ 覆盖当天更全的数据**。

### 仍未解决（归用户裁）

1. **`ExecutionTimeLimit = PT2H`** —— 属**配置变更**，无授权记录，**我没动**。
   即使搬到链尾，一次 4 小时的拷贝仍会在 17:30 被杀（子进程变孤儿继续跑完，如 09-21 所见）。
2. **`minute_bars.db` 仍未纳入日常备份**（只在周五 `--all` 里）。2026-09-22 已用
   `backup_data.py` 的**同一代码路径**手工补一份到 `backups/20260922_001604/`：
   46 秒完成，建表语句逐字一致、行数 **16,626,364** 两侧相等、`PRAGMA quick_check` = `ok`。
   **根因仍在「周五 `--all` 何时能真正跑起来」。** 本次刻意**没跑 `cleanup_old()`**（纯加法）。
3. `backup_data.py:72` docstring 写 `minute_bars(514MB)` —— **实测 10.31 GB，差 20 倍**。
   这个数正是「跳过它没关系」这个判断的依据 ⇒ 该改。
