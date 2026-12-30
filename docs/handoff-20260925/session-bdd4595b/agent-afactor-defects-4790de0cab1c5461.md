# 分片报告：factor-defects

> 队：session-bdd4595b
> 描述：Fix factor-side defects
> 分身文件：`agent-afactor-defects-4790de0cab1c5461.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

「重实现漂移」收口。**616 passed / 0 failed @2026-09-20 00:51:19–00:52:06**（597→616 的 +19 全部来自他人新增的 5 个测试文件；我本轮加 0 测试、0 失败）。

## 二选一：选 **(a)** —— 理由是实测的漂移清单有 6 条，其中 3 条正确性相关

| # | 漂移 | 性质 |
|---|---|---|
| ① | 缺 `sel_amount_med` ⇒ Gate 11 **恒 FAIL** | 伪影（§6b 单变量实验已证） |
| ② | 可买性用 `entry_chg`（入场日**全日** change_pct） | **前视** —— `_add_calendar_aligned_forward:557` 明写它是「未来函数」，真引擎 09-10 已修 |
| ③ | 未做 `_sellable_exit_close`（出场日跌停顺延） | **正确性** |
| ④ | 成本缺印花税分档 ⇒ 2016~2023（≈70% 样本）成本偏低 | 口径 |
| ⑤ | `_finalize` 不传 `audit`/`contract` ⇒ **Gate 9/10 结构性恒 PASS** | 伪影 |
| ⑥ | 无 `cost_scale` | 口径 |

**为什么 (b) 不行**：09-05 那次就是 (b)（补了成本/覆盖/净额三列），其 docstring 自记「否则会因**缺列**而恒 FAIL」——补完三列，后来新增的 Gate 11 又没跟上。⇒ (b) 修 ① 的前身，②③④⑤⑥ 全在。

## 要求 4（trial 计数器）—— **未触发，已实测**

我**没有**调 `bt.backtest()`（它在 `:1349` 会 `_increment_trial_count()`）。改为复刻其组合**去掉那一行**：`_backtest_series(...)` + `_finalize(..., audit=, contract=)`。依据是读码：`trial_index` 仅作 meta 字段、无消费方；DSR 自 09-17 修 #8 起用固定 `DSR_N_TRIALS`。**实测** `factor_trial_count.json` mtime 全程 `09-19 01:02:37` 不变 ⇒ **不需停下问你**。

## 要求 1/2/3 结果

```
verdict:  before FAIL 42/42 → after FAIL 42/42     ⇒ **0 翻**（测了没翻，非零对象）
失败门:   有"去掉"的行 42 / 有"新增"的门 10 / 完全同 0
去掉: 容量闸门 42 · train/test同号 2 · 置换p 1 · test-t 1 · 子区间 1
新增: train/test同号 7 · 子区间符号一致 3 · 置换p 1
```

**逐行定性，分两类不混说**：

- **A 类 = 伪影修复（42 行）**：容量闸 42/42 → 0/42。**这是本次唯一确定「只修伪影」的部分。**
- **B 类 = 真变化（10 行）**：`analyst_rating low` h5/h10/h20；`pb low` h5（+2 门）/h10/h20；`pe_ttm low` h20；`main_net_flow high` h10；`roa high` h5；`profit_growth high` h10。新增失败**集中在两条稳定性闸门**（train/test同号 7、子区间符号一致 3）⇒ 移除前视 + 补跌停顺延后收益序列不再被抹平，**原实现的前视在虚高「稳定性」**，机制自洽。

**不是「真翻」**：无 verdict 翻转；门变化源于成本口径(④)+可买性口径(②)同时变更 ⇒ 按契约 §7 属**口径变化**，我全程用「口径变化」措辞。

**对结论的影响**：42 行 verdict **全部仍 FAIL** ⇒ **dead 结论对本次修正稳健**（与项目既有「dead 对成本不敏感」方向一致）。**没救活也没杀死任何因子——改的是证据质量，不是结论。**

- 基线 `scripts/_reverify_before_20260919.json`（42 条，22:22:48，~54min）
- 改动后 `scripts/_reverify_after_20260919.json`（42 条，00:43:09，~2h13min——真引擎多 `neutralize`+`audit`/`contract`）
- **`reverify_factors.json`（09-12）全程未触碰** ✓
- `backtest_column` 改为**调用即抛 `RuntimeError`**（非删除——删除会让后来者重写一份；保留 docstring 作漂移清单历史，`raise` 保证无人误用），已实测确实抛 ✓

## 一处自查修正

你转述的第 8 例（循环里加 DB 调用 8.2ms×426=3.5s）**正好打在我 N1b 的建议上**——我原先写「逐信号调 `_log_gate_rejection`」，**只验了幂等/不阻断，没量「单次代价×最坏次数」**。已将证据档 §1c 的建议改为**必须批量（单连接 + executemany）**，并注明 426 是实测上限。

**红线**：`market_data.db` 09-19 12:34:33 / `factor_trial_count.json` 09-19 01:02:37 / `scheduler_state.json` 09-18 21:37:13 / `reverify_factors.json` 09-12 17:45:37 —— 全部未变。`trading_daemon.py` 与 `COVERAGE_SPARSE_MIN` 仍未触碰。

相关文件：`C:/Users/<USER>\finagent\reverify_factors.py`、`C:/Users/<USER>\finagent\scripts\_compare_reverify_ab.py`、`C:/Users/<USER>\finagent\docs\evidence-20260919-factor-defects.md`（§6c）
