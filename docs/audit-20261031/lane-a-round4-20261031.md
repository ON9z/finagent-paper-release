# Lane A · 第四轮（2026-10-31）—— 分母错配普查 / FN-4 串行实跑 / 等条件 9 条

> 新文件。前三轮文件（`decision-lists-20261031.md` · `negverdict-fn-audit-20261031.md` · `lane-a-round3-20261031.md`）⛔ 一个字未改。
> 解释器：`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`（3.11.9），全部命令 `-X utf8`。
> 约束：⛔ 未写生产库（只 `mode=ro` 读）· ⛔ 未 commit · ⛔ 未碰期货 · ⛔ 未起 GPU · ⛔ 未改运行中脚本。

## 0. 时间线（实测）

| 时刻 | 子任务 | 读数 |
|---|---|---|
| 15:52 | 可用内存 / R1 探活 | 3.06 GiB 可用；PID 4996 在（Get-Process 只读） |
| 15:53 | FN-4 串行器首跑 | **崩**：`_RUNNER % seed` TypeError（模板在定义时已格式化）⇒ 修后重跑 |
| 15:54–16:03:46 | FN-4 串行重跑 | 13 名实跑（全 rc=0）+ 3 名按规则跳过；总耗时 490.6 s；见 §2 |
| 15:56 | 分母普查 | 见 §1（17 行表） |
| 15:58–16:00 | 等条件 9 条 | 见 §3 |

---

## 1. ① 分母错配系统性普查（账本自己的闸与脚本）

### 1.1 结论：今天找到 **3 条「绿着但分母是 0 / 是旧布局」**，外加 10 条同一形状的次级件

1. ⭐⭐ **`doc_consistency_check.py` 今天「声明点 0 处」仍 rc=0** —— 闸的输出逐字 `【声明点】共检查 0 处显式声明` + `✅ 全部一致`。原因不是文件没了（`docs/lessons-taxonomy.md` 与 `docs/task-board.md` 都在），而是：税目页的数字已被改成「（条数现算，⛔ 不写死）」⇒ 4 条正则命中 0；task-board 里没有「全量 N passed」⇒ 另 2 条命中 0。**「全绿」= 什么都没查**（准则 10：没跑 ≠ 通过）。
2. ⭐⭐ **账本六闸的缺文件分支是 fail-open**：`.githooks/pre-commit:494` `if [ "$_lgrall" -eq 1 ]`，缺文件时只打印 `MISSING ... (cannot judge != pass)`，**没有 else、没有 exit 1**（`_lgrall` 全程只在 `:487/:491/:494` 出现）⇒ 改名/搬走一个账本测试 ⇒ 那一道闸**静默缺席，提交照过**。
3. ⭐ **`fence_check.py` 只扫 `docs/*.md`（887 份），全仓 `docs/**/*.md` 是 4,241 份** ⇒ **3,354 份（79%）不在它的域里**，而它在 pre-commit 里是 `--strict` 阻断闸。⚠ 本文档自己就在 `docs/audit-20261031/` ⇒ **它也不被这道闸检查**。

### 1.2 逐条表（分母 = 它今天实际数的那个集合）

| # | 件:行 | 断言原文（逐字） | 它现在的分母 | 今天重算的分母 | 差 | 会遮蔽新对象吗 |
|---:|---|---|---|---|---:|---|
| 1 | `.githooks/pre-commit:494` | `if [ "$_lgrall" -eq 1 ]; then` | 六个**字面**测试路径（`:481-486`） | 6/6 存在 | 0 | **会**：缺一个 ⇒ 整组不跑且**不阻断**（只打印 MISSING） |
| 2 | `.githooks/pre-commit:334` | `if [ -f "$_fcroot/scripts/fence_check.py" ]; then` | 字面 `scripts/fence_check.py` | 存在 | 0 | **会**：搬走 ⇒ 打印 SKIPPED，**不阻断**（代码自己写「Not blocking」） |
| 3 | `.githooks/pre-commit:408` | `if [ -f "$_dcroot/scripts/doc_consistency_check.py" ]; then` | 字面脚本路径 | 存在 | 0 | **会**：搬走 ⇒ **连 else 都没有**，静默跳过 |
| 4 | `scripts/doc_consistency_check.py:256` | `print(f"【声明点】共检查 {checked} 处显式声明")` | `CLAIMS` 的 6 条正则（`:83-94`） | **0 处命中**（数字已改「现算」/task-board 无匹配） | **0** | **会**：闸绿 = 零检查；新写死的数字若不合这 6 条形，**抓不到** |
| 5 | `scripts/gen_memory_index.py:72` | `files = sorted(p for p in MEM.glob("*.md")` | memory **顶层** `*.md`（非递归） | 668（顶层） / **681（递归，剔 3 个索引名）** | **13** | **会**：子目录里的新记忆不进索引（1 个 `archive/` + 12 个备份件） |
| 6 | `scripts/doc_consistency_check.py:47` | `n_ws = len(list(MEM.glob("work-style-*.md")))` | work-style 顶层 | 270（顶层） / **274（递归）** | **4** | **会**：子目录里的 4 条 work-style 不计入「教训条数」 |
| 7 | `scripts/doc_consistency_check.py:179` | `files = [p for p in MEM.glob("*.md")` | 顶层 | 668 / **681** | **13** | **会**：与 #5 同一定义 ⇒ 两边一致地漏 |
| 8 | `scripts/lessons_gate.py:109` | `MEM_DIR.glob("work-style-*.md")` | 顶层 | 270 / **274** | **4** | **会**：SessionStart 注入的条数漏子目录 |
| 9 | `scripts/lessons_gate.py:216` | `(_P.home()/".claude"/"projects").glob("*/memory/work-style-*.md")` | **所有项目**的 memory（另一套分母） | 今天 270（只一个项目） / 本项目递归 274 | **4** | **会**：多一个项目就变；与本项目口径不同源 |
| 10 | `scripts/check_pending.py:1113` | `for _f in sorted(os.listdir(_d)):`（`_d=docs`） | docs **顶层** | 887（顶层） / **4,241（递归）** | **3,354** | **会**：子目录里的「孤儿文档待办」永远不报（只报告、不改 rc） |
| 11 | `scripts/fence_check.py:51` | `files = sorted(ROOT.glob("docs/*.md"))` | docs 顶层 | 887 / **4,241** | **3,354** | **会**：子目录文档的未闭合围栏不拦提交 |
| 12 | `scripts/check_new_scripts_syntax.py:34` | `files = sorted((ROOT / "scripts").glob("*.py"))` | scripts 顶层 | 1,224 / **1,224（递归）** | **0** | 今天不会；**形状留患**：`scripts/` 一旦有子目录，新脚本不被语法检查 |
| 13 | `scripts/check_pending.py:773` | `_fs = sorted(_glob.glob(os.path.join(ROOT, "logs", "restart_and_verify_*.log")))` | 字面 `logs/` 目录 | 52 个 | 0 | 今天不会；搬目录 ⇒ 静默（本函数设计为「没日志 ⇒ 静默」） |
| 14 | `tests/test_closed_rows_have_evidence.py:184` | `assert len(bad) <= MAX_NO_ANCHOR`（=28） | 已收口 346 行 | 实际 `_unverifiable` = **26** | **2 个空位** | **会**：再进 2 条「无锚点且不在留底册」的收口，**仍然全绿** |
| 15 | `tests/test_ledger_status_marks_are_ambiguous.py:112` | `assert len(bad) <= MAX_AMBIGUOUS`（=20） | 已收口 346 行 | 实际 `_ambiguous` = **18** | **2 个空位** | **会**：再进 2 条歧义标记，仍然全绿 |
| 16 | `.githooks/pre-commit:520` | `SCAN_RE='\.(py\|json\|ya?ml\|toml\|ini\|conf)$'` | 扩展名字面清单 | 今天被扫的 7 类 | — | **会**：只改 `.cfg`/`.env`/`.mdx` 等未列类型 ⇒ 审计整段不跑（钩子自己写了「必须是读集的超集」） |
| 17 | `scripts/backlog_status.py:416`（六闸的共同输入） | `def parse() -> dict:`（六闸全部消费它） | **解析器输出 = 581** | 没有第二个独立人口（今天无法证伪） | 0 | **会**：新 ID 形状若不被 `parse()` 认 ⇒ 六个闸**全部**看不见它（没有「账本声明人口 vs 解析人口」的对账） |
| 18 | `scripts/freshness_sentinel.py`（A17/A80 同族的哨兵，⛔ 非账本闸） | 实际输出行逐字 `✅ observation_overseas_macro max=2026-10-30 lag=0td … ⚠ 实测 0/20 … 本行**今天就该 FAIL**，下一次 pre_market 成功后自愈` | 行的**首符号**（✅） | 该行自述**今天就该 FAIL**（0/20） | **自相矛盾** | **会**：读者只看 ✅ ⇒ 一条「今天该红」的静默故障被读成绿（⚠ 本条不是账本闸，列在这里是因为它是**同一个「绿 ≠ 对」形状**，且 A17/A80 就在它旁边） |

⚠ **口径说明**：#5–#9 的「递归」数已剔掉 3 个**索引名**（`MEMORY.md` / `MEMORY-FULL-INDEX.md` / `MEMORY-INDEX-B.md`）与 `.bak-` 名；子目录里多出 **13** 个：`archive/finagent-handoff-20260831.md` 1 个 + 备份件 12 个（`.backup-20261006-tqsdk/` 5 · `memory-backups/` 7）。**「备份该不该算」是另一个口径问题，本节只报两个分母的差，⛔ 不判谁对。** ⚠ 我第一版算成「684 / 差 16」，是把子目录里同名的 3 个索引件也算了一遍 —— 当场重算改为 **681 / 差 13**。

### 1.3 普查域说明 + 本节没做 / 怎么算我错

**域**：本表只普查**账本自己的闸与脚本**（`.githooks/pre-commit` 的账本段、六道账本闸、`backlog_status/check_pending/backlog_open_composition`、以及 pre-commit 调用的 `gen_memory_index / doc_consistency_check / fence_check / lessons_gate / check_new_scripts_syntax`）。lead 举的另外两条实例**不在本表**：`_arms_7b` 那条在 `docs/llm-lifecycle-paper-20261029/recompute_373_denominator_20261031.py:27`（paper lane 的脚本，我**只读到 glob 的写法**，未实跑核对 19/128），「本文件 16 行 / 分母剔 17 行」在 lane-b 的文档里。⇒ 本表**不能**当作「全仓同类问题的总量」。



- ⛔ **没有补任何闸、没有扩任何域**（按 lead 的要求：这是核对，不是加守卫）。
- 若 `doc_consistency_check` 的 `checked=0` 其实是**设计目标**（数字改成「现算」后，这个守卫本就该退休）⇒ 那它现在应当被**删除或改成断言 `checked > 0`**，而不是继续以「✅ 全部一致」出现在每次提交里。我的表把它列为缺陷形状，**没有**替它决定去留。
- 若 `_unverifiable=26` 与上界 28 的 2 个空位是**有意留的缓冲**（例如留底册 45 条里有 12 条已覆盖 38 条 no-anchor）⇒ 那它是设计，不是遮蔽；我**没有**读它的最初标定理由（`MAX_NO_ANCHOR=28` 的出处）。
- 若 `docs` 的 4,241 份里有大量**非文档产物**（生成的 md）⇒ #10/#11 的 3,354 会高估。我只数了扩展名，**没有**按目录逐个分类。

---

## 2. ② FN-4：16 名串行实跑（一次一个进程）

### 2.1 结论

- **13/13 可跑名全部 rc=0**，每条 stdout 末行逐字 `RUNNER_OK`；总耗时 **490.6 s**（8.2 min）；峰值 RSS **6,477–9,293 MB**。
- **3 名按规则跳过**：`ocf_yield` · `profit_elasticity` · `target_price_revision_momentum`（旧的 reject_reason 要求 4.35–4.68 GiB 单次分配）。
- ⇒ ⭐ 这**证实**了 FN-4 的定性：同一份已存代码（`generated_factors/rejected/<sha>.py`）、同一份 `df.parquet`、同一个 120 s 上限，今天 **pyarrow 读错与超时全部复现不出来** ⇒ 上一轮的失败是**环境/版本**，不是因子质量。
- ⚠ **「沙箱通过」≠ alpha 判决**：本次只跑到 `compute(df)` / `compute(df2)` 结束（`RUNNER_OK`）；**没有**跑 `validate_contract` / `check_future_dynamic` / 回测。这 13 名在 `factor_registry` 与 `factor_hypotheses` 里仍然是 **0 命中**（本笔只读查过）。
- ⚠ **内存实况（必须报）**：首个进程开跑前可用 **2.67 GiB**，而它峰值 **6,477 MB**（≈6.3 GiB）⇒ 靠 pagefile 顶住；R1 **未被杀**（16:03:xx `Get-Process -Id 4996` 仍在，WorkingSet 64 MB）。「< 1.5 GiB 就停」的地板**被遵守了**，但它**不是安全边际** —— 真实峰值是可用内存的 2–3 倍。下一次同类串行应把地板提到 **≥ 8 GiB 可用**（⚠ 我的建议，不是本轮规则）。

### 2.2 逐名表（16 名；`先前` = 上一轮 audit 的失败类；`本次` = 今天实跑）

| # | 因子名 | 先前失败类 | 本次 rc | 耗时 | 峰值 RSS | 结果 |
|---:|---|---|---:|---:|---:|---|
| 1 | `analyst_target_revision_20` | pyarrow 读路径 | 0 | 42.2 s | 6,477 MB | ✅ RUNNER_OK |
| 2 | `cash_roe` | pyarrow 读路径 | 0 | 32.1 s | 9,293 MB | ✅ RUNNER_OK |
| 3 | `earnings_acceleration` | 超时 >120 s | 0 | 53.2 s | 8,206 MB | ✅ RUNNER_OK |
| 4 | `fundamental_acceleration` | pyarrow 读路径 | 0 | 34.6 s | 8,688 MB | ✅ RUNNER_OK |
| 5 | `high_52w_proximity` | pyarrow 读路径 | 0 | 30.2 s | 8,416 MB | ✅ RUNNER_OK |
| 6 | `institutional_block_accumulation` | 超时 >120 s | 0 | 35.6 s | 8,222 MB | ✅ RUNNER_OK |
| 7 | `intraday_info_ratio_20` | pyarrow 读路径 | 0 | 41.7 s | 7,702 MB | ✅ RUNNER_OK |
| 8 | `net_cash_to_market_cap` | pyarrow 读路径 | 0 | 23.6 s | 8,220 MB | ✅ RUNNER_OK |
| 9 | `net_debt_to_equity` | 超时 >120 s | 0 | 52.2 s | 8,141 MB | ✅ RUNNER_OK |
| 10 | `operating_leverage_surprise` | pyarrow 读路径 | 0 | 25.7 s | 8,338 MB | ✅ RUNNER_OK |
| 11 | `overnight_momentum` | 超时 >120 s（10-29） | 0 | 38.2 s | 7,969 MB | ✅ RUNNER_OK |
| 12 | `super_large_persistence` | pyarrow 读路径 | 0 | 41.6 s | 8,349 MB | ✅ RUNNER_OK |
| 13 | `vol_price_corr` | pyarrow 读路径 | 0 | 39.7 s | 7,882 MB | ✅ RUNNER_OK |
| 14 | `ocf_yield` | 内存 4.35 GiB | — | — | — | ⏭ 按规则跳过 |
| 15 | `profit_elasticity` | 内存 4.35 GiB | — | — | — | ⏭ 按规则跳过 |
| 16 | `target_price_revision_momentum` | 内存 4.68 GiB | — | — | — | ⏭ 按规则跳过 |

JSONL：`logs/tmp/_fn4_serial_20261031.jsonl`（13 行明细 + 1 行 `SUMMARY`）；日志：`logs/tmp/_fn4_serial_20261031.log`。

### 2.3 本节怎么算我错

1. 若**原始生成器**的沙箱与我这支复刻器在**解释器/依赖版本**上不同（我用 Python311 + 同一份 `_RUNNER` + `sys.executable`；生成器也是 `sys.executable`）⇒ 我的「今天能跑通」只对**这条复刻路径**成立。⚠ 我**没有**重跑生成器自己的 `_run_sandbox` 包装（那会写 `generation_audit.jsonl`，属写仓内产物）。
2. `RUNNER_OK` 只证明 `compute(df)` 与 `compute(df2)` 没抛；**不证明** `validate_contract`（NaN 比例/覆盖率）、`check_future_dynamic`、`output_contract` 会过 ⇒ ⛔ 本表不能读成「13 名通过全部闸」。
3. 峰值 RSS 是 **0.5 s 采样** ⇒ 真实峰值可能更高。
4. 3 名跳过的「4.35–4.68 GiB」来自**旧 reject_reason**；今天 13 名的基线峰值已到 8–9 GB ⇒ 这 3 名的真实需求可能是 **12+ GB**，不是 4.35 GiB。跳过的决定成立，但**需求的数字是旧的**，标 `[未核]`。

---

## 3. ③ 「等条件」9 条逐条复查（🚧 节 · `check_pending` 口径）

### 3.1 结论

**0 条「条件已成立」；1 条的前提今天被**推翻**（A17）；2 条拿到了今天的可观测读数（A80 / A107）；2 条没有任何可观测完成条件（A66 / A114）；4 条仍被外部源/日期/内存挡着（A134 / A87 / A95 / A71）。**

⚠ 这与 lead 的 C-M9 教训**方向相反**：这 9 条里**没有**「条件早满足、只是没人复查」的；今天真正的意外是 **A17** —— 它不是「等到了」，是**它等的那个量早已越界而没人看**。

### 3.2 逐条表

| # | 它等的条件（逐字/摘要） | 今天成不成立 | 可观测事实（成立时看什么） | 建议 |
|---|---|---|---|---|
| A17 | `freshness_sentinel` 对 `itick_daily` 容差 = 3 日历日；格内「lag=3 被判 ✅」「不擅改」**两处都已过期** | **不成立（且是反向）**：`MAX(trade_date)=2026-09-19`，今天 10-31 ⇒ **lag 42 天**；**实跑** `freshness_sentinel.py` rc=0，出口逐字 `ℹ️ itick_daily max=2026-09-19 lag=41日`（**INFO，不是 FAIL**） | 源已在 2026-09-19 到期（`freshness_sentinel.py:318` + `_expired_source_note`：到期后改发 INFO）⇒ **这条不是待办，是过期记录** | **可收口为 📝记录**（证据：`scripts/freshness_sentinel.py:318`、`_expired_source_note`、max date 实测、sentinel rc=0） |
| A134 | 退市收益回填（delisting returns） | **不成立**：全库只有 `stocks.delist_date`，没有任何 delisting-return 表/列 | 出现一张带退市收益的表/列，或用户裁决采用近似算法 | 转「等你」：`批准 A134 立预注册后开工` |
| A80 | 2027-03-31 到期，或 3–5% 覆盖率区间出现第二个显著因子 | **不成立**：日期未到；`factor_hypotheses.metrics` 里 coverage∈[0.03,0.05) 命中 **0** | 2027-03-31，或 `_probe_coverage_distribution.py`（≈90 min）跑出第二个显著因子 | 保持等条件 |
| A95 | `factor_env_map.run()` 能跑完（处方「重跑一次」可执行） | **不成立**：实测它 9 分钟 RSS ~5 GB 仍在涨；今天可用 3.06 GiB | 一次 `run` rc=0 且产物 JSON 刷新 | 保持等条件（需内存窗口） |
| A107 | 出现 `sim_trades` 的 `amount IS NULL` 或 `quantity IS NULL` 行（守卫漏保护除数） | **不成立**：342 行，NULL 行 **0**；且两列 `NOT NULL` | `SELECT COUNT(*) FROM sim_trades WHERE amount IS NULL OR quantity IS NULL` > 0（或建表约束被放宽） | 保持等条件；修法是 1 行守卫（改 `row[0] is not None`），与 #127 一起裁 |
| A87 | 466 交易日（≈2028-08）到期复核 | **不成立**：日期未到 | 交易日计数到 466 | 保持等条件（K4 类按构造不可闭） |
| A71 | `vs_best_single` 增量完成（`backtest_composite` 那条路 OOM） | **不成立**：内存仍受限（3.06 GiB 起点） | 一次 `backtest_composite` rc=0 并输出 `vs_best_single` | 保持等条件（需内存窗口） |
| A66 | 25 项「未挂项」逐条处置 | **不成立**：无单点可观测条件 | 25 项各自有一条账本行或一次裁决 | **改判「说不清/记录类」**，逐项建行（⛔ 不是我本轮能替它决定） |
| A114 | 自查：对话里的作用域写宽了 | **不成立**：这是行为规则记录，**没有完成判据** | 无（规则已在记忆 `work-style-declaration-scope-is-its-author`） | **可收口为 📝记录**（规则已入记忆；不再是一个待办） |

### 3.3 本节怎么算我错

1. **A17**：`_expired_source_note` 的触发前提我已**实跑核对**（`freshness_sentinel.py` rc=0，`ℹ️ itick_daily max=2026-09-19 lag=41日`）。⚠ 但这只证明**哨兵**把它当 INFO；**不证明**「itick 的源确实不再需要」。若用户仍想要这条全球行情 ⇒ 「可收口」要收回（那是**功能缺失**，不是过期记录）。本轮⛔ 未核源的商业/使用状态。
2. **A80**：`factor_hypotheses.metrics` 里 coverage 3–5% 命中 0 **不等于**「3–5% 区间没有第二个显著因子」—— 因为 metrics 的 coverage 可能不是同一个口径（历史 33 因子的面板覆盖率不在这个表里）。我用的是**可得字段**，标 `[未核口径]`。
3. **A95/A71**：我说「不成立」的依据是**今天 3.06 GiB 可用**，而 15:54 之后可用内存升到 ~8 GiB（R1 的宿主工作集从 1.49 GB 掉到 65 MB）⇒ 这两条**可能今天已经可跑**。⚠ 我没有在内存回升后重试它们（本轮规则只要求 FN-4 串行；重试 A95 是另一件事）⇒ **这半句是推断，不是实测**。
4. **A66/A114**：把它们判「记录类」是我的处置建议，**不是**账本裁决；⛔ 我没有改任何状态格。

---

## 4. stop_when 与第五轮

**本 lane 的 stop_when（预注册，⛔ 不写 done_when）**：
1. 三个交付物都落盘且每条带「文件:行 / 命令+rc」⇒ 停本轮，开第五轮；
2. 第五轮里若**所有可执行项**都被「不写库 / 不起 GPU / 不改运行中脚本」挡住 ⇒ 停，交「需 user 点名」表；
3. 若 FN-4 出现**一个非机械失败**（因子代码本身错、或回测闸真红）⇒ 停并对该名单独取证，⛔ 不把它混进「环境问题」。

**第五轮计划（等本轮 §2 结果定）**：若 13 名里有通过者 ⇒ 对通过者查它是否进 `factor_hypotheses`（那是 alpha 判决的入口）；若 3 名内存重跑需要的峰值在 16:0x 的可用内存内 ⇒ 逐名串行补跑（仍需一次一个）。

---

## 5. 命令与 rc（复跑清单）

| # | 命令（解释器 = Python311 3.11.9） | rc |
|---:|---|---:|
| 1 | `python -X utf8 scripts/backlog_status.py --open`（第三轮收尾读数） | 0 |
| 2 | `python -X utf8 scripts/doc_consistency_check.py --strict` | **0**（输出 `【声明点】共检查 0 处`） |
| 3 | `python -X utf8 logs/tmp/_fn4_serial_20261031.py`（首跑） | 1（`_RUNNER % seed` TypeError） |
| 4 | 同上（修后） | 见 §2 |
| 5 | `python -X utf8 -c "…`_unverifiable`/`_ambiguous` 计数…"` | 0 · 26 / 18 |
| 6 | `python -X utf8 -c "…memory/docs/scripts 递归 vs 顶层计数…"` | 0 · 668/681 · 270/274 · 887/4241 · 1224/1224 |
