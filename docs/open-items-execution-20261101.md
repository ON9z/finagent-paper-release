# 未收口 7 条「推进」+ 18 条「判不了」取数面（2026-11-01）

- 生成时刻：`2026-11-01 13:29:43`（取自 `datetime.now()`，与本写入**同一条命令**；⛔ 非手写）
- 上游：`docs/open-items-census-20261101.md`（86 条未收口 / 7 条可动 / 18 条判不了）
- 本轮定位：**⛔ 不再做普查**。把「可动」推到最远处，把「判不了」拆成**可执行取数命令**。
- ⛔ 本文件不关任何条目、⛔ 不改任何台账状态格、⛔ 不写生产库、⛔ 不 commit / push / stash。
- 证据约定（准则 08）：`实测` = 本轮亲跑并贴输出；`转述` = 引自账本/审计件；`推断` = 我的判断。

---

## 1. `A153` —— probe 不得当筛子：代码面核对 + 回归锁

### 1.1 账本原文（`A153` 状态格 [01]，逐字）

> ⭐ **probe 不能当筛子：probe 与 full 两套 LoRA 配置 8 个字段里 6 个不同** ——
> 「probe 没过 ⇒ full 也别跑」是拿另一把尺的读数否掉本尺的候选。
> **补救**：probe 降级为连通性检查；开工单模板里删除 probe 筛子。
> ⚠ **数源**：未核（未跑 `sed -n '77,82p'` 复核）。

格格 [03] 02:14 一笔：「状态 = **待执行 · 代码修复归 team-lead（已认领）**」。

### 1.2 我做了什么（三条独立核对，⛔ 不是转述上一笔）

| # | 核对项 | 命令 | 实测结果 |
|---|---|---|---|
| ① | 「probe 降级为连通性检查」有没有写进**代码** | `grep -rn "连通性" --include=*.py scripts/ src/` | **1 个文件**（`scripts/_ask_advisor.py:14`，与本条无关）⇒ 该措辞**只在文档里**（`docs/audit-20261031/llm-negverdict-1023-1031-20261031.md:248`），⛔ 未落码 |
| ② | 训练器会不会按 probe 读数选配置 | 读 `scripts/mc4_qlora_train.py` 的 `main()` | 选择器逐字只有两句：`which = a.config` / `if which == "auto": which = "probe" if "probe" in cdir.name else "full"` ⇒ **只读 CLI 与语料目录名**，⛔ 不读任何 probe 评测产物 |
| ③ | 全仓有没有「probe 读数 ⇒ 跑不跑 full」的装置 | AST 扫 `scripts/**/*.py`（排除 `futures_cup*`）+ `logs/tmp/_mc4/**/*.py\|*.sh` | **扫 2823 个文件 · 命中 0** |

⭐ ③ 的口径（⛔ 不是「grep probe」）：判据 = **一个名字被赋值自「含 probe 产物的读取调用」**（`json.load` / `open().read()` / `read_text` …），**且**某个 `if` 的条件读到它、分支体里出现 `full`/`skip`/`abort`。
⚠ 第一版判据把「拼 `_ruler_runs` 输出路径」也算成读 ⇒ **误报 4 个幂等脚本**（`_eval_ablsfx_20261020.py` 等，它们是「产物已在盘就跳过重算」）；已改成**只认读调用**，误报归零。

### 1.3 一个必须记下的结构性事实：**没有版本历史 ⇒「什么时候改的」本身不可核**

`scripts/mc4_qlora_train.py` **不在 git 里**（本轮实测，三条命令）：

```
$ git status --porcelain -- scripts/mc4_qlora_train.py
?? scripts/mc4_qlora_train.py
$ git log --oneline -- scripts/mc4_qlora_train.py | wc -l
0
$ stat -c '%s %y' scripts/mc4_qlora_train.py
31538 2026-10-26 21:58:28.685609900 +0800
```

⇒ ⭐ 「代码修复已落到代码里」这件事**没有版本历史可核**；也意味着任何人改它都不会出现在 diff 里。

⭐ **这条事实的严格含义**（team-lead 2026-11-01 点名要写清）：
**没有版本历史 ⇒「什么时候改的」这件事本身不可核。**
唯一的时间证据是 mtime = `2026-10-26 21:58:28`，而它 ① 只记录**最后一次写**（⛔ 不记录改了什么）；
② 可被 `touch` / 复制 / 检出重写（**不单调、不可信**）。
⚠ `git log` 给 0 行 ⇒ **这不是「10-26 之后没改过」，是「没有可核的记录」**（准则 07：载体缺失的 0，⛔ 不是对象层面的 0）。

**同一件事的范围比一个文件大**（本轮独立复算，⛔ 转述）：

| 面 | 已跟踪 / 盘上 | 命令 |
|---|---|---|
| `evals/**/*.py` | **2 / 61** | `git ls-files evals \| grep -c '\.py$'` · `find evals -name '*.py' -type f \| wc -l` |
| `scripts/**/*.py` | **1041 / 1230** | 同上两条（目录换成 `scripts`） |

⚠ **量这组数时我自己先量错过一次**：`git ls-files 'evals/**/*.py'` 给 **0** ——
那是 **pathspec 通配**造出来的 0：`**/` 要求**再下一级目录**，而这 61 个 `.py` **全部直接躺在 `evals/` 下**
（实测 `find evals -name '*.py' | awk -F/ '{print NF-1}' | sort | uniq -c` ⇒ `61` 个都在深度 1）⇒ 一个都不匹配。
⛔ 不是「一个都没跟踪」。改用 `git ls-files evals | grep -c '\.py$'` 得 **2**。
⇒ 与下面 §4.3 是**同一条教训**：**检索式的 0 ≠ 对象的 0**。

⚠ 与 team-lead 审计 `docs/audit-20261031/eval-gold-nonexecutable-11items-20261101.md` §18.41.2 同源
（他报 `2/61` · `1041/1230`，本轮复算一致；他从「论文可复现性」角度记为 limitation）。
⛔ 本轮**没有**改 `mc4_qlora_train.py`（它不在自动通路上，且改动会改训练行为）。

### 1.4 回归锁（新增，可喂靶）

- 文件：`tests/test_probe_is_not_a_filter_153.py`（5 条断言）
  1. **前提**：CONFIGS 的 `probe` 与 `full` 至少 **2 个键不同**（实测 9 键 / 6 异）
  2. **选择器**：`main()` 的 `which` 只能读 `a.config` 与 `cdir.name`，且 `main()` 里**零 probe 产物字符串**
  3. **全仓零装置**（上面 ③）+ **扫描面下界** `>= 100` 个文件（实测 2823）
  4. **自证（坏样本必须命中）**：3 条已知坏片段喂进检测器
  5. **自证（好样本不得误报）**：2 条好片段（其中一条就是本仓现行的选择器）

实测：

```
$ python -X utf8 -m pytest tests/test_probe_is_not_a_filter_153.py -q      → 5 passed   (rc=0)
$ TRAINER_PATH=logs/tmp/_oi_exec/_bad_trainer_153.py python -X utf8 -m pytest …same… -q
  → 1 failed, 4 passed  (rc=1)
    FAILED test_config_selector_reads_only_cli_and_corpus_name
```

坏训练器副本 = 在 `main()` 里插「读 `_ruler_runs/probe_L0.json`，<0.3 就 `return _die("full 不跑")`」——**锁立刻红**。

⚠ **未接线**：⛔ 没加进 `.githooks/pre-commit` 的守名单 —— 它依赖的 `scripts/mc4_qlora_train.py` **未入库**，接进去会让「没有该文件的树」每次提交都红。接线需要先决定「那个文件要不要入库」。

### 1.5 还差什么 / 谁裁

- 还差：**把「probe = 连通性检查」写成一行代码或注释**（当前它只活在审计件里）；以及决定 `mc4_qlora_train.py` 是否入库。
- 谁裁：**team-lead**（格内 02:14 已写「代码修复归 team-lead（已认领）」）；首标记翻转另需用户。

---

## 2. `A56` —— verify-honest-eval 判决写进方向件（**已落盘**）

### 2.1 账本原文（`A56` 状态格 [03] 末段，逐字）

> `02:19 D3 裁决记录（team-lead 2026-11-01：D3 15 条全部批准）：批准「允许把 verify-honest-eval
> 判决写进方向件」。⚠ 本笔只 append 裁决，⛔ 未翻首标记；⚠ **方向件写入是另一动作，尚未做**。

### 2.2 我做了什么

在 `docs/decision-ai-agent-direction-20261004.md` **末尾追加 §10**（该页是本仓唯一标题含「方向」的决策页；`grep -rn "方向件" docs/` 除账本/审计件外**没有第二处定义**——这是我对「方向件 = 哪一份」的唯一依据，⚠ 若指别的件请纠正）。

写入方式：`open('a', newline='')` 追加，当场核：

```
before = 39851 · after = 44942 · delta = 5091 · len(block utf8) = 5091
断言 delta == len(bytes): True · 新增文本 CRLF = 0 · 全文件控制字节 = 0
```

### 2.3 落了什么（三条判决 + 一条净影响）

| # | 判决 | 等级 |
|---|---|---|
| ① | 「Sharpe 35 的泄露 oracle 通过 **DSR**」= 属实，且被独立复算（N 1→10⁹、sd 0→5.0，DSR 恒 1.000000） | abstract 逐字 + 复算（**转述**核验件） |
| ② | 「通过 **PBO**」= 论文写了，**正文无该证据**，且 oracle 被排除在 trial ledger 之外 ⇒ **断言未列表** | **转述**核验件 §2.2 |
| ③ | ⭐ **它的解药救不了本项目**：论文拦的是**特征空间**，本项目的口子在**提案分布** | **转述**核验件 §6.3（外推） |

净影响：**C1/C2/C3 不变**；给 §五「为假条件」补一条 —— 「让 LLM 产因子 + 回测闸把关」**不能靠 DSR/PBO 自证干净**，必须先答「这条假设在没有 LLM 记忆的前提下是否仍会被提出」，答不出只能记**未定**。

### 2.4 顺带抓到的一处数字漂移（准则 02）

核验件 §6.1 写 `DSR_N_TRIALS = 44`；本轮实测 `src/agent/factor_backtester.py:311` = **61**（2026-10-31 第二条 as-of 记录）。⇒ 方向件里引用一律写「当前 61」，⛔ 不写 44。

### 2.5 还差什么 / 谁裁

- ⛔ `A56` 首标记**不动**：账本自述它的 ⏳ 是用户 2026-09-26「修④保⑤」裁决后**故意保留**的显示，**收口另需用户那句话**。
- 谁裁：**用户**（解除「修④保⑤」的保留）。

---

## 3. `#16` —— 观察表逐表 cadence（**已落盘 + 已接线**）

### 3.1 账本原文（`#16` 状态格末笔，逐字）

> `08:46 16 处方改写（team-lead 2026-11-01 裁定，采纳）` —— 观察表**逐表**定 cadence
> （3 张随 `stock_daily` 同沿）；`observation_plate_boom` **属事件驱动**（只报事实、⛔ 不判 FAIL）。
> ⚠ 本笔只 append，⛔ 未改 cadence …

### 3.2 现状核对：处方**已经在代码里**（本轮一手实测）

`scripts/freshness_sentinel.py`：`RULES` 里三张 `tol=0`（DAILY）· `EVENT_GATED` 里有 `observation_plate_boom`。
只读复量（直接调 `evaluate()`，⛔ 不跑 `main`、⛔ 不写状态文件）：

```
时刻 2026-11-01 13:18:04 · db mode=ro · clock=2026-10-30
table                            max        lag(td) tol  sev   cadence
observation_sentiment            2026-10-30 0       0    OK    DAILY
observation_daban_opportunity    2026-10-30 0       0    OK    DAILY
observation_overseas_macro       2026-10-30 0       0    OK    DAILY
observation_plate_boom           2026-10-28 2       None INFO  EVENT_GATED
fails(4) = ['exec_repos','gate_rejections','pre_gate_signals','stock_daily_qfq']
```

⭐ **双向夹逼**（准则 05）：三张同沿 ⇒ OK；plate_boom 落后 2 个交易日 ⇒ 仍只是 **INFO**；**同时**另有 4 张表照常 **FAIL** ⇒ 这不是「全绿的空闸」。

### 3.3 真正缺的东西 = **回归锁**（本轮补上）

实测 `grep -c "plate_boom" tests/test_freshness_sentinel.py` ⇒ **0** · `grep -c "cadence" …` ⇒ **0**（14 条既有用例没有一条钉住 cadence；该文件唯一提到 `EVENT_GATED` 的是 `:57` 的一行注释）⇒ 一个「把 plate_boom 挪进 RULES」或「把某张观察表 tol 0→1」的改动会**静默通过全套**。

新增 `tests/test_observation_cadence_16.py`（5 条）：

| 用例 | 断言 | 方向 |
|---|---|---|
| `test_three_observation_tables_are_daily_with_tol_zero` | 三张 ∈ RULES 且 tol=0 且 CADENCE=DAILY | 静态 |
| `test_plate_boom_is_event_gated_not_daily` | EVENT_GATED 且 **不在** RULES | 静态 |
| `test_observation_table_stale_still_fails` | 落后 1td ⇒ **FAIL** | 放松方向 |
| `test_plate_boom_stale_is_info_not_fail` | 落后 3td ⇒ **INFO** 且不进 fails | 收紧方向 |
| `test_all_four_tables_are_present_in_rows` | 四张都有读数（⛔ 不许 NODATA 冒充通过） | 空满足守卫 |

喂靶（已知坏副本：把 `observation_sentiment` 的 tol 改 1 + 把 plate_boom 塞进 RULES）：

```
$ FS_SENTINEL_PATH=logs/tmp/_oi_exec/_bad_freshness_sentinel.py pytest tests/test_observation_cadence_16.py -q
  → 3 failed, 2 passed  (rc=1)
$ pytest tests/test_observation_cadence_16.py tests/test_freshness_sentinel.py -q
  → 19 passed  (rc=0)
```

### 3.4 接线（⚠ 这一步是**判断**，写在这里供推翻）

在 `.githooks/pre-commit` 的 `_grt` 守名单里**追加一行** `test_observation_cadence_16`。
判据沿用本页 §9.9 已裁的口径：**只向「已有列表」追加一个已存在的测试标识**，钩子的入口/触发/调度/权限/豁免/严重级别/断言方向/阈值全部未动 ⇒ 算**任务面**，⛔ 不是新增闸。

```
$ git diff -- .githooks/pre-commit      → 5 insertions(+), 1 deletion(-)
  ⚠ 其中 4 行是**别人在飞**的改动（`test_pending_waiting_group_caliber` / `test_defect_gate_negation` /
    `test_g4_walkforward`），**我这一笔只有 +1 行**。⛔ 本轮未提交，所以没有把它们卷走。
$ pytest tests/test_precommit_guard_list_entries_exist.py -q   → 3 passed
```

⚠ **如果要回退**：删掉那一行即可（单行、可逆）。

### 3.5 还差什么 / 谁裁

- 还差：`#16` 的**首标记**（`开`）—— 格内自述它是「可观测项，自声明继续跟踪」。
- 谁裁：**用户/team-lead**（是否把这条从「观察项」改成收口）。

---

## 4. `A57` / `A31` / `A79` / `W50` —— 四条**只差一句话**的，到底差什么

### 4.1 我做了什么：**干跑**（真工具 + 真解析器 + 副本），⛔ 真账本一个字节没动

脚本：`logs/tmp/_oi_exec/_close_dryrun.py`（改法②：复制账本到 `_ledger_dryrun.md`）与
`logs/tmp/_oi_exec/_close_dryrun2_updatecell.py`（改法①：**每条都重新复制一份副本**，输出 `_close_dryrun2_out.txt`）。
两者都把 `_ledger_edit.LEDGER` 与 `backlog_status.BACKLOG` 指到副本，再跑**真工具 + 真解析器**。

**结果（两种改法形状完全不同，这是本轮最有用的发现）：**

| 阶段 | 结果 |
|---|---|
| 干跑前 | `total=622 open=86 done=404 第三态=132` |
| **改法② 严格模式**（`append --set-lead ✅`，不带开关） | **4/4 被工具拒绝**（A57 · A31 · A79 · W50）：`⛔ 这一步会造出「完成类首标记 + 待办词」的歧义形状` |
| **改法② 显式覆盖**（`append … --allow-ambiguous-mark`） | 4/4 `rc=0`。三条一起跑：`open 86 → 83`，消失的 id = `['A31','A57','A79']`；W50 单跑：`open 86 → 85` |
| **改法① 整格重写**（`update-cell --col 4`；W50 是 `--col 3`），**不带开关** | **4/4 `rc=0`**，每条 `open −1`（86→85，只该条退出）—— 前提是**新写的格自己干净**（不含待办词） |
| **喂靶（改法① 的闸）**：新格首写成 `✅ 待办 …` | **被拒**（同一条闸）⇒ 改法① ⛔ 不是「免检」，是「新文本干净才不需要开关」 |
| 真账本 | `size 4676663`，**未变** |

⚠ 喂靶中途我换过一次坏样本：第一版把「待办」写在**正文**里（`✅ 已收口 … 但下面还有一条待办未做`）⇒ **闸没红**。
查 `_refuse_ambiguous_mark` 后确认判据是 `creates_ambiguous_head(新格首) and not creates_ambiguous_head(旧格首)` —— **只看【格首】**，与 `_is_done` 只看首标记同构。
⇒ 换成格首带 `✅ 待办` 的真坏样本才红（上面那行）。⭐ 这不是漏洞，是**同一把尺子**；但它给重写的人留了一个责任面：**正文里说「还有事要做」不会被拦**。

⇒ ⭐ **这四条差的不是「一个动作」，是「一个决定」**：格子的**历史正文本身**含「待裁/待办」字样，工具的白名单不知道那是历史 ⇒ 收口必须二者之一：
① `update-cell --col <状态格>` **整格重写**（⚠ 会覆盖掉那一格的历史留痕，损）；或
② `--allow-ambiguous-mark`（⚠ 工具自己的措辞：**那是【决定】不是清理**，须在提交信息里写理由）。

⚠ **还有一层我先前漏了、本轮补上（准则 19：先读对象自己声明的规矩）**：这四格**各自**写着「不闭 / 不收口」，或引用审计契约「`keep` ⇒ 不许闭」——

| id | 格内自己写的那句（逐字摘） | 审计字段（`docs/audit-staleness-20260925/AUDIT-S3.json`） |
|---|---|---|
| A57 | 「⛔ **本行不收口**」（4 处）·「⭐ 更根本：**首标记是本条【自己的声明】，它说「我没闭」⇒ ⛔ 不许靠改它去改计数**」 | 无该 id |
| A31 | 「本条仍 ⏳ 待裁（K2），⛔ 本笔不闭、不删、不改机制」 | `action=update_cell` · `k_rules=["K2","K9"]` · `why` 末句：「仍待用户裁 ⇒ 不许 close」 |
| A79 | 「⛔ 本条**仍不闭**（`AUDIT-S3.json#A79` = `keep` + K2 ⇒ 按契约不许闭）」·「**`keep`/`unverifiable` 不许闭**」 | `action=keep` · `k_rules=["K2","K8"]` · `why` 含「并集动作无产物 ⇒ 不许 close」 |
| W50 | 「⛔ **本条【不闭】** —— 判据①『让迁移与交易窗口解耦』仍未做（⚠ 而它是**另一件事**）」 | 无该 id |

⇒ ⭐ 「只差用户一句话」的**准确形状** = 那句话要**同时**解除三层：① 用户的常设明令；② 格内「不闭/不收口」那句；③ 审计的 `keep` / K2「不许 close」。
（W50 例外：格内 11-01 那笔已自述「那个『不闭』理由归 `W52`，⛔ 不据它拖着本行」⇒ 第 ② 层已由格内自己解掉，且 W50 没有审计字段 ⇒ 只剩第 ① 层。）
⇒ §4.5 的四句话已按这三层写好。

### 4.2 两条改法的可复制命令（⚠ 给拿到用户那句话的人；⛔ 我未执行）

⚠ 下面的 `<ID>_rewrite.txt` / `<ID>_close.txt` 是**干跑用的样例文本**，里面写着「干跑」二字
⇒ ⛔ **不许原样落到真账本**。执行人须自己写一格文本，硬约束与工具相同：**单行 · 无内部换行 · 无裸 `|`（U+007C）**。

```bash
# 改法① 整格重写（状态格列号：A57/A31/A79 = 4，W50 = 3）
python -X utf8 scripts/_ledger_edit.py update-cell --row "| **A57** |" --col 4 \
  --text-file logs/tmp/_oi_exec/_close_texts/A57_rewrite.txt \
  --set-lead "✅" --allow-status-flip --apply

# 改法② 追加 + 显式覆盖歧义闸
python -X utf8 scripts/_ledger_edit.py append --row "| **A57** |" \
  --text-file logs/tmp/_oi_exec/_close_texts/A57_close.txt \
  --set-lead "✅" --allow-status-flip --allow-ambiguous-mark
```

⚠ 两条都**先不带 `--apply` 跑一遍**看 `OLD cell` 打印（改法①的旧格只在这一步可见，`--apply` 之后账本里就没有了）。

### 4.3 ⚠ 措辞订正：那两个 0 是【检索式】的 0，⛔ 不是【对象】的 0（`W50`）

`docs/open-items-census-20261101.md` §7.1 写：「W50 格里 **0 处**『已批 / 裁定可收口 / 接受现状』⇒ 授权**根本不存在**」。

- ✅ **检索那一半成立**：按它给的那三个字串数，`已批` = 0（本轮逐字读 `W50` 状态格，格体 **12225 B**；整行 `logs/tmp/_oi_exec/rows/W50__L4797.txt` = 12730 B）。
- ⚠ **「⇒ 授权根本不存在」是从检索结果外推的一句**，而格内**有**一句形如授权、只是词序不同的记录：
  **「`08:46 W50 可收口（team-lead 2026-11-01 裁定）`」**（`可收口`=3 · `裁定`=1）。
- ⇒ 按 `[[work-style-lookup-miss-masquerades-as-false]]` 的写法：**这是检索式的 0，不是对象层面的 0**。
  ⛔ 不要写成「普查错了」—— 普查写的是**一个检索式**，那个检索式确实给 0；不成立的是从它外推出的那一句。

**判决不变 = ⛔ 不翻**，但理由按 team-lead 2026-11-01 给的这条（比我原来那条硬一档）：

> ⭐ **用户在本卷的常设明令逐字「⛔ 不翻 A57/A31/A79/W50 的 set-lead 首标记」，这条越过任何 team-lead 裁定。**

⇒ 格内那句「team-lead 裁定可收口」**构不成授权，无论署名是不是 team-lead**。
我原来的理由（「署名不是用户」，准则 11）方向对但**弱了一档**：它的推论是「换个人署名就行」，而常设明令说的是**根本不许动**。
⇒ 因此 §4.5 的四句话里，每一句都**显式写了解除这条常设明令**，否则照做的人仍会被它拦住。

⇒ ⭐ 同一条教训在本文件 §1.3 又出现一次（我自己 `git ls-files 'evals/**/*.py'` 也得 0）。

### 4.4 谁裁

**用户**。目前**三条**（`A57`/`A31`/`A79`）各需一句逐字授权，⛔ 同侪 agent 的批准不够 ——
这条**同时适用于 team-lead**：§4.3 已说明他的裁定越过不了用户的常设明令。

⚠ `W50` 另有一半已经判了：**team-lead 2026-11-01 判「不翻」**（理由 = 用户常设明令）⇒ 除非用户推翻它，这一条**不动**。

⇒ 需要用户给的句子在 §4.5：**三条必选 + 一条（W50）仅在你要推翻 team-lead 那个判决时才用**。

### 4.5 可复制短句清单（原样转给用户；每条一句，可直接抄）

这四句都写成**三段式**：「解除常设明令 + 授权翻首标记 + 处置格内/审计的反向声明」。
⚠ 只写「授权收口」不够 —— 执行人会撞上格内那句「不闭」或审计的 `keep`（§4.1 末表）。
⚠ **整句抄**，别只抄前半句。⚠ 你也可以换成自己的说法：只要三个要素都在（点名 id · 明确授权把首标记改成 ✅ · 明确处置格内与审计的反向声明），执行人都能照做。

| 编号 | 你要逐字说的那句（直接抄） | 改法① 整格重写 `update-cell --col N` 的后果 | 改法② 追加 `append --set-lead ✅ --allow-ambiguous-mark` 的后果 |
|---|---|---|---|
| **A57** | `A57 收口：我解除「不翻 A57/A31/A79/W50 的 set-lead 首标记」对 A57 的限制，授权把 A57 状态格首标记改成 ✅；格内「本条不收口 / 首标记是本条自己的声明」那句以我这句话为准。` | 状态格现有 **11370 B** 历史正文被替换（账本里不再留痕；旧格只在 `--apply` 前的 stdout 出现一次，**先把 stdout 存盘**）。新文本自己干净 ⇒ 不需要开关。实测副本：`rc=0`，`open 86→85`，只 A57 退出。 | 11370 B 历史**保留**；格首从此「✅ + 待裁」并存 ⇒ **必须**加 `--allow-ambiguous-mark`（工具措辞：那是【决定】不是清理，须在提交信息里写理由）。实测副本：严格模式被拒 → 加开关 `rc=0`。 |
| **A31** | `A31 收口：我解除「不翻 A57/A31/A79/W50 的 set-lead 首标记」对 A31 的限制，授权把 A31 状态格首标记改成 ✅；AUDIT-S3 的「仍待用户裁 ⇒ 不许 close」由我这句话满足 —— 接受现状（分层 + 不塞回）。` | **6391 B** 被替换；不需要开关。实测副本 `rc=0`，`open 86→85`。 | **6391 B** 保留；必须加开关。实测副本：严格模式被拒 → `rc=0`。 |
| **A79** | `A79 收口：我解除「不翻 A57/A31/A79/W50 的 set-lead 首标记」对 A79 的限制，授权把 A79 状态格首标记改成 ✅；AUDIT-S3#A79 的 action=keep 与「不许 close」作废 —— 接受现状（不建唯一入口页、保持多处入口 + 索引）。` | **16726 B** 被替换；不需要开关。实测副本 `rc=0`，`open 86→85`。 | **16726 B** 保留；必须加开关。实测副本：严格模式被拒 → `rc=0`。 |
| **W50** ⚠ | ⚠ **team-lead 2026-11-01 已判「不翻」；下面这句只在你推翻那个判决时才用。**<br>`W50 收口：我解除「不翻 A57/A31/A79/W50 的 set-lead 首标记」对 W50 的限制，授权把 W50 状态格首标记改成 ✅。` | **12225 B** 被替换；不需要开关。实测副本 `rc=0`，`open 86→85`。 | **12225 B** 保留；必须加开关。实测副本：严格模式被拒 → `rc=0`。 |

⚠ 列号（1-based，`_ledger_edit.py` 口径）：`A57`/`A31`/`A79` 状态格 = **第 4 格**，`W50` = **第 3 格**（该行只有 3 格）。
⛔ 我本轮**没有执行**这四句中的任何一句：它们是用户的话，不是我的话（准则 11）。

---

## 5. 18 条「判不了」→ 每条的**取数命令** + 本轮实测读数

> ⛔ 目标不是关掉它们，而是把「判不了」拆成「缺什么才能判」。
> 脚本：`logs/tmp/_oi_exec/_undecidable_probes.py`（只读；DB `mode=ro`；HTTP 只打本机 8888）。全量输出：`logs/tmp/_oi_exec/_undecidable_out2.txt`。

| id | 缺什么 | 一条可执行命令 | 本轮实测读数 |
|---|---|---|---|
| A20 | 活实例数 + 「改既有闸 vs 新建闸」的归属 | 读 `logs/defect_claim_gate_decisions.jsonl` 统计行/会话 | **1251 行 · 12 个会话** ⇒ 活实例这一半**已回答**；归属仍需人裁 |
| A41 | 「报告工具剩余部分」清单 | `python -X utf8 scripts/_scan_nature_claims.py --help` | rc=0，CLI 面 = `--report` / `--all`（**只有两个开关**） |
| A114 | 哪次汇报丢了作用域 | 遍历 `~/.claude/projects/**/*.jsonl` 搜 `被杀还是自己退`，阳性对照 `回补跑完` | **315 文件 · 目标 20 命中 · 对照 25 命中** ⇒ ⭐ **载体今天存在**（⚠ 与账本「缺载体」相反） |
| O4 | 「改判据文本 vs 改产物检查」的归属 | `grep -n concept_board check_readiness.py scripts/longrun_sentinel.py` | `check_readiness.py`（仓根，112 行）**0 命中**；`longrun_sentinel.py` **3 命中** ⇒ 检查在被后者，**改哪处归人** |
| #40 | 潜伏隐患 vs 已消费 | AST 扫 `LastTaskResult` 的**真读取点**（剔除注释/docstring 区间） | **真读取点 = 0** ⇒ 仍是「被零消费者挡着的隐患」，⛔ 不是已出事 |
| A131 | 本行仍开的那半（`task=` 传播） | `SELECT COUNT(*), SUM(task IS NULL) FROM llm_calls [WHERE ts >= date('now','-7 day')]` | 全表 **10185 行 / NULL 7172 = 70.4%**；**7 日窗 295 / 23 = 7.8%** ⚠ 账上「44%」是 332 行时的快照，**两个分母不许相减** |
| A139 | 哪条 append 是现行裁决 → 先量存量 | 遍历 `_ruler_runs/*.json` 统计假 kind + warning | **136 件 · 假 kind 107 · 带 warning 3 ⇒ 假 kind 且零警告 = 104** |
| A141 | 一条「−12 不带定语」的活实例 | `grep '−12' docs/**/*.md` 后剔除带「含口径罚分」的行 + 账本自身 | **候选 218 处**（⚠ 候选集 ≠ 义务计数，须人读） |
| A144 | 训练侧噪声的可数载体 | 列 `logs/tmp/_mc4/**/adapter_model.safetensors` 算 sha256 | 12 件已读；`_rank64_pilot/s2026 1011–1014` 是**同配置不同 seed 的 4 臂**（最强候选）；`_ladder_r1_20261031/step_*` 是**同一次跑的断点**，⛔ 不能当噪声臂 |
| A145 | 泛化载体 | `json.load('logs/tmp/_mc4/full_eval_rest_20261009.json')['arms']` | `M_bf16 n_ok=167/203` · `M_nf4 145/203` ⇒ 读数**可复现**；泛化仍是缺口 |
| A146 | 可数载体（906/837/86） | 读 `k906_measurement_layer_20261031.json` | `K_rows=906` · `K_unique_content=837` · `dup_groups=69`（全为 2 行） |
| A147 | ICC / design effect / 有效 n 是否并报 | 读 `docs/audit-20261031/eval-cluster-structure-20261031.md` | 69 行 · `ICC` 7 · `有效 n` 7 · `design effect` **0**（⇒ 该件写法不同，需人读判决行） |
| A149 | 互斥分桶（224 标签 / 162 题） | ⚠ **先核它引的「可复跑证据」** | `_contract_scan_20261023.json` = **11 字段合规扫描**（75 件 / 2 合规），**无任何 clause/标签 字段**；引用的 `.py` **不存在**（全仓实际是 `scripts/contract_scan.py`）⇒ ⭐ **缺的是生成器，不是数据** |
| A159 | 「探索」标签 + 确认性预注册 | 读 `v6-p1-mechanism-probe-20261031.md` | `p=0.00739` 3 处 · `不是判决` 1 处 · `探索` 2 处；**v6 预注册件未找到** |
| A160 | 契约改写的预注册 | `rglob('*.md')` 取名字含 prereg+contract | 只有两条 **期货域** `_fcup_*_CONTRACTMONTH_*` ⇒ ⛔ 不得当载体；**MC-4 契约改写仍未预注册** |
| A161 | 96 面 · 14 true · 5 纯否定 | 打开 `extract_face_20261027/_d0_baseline_96_20261027.json` 按 `gold==true` 过滤 | 候选工件已定位（`tasks_extract_v2schema96_20261030.meta.json` 等）⇒ **按题号的 14/5 名单可复现**，本轮未逐题列 |
| #80 | 24h 尘封事件 | `curl -s localhost:8888/api/health` 读 `scheduler` | `loop_stuck=False` · `missing_today=[]` · `running=True` ⇒ **今天 0 个活实例**（⛔ ≠ 缺陷不存在） |
| W26 | 进程 env 键名集合 / 含「空 webhook」的日志行 | 数最近 5 份 `logs/*.log` 的 `400` | 出现 **2** 次；要答「哪条 `_post` 腿」仍**取不到**（Windows 读他进程 env 需额外工具）⇒ 明确标**取不到**，⛔ 非「不存在」 |

⭐ 净收获：**A114** 从「缺载体」变成「载体已存在」；**A20 / A139 / A131 / A146 / A145 / #40 / #80** 的读数已拿到；**A149** 定位到缺口 = 生成器缺失。

---

## 6. 汇总

| 项 | 数 |
|---|---|
| 真正动了（代码/测试/文档落盘） | **3 条**：`A56`（方向件 §10）· `#16`（回归锁 5 条 + 接线 1 行）· `A153`（回归锁 5 条） |
| 关掉的条目 | **0**（⛔ 本轮一次 set-lead 都没翻；真账本 size 未变） |
| 新增可复核产出 | **6 份**：`tests/test_observation_cadence_16.py` · `tests/test_probe_is_not_a_filter_153.py` · `docs/decision-ai-agent-direction-20261004.md §10` · 本文件 · `logs/tmp/_oi_exec/_undecidable_probes.py` · `logs/tmp/_oi_exec/_close_dryrun2_updatecell.py`（后两份一次性，git-ignore） |
| 干跑证明「可执行」的收口 | **4 条 × 两种改法**：改法②（追加+开关）4/4 `rc=0`；改法①（整格重写）4/4 `rc=0`、每条 `open −1`（均在副本上） |
| 「判不了」拆成取数命令 | **18/18 条都有命令**；其中 **9 条**本轮已拿到读数，**2 条**明确「取不到 + 为什么」 |
| 必须用户裁 | **3 条待授权**（A57/A31/A79，四句话已拟好见 §4.5，可直接抄）· **W50 已由 team-lead 判「不翻」**，用户要推翻才需那句 · 另需选改法①/② · **A56** 收口需解除「修④保⑤」 |
| 必须 team-lead | **A153** 的代码改动（格内 02:14 已认领）+ 「`mc4_qlora_train.py` 要不要入库」 |

---

## 7. ⛔ 本轮没有做的事（照实）

- ⛔ 未翻任何 set-lead 首标记；⛔ 未跑任何会改台账的 `_ledger_edit.py` 写操作（只在**副本**上跑）。
- ⛔ 未 commit / push / stash；工作树上别人的在飞改动原样保留。
- ⛔ 零 GPU、零外部 API 调用；未训练、未推理。
- ⛔ 未写生产库（所有 DB 均 `mode=ro`）；⛔ 未碰期货内容；⛔ 未杀任何进程。
- ⛔ 未编辑任何在跑的脚本（`mc4_qlora_train.py` 只读+AST；`freshness_sentinel.py` 只读+import）。
- ⚠ 三处「我可能错」的自陈：① 「方向件 = `decision-ai-agent-direction-20261004.md`」是**据标题推的**，仓内没有第二处定义；② `A153` 的 AST 检测器**只认数据流的一跳**，间接经函数参数的传递抓不到（已写进文件头）；③ `#40` 的 AST「真读取点」判据会把**动态 getattr** 之类的写法漏掉（本轮 0 命中，未用动态样本喂过）。

### 4.6 ⭐ 用户 2026-11-01 逐字授权（四条）→ 已执行 + 逐字节核对

> 时刻由 `date` 实读，与本节写入**同一条命令**（⛔ 非手写）。⛔ 未提交；⛔ 未动评测/训练/语料。

**用户原句（四句，逐字，⛔ 未改写）** —— 一次消息给出，合并在同一轮：

1. `A57 收口：我解除「不翻 A57/A31/A79/W50 的 set-lead 首标记」对 A57 的限制，授权把 A57 状态格首标记改成 ✅；格内「本条不收口 / 首标记是本条自己的声明」那句以我这句话为准。`
2. `A31 收口：我解除「不翻 A57/A31/A79/W50 的 set-lead 首标记」对 A31 的限制，授权把 A31 状态格首标记改成 ✅；AUDIT-S3 的「仍待用户裁 ⇒ 不许 close」由我这句话满足 —— 接受现状（分层 + 不塞回）。`
3. `A79 收口：我解除「不翻 A57/A31/A79/W50 的 set-lead 首标记」对 A79 的限制，授权把 A79 状态格首标记改成 ✅；AUDIT-S3#A79 的 action=keep 与「不许 close」作废 —— 接受现状（不建唯一入口页、保持多处入口 + 索引）。`
4. `W50 收口：我解除「不翻 A57/A31/A79/W50 的 set-lead 首标记」对 W50 的限制，授权把 W50 状态格首标记改成 ✅。`

⭐ **第 4 句推翻了我在 §4.3/§4.4 写的判决**（「W50 已判不翻，除非用户推翻」）—— 现在用户推翻了它。
⇒ 本节是那条判决的**推翻记录**，§4.3/§4.4 的原文**保留不动**（append-only），以本节为准。

**用了哪种改法（⭐ 理由）**：**都不是 §4.2 的那两种**，而是 `_refuse_ambiguous_mark` 自己写下的**处方①**
（`scripts/_ledger_edit.py:245-247` 逐字：「**证明确实做完了** ⇒ 用 `update-cell --col <末格>` 把格首那个
「待办/待做」**一并改成**「已处置」之类（⚠ 其余逐字保留）」）。

| | 改法①（§4.2，整格重写） | 改法②（append + 开关） | ⭐ 本节实际用的 |
|---|---|---|---|
| 历史正文 | **整段被替换**（11370/6391/16726/12225 B 全没） | 保留 | **保留（逐字节）** |
| 格首 | `✅ 已收口`（干净） | `✅ **待裁** …`（= 本仓已废弃的「完成类 + 待办词」形状） | `✅ 已收口 2026-11-01`（干净） |
| 需 `--allow-ambiguous-mark` | 否 | **是** | **否** |

⇒ 实际做法 = **只把格首那一个 token（`⏳ **待裁**` / `⏳ **待办（…）**` / `⏳ **待做**`）换成授权句 + 已收口头**，
**其余字节原样保留**。两侧夹逼：构造时断言 `head + rest == 原格` 且 `新格 == 新头 + rest`；
落盘后断言「账本里的格 == 我写进 `--text-file` 的那份」**逐字节相同**。

**读数（前 → 后，同一把尺：`scripts/backlog_status.py`）**

| 读数 | 前 | 后 | 差 |
|---|---:|---:|---:|
| 账本字节 | 4676663 | 4678758 | **+2095** |
| 已收口 | 404 | **408** | +4 |
| 未收口 | 86 | **82** | −4 |
| 无状态格（第三态） | 132 | 132 | 0 |
| 覆盖闭合 | — | 408+82+132 = **622** ✓ | — |

⭐ **+2095 = 530+555+573+437（四格各自增长之和，逐格核对）** —— 差 1 字节都说明别处也动了。
⚠ 每次 `update-cell` 都是**整文件重写**（`newline=""` 写死 LF）⇒ 若行尾被动过，这个和**对不上**；它对上了。

**逐格核对（落盘后重读账本，⛔ 不是转述工具的 stdout）**

| 行 | 状态格 | 新首标记 | 歧义形状 | `_is_done` | 与 text 文件逐字节相同 | 新格字节 |
|---|---|---|---:|---|---|---:|
| A57 | 第 4 格 | ✅ | False | True | **True** | 11900 |
| A31 | 第 4 格 | ✅ | False | True | **True** | 6946 |
| A79 | 第 4 格 | ✅ | False | True | **True** | 17299 |
| W50 | 第 3 格 | ✅ | False | True | **True** | 12662 |

**账本闸（CLAUDE.md §B3 要求改完当场跑）**：`pytest` 10 个账本件 ⇒ **78 passed, 1 skipped**（Python 3.11，
`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`）。

⚠ **本节不担保的部分**：四格正文里那些「待裁 / 不收口 / 不闭 / 不许 close」的**历史词仍然在**（这正是「保留历史」的代价）
⇒ 按这些词检索仍会命中这四行；它们的**首标记**已是 ✅，`backlog_status` 的口径按首标记 ⇒ 计数正确。
⭐ 这正是「状态 = 首标记，正文 = 日志」的分工；⛔ 不要因为检索命中就把它们当成仍未收口。
