# 「无分母」三件落地 —— 独立复核 + 一处自我订正（2026-10-07）

> ⚠ 本页是**复核**页，⛔ 不是计划页。计划/顾问裁决见
> `deepseek-a97-v2-egress-20261007.md` · `deepseek-a97-nodenom-20261007.md` ·
> `deepseek-a97b-landing-20261007.md`。
> ⭐ 落盘的那一笔：`2b622015`（15 个文件，+1016 / −27）。

## 1. 三件落地了什么

| # | 面 | 形状 |
|---|----|------|
| ① | 生产写 | `money_flow_daily` 里「分母在世界里不存在」的 **996 行**五列 `0.0` → `NULL`；备份表 `money_flow_daily_nullbackup_20261007`（按 rowid 索引）⇒ 可 `--revert` |
| ② | `src/data/money_flow.py` | `money_flow_caliber()` 加 **`MISSING` / `EXOTIC`** 两态 |
| ③ | `src/ml/trainer.py` | `_fetch_real_money_flow_values()` 删 `fillna(0)` ⇒ `merge(..., indicator=True)` + `joined` 掩码；结构性 miss 仍填 `0.0`（旧语义保留），「键在、值 NULL」抛 `MoneyFlowInvariantError(ValueError)` |

⚠ 与用户**字面**不同的两处（⛔ 不静默，已记 `MECH-FROZEN.md` 第 5 次解冻）：
`assert` 改 `raise`（`FLOW_COLS` 在本仓不存在、且该函数返回两个 Series 不是 df）；
`MISSING` 不能只判 `None`（一手实测：SQLite `NULL` 经 `pandas.read_sql_query` 出来是
`np.float64(nan)`，`dtype=float64`，996 行里 **0 个 `NoneType`** ⇒ 只判 `None` 的谓词
**在真实消费通路上永不触发**）。

## 2. 独立复核（⛔ 不复用落地脚本自己的日志当证据）

复跑：`python -X utf8 logs/tmp/_345/verify_landed_11.py`（只读 `mode=ro`）
—— ⚠ 该探针在 `logs/`（被 ignore），故**实测数落在这里**：

```
① money_flow_daily
   全表 main_net IS NULL        = 996      （super_large/large/medium/small 各自也是 996）
   其中 date >= 2026-05-01      = 996      ⇒ 全表就这 996 个，⛔ 没有别的
   ★ 窗口内(>=2026-05-01)「五列同时 0.0」  = 68      （= 5 个 B 类 + 63 个 C 类）
   ★ 全表           「五列同时 0.0」  = 391,665

② stock_daily.amount 回补后残余（窗口 2026-05-01 .. 2026-09-07，amount 空/<=0）= 0

③ 备份表 stock_daily_backfill_20261007 = 45,631 行
   真表当前值 == 备份记的【新值】的行数 = 45,631 / 45,631     ← ⭐ 拿值比，⛔ 不是拿行数比
   其中真表仍是 NULL 的行数            = 0
   样本 ('158000','2026-08-26') 旧 (None, None) → 新 (121760428.619, 0.5456)
```

⭐ 冒烟纪律（本仓实伤：5 万行 `thscode` 全 NULL 而冒烟只报「240 行入库」）：
第 ③ 条**取一行看值**，⛔ 不只看行数。

## 3. ⚠ 一处我自己犯的错：**标签的总体 ≠ 数字量到的总体**

**症状**：落盘的那块 `docs/anchor/handoff/000572.md` 与提交信息 `2b622015` 里都写着
「**全表**「五列全 0」1,064 → 68」。

**错在哪**：`1,064` 与 `68` **两个数都是窗口内**（`date>=2026-05-01`）的量到的；
**全表**的真值是 **391,665**（2016–2025 那批 `whole_pct_quantized` 里本来就有合法的全 0 行）。
⇒ 标签写「全表」而数字来自窗口 ⇒ ⭐ 与准则 **[29]**（判据粒度不得粗于事实粒度）/
**[22]**（分隔符重分栏）同族 —— 错的方向是「让人以为全表的全 0 几乎清干净了」。

**判据**（可复跑，复现上面那条错）：一句话里的**修饰语**（这里是「全表」）必须与
产出这个数的**那个查询的 WHERE** 是同一个总体。⇒ 写法：**数后面跟着它的 WHERE**。

**处置**：⛔ 不删那块（本仓铁律：删 `handoff/*.md` 会留洞 ⇒ 重号 ⇒ 静默覆盖已提交的块）。
⭐ **原地订正**「全表」→「窗口内(≥2026-05-01)」，并**同步 `INDEX.jsonl` 的 `bytes`/`sha8`**
（`000572`: bytes `3474`→`3492`，sha8 `c44ea39c`→`d0dff1b8`），
因为 `tests/test_anchor_handoff_byte_caliber.py` 的「现实锁」比对的就是这两样
⇒ 跑它：**5 passed**（含对全部 572 行的逐行比）。
⚠ **提交信息 `2b622015` 里的同一个错标签改不了**（改写历史⛔ 不做）⇒ 本页是它的订正件。
⚠ 而订正件与被订正的原值**同处一份产物**时，消费方会读到被订正的那份
——⚠ 所以本页要**写明错的是什么**，⛔ 不能只写对的。

## 4. ⛔ 只报告、未改（在授权面之外）

- `src/ml/predictor.py:147/185` `np.nan_to_num(X, 0)` —— 会把新抛的异常在**上游**再抹平。
- `predict_daily` 的 `try:`（`:140`）`/ except Exception:`（`:161`）—— ⭐ **会吞掉**新 raise
  ⇒ 在那条路上「保证落在代码路径上」**打了折**。⚠ 这是本页最该被看见的一条。
- `stock_daily.amount` 空/<=0 = **585,722 行（5.04%）**，逐年升高，根因未查。

## 5. 回滚

```bash
python -X utf8 scripts/null_money_flow_nodenom_20261007.py --revert
python -X utf8 scripts/backfill_stock_daily_amount_20261007.py --revert
```
⚠ 两张备份表（`money_flow_daily_nullbackup_20261007` · `stock_daily_backfill_20261007`）
都是**唯一副本**（⛔ 未进 git）⇒ ⛔ 别 drop。
