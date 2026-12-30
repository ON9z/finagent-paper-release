# A30 .bat cmd 可解析性核对

**结论一句话**：24 个 `.bat` 全部**能被 cmd 解析执行**（含 20 个非 ASCII 缺陷文件 —— 见 §三 A 类，
它们是"能跑但有实测的解析错位"）。**空输出歧义已消除**：判据从不依赖"输出为空"，
对每个输入（含不存在的文件、0 字节文件）都打印一个显式的 `VERDICT=` 词。
⚠ 一个反直觉的实测结果：**未闭合引号、行首孤立 `)`、纯 ASCII 的 LF-only 行尾，cmd 全都照常跑**
⇒ 我**故意没实现**这三条"看起来该报错"的检查（见 §一 B 组），实现它们会制造假阳性。

---

## 一、判据与它的自证

### 判据是什么（先讲清它**不是**什么）

cmd **没有整文件语法检查阶段**。实测：cmd 逐行/逐块读取执行，
**语法错会让文件剩余部分整体中止**（`bad_forpct.bat` 第 1 行跑了、第 2 行报错、第 3 行再没跑），
而**"命令未找到"不会中止**（`call :nosub` 报错后 rc=0 且继续）。
所以"能不能解析整个文件" ≡ "有没有任何**会被执行到**的行/块含语法错"——
这**不能**用"跑一遍"来回答（跑一遍就是执行），也**没有** `cmd /syntaxcheck` 这种开关。

⇒ 因此本判据是**静态结构判据**，共 5 条规则（K1–K5），
**每一条都先拿合成样本喂给真 cmd.exe 跑过**，只保留与 cmd 实际行为一致的规则。

复现命令（真 cmd，我自己造的样本，位于 `%TEMP%\a30bat`）：

```
cmd /c <sample.bat>          # 抓 rc / stdout / stderr（stderr 按 GBK 解码）
```

### A 组：判据必须**变红**的、cmd 实测会红的样本（贴出真实输出）

| 样本 | cmd rc | stderr（GBK 解码） | 该行是否还跑 | 我的判据 | 一致 |
|---|---|---|---|---|---|
| `bad_goto.bat`（goto 不存在标签） | **1** | `系统找不到指定的批处理标签 - nosuchlabel` | 否 | K2 红 | ✓ |
| `bad_if.bat`（`if "a"="b" (` ） | **255** | `此时不应有 ="b"。` | 否 | K3+K5 红 | ✓ |
| `if_single_eq.bat` | **255** | `此时不应有 ="b"。` | 否 | K3 红 | ✓ |
| `bad_forpct.bat`（`for %A` 单 %） | **255** | `此时不应有 A。` | 否 | K4 红 | ✓ |
| `paren_unclosed.bat`（`(` 未闭合） | **255** | **（空！）** | 否 | K5 红 | ✓ |

⚠ 注意第 5 行：**cmd 对未闭合 `(` 给出 rc=255 而 stderr 完全为空、stdout 完全为空。**
这正是 A30 里"空输出有两种读法"的同一个坑 —— 而且它**不是**罕见情况。

### B 组：判据必须**保持绿**的、cmd 实测**照常跑**的样本（我因此否掉了 3 条候选规则）

| 样本 | cmd rc | 真实行为 | 若天真实现会怎样 |
|---|---|---|---|
| `bad_quote.bat`（`echo "unterminated`） | **0** | 原样打印 `"unterminated`，下一行照跑 | 「引号数必须为偶」**假阳性** |
| `paren_stray.bat`（`echo A )`） | **0** | 正常 | 「括号必须配平」**假阳性** |
| `paren_stray_lead.bat`（行首孤立 `)`） | **0** | 正常 | 同上 |
| `lf_goto.bat`（**纯 ASCII + LF-only** + goto/标签） | **0** | 正常跳到标签 | 「LF 行尾 ⇒ 坏」**假阳性** |
| `unbalanced_pct.bat`（`echo 100%% done`） | **0** | 打印 `100% done` | 「% 必须配平」**假阳性** |

```
good.bat                       VERDICT=可解析(静态-未见缺陷)     # cmd rc=0, out='BLOCK_OK\nFOR_OK\nSENTINEL_GOOD'
bad_goto.bat                   VERDICT=有缺陷(1)
        [K2] line 2    goto -> missing label :nosuchlabel : goto nosuchlabel
bad_if.bat                     VERDICT=有缺陷(2)
        [K5] line 4    unclosed ( block                   : depth=1 at EOF
        [K3] line 2    if with single =                   : if "a"="b" (
bad_forpct.bat                 VERDICT=有缺陷(1)
        [K4] line 3    for with single-% var %A           : for %A in (1 2) do echo SINGLEPCT_OK
paren_unclosed.bat             VERDICT=有缺陷(1)
        [K5] line 5    unclosed ( block                   : depth=1 at EOF
bad_quote.bat                  VERDICT=可解析(静态-未见缺陷)     # ← 故意不报，cmd rc=0
lf_goto.bat                    VERDICT=可解析(静态-未见缺陷)     # ← 故意不报，cmd rc=0
empty.bat                      VERDICT=判不了:空文件(0 字节; cmd 对空文件 rc=0 且零输出 = 恒真入口)
nope.bat                       VERDICT=判不了:文件不存在
```
（以上为 `python -X utf8 %TEMP%\a30bat\batparse.py ...` 的真实输出，节选）

### 这个判据在什么输入下会为假？（准则 06）

**已实测到一条**（不是"想不出来"）：
`if_oneline_open.bat` = `if 1==1 (echo A`（`(` 在行中间、从不闭合）→ **cmd rc=255**，
而我的 K5 只数"行尾 `(`"，**漏报**，判据输出 `可解析`。这是**已知假阴性**，见 §四。

判据自证的入口条件（准则 10，"没跑"≠"通过"）：
`nope.bat`（文件不存在）→ `判不了:文件不存在`；`empty.bat`（0 字节）→ `判不了:空文件`。
两者都**不是** OK —— 空文件虽然 cmd rc=0，但那是**恒真入口**（空输入必然"成功"），我拒绝把它读成"可解析"。

### 校准过程中被我自己推翻的一次误判（准则 05/16）

第一版 K3（`if` 里出现单个 `=` 即报错）把 **`backup_task.bat:67` 报成缺陷**：
`if %errorlevel% equ 0 set IS_TRADE=1`。喂给真 cmd：

```
equ_then_set.bat   rc=0   out='END_OK IS=1'   err=''      # 跑得对，IS_TRADE 真的变成 1
```
⇒ **是我的判据错，不是文件的错**。已修：K3 只看"比较段"，在 `set`/`echo`/`exit`… 等正文关键字处截断。
修完回归：`v5/equ_then_set.bat`、`neq_then_set.bat`、`eqeq_then_set.bat` 全绿，`if_single_eq.bat` 仍红。

---

## 二、文件清单

计数来源（两条都跑过，结果一致）：
```
cd C:/Users/<USER>\finagent && python -X utf8 -c "import glob;print(len(glob.glob('**/*.bat',recursive=True)))"
→ 24
```

### 组 1：下划线手动入口（2 个）—— 按 `scripts/freshness_sentinel.py:484` 的约定（`p.name.startswith("_")` ⇒ 不算接线）

| 路径 | 字节 | 行尾 | ASCII? |
|---|---|---|---|
| `C:/Users/<USER>\finagent\scripts\_run_envmap_detached.bat` | 177 | LF | ✓ |
| `C:/Users/<USER>\finagent\scripts\_run_valuation_sse_detached.bat` | 2189 | LF | ✓ |

### 组 2：非下划线 = 接线（22 个）

| 路径 | 字节 | 行尾 | ASCII? |
|---|---|---|---|
| `archive_logs.bat` | 247 | LF | ✓ |
| `auto_run.bat` | 915 | LF | ✓ |
| `backfill_task.bat` | 160 | LF | ✓ |
| `backup_task.bat` | 8411 | LF | ✓ |
| `concept_board_daily.bat` | 642 | LF | ✓ |
| `evening_collect.bat` | 1101 | LF | ✓ |
| `finagent.bat` | 179 | LF | ✓ |
| `fund_holdings_collect.bat` | 253 | LF | ✓ |
| `ic_eval_weekly.bat` | 206 | LF | ✓ |
| `mairui_task.bat` | 2706 | LF | ✓ |
| `replay_task.bat` | 260 | LF | ✓ |
| `run_backfill_10yr.bat` | 871 | **CRLF** | ✓ |
| `watchdog.bat` | 4091 | LF | ✓ |
| `web_server.bat` | 456 | LF | ✓ |
| `weekend_task.bat` | 414 | LF | ✓ |
| `scripts\preflight_0730.bat` | 433 | **CRLF** | ✓ |
| `scripts\run_combination_detached.bat` | 523 | LF | **✗** |
| `scripts\run_factor_families_detached.bat` | 295 | LF | **✗** |
| `scripts\run_fm_detached.bat` | 317 | LF | **✗** |
| `scripts\run_holder_change_detached.bat` | 331 | LF | **✗** |
| `scripts\run_researched_detached.bat` | 545 | LF | **✗** |
| `scripts\run_retest_turnover_detached.bat` | 320 | LF | **✗** |

⚠ 约定只认**文件名前缀**：`scripts/run_combination_detached.bat` 是"分离进程启动器"，
但名字以 `run_` 开头 ⇒ 按 `freshness_sentinel.py:484` 它**算接线**（不会被 `_*` 减法豁免）。
`_run_valuation_sse_detached.bat` 正是 2026-09-23 为这条约定改过名的（见 `docs/backlog-master-20260917.md`）。

---

## 三、逐文件结论

**24/24 都可解析**（cmd 层面），但其中 **6 个带一个已实测的解析错位缺陷**（A 类）。

### A 类：6 个非 OEM 码页文件 —— 可解析，但有**已实测**的解析错位（非致命）

`[K1] non-OEM-codepage bytes`：文件含 GBK 无法解码的字节（即 UTF-8 多字节），
位置全在**开头的 `rem` 中文注释**行：

```
run_combination_detached.bat    rem 组合弱信号叠加检验 — 分离进程启动器。      (line 2,3,4)
run_factor_families_detached.bat rem P0 因子族合成层 — 分离进程启动器。        (line 2)
run_fm_detached.bat             rem FM 横截面回归 — 分离进程启动器(重活, …)   (line 2)
run_holder_change_detached.bat  rem #268 股东户数变化(holder_change) 冒烟+…   (line 2)
run_researched_detached.bat     rem 研究产出因子融合回测 — 分离进程启动器。   (line 2,3,4)
run_retest_turnover_detached.bat rem 降换手+短腿剔除重测(idio_vol/amihud) — … (line 2)
```

**怎么测的（没跑仓库里的 .bat）**：把这 6 个文件**逐字节复制**到 `%TEMP%`，
只把 python 可执行路径换成**等长的** `echo`+空格（保持字节偏移不变），
把 `cd /d` 的目标改到 temp 目录，末尾加 `echo SENTINEL_END`，再跑副本。

**实测结果（6/6 一致）**：

| 观测 | 值 |
|---|---|
| `SENTINEL_END` 是否打印 | **是**（6/6）—— 控制流走到最后一行 |
| rc | **0**（6/6） |
| stderr | `'<乱码片段>' 不是内部或外部命令` + `系统找不到指定的路径。` |
| 被当作**命令执行**的片段 | `run_holder_change` → `'_change)'`；`run_factor_families` → `'眰'`；`run_retest_turnover` → `'嶆祴'`；其余为整段乱码 |

⇒ **当前这 6 个文件功能上没坏**（python 照样被调用），缺陷表现为 **stderr 噪声**。

**为什么这种写法危险（实测，非推测）**：做了一次字节偏移扫描 ——
把同一句中文注释放到 86 个不同偏移上，**85/86 都出现"把一段无关 ASCII 文本当命令执行"**，
且被执行的片段恒为**该位置上恰好存在的文本**（padding 实验里是那串 `x`）。

```
distinct-outcome rows: 86
rows where sentinel did NOT run: 0          ← 文件永远跑完，不中止
rows whose fragment is a run of x (落在 padding 上): 85
rows with a NON-x fragment: 0
rows with fragment=[] (无报错): 1
```

⇒ 执行哪个片段**由字节位置决定，与作者意图无关**。这解释了仓库自己记录的那次事故
（`backup_task.bat` 头部注释：2026-09-18 观测到 `'cho' is not recognized`，即 `echo` 掉了首字母 `e`，
`FinAgent_Backup LastTaskResult=255`）—— 同一条机制，只是那次偏到了 `echo` 上。
**⚠ 字节级偏移量的精确算式我没核**（只核到"片段=该位置文本"）。

**这 6 个文件里没有任何 `if errorlevel` 判断**（我逐个读全文核过），
所以错位片段设的 errorlevel 不会导致分支误判。

**结构性观察**：仓库里 **5 个文件在自己的注释里写着"KEEP THIS FILE PURE ASCII"**
（`backup_task.bat` / `mairui_task.bat` / `watchdog.bat` / `scripts\preflight_0730.bat` /
`scripts\_run_valuation_sse_detached.bat`），**5 个全部合规**（实测 0 个非 ASCII 字节）。
**6 个违规文件都在 `scripts/`，且都没有这条警告。**

### B 类：其余 18 个 —— 可解析（静态-未见缺陷）

`archive_logs` `auto_run` `backfill_task` `backup_task` `concept_board_daily` `evening_collect`
`finagent` `fund_holdings_collect` `ic_eval_weekly` `mairui_task` `replay_task` `run_backfill_10yr`
`watchdog` `web_server` `weekend_task` `scripts\preflight_0730` `scripts\_run_envmap_detached`
`scripts\_run_valuation_sse_detached`

逐条都过：无 K1 非 OEM 字节、无 K2 `goto/call` 悬空标签、无 K3 `if` 单 `=`、无 K4 `for %X` 单百分号、无 K5 未闭合 `(`。
其中 `watchdog.bat` 是标签最密的（`:loop` `:down` `:frozen` `:hang` `:killrestart` `:wait` + 6 处 `goto`）
且是 **LF-only** —— 它的 `goto` 全部解析得到，且该文件在生产里每天真跑（独立旁证）。

### C 类：判不了（0 个）

24 个文件里**没有**判不了的。判不了的**分支本身已自证可触发**（`nope.bat` / `empty.bat`，见 §一）。

---

## 四、⚠ 诚实边界（我没覆盖的）

1. **⚠ `*.cmd` 和 `*.ps1` 我没查。** 计数：`bat=24 cmd=0 ps1=20`（同一 glob 通路数出）。
   `.cmd` 为 0 ⇒ 没有漏；`.ps1` 有 20 个（含 `logs\tmp\_launch_task*.ps1`、`setup_*.ps1`、`register_*.ps1`）
   —— 它们**各自的解析问题**完全不在本核对内，需要另一套判据（PowerShell 的解析器与 cmd 无关）。
2. **我这套是静态判据，不是 cmd 本体解析。** 我**没有执行任何仓库 .bat**（硬约束）。
   §一的自证全部在 `%TEMP%` 的合成样本 / 逐字节副本上完成。
3. **已知假阴性（实测到的那一条）**：`if 1==1 (echo A` —— `(` 在行中间且从不闭合，
   cmd rc=255，**我的 K5 漏报**（K5 只认"行尾 `(`"）。
   真实语料里 24 个文件**都**用"行尾 `(`"风格，所以本次不漏；但这是一个**已量化**的盲区。
4. **完全没建模的 cmd 语法**（一条都没校准，所以一条都没实现，也**不能说"没问题"**）：
   `set /a` 表达式；`for` 的 `skip=`/`tokens=` 参数畸形；`%var:~a,b%` 子串语法；
   `!var!` 在未 `setlocal enabledelayedexpansion` 时；`endlocal` 配对；
   `&` / `&&` / `||` 链式语义；重定向语法畸形；`call` 的参数引号；`%~dp0` 展开；
   `shift`；`choice`/`pause` 在非交互上下文；`for` 块内的标签；`goto` 跳进/跳出块。
5. **只测了 CP936（zh-CN）**。本机 OEM 码页是 936（由 cmd 的 GBK stderr 反证）。
   判据 K1 的"非 OEM 字节"结论**随机器码页变化** —— 换一台非中文 Windows，"6 个违规"就不是这 6 个。
6. **`schtasks` 里的绑定我没核**：12 个计划任务的 action 指向 .bat（`FinAgent_0730_preflight` /
   `_Backup` / `_ConceptBoard` / `_EveningCollect` / `_FundHoldings` / `_IC_Eval` / `_LogArchive` /
   `_Replay` / `_Weekend` 各 1，`_NightLearn` / `_PostMarket` / `_PreMarket` 三个共用 `auto_run.bat`，
   后三个状态是**已禁用**，且状态列不由我判）。
   我**没有**核对"注册的路径是否等于当前文件""Start-in 目录是否正确""改过的文件会不会被重新加载"。
   `watchdog.bat` 不在 `.bat` action 列表里（它经 `watchdog_hidden.vbs` 拉起），这条链路我也没查。
7. **"能解析" ≠ "能干成事"**。一个 .bat 可以解析满分却指向不存在的 `.py`。
   本核对**只**回答 cmd 语法层面，**没有**验证任何一个 .bat 的实际效果。
8. **仓库外**：`C:/Users/<USER>\Desktop\FinAgent.bat`（1468 字节，ASCII，LF，含 `if…equ 0 (…) else (…)`）
   —— 判据给 `可解析`。它**不在**那 24 个里（在桌面，不在 `finagent\**`）。
   更远的机器范围我只做了 `C:/Users/<USER>` 下 maxdepth 3 的扫描，另外只撞到 2 个无关的 `keilkilll.bat`。
9. **凭据**：24 个 .bat **全文中无任何凭据**（我通读了全部内容；正则扫描命中的
   `tokens=5` 与 `ta`**`sk-n`**`otes` 是我自己模式的假阳性，已逐条核过）。
   本报告不含凭据。

---

### 附：本次没写进仓库的任何东西

判据脚本与全部合成样本都在
`C:/Users/<USER>\AppData\Local\Temp\a30bat\`（`batparse.py` + `good.bat` / `bad_*.bat` / `v3..v5/` / `full/`）。
24 个 `.bat` 的 mtime 全部早于本次核对（唯一今天的 `_run_valuation_sse_detached.bat` @12:04 是别人 09-23 的改名，非我所为）。
