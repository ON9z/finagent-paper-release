# Lane A · 第六轮（B 段）—— FN-4 13 份 out parquet 的 sha 溯源（核掉 round5 `:97` 的 `[未核]`）

- 时点：2026-10-31 16:15–16:35
- 解释器：`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`（3.11.9），全部 `-X utf8`
- 边界：⛔ 零 GPU · ⛔ 零 DB 写 · ⛔ 零 commit · ⛔ 未重跑任何因子（本轮只读盘、只算 hash）
- 被核的那一句：`lane-a-round5-20261031.md:97` ——「out parquet 可能来自不同 sha 的旧代码 ⇒ 张冠李戴，`[未核]`」

---

## §0 结论（三行）

1. **13/13 的 `sha` 都能复算出原值**（`SHA_MATCH`），且 **13/13 的 `out.parquet` 时间戳落在它自己那一名的运行窗口内** ⇒ 「张冠李戴」不成立，`round5:97` 的 `[未核]` **可撤销**。
2. ⚠ **但记录里的 `sha` 不是「生成器的 sha」** —— 它是**候选代码**的 `sha256(code)[:16]`（定义在 `src/agent/factor_generator.py:583-584`）。⇒ 你要求的三值里「与当前 `factor_generator.py` 比」这一步**量纲不对、不能这么比**；我把它拆成两把尺子，分别报（§1、§3）。
3. **运行器那一侧是可以证的**：今日磁盘上实际执行的 `.runner.py` 与**当前模块的 `_RUNNER`** 逐字相同（13/13 `RUNNER_MATCH`），而 `_RUNNER` 与 `HEAD` 也逐字相同 ⇒ 「这 13 份 parquet 由当前 runner 模板产出」**成立**。
4. ⚠ **另测到一件与 sha 无关、但会影响「该不该回测」的事**（§2.2，单独报）：`institutional_block_accumulation` 的输出 **98.82% 是 NaN**（覆盖 1.18%），而契约闸的线是 **99%**（`:42`）—— 它是**贴着线通过**的。

---

## §1 尺子订正：`code_sha256` 是什么，不是什么

| 项 | 逐字出处 / 读数 |
|---|---|
| 记录字段 | `generated_factors/generation_audit.jsonl` 每行都有 `code_sha256`（75/75 行） |
| 算法（**唯一**权威） | `src/agent/factor_generator.py:583-584`：`def _sha256(self, code: str) -> str:` → `hashlib.sha256(code.encode("utf-8")).hexdigest()[:16]` |
| ⇒ 它的输入 | **候选代码字符串 `code`**（LLM 产出的 `compute(df)` 那段），⛔ 不是模块文件字节 |
| ⇒ 它的长度 | 16 hex = 64 bit（截断）；比对按同规则重算，⛔ 不与 git blob sha 混用 |
| 代码文件位置 | `generated_factors/rejected/<sha>.py`（**内容寻址**，文件名就是这个 sha） |
| VCS 状态 | 这 13 个文件 **均未被 git 跟踪**（`git ls-files --error-unmatch` → 13/13 `tracked=0`；`rejected/` 下另有 11 个被跟踪）⇒ **没有历史可比**，内容 sha 是唯一身份 |
| `SHA_UNRECORDED` 的正确语义 | 「这条记录**没写** `code_sha256`」⇒ 该次运行**没有任何代码身份**。本轮 **0 条**属于这一类（13/13 都有） |
| ⚠ 不适用的一步 | 把 `code_sha256` 拿去和 `sha256(factor_generator.py)` 比 —— 那是**两个量纲**（候选代码 vs 模块文件），得出来的「不等」没有信息量 |

---

## §2 13 行三值表（每行的证据在 §2.1）

判决 A = `code_sha256` 复算；判决 B = 运行器与当前模块一致。⛔ 二者不可互相替代。

| # | name | 原失败类 | 原 record `ts` | 判决 A | 判决 B | out 在窗口内 | out rows |
|---|---|---|---|---:|---|---:|---:|
| 1 | `analyst_target_revision_20` | pyarrow | 2026-10-20T22:18:36 | **SHA_MATCH** | **RUNNER_MATCH** | ✅ | 11,295,470 |
| 2 | `cash_roe` | pyarrow | 2026-10-19T22:21:17 | **SHA_MATCH** | **RUNNER_MATCH** | ✅ | 11,295,470 |
| 3 | `earnings_acceleration` | **timeout** | 2026-10-30T22:12:55 | **SHA_MATCH** | **RUNNER_MATCH** | ✅ | 11,295,470 |
| 4 | `fundamental_acceleration` | pyarrow | 2026-10-19T22:21:28 | **SHA_MATCH** | **RUNNER_MATCH** | ✅ | 11,295,470 |
| 5 | `high_52w_proximity` | pyarrow | 2026-10-19T22:21:05 | **SHA_MATCH** | **RUNNER_MATCH** | ✅ | 11,295,470 |
| 6 | `institutional_block_accumulation` | **timeout** | 2026-10-29T22:21:36 | **SHA_MATCH** | **RUNNER_MATCH** | ✅ | 11,295,470 |
| 7 | `intraday_info_ratio_20` | pyarrow | 2026-10-20T22:17:45 | **SHA_MATCH** | **RUNNER_MATCH** | ✅ | 11,295,470 |
| 8 | `net_cash_to_market_cap` | pyarrow | 2026-10-20T22:16:02 | **SHA_MATCH** | **RUNNER_MATCH** | ✅ | 11,295,470 |
| 9 | `net_debt_to_equity` | **timeout** | 2026-10-30T22:17:54 | **SHA_MATCH** | **RUNNER_MATCH** | ✅ | 11,295,470 |
| 10 | `operating_leverage_surprise` | pyarrow | 2026-10-20T22:16:54 | **SHA_MATCH** | **RUNNER_MATCH** | ✅ | 11,295,470 |
| 11 | `overnight_momentum` | **timeout** | 2026-10-29T22:23:37 | **SHA_MATCH** | **RUNNER_MATCH** | ✅ | 11,295,470 |
| 12 | `super_large_persistence` | pyarrow | 2026-10-21T22:16:35 | **SHA_MATCH** | **RUNNER_MATCH** | ✅ | 11,295,470 |
| 13 | `vol_price_corr` | pyarrow | 2026-10-19T22:21:22 | **SHA_MATCH** | **RUNNER_MATCH** | ✅ | 11,295,470 |

**⇒ 没有一名 mismatch ⇒ 按你的规则，13 名**全部留在**「纯环境事故」里**，⛔ 无需摘出。

⚠ `overnight_momentum` 有**两条** `sandbox_runtime`（10-21 与 10-29），两条都是 timeout；`_fn4_serial` 取的是**最后一条**（`load_jobs` 按 `ts` 排序取 `v[-1]`）⇒ 上表的 `sha` 是 10-29 那次的。⚠ 两条 `code_sha256` 是否相同，本轮**未核**（不影响判决 A：我核的是「取到的那条」）。

### §2.1 每行判决的证据（同一条命令的 13 行输出）

- 判决 A：`sha256(归一化后的 <sha>.py 文本)[:16] == 记录 sha` —— 13/13 相等。
- 判决 B：`归一化(<name>.runner.py 磁盘内容) == 归一化(_RUNNER.replace("__COMPUTE_CODE__", code))` —— 13/13 相等。
- 「out 在窗口内」：`out.parquet` 的 `st_mtime` 落在 `[start, start+dur_s+5s]`，且 `.runner.py` 的 mtime ≤ start —— 13/13 `True`。
- 归一化：两侧都 `\r\n → \n`（`Path.write_text` 在 Windows 写 CRLF，`read_text` 读回已归一；**同一把尺子**，⛔ 不是一边 CRLF 一边 LF）。

命令与 rc 见 §6。

### §2.2 ⚠ 单独报（⛔ 与 sha 判决无关，不许并进「一致」）：这批输出的 **NaN 覆盖**

读 parquet 元数据（⛔ 不加载数据，零内存峰值），`fv` 列的 `null_count / rows`：

| name | NaN | 覆盖 | 距 `NAN_RATIO_MAX` 线 |
|---|---:|---:|---:|
| `institutional_block_accumulation` | **98.82%** | **1.18%** | **0.18 pp** ⚠ |
| `analyst_target_revision_20` | 79.32% | 20.68% | 19.68 pp |
| `net_cash_to_market_cap` | 69.22% | 30.78% | 29.78 pp |
| `net_debt_to_equity` | 69.08% | 30.92% | 29.92 pp |
| `operating_leverage_surprise` | 20.20% | 79.80% | 78.80 pp |
| `earnings_acceleration` | 8.56% | 91.44% | 90.44 pp |
| `high_52w_proximity` | 6.16% | 93.84% | 92.84 pp |
| `fundamental_acceleration` | 5.22% | 94.78% | 93.78 pp |
| `super_large_persistence` | 3.46% | 96.54% | 95.54 pp |
| `cash_roe` | 2.77% | 97.23% | 96.23 pp |
| `vol_price_corr` | 1.48% | 98.52% | 97.52 pp |
| `intraday_info_ratio_20` | 0.50% | 99.50% | 98.50 pp |
| `overnight_momentum` | 0.46% | 99.54% | 98.54 pp |

⭐ **契约闸的线是 `NAN_RATIO_MAX = 0.99`（`src/agent/factor_generator.py:42`，判据在 `:206-207`）** ⇒ `institutional_block_accumulation` 以 **98.82% NaN** 通过，**离「无覆盖」只差 0.18 pp**。
⇒ 「过契约闸」在这一名身上**几乎不含信息**：它只说明「没到 99%」，⛔ 不说明「有可用信号」。这一条**不影响** §2 的 sha 判决，但直接影响「该不该拿它去回测」。

⚠ 这是**输出**的属性，不是**失败原因**的属性 —— 原 reject 是 timeout（10-29 22:21），与覆盖无关；今天跑出来的覆盖是否等于当年那份，**不可比**（§3：无数据版本记录）。

---

## §3 三把尺子分开报（⛔ 不合并成一个「一致」）

| 量 | 今日读数 | 与生成时（2026-10-19 ～ 10-30）比？ |
|---|---|---|
| **运行器模板 `_RUNNER`** | `sha256[:12] = 6d1c5c3ab1ea`，长 916 B | ✅ **可比且相同**：工作树 vs `HEAD`（`0e7bcde6`）**逐字相同**；该文件最后一次提交是 `bf0fbb1c`（**2026-10-01**），**早于**全部 13 条的生成日 ⇒ 模板在生成期与今天之间**没有变过** |
| **`_sha256` 方法体** | `ast.unparse` 与 `HEAD` **逐字相同** | ✅ 同上 |
| **阈值常量** | `TIMEOUT_S=120` · `PERTURB_QUANTILE=0.85` · `_PERTURB_SEED=20260912`（工作树 = HEAD） | ✅ 同上 |
| **生成器模块文件** | `sha256 = a6b04abe68a9e368…b96a`（48,989 B，mtime 2026-10-14 13:54） | ⚠ **工作树是脏的**：`git status` = `M`，`+23/−1` 行（HEAD 之后未提交）。⭐ 但 `git diff` **不触及** `_RUNNER` / `_sha256` / `TIMEOUT_S` / `PERTURB*` / `read_parquet` / `to_parquet` —— 只在 `:516-536`（LLM 空响应留痕）与 `:822-829`（`LIMITED_PIT` 转存）两处 |
| **输入面板 `df.parquet`** | `sha256 = 647b3844f2db483b…fafa`，1,072,503,937 B，**rows 11,295,470**，mtime **2026-10-30 22:11:46** | ⛔ **不可比**：`generation_audit.jsonl` 的字段全集里**没有任何数据版本字段**（75 行的键并集 = `ts/name/rationale/code_sha256/status/verdict/...`，**无 sha、无 mtime、无 rows**）⇒ 生成时用哪一版面板**没有被记录过** |

⚠ **由此必须写下的两句话（⛔ 不许合并成「一致」）**：
- 「**代码没变**」—— 能证，且只到 `_RUNNER` + 候选代码文件为止。
- 「**输入数据没变**」—— **证不了**。而且有反向迹象：`df.parquet` 的 mtime 是 **10-30 22:11:46**，晚于 9 条 pyarrow 失败（10-19～10-21）与 2 条 timeout（10-29），早于 2 条 timeout（10-30 22:12 / 22:17）⇒ **至少 11/13 的原失败与今天的重跑用的不是同一份面板文件**。

---

## §4 原失败分类要重排：**9 pyarrow + 4 timeout**，⛔ 不是「13 条同一机制」

| 类 | 名 | 原 `reject_reason` 逐字（截断） | 今日耗时 |
|---|---|---|---:|
| pyarrow 读路径（9） | `analyst_target_revision_20` · `cash_roe` · `fundamental_acceleration` · `high_52w_proximity` · `intraday_info_ratio_20` · `net_cash_to_market_cap` · `operating_leverage_surprise` · `super_large_persistence` · `vol_price_corr` | `沙箱异常退出(rc=1): … pyarrow/_dataset.pyx, line 589, in pyarrow._dataset.Dataset.to_table` 或 `pyarrow/pandas_compat.py` | 23.6–53.2 s |
| 超时（4） | `earnings_acceleration` · `institutional_block_accumulation` · `net_debt_to_equity` · `overnight_momentum` | `沙箱超时(>120s), 进程树已杀` | 25.7–53.2 s |

⭐ **一条可测的共性**：26 条 `sandbox_runtime` 记录 **全部落在 22 点档**（`hours = [('22',26)]`），而 `generated_factors/` 下的 `.tmp_*.parquet` 也在 22:09–22:27 密集写入 ⇒ **生成批次与夜间面板重建同时段**。⇒ 这两类失败的共同外因是**同一时间窗内的资源争用**（读路径抢文件 + 墙钟被拉长），⛔ 但**这只是时间上的共现，我没有单独测过争用本身**（见 §7-2）。

---

## §5 「纯环境事故」这句现在能写到什么强度

| 能写 | ⛔ 不能写 |
|---|---|
| 「这 13 条**从未进入 backtest 判决**」（每条只有 `sandbox_runtime`，13/13 无 `backtest` 记录） | 「这 13 个因子**没有 alpha**」 |
| 「把**同一份候选代码**放到今天的运行器上，13/13 都能跑完并产出 11,295,470 行、过两道官方闸（round5 §3）」 | 「当年那次失败**也是**同样的原因」—— 当年的输入面板不是今天这份（§3） |
| 「原失败记录的原文是 **pyarrow 异常 / >120 s 超时**，两者都**不含**任何关于因子经济意义的判决」 | 「重跑成功 ⇒ 它们**该**进 alpha 判定」—— 是否回测受 `n_trials` 家族（冻结 56）约束，由你推预注册 |
| 「13 名**都**通过了输出契约」 | 「13 名**质量相当**」—— 覆盖从 **1.18%**（贴 99% 线）到 **99.54%**，差两个数量级（§2.2） |

---

## §6 命令与 rc（⛔ 全部只读；解释器 = Python311 3.11.9）

```bash
# 主探针：q1 代码 sha 复算 + q2 运行器逐字比对 + out 元数据/行数 + 两个全局锚点
"C:/.../Python311/python.exe" -X utf8 logs/tmp/_fn6_sha_provenance_20261031.py
# rc=0 ；13 行全部 q1=SHA_MATCH q2=RUNNER_MATCH rows=11295470
# [anchor] generator_sha256_12=a6b04abe68a9 data_sha256_12=647b3844f2db data_rows=11295470 tmpl=6d1c5c3ab1ea
#   输出件：logs/tmp/_fn6_sha_provenance_20261031.jsonl（1 行 anchor + 13 行）

# 工作树 vs HEAD 的 _RUNNER / _sha256 / 阈值常量（ast 抽取，⛔ 不执行被比较的模块）
"C:/.../Python311/python.exe" -X utf8 logs/tmp/_fn6_head_cmp_20261031.py
# rc=0 ：RUNNER_IDENTICAL True · SHA_METHOD_IDENTICAL True · TIMEOUT_S 120/120 ·
#        PERTURB_QUANTILE 0.85/0.85 · _PERTURB_SEED 20260912/20260912 · HEAD 0e7bcde6

# out 窗口校验（张冠李戴反证）
"C:/.../Python311/python.exe" -X utf8 -c "...mtime ∈ [start, start+dur]..."   # rc=0 → all_ok 13 / 13

# 记录字段全集（判「有没有数据版本字段」）
"C:/.../Python311/python.exe" -X utf8 -c "...Counter(r.keys())..."              # rc=0 → 无 data version 字段
# 关键字段计数：code_sha256 75/75 · ts 75/75 · limited_pit 22 · trial_index 37 · wl_audit 63

# NaN 覆盖（只读 parquet 元数据，⛔ 不加载数据）
"C:/.../Python311/python.exe" -X utf8 -c "...pq.ParquetFile(p).metadata...null_count..."   # rc=0 → §2.2 表
#   阈值出处：src/agent/factor_generator.py:42 NAN_RATIO_MAX = 0.99 · :206-207 判据
#   双向核对（2 名）：meta_null == np.isnan().sum() —— institutional 11,161,681 对 11,161,681；net_debt 7,803,310 对 7,803,310

# 代码文件是否被 git 跟踪
git ls-files --error-unmatch generated_factors/rejected/<sha>.py   # 13/13 → tracked=0（未跟踪）
git log -3 --format='%h | %cI | %s' -- src/agent/factor_generator.py  # 最近一次 bf0fbb1c 2026-10-01
git status --porcelain -- src/agent/factor_generator.py                # M
git diff -- src/agent/factor_generator.py | grep -E "^[+-].*(_RUNNER|_sha256|TIMEOUT_S|PERTURB|parquet)"  # 0 行
```

⚠ **本轮的第一次运行 rc=1**（两次）：① 用系统默认 `python` ⇒ `ModuleNotFoundError: No module named 'pandas'`；② 用 3.11.9 但 `from src.agent.factor_generator import _sha256` ⇒ `ImportError`（`_sha256` 是**类方法** `FactorGenerator._sha256`，非模块级）。⇒ 改为按 `:583-584` 的**同一表达式**复刻。⚠ 前两次失败没有产出任何读数，⛔ 不构成「已核」。

---

## §7 本节怎么算我错

1. **若 `generated_factors/rejected/<sha>.py` 在生成之后被人工改写过** ⇒ 判决 A 只证「磁盘文件 = 名字」，⛔ 不证「它 = 当年执行的那份」。⚠ 现状：无 VCS 历史（未跟踪）、无落盘时的执行日志 ⇒ **这一层不可证**，只能靠内容寻址的惯例。
2. **§4 的「同一时间窗 ⇒ 资源争用」是共现，不是测量** —— 我没有在那两个时段采过内存/IO 计数。若夜间批次其实**串行**执行（一个接一个），争用解释就弱。⚠ 反证要件：需要当时段的并发进程数或 `df.parquet` 的写锁/读取错误计数 —— **本轮未核**。
3. **若 `df.parquet` 每天 22:11 被整份重写但内容一致** ⇒ §3 里「至少 11/13 用的不是同一份面板」应弱化为「不是同一个文件版本，内容未知」。⚠ 现状：没有历史 sha ⇒ 两种说法都**不可判**；我选择写强的那句并标为不可判风险。
4. **若 `_RUNNER` 的 `HEAD` 版本与生成期版本不同、只是恰好工作树 = HEAD**（例如 10-01～10-19 之间有过未提交改动后又还原）⇒ §3 的「没有变过」只到**已提交历史**为止。⚠ 未提交的中间态**不可从 git 还原**。
5. **§2.2 的覆盖数取自 parquet 元数据 `null_count`** —— 只有当 NaN 落盘时**存成 null** 才成立。⚠ 现状：我在 **2 名**上做了双向核对（`institutional_block_accumulation` 11,161,681 / 11,161,681；`net_debt_to_equity` 7,803,310 / 7,803,310，`meta_null == actual_isnan` 逐数相等）⇒ 机制成立，但 **13 名里只核了 2 名**，其余 11 名是同一写法的推断。

---

## §8 这轮没有做的事（⛔ 按你的停止条件）

- ⛔ 未重跑任何因子；⛔ 未跑回测；⛔ 未碰 `n_trials`；⛔ 未开第七轮。
- ⛔ 未动 3 名跳过项（`ocf_yield` / `profit_elasticity` / `target_price_revision_momentum`）—— 它们的 `sha` 在 `_fn4_serial` 里已记（`d238a2cc0a16439f` / `1bf7a31f503d6a99` / `4c8250a614f3f580`），将来跑的时候可用**同一条** `_fn6_sha_provenance` 复核，无需再推。
