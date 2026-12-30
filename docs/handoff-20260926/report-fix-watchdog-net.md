# watchdog 安全网默认 ALLOW + `A106` 落账本 —— 修复分片报告

> **分片**：`fix-watchdog-net` · 2026-09-26 · 修订 **v2**
> **落盘**：由队长（`<USER>-f5`）代落。⚠ **原因不是分片偷懒** —— harness 拦了它：
> `Subagents should return findings as text, not write report files.`
> ⭐ 分片**没有绕**（没换后缀、没 heredoc）—— ⛔ 那正是本仓禁的「绕闸」。
> **提交**：⛔ 未 `git add` / 未 commit（队长统一提交，见 `fc8a309`）。

## §0 修订记录（v2）
| # | 改了什么 | 触发 |
|---|---|---|
| ① | §4 措辞从「我发现」→「**我复核并确认了一条【已登记】的状态**」，补两处出处 | 队长复量后指出：`grep -c watchdog_ctl watchdog.bat`=0 **早就有据可查** |
| ② | 新增 **§6「影响面」** | 队长要求确认「当前零生产影响」 |

⭐ **① 的根因（照实写）**：那两处出处**出现在我第一次 `grep -rn "watchdog_ctl"` 的输出里**
（`AUDIT-S5.json:7` 与 `KS-OUT-2.json:423` 都在屏幕上）—— **我读到了却没引用**，反把它当本轮量出来的。
⇒ 判据：写「发现」前先 grep 那个对象（账本 + `docs/audit-staleness-*/`）；答不出「最近的上位出处是哪一条」⇒ 先怀疑自己没找到。

## §1 我量了什么
定位真身（任务书写 `src/**`，真身在 `scripts/`）：`find . -name "watchdog_ctl*"` → `./scripts/watchdog_ctl.py`（222 行）

**先读它自己声明的规矩**（准则 19），三处逐字：
- `:11-12`「本文件提供两件事，并且**必须先于任何其他守护改动落地**（§4 硬约束第 1 条：「`budget` 必须是所有其他改动之前就活着的**安全网**」）」
- `:147-156` **写**路径既有原则：「预算**写不下去**时**绝不能假装 ALLOW**」⇒ 退到 `BACKOFF_LADDER` 末位 + 大声留痕（⛔ 不 TRIP，「不永久停 watchdog」）
- `:71-72`「状态文件是**外部可改的 JSON**，不能假定干净」

**改前 4 个坏样本**（同一命令，`--state` 指 tmp，⛔ 未碰生产状态文件）：
```
A: corrupt (invalid JSON)                ALLOW  rc=0
B: missing                               ALLOW  rc=0
C: valid JSON, not a dict                ALLOW  rc=0
D: {"restart_times": 123}   TypeError: 'int' object is not iterable  rc=1  ← 崩溃，stdout 一行都没有
```
**两处缺陷**：① `read(corrupt) == read(missing) == ALLOW`；② CASE D 崩溃。

**接线侧一处现场**：`scripts/_watchdog_bat_v2.bat.txt:115` 逐字
「Unreadable or empty output falls through to :budgetfail (fail CLOSED): an unparseable budget must never silently degrade into "no budget"」
⚠ 但它**只挡得住「输出不可解析」**；本缺陷到达时输出是**合法的一行 `ALLOW`** ⇒ 守卫全程静默。
⭐ **同一意图被声明了两次**：`scripts/_verify_watchdog_72.py:21` 的验证项 **D** 逐字「budget **输出不可读** ⇒ **fail CLOSED**（不是静默降级成「没有预算」）」
⇒ 两处都写了「不许静默降级成没有预算」，**两处都只覆盖「不可读」那一半** —— ⭐ 本仓「照你看见过的那一次失败造的守卫，只在那个方向上有效」的实例。

## §2 改前/改后（⭐ 同一命令）
| 样本 | 改前 | 改后 |
|---|---|---|
| A 损坏 | `ALLOW` rc=0 | `BACKOFF 60` rc=10 |
| B 不存在 | `ALLOW` rc=0 | `ALLOW` rc=0 + `[budget] NOTE: no state ...` |
| C 根不是 dict | `ALLOW` rc=0 | `BACKOFF 60` rc=10 |
| D `restart_times` 非 list | **TypeError 崩溃** | `BACKOFF 60` rc=10 |

- **关的是哪条路径（⛔ 不一刀切）**：三态 `ok/missing/corrupt`，只有 **`corrupt`** 改判 `BACKOFF`，**⛔ 不 TRIP**。
- **一次性降级**：`call 1 → BACKOFF 60` / `call 2 → ALLOW`。
- `cmd_status` 在 corrupt 报 `state_read:"corrupt"`、`count_in_window:null`、`remaining_allow:null`（⛔ 不编造）；**退出码仍 0**（docstring 声明 `status: 0(只读)`，⛔ 没悄悄改契约）。
- 现有 16 项未被破坏：`tests/test_watchdog_budget.py ... 16 passed`。

## §3 自证
```
### 新套件 vs 【改动前】的读法（内嵌字面量）
18 failed, 4 passed in 0.47s
### 同一套件 vs 【已发货】的读法
22 passed in 0.43s
```
- 留下 4 条绿的是**定向**的（本就不该受 corrupt 影响）：`test_known_bad_reader_reproduces_the_defect` / `test_entry_level_dirt_is_still_not_corruption` / `test_write_failure_still_fails_closed` / `test_status_on_healthy_state_is_ok_and_readonly`。
- ⭐ **双向夹逼**（准则 05）：`test_guard_is_not_vacuous_same_input_old_vs_new` 断言**同一份坏样本上 `bad != good`** ⇒ 放松方向也变红。
- ⚠ **自证当场抓到我自己的错**：`test_known_bad_reader_reproduces_the_defect` 第一版**忘了装旧读法**，首跑即 FAIL（`(10,'BACKOFF 60') != (0,'ALLOW')`）。已修。
- ⚠ 插件里的 `_OLD` **逐字就是改动前的实现**，⛔ 不是 `HEAD:`（本仓规定不许拿 `HEAD:` 当坏样本）。

**⭐ 队长的独立复现**（⚠ 队长已实跑，见 `fc8a309` 的提交信息）：
截断 JSON / 根不是 dict / `restart_times` 非 list ⇒ 全部 `BACKOFF 60` rc=10 + stderr 出声；
文件不存在 ⇒ `ALLOW` + stderr NOTE；正常空状态 ⇒ `ALLOW`（网没被改成停工）；
损坏文件连跑三次 ⇒ 第 1 次 `BACKOFF 60` 且写回干净状态、第 2/3 次 `ALLOW`；
连跑到第 7 次 `BACKOFF 30`、第 13 次 `TRIP` rc=11（阶梯没被吃掉）。

## §4 它现在为什么没出事 ⭐【复核并确认一条已登记的状态】
> **判定**：`watchdog.bat` **没有**调用 `watchdog_ctl`。这**不是「被默认值挡住」，是【真没有这条路径】**。
> ⚠⚠ **但这条状态【早已登记在册】—— 本节是我【复核确认】，⛔ 不是本轮发现。**

**两处上位出处**：
- `docs/audit-staleness-20260925/AUDIT-S5.json:7` 逐字「`watchdog_ctl` 命中 **0 处**（rc=1）；`timeout.exe` 命中 `:52,:82,:84,:87`，与账本写的行号逐字一致；`watchdog_ctl.py` = 9469 B；`test_watchdog_budget.py` 收集 16 项；另有**预备件** `_watchdog_bat_v2.bat.txt`（7625 B）与 `_verify_watchdog_72.py`」
- `KS-OUT-2.json:423` 列成待选 `["A 接（用已备好的 _watchdog_bat_v2.bat.txt）", "B 不接，继续挂着", "C 只接「重启预算」不接 pace"]`
- ⭐ 它就是账本 **`A7` 的剩余项 `#72`**（`A7` 逐字「真实剩余**只有 `#72`**」），且已在 `docs/pending-decisions-20260926.md` §B-3 等点名。

**本轮复核（三通道，因是否定结论，准则 07）**：
- ① `grep -c "watchdog_ctl" watchdog.bat` → **0**（rc=1）
- ② 逐字节：**4091 B · non-ASCII = 0** · `'watchdog_ctl' in text` → **False** · `'budget' in text.lower()` → **False**
- ③ **全量枚举它实际调用了什么**：`:10 wscript.exe` · `:51/:83 start /min "" "%PYTHON%" -m src.web_server` · `:80 taskkill /F /PID` · `:52/:82/:84/:87 timeout.exe /t 10|3|10|60 /nobreak`
⇒ 生产重启路径逐字 `taskkill` → `timeout.exe` → `start web_server`，**零预算门** ⇒ `cmd_budget` 在生产里**一次都没跑过** ⇒ 那个 fail-open **至今不可达**。

**⚠ 两档的正确切法**：
- **【真没有这条路径】= 主因，已确证** ⇒ 是「**未接线的缺陷**」，⛔ 不是「被挡住的隐患」⇒ **严重度不能按「被挡住」往下调**。
- **【被默认值挡住】确实有一层，但是另一样东西**：`cmd_budget` **无条件** `_save_state` ⇒ 空/坏状态**同一次调用就被写回** ⇒ 即便接线暴露也**有界**（最坏 = 窗内前 `MAX_RESTARTS`=6 次 ALLOW，**恰好是设计自己容忍的速率**）；另一层 `:147-156` 写失败路径**早就** fail-closed（覆盖「读失败**且**写失败」）。⚠ **这两层都不是第一层的托底** —— 第一层只是**尚未上线**。

**接线覆盖两件事**：四行 `timeout.exe` 仍在 ⇒ **`pace` 也没接**。docstring 逐字：`timeout.exe /t N /nobreak` 无控制台 stdin 时实测 **0.06s 秒退 / RC=1**（失败形态=「看起来睡了、其实没睡」）。⚠ **这条我未独立复核** → §8-2。

**预备件 = 零消费者，等一次人工 `--apply`**：
| 文件 | 字节 | tracked |
|---|---|---|
| `scripts/_watchdog_bat_v2.bat.txt` | 7,625 | ⛔ **NOT tracked**（`.gitignore:103` 的 `*.txt` 吃掉它） |
| `scripts/_watchdog_bat_v2.bat.prep` | 7,625 | ✅ TRACKED（`cmp` 与 .txt **逐字节相同**） |
| `scripts/_patch_watchdog_72.py` | 20,202 | ✅ TRACKED —— **写方** |
| `scripts/_verify_watchdog_72.py` | 19,954 | ✅ TRACKED |

- **消费方 = 零（行为级）**：`.prep`/`.txt` **无读者**；`_patch_watchdog_72.py` 只是**生产者**（默认只写预备件，要 `--apply` 才动 `watchdog.bat`）。
- `--apply` **从未跑过**：`watchdog.bat` **4091 B / mtime 2026-09-21 17:22**（5 天未动）· `grep -c "CTL|budget|prestart|:pace"` = **0**。
- ⇒ 状态 = **「成品 · 待一次人工点名」**，⛔ **不是被遗忘**：P10 已裁 (B)，门控是「落地须先停守护」。它与 `watchdog_ctl.py` **同属「工具已建、接线未做」，是一次接线的两半**。

## §5 是缺陷还是设计? → **缺陷**，三重独立旁证
**不是设计** —— 「读不到就当作 0」在任何 docstring、`docs/fix-plan-guardian.md`（grep `读不到|损坏|corrupt|解析失败|空表|默认` ⇒ **0 命中**）或记忆里都没声明；而**同一份文件**为**写**方向声明了**相反**的原则。
- `scheduler.py::_load_state`（`#81`）逐字「(a) 文件**不存在** = 首次运行，合法空状态 ⇒ `{}`。(b) 文件在但**解析不了** ⇒ 状态**未知**，不是「今天什么都没跑」」⇒ `_state_corrupt` ⇒ `_tick` **不补跑**。
- `structural_validator.py::_load_state`（`#7`）⇒ 共享实现 + quarantine + 告警。
- `atomic_state.py::read_state` 返回 `(payload, status)`，`status` 逐字就是 **`"ok"/"missing"/"corrupt"`**，docstring 逐字「`missing` = 文件不存在 = **首次运行**，合法空状态」。
⇒ ⭐ **我在不知情下写出了同一套词表、同一套划分、同一个 `corrupt ⇒ 拒绝危险动作` 的形状**；⚠ 而那个模块自我定位是「抽成一份实现…**再出现第三处时不会各漂各的**」—— **`watchdog_ctl._load_state` 就是被漏掉的第三处**。
- **新测试钉了跨模块词表一致性断言**；⚠ 只钉**词表**，⛔ 不钉判决一致。
- ⚠ **`missing` 留 ALLOW 与任务书字面要求有偏差，请裁**：① `atomic_state`/`scheduler` 都把 missing 定为「首次运行，合法」；② 暴露有界且同调用自愈；③ `reset` 写的才是干净起点令牌（文件**存在** + `decision=="RESET"`）；④ **硬约束**：`test_budget_allows_first_six` 的 fixture 就是「文件不存在」，而该文件**不在我可写清单**。若你要 missing 也 fail-closed ⇒ 需同时改那个测试文件（越界），代价是全新 clone 首次重启多睡 30s，一行可改。

## §6 ⭐ 影响面
**✅ 我确认「当前零生产影响」，且是复量过的**：可执行消费者普查（`*.py,*.bat,*.ps1,*.vbs,*.cmd,*.sh`，排除 `tests/`）⇒ 唯一提到 `watchdog_ctl` 的两个可执行文件是 `_patch_watchdog_72.py` 与 `_verify_watchdog_72.py`，**都只把它的路径当【字符串】嵌进生成的 .bat 文本，⛔ 不在运行期调用**；⭐ 且接线项目**自己的验证器用的是替身**（`_verify_watchdog_72.py:44`「`PROBE/CTL -> %TEMP%\stub_agent.py`（否则会读/消耗真预算）」、`:130-131` 把 `set CTL=...watchdog_ctl.py` 换成 `set CTL=__WORK__\stub_agent.py`）⇒ **它从不执行真的 `watchdog_ctl.py`** ⇒ 我的改动**不影响**它。已接线的 `watchdog_probe.py` 对 `watchdog_ctl`/`budget` 引用 = **0**。

**三条边界**：
1. **不是「无影响」，是「影响全在测试面」**（38 项）；
2. **价值不是「防住了一场风暴」** —— fail-open 本来**有界且自愈**（最坏 6 次 ALLOW）⇒ ⛔ 说成救了一场热重启风暴就是过度断言。准确说法：**接线那天，网是安全的**；
3. ⚠ **一处方向性变化请队长 ratify**：corrupt **形状**那路（`{"restart_times":123}`）旧代码**崩溃 ⇒ stdout 空 ⇒ `.bat` 落 `:budgetfail` ⇒ 拒绝重启**；新代码 **`BACKOFF 60` ⇒ 退避后重启** ⇒ **在可用性方向更宽松一档**。我判断对（兑现本文件自声明的 `BACKOFF` 而⛔非 `TRIP`，「不永久停 watchdog」；且「守护者退出」比「守护者退避」更坏），**但这是判断，请队长裁**。
4. ⭐ **给 `#72` 接线项目的附带结论**：验证器的 **D 项**是「budget **输出不可读** ⇒ fail CLOSED」，而**真实 fail-open 从不产生「不可读的输出」**（它产生合法的一行 `ALLOW`）⇒ **那套控制流验证可以全绿而网仍是漏的**。建议加验证项 **E**：`printf '{"restart_times": [1,2,3' > x.json && python -X utf8 scripts/watchdog_ctl.py --state x.json budget` ⇒ 期望 `BACKOFF 60`。

## §7 `A106` 已落账本
`docs/backlog-master-20260917.md`：**+1 行 / +2886 字节** · `sha256 f0885598… → dc1277a9…` · 插在 `| **A105** |` 之后 ⇒ **A10x 块现在 A100…A107 连续**，每行 4 格。
```
✅ insert-row 成功 · 插在 '| **A105** |' 之后 · 新行判定 = open
```
**闸逐字拒绝过**（⛔ 不是我绕开的）：
```
⛔ 账本里【已有条目】提到 'advance_ratio' —— **默认拒绝立新条**（命中 2 处）:
    :266   首格=**A101**   …key: volatility_regime + advance_ratio bucket + time_of_day`…
    :2347  首格=70         …⇒ **分母只有 1–3 个指数**…
```
我按其提示 ② 走（`--allow-duplicate`），并在**格内写明与 `B7`/`#70`/`A101` 的区别**。⚠ 闸**没报 `B7`**（它写中文「涨跌比」，不含 `advance_ratio`）⇒ 印证它自述「提醒闸，不追求完备」。

**接线≠生效已量**：
```
$ python -X utf8 scripts/backlog_status.py | grep A106
103: ❗ A106 [⏳ 待裁(⚠ 口径决策 + ] ⚠⚠ 「涨跌比」的分母只有 1–3 个指数 …
```
写前跑了同侪检查器：`格数 = 4（期望 4）✅ 通过 · _is_done = False · 误中 DONE_MARKS = 无`。写后账本 4 项守卫 **39 passed**。

⚠⚠ **两条要队长知道的**：
- **(a) `A106` 不是「内容不在账本」，是「编号不在账本」** —— 内容**已出现两次**（`B7` :2077 报告级 · `#70` 末格）。而 ⭐ **`#70` 末格里有字面量 `` `A…` ``（:2348）从未解析** —— **那才是悬空指针的实体**。⛔ 我**不能**修：队长禁手写编辑，而 `_ledger_edit.py` 只有 `append`/`insert-row`，**没有「改格内文本」** ⇒ **需要队长处理**（或落个新工具）。`A101 → A106` 的反向引用**仍缺**。
- **(b) §4 那个 0 是三通道做的**，因为它是**否定结论**（准则 07）。

## §8 未核项（⛔ 不把「判不了」写成结论）
1. ⛔ 接线后 `:budgetfail` 在**真实 cmd.exe** 下的行为（只读了文本，没跑 `.bat`）。
2. ⛔ `timeout.exe` 无 stdin 秒退（0.06s/RC=1）—— **转述自本文件 docstring，我没复现**。
3. ⛔ `advance_ratio` 下游 scenario **分桶具体怎么变**。
4. ⛔ `_read_state` 与 `atomic_state.read_state` 的**判决**是否处处一致 —— 只核了**词表**（有测试钉住）。
5. ⛔ `git` 的 LF→CRLF 警告对 `scripts/watchdog_ctl.py` 有无实际影响（未跑 .bat、未 add）。

## §9 可证伪判据 —— 什么条件下「暂不切到 `atomic_state`」变成错的
> **一旦 `scripts/watchdog_ctl.py::_save_state` 因任何别的理由被改动一次，或 `.watchdog_state.json` 上出现一次「合法 JSON 但内容不对」的坏状态 —— 「暂不切换」就错了。**
- **① `git log --oneline -S"_save_state" -- scripts/watchdog_ctl.py` 出现新提交** ⇒ 我据以拒绝的核心理由（「只换读侧 = 零收益」）**本身失效**。**最可能先到。**
- **② `test_status_vocabulary_matches_atomic_state` 变红，且原因是权威侧新增状态**（如 `"locked"`）⇒ 副本从「冗余」变成「负债」。

**两前提已从「断言」改成「实测」**（只读探针，写 tmp，⛔ 未碰生产状态文件）：
```
① v1 文件（逐字照 _save_state 的写法） -> read_state status = 'ok'
   => 只换读侧能否拿到 checksum 保护：否（它认 v1）          ← "零收益"成立 ✅
② 篡改后的文件 —— json.load 看得见吗？
   json.load 成功了，读到 = {'restart_times': [1.0], '_v': 2, '_checksum': '21d6b1f2…'}
   => json.load 判定：**成功**（静默接受错状态）
   read_state status = 'corrupt'  => checksum 层：**corrupt**（抓到了）   ← 我放弃的正是这层
```
⭐ **② 把判据从「假设」变成「活隐患」**：一次位翻转 / 错的 tmp 被 replace，若产出**合法 JSON**，会**静默改掉重启计数** —— 而**新加的 `corrupt ⇒ BACKOFF` 守卫抓不到它**（它走 `json.load` 成功那条路）。⇒ **这就是「暂不切换」的代价，现在是量出来的。**

**不合并且不切换的理由（范围，⛔ 非偏好）**：整包切换要连 `_save_state` 一起换 `write_state`（写侧加 `_v`/`_checksum` 信封）⇒ **改盘上格式** + 仓库根多一个旁路 `.lock`（`*_state.json` 盖不住 **`.lock`**）⇒ 属另一次需单独裁决的**「写面」**改动。本文件保留 **stdlib-only 自足实现**（安全网不该依赖 `src` 导入链）。

## §10 文件清单（⛔ 未 add / 未 commit —— 队长已代提交为 `fc8a309`）
- `scripts/watchdog_ctl.py` —— **+112 / −14**
- `tests/test_watchdog_safe_net_corrupt_state.py` —— **新建，22 项**
- `docs/backlog-master-20260917.md` —— **仅**经 `scripts/_ledger_edit.py`，**+1 行**

**未碰**：`.watchdog_state.json`（sha256 `25376542…` / 105 B / mtime 仍 `2026-09-24 23:27:31`，逐字未变）。

⚠ **另报一件事（hook 级隐患）**：我跑 `scripts/audit_write_paths.py` 时它**改写了 tracked 的 `docs/write-path-audit.snapshot.json`**（`generated_at` + **别人正在改的 `web_server.py` 行号** —— 与我的改动无关）⇒ 我**已 `git checkout --` 还原**并复核为空。
⚠ 但这是个 hook 级隐患：**任何人跑一次该守卫，工作树就多一处非自己的改动**，而 pre-commit 又要求快照单独提交。

**最终绿**：`86 passed`（我的 22 + `test_watchdog_budget.py` 16 + `test_watchdog_liveness.py` + 4 个账本守卫）；三道守卫 `fence_check`/`doc_consistency_check`/`audit_write_paths` 全 rc=0。
