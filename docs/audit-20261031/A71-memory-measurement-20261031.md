# A71 ⑥㈠ —— 「脚本自声明内存安全 vs 实测 4.46 GB」的实测判决（2026-10-31）

> 判决对象：账本 `A71` 第 ⑥ 条 ㈠，逐字 = 「本行 (三) 那条『脚本自声明为内存安全、实测仍涨到 **4.46 GB**』—— ⚠ 今天这两跑**没记内存** ⇒ 那次冲突今天**既没复现也没被否证**（判据：跑时套 `logs/tmp/_run_a71_guarded.py` 那类外壳，它每 5 s 记 avail 与【整棵子树】RSS 到 json）」
> 判决方式：**照该判据原文执行** —— 用 `logs/tmp/_run_a71_guarded.py` 拉起同一条命令，记 avail 与整棵子树 RSS。

## 0. 判据在读数到达【之前】就写死了

见 `logs/tmp/_a71_prereg_20261031.md`（写入时刻 `2026-10-31 04:02:10`，取自同一条命令里的 `date`）。
四档判决线：`killed=True` ⇒ 不安全且更严重；`peak>=4.46` ⇒ 不安全且 09-27 那个数复现；
`1.0<=peak<4.46` ⇒ 不安全但可解释；`peak<1.0 且 avail_min>=3.0 且 killed=False` ⇒ 自声明成立。

## 1. 读数（实测，`logs/tmp/_a71_status_20261006.json`，2026-10-31 04:00:01 → 04:02:07）

⚠ **文件名骗人，先说清楚**：`_a71_status_20261006.json` 与 `_a71_stdout_20261006.txt` 里的 `20261006`
是**外壳里写死的常量**（该外壳 10-06 写的），**里面装的是 2026-10-31 这一次跑**的读数。
⇒ 引这两个文件时必须以 json 里的 `"started"` 字段为准，⛔ 不能按文件名断代。

```json
{"started": "2026-10-31 04:00:01",
 "avail_start_GB": 8.75, "avail_min_GB": 0.62, "peak_child_rss_GB": 8.51,
 "killed": true, "returncode": 1, "elapsed_s": 125.8,
 "child_still_alive_GB": 0.0, "script_reached_completion_line": false,
 "tail": "_load_qfq: 2605 行 close 送转断点(|ret|>30%) 置 NaN",
 "out_json_bytes": 2542}
```

命令：`Python311\python.exe -X utf8 -m scripts._verify_accrual_bs_neutralized --out generated_factors/accrual_neut.json`
（stdout **直接落文件** `logs/tmp/_a71_stdout_20261006.txt`，⛔ 无管道 —— 本行 (五) 自己写的要求）

**按 §0 那张表 ⇒ 落在第一档：`killed=True` ⇒ 「内存安全」的自声明【不成立】，且比 09-27 更严重。**

## 2. ⚠ 但 4.46 GB 那个数【从来不是峰值】—— 它是被截断的中途读数

09-27 的原文逐字是「进程 RSS **~2 GB → 4.46 GB 仍在涨**；⚠ 我在 0.23 GB 时把它杀了」——
「仍在涨」⇒ 4.46 是**杀的那一刻**的值，⛔ 不是峰值。
⇒ 所以本条不能写成「从 4.46 涨到 8.51 = 回归」，**能写的只有**：
**在当前库上，这条命令的峰值 ≥ 8.51 GB（被 1.8 GB 地板截断，真峰值更高）。**

## 3. `out_json_bytes=2542` 是个陷阱，⛔ 不能读成「跑出了产物」

`script_reached_completion_line=false`，而 `generated_factors/accrual_neut.json` 是 **10-06 11:20 的旧件**
（我已备份到 `logs/tmp/a71_backup_20261031/accrual_neut.json`，同样 2,542 字节）。
⇒ 「产物存在」与「这次跑出来的」是两件事；外壳记了完成行，才能把这两件事分开。

## 4. 死在哪一段：现象边界（⛔ 不是结论）

- 脚本自己的进度行 `[neut] df shape=... load=...s`（`scripts/_verify_accrual_bs_neutralized.py:50`）**从未打印**
  ⇒ 死在 `FactorBacktester._data()` 返回之前。
- 最后一行打印来自 `src/agent/factor_backtester.py:558`（`_load_qfq` 内部）
  ⇒ 只能确定「死在那一句**之后**」，⛔ 不能确定是 `_load_qfq` 本身还是它后面那 4 次 `merge`。
- 为把这段量出来，另跑 `logs/tmp/_probe_load_qfq_rss_20261031.py`（只调 `_load_qfq(c)` 一个函数，
  后台线程看 avail，低于 3.5 GB 就 `os._exit(9)`）。**读数见 §5。**

## 5. `_load_qfq` 单独一跑的读数（实测，04:03:13 → 04:05:0x）

探针 `logs/tmp/_probe_load_qfq_rss_20261031.py`，输出 `logs/tmp/_probe_load_qfq_rss_20261031.out`：

```
[start] avail=9.20GB rss=0.03GB
[pre]  rss=0.12GB
_load_qfq: 2605 行 close 送转断点(|ret|>30%) 置 NaN
[FLOOR] avail=3.36 < 3.5 at stage=load_qfq rss=5.69 ⇒ os._exit(9)
```

**只调 `_load_qfq(c)` 一个函数、⛔ 不碰 `_data()` 之后任何东西**，它在 **rss = 5.69 GB 时仍未返回**，
被我设的 3.5 GB 水位线硬退。

### 5.1 能说的
- `_load_qfq` **单段就 ≥ 5.69 GB**，且到那一刻**还没跑完** ⇒ 它是 8.51 GB 里的**主因段**，
  ⛔ 不是「`_data()` 之后才算账」。（准则[01]：量的是**哪一段**，不是总量。）
- ⚠ **它的真峰值本笔仍然没有** —— 3.5 GB 水位线把它截断了，与 09-27 在 0.23 GB 截断是同一种截断。
  ⇒ 本条**只能说「≥5.69 GB」**，⛔ 不许写成「就是 5.69 GB」。

### 5.2 为什么它这么贵（**读码，⛔ 非实测**，别当读数用）
`_load_qfq` 的跨度是 `factor_backtester.py:524`–`:828`（**305 行**），名字与作用不符：
它在同一个函数里做完 8 件事 —— qfq 读出（11,750,646 行）→ 未复权 `close_nom` 合并（`stock_daily` **12,882,609** 行）
→ 估值双源 → 龙虎榜 → 大宗交易 → 主力资金 → 增减持（`ATTACH` 另一库）→ ths 年报 PIT as-of join。
**每一次 `df.merge(...)` 都会复制整帧**（11,295,470 行 × 56 列；float64 静态态 ≈ 4.9 GB，
外加 `code`/`date` 两列 object ≈ 1.4 GB）。
⇒ **候选主因**（⛔ 未逐个量过，不许当结论）：多次全帧 merge 的**瞬时拷贝**，而不是静态常驻。

### 5.3 这条实测对「13 个候选因子回测」的直接约束
- 单个 `FactorBacktester` 一次 `_data()` 就要 ≥8.5 GB ⇒ **在同一台 15.7 GB 机器上，两个并行必炸**。
- ⇒ ✅ 正确跑法 = **一个进程、一个 `FactorBacktester`、串行跑完全部候选**（`_data()` 的缓存挂在实例上），
  ⛔ 不是「每个因子一个进程」。
- ⚠ 且必须在 `pub_date` 回补**之后**跑 —— `_load_qfq` 里的 ths 年报块读 `fundamental_indicators.pub_date`
  做 PIT as-of join（`:645-665` 那段的注释逐字：「唯一可用的 PIT 锚 = `fundamental_indicators.pub_date`」）
  ⇒ 回补会改变面板内容本身。

## 6. 判据会不会恒真（准则 06）

本判据**会为假**：若 `killed=False` 且 `script_reached_completion_line=True` 且 `peak<1.0`，
结论就翻成「自声明成立」。今天三条都不成立，⛔ 不是「不管怎样都说它不安全」。
⚠ 反方向自证也做了：若 `script_reached_completion_line=False` 而 `killed=False`，
本判据**不得使用**（那是「没跑到」，不是「通过」）—— 今天 `killed=True`，不属此列。

## 7. ⚠ 这次实测把整机拖到 avail = 0.62 GB

外壳的地板是 1.8 GB，而它在 **0.62 GB** 才杀掉 —— 因为子进程从 5.1 GB 涨到 8.51 GB
只用了约 2 分钟，5 s 的轮询间隔**追不上**这个速率。
⇒ **一条给下次的教训（⛔ 还没变成任何守卫）**：在这个增速下，「每 5 s 看一次水位」的护栏
会把「接近 OOM」放过去。要挡住它，地板必须显著高于目标线（例如 avail < 3.5 GB 就杀），
或者按 **RSS 增速**而不是按水位判。
