# 闸「假红」普查 · goal① 第三条族（2026-10-14）

> ⛔ 只动**测试文件**（`tests/`）· ⛔ 不碰 `src/`、⛔ 不碰冻结件、⛔ 不改任何阈值/交易路径。
> 前三族：①`buy-gate-verdict-census-20261014.md`（拦 BUY 的闸判决）②`negation-meter-caliber-20261014.md`（量具口径）。
> 本族查的是**第三类否/fail 结果**：**闸自己报的 FAIL —— 它本应为绿，却红了**（= goal① 原话「本应该是对的，却导致失败」）。

## 0. 一句话

一条**未提交**的并行改动（把三个 mairui 池事件的产出声明抽进模块级助手 + 用 `in (...)` 接新事件）
把**三道结构闸**同时打红 —— 而**三道全是假警报**：分支确实都声明了、事件确实都接了线。
根因 = **闸的静态提取器漏了两个维度**（元组成员判定 / 模块级助手委派）；另修一条**空转的反向夹逼**。

## 1. 触发

`pytest` 报三条红（我接手时的真实状态）：

| 测试 | 报的 | 实际 |
|---|---|---|
| `test_schedule_dispatch_coverage::test_no_scheduled_event_without_a_dispatch_branch` | `missing=['mairui_dtgc','mairui_zbgc']` | 两事件**有**分支（`:2633`） |
| `test_a16_zero_output_not_ok::test_every_dispatch_branch_declares_its_output` | `missing=['mairui_ztgc','<非 event_name 判据>']` | 三分支**都**声明了（经助手） |
| `test_a16_zero_output_not_ok::test_dispatch_branch_set_matches_schedule` | 分支集缺 `mairui_dtgc/zbgc` | 同上 |

**触发者 = 一条未提交的并行改动**（实测 `git show HEAD:src/web_server.py | grep -c mairui_dtgc` = **0**，工作树 = 4）：
- 把 `mairui_ztgc` 的产出声明抽进**模块级**函数 `_run_mairui_pool_event`（`:2216..2278`，
  唯一 `return` = `{"produced","target","note"}`，`:2273`）—— 三个 pool 事件共用；
- 新加 `elif event_name in ("mairui_dtgc", "mairui_zbgc"):`（`:2633`）—— **元组成员的判定形态**。

⇒ 两个动作各自踩中闸的一个**从未被想到的维度**。

## 2. 根因（两个维度 + 一条空转）

| # | 维度 | 老判据 | 后果 |
|---|---|---|---|
| 甲 | **元组成员** | 只认 `event_name == "X"`（`ast.Eq`） | `event_name in ("A","B")` 取不出名 ⇒ 报「无分支」/「`<非 event_name 判据>`」 |
| 乙 | **模块级助手委派** | `_has_produced_return` 只认 `return {...}` 字面量 | `return _helper(...)`（helper 在模块级声明了产出）⇒ 报「缺声明」 |
| 丙 | **空转的反向夹逼** | `test_THIS_GATE_goes_red_on_the_REAL_source` 注入 `if`（非 `elif`） | 注入的 `if` 与和原链头**并列** ⇒ `_dispatch_chain` 只返回**第一条** `ast.If`（orelse 空） ⇒ 那句「原来的 13 个分支一个都不许被误报」**永远走不到、恒真** |

⚠ **丙的实测**：注入后 `_branches_without_declaration` 只含注入项（反向夹逼从未生效）。
这正是为何三道闸红了两道、而它自证那句「真·自证」却**绿着**。

⚠ **危险副作用**（为什么这不是「只要测试好看」）：`test_schedule_dispatch_coverage` 的报错文案
逐字建议「**修法：在 dispatcher 里加分支，或从 SCHEDULE 里删掉该事件**」——
照后者做会**静默砍掉 mairui 跌停池/炸板池的 T+1 数据拉取**（观察层数据，失败不上抛）。
⇒ 一条假警报，其**推荐的补救**是破坏性的。

## 3. 改了什么（全部在 `tests/`，四处）

**`tests/test_schedule_dispatch_coverage.py`**
- `_branches_from_source`：加 `ast.In` + **字面量** Tuple 分支；⛔ 仍不认 `not in`（排除）、不认 `in <变量>`。
- 新增自证 `test_extractor_reads_tuple_membership_branches`（正 + 反：`not in` 不许被算）。

**`tests/test_a16_zero_output_not_ok.py`**
- 新增 `_branch_event_names(test)`：**唯一**的事件名提取器（甲乙共用），`==` 与 `in (...)` 都认。
- `_has_produced_return(stmts, declarers=∅)`：加「`return _helper(...)` 且 `_helper` 在 `declarers`」。
- 新增 `_declaring_helpers(tree)`：**只收模块顶层**、**自己**声明了产出的函数名；**不递归**（一层）；
  **排除 dispatcher 自己**。⇒ 不把「嵌套 def 假绿」那个旧洞重新打开。
- `_branches_without_declaration` / `test_dispatch_branch_set_matches_schedule` 的 `walk_chain`
  改用 `_branch_event_names`。
- 新增两条自证：`test_declaration_extractor_follows_the_two_new_dimensions`（好/坏样本各一）、
  `test_nested_def_still_does_not_fake_declare`（旧洞不许重开）。
- `test_THIS_GATE_goes_red_on_the_REAL_source`：注入改成「新 `if` **开新头** + 原链头降 `elif`」
  ⇒ 反向夹逼**走完整链**（实测 19→20 个分支）。

## 4. 自证（准则 05 / 10，双向夹逼）

| 样本 | 期望 | 实测 |
|---|---|---|
| 真源码喂 `_branches_without_declaration` | `[]`（无象） | **`[]`**（修前 `['mairui_ztgc','<非 event_name 判据>']`）✅ |
| 真源码喂 coverage 的分支集 | `sch ⊆ br` | **绿**（修前缺 2）✅ |
| **反向**：同一好样本喂**旧**提取器 | 必须红 | `['<非 event_name 判据>','丁'] ≠ ['丁']` ⇒ **会红 ✓（非空转）** |
| **反向**：`return _silent()`（helper 没声明） | 必须报 `丁` | 报 **`丁`** ✅（委派维不是「一律放行」） |
| **反向**：分支内嵌套 def 声明 | 必须仍报 | 报 **`戊`** ✅（旧洞没被打开） |
| **反向**：`not in ("戊",)` / `in EVENTS` | 取不出 ⇒ 空 | 空 ✅ |

`pytest tests/test_schedule_dispatch_coverage.py tests/test_a16_zero_output_not_ok.py` = **49 passed**。

## 5. ⛔ 不做 / 未核

⛔ 不碰 `src/`（并行写者的在飞改动归他）· ⛔ 不改任何闸的**判据语义**（只补它漏的维度，未放松）·
⛔ 不动 `_dispatch_chain`（它仍只取**第一条** `ast.If` —— 见 §6）。
⚠ **未核**：写者是否已完成其改动（其 `src` 改动**仍在工作树未提交**）；
⇒ 我的改法是**向后兼容**的（他们提交/回退/换形态都不受影响：只会**多**提取到合法的分支/声明）。
⚠ **未核**：全仓测试套件在写本页时**仍在后台跑**，结果待补。

## 6. 留档（另一条未改的同族隐患）

`_dispatch_chain` 只返回顶层 `try` 体里**第一条** `ast.If`，然后沿 `orelse` 走。
⇒ 若将来有人把 dispatcher 的 `if/elif` 链**拆成两条并列 `if`**，这条链会被截断
（丙 就是这样空转的）。⛔ 本次未改（超出「补维度」范围，且会牵动判据语义）—— **记在此备查**。
