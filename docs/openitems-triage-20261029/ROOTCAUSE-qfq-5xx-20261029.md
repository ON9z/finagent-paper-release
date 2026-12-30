# 根因：`stock_daily_qfq` 的 ETF（`5xx`/`1xx`）自 2026-10-19 起整类消失（2026-10-29 21:39–21:48 实测链）

> ⚠ 本件只写**跑出来的链**，每段附「哪一行/哪条命令给的」。⛔ 不是推断汇总。
> ⭐ 触发：侧线①分诊（`DONE.md §2.1`）报了「5xx 自 10-19 起 947 → 0」，但**没给根因**。这里的根因是我自己量的。

## 1. 现象（可复跑）

```bash
python -X utf8 scripts/_check_qfq_completeness.py --days 15
# 阈值 = 0.995 · FAIL 9/15 → 10-19..10-29 全部 🔴（≈0.8632）；10-16 及以前 0.9999/1.0000
python -X utf8 scripts/_qfq_gap_rerun.py --dates <那九天>     # dry-run
# 逐日 缺 = 944–948 个 code · 本次将补 949 只 · 前缀全是 5xx/1xx（ETF：510/512/513/515/516/560/561/563/588/589/159/160/161…）
```

`stock_daily_qfq` 里 `substr(code,1,1)='5'` 的逐日行数（`mode=ro` 实查）：
`09-24 938 · … · 10-16 946 | 10-19…10-29 全 0`（回补过程中才变成 257/日，那是本次回补写的）。

## 2. 根因链（三段，都有出处）

| # | 事实 | 出处（逐字） |
|---|---|---|
| ① | **baostock 那一路今天失败了**，理由是「停滞」 | `web_server.stdout.2026-10-29.log:2750`：「`[Scheduler] baostock 追加失败[停滞(20min 无新增行, 疑似 baostock 挂起)] → 触发 tushare 兜底`」 |
| ② | **兜底走的是 tushare，而它只覆盖股票**，且这是**结构性的**（不是当天偶发） | 同 log `:2751` 之后：「`tushare 兜底完成(99.8% 股票)`」+ 覆盖率 `stock_daily_qfq_new: 5,103,418 行 / **5,227 只**`（而 qfq 主表 7,536 只）· 脚本 `backfill_qfq_tushare.py:4-6` 逐字：拉的是 `daily`/`adj_factor`/`daily_basic`（**股票接口**；ETF 在 `fund_daily`，本脚本**从不调它**） |
| ③ | **源侧有数据**（⛔ 不是「ETF 没有前复权」） | 今天用**同一个** `backfill_qfq_daily.backfill()`（`_qfq_gap_rerun.py` 直调）补 949 只：`[300/949] … 失败 0 · 无数据 0`，每只 +9 行 |

⇒ **机制**：baostock 全宇宙跑「停滞」⇒ 调度器兜底 ⇒ 兜底只有股票接口 ⇒ **ETF 每个交易日都补不上**，而 `freshness_sentinel` 只比 `MAX(date)`（`lag=0`）⇒ **这 9 天没有任何告警**。

## 3. 这次回补**只治历史**，⛔ 不治明天

- 已跑：`python -X utf8 scripts/_qfq_gap_rerun.py --dates 2026-10-19,…,2026-10-29 --execute`
  （949 只 · 幂等 `INSERT OR IGNORE` · 精确回滚 `--rollback` · 日志 `logs/tmp/_qfq/gap_rerun_20261029.log`）。
- ⚠ **明天收盘后同一时刻大概率再缺一次**，因为 ① 与 ② 都没变。
  ⇒ 判据（**可复跑**）：下一个交易日 15:00 后再跑一次 `_check_qfq_completeness.py --days 3`；
  **若新那天又 🔴 ⇒ 本条回补 = 借来的资产**（同族：一次性回补 vs 每日写者）。

## 4. 两条修法（⚠ 都要人点头：改 writer / 加调度 = MECH_FROZEN 面）

| 方案 | 改动面 | 代价 | 风险 |
|---|---|---|---|
| **A. 兜底补 ETF** | `backfill_qfq_tushare.py` 增加 `fund_daily` 拉取 + 本地 qfq | 需 tushare 积分/接口验证；改动在**生产写者**上 | 中：ETF 复权口径需与 baostock 对拍（可照它现有 600519 那种对拍办法） |
| **B. 兜底失败后补跑定向缺口** | 调度器在 `_qfq_tushare_fallback` 之后再跑 `_qfq_gap_rerun.py`（949 只 ≈ 25 min，今天实测 0 失败） | 加一个调度步 = **新机制** | 低：工具已在、幂等、可回滚；代价是每天多 25 min |

⚠ 我的推荐 = **B 先落地（今天就能用）**，A 作为根治另立项。
⛔ 但在 `MECH-FROZEN` 下 B 属于「新增调度步」⇒ **⛔ 我不自己接**，等你点头。

## 5. 我**没有**核的

- ⛔ **baostock 为什么在全宇宙跑上「停滞」**：我只知道它今天停滞了（log 逐字），也知道**同样 949 只它跑得通**。
  两者不矛盾，但**停滞点在哪一段**没量（可能在某只票上 `rs.next()` 挂起 —— 09-24 `logs/valuation_sse_backfill.log` 里有 `10002007 网络接收错误` 的先例，但那**不是今天的日志**，⛔ 不能拿它当今天的证据）。
- ⛔ **10-19 之前那几天是不是同一条链断的**：我只查到 git 上 10-16..10-20 对 `backfill_qfq_daily.py` / `backfill_qfq_tushare.py` / `web_server.py` **没有提交**（`git log --since=2026-10-16 --until=2026-10-20 --oneline -- <那三个文件>` 空输出）⇒ **不是仓内代码变更引起的**；至于是源侧变了还是调度时序变了，未核。
