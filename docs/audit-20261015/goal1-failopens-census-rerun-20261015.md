# ① 指令① —— `FAILOPENS-CENSUS` **重跑**：名册**非单调**（25→29）· 手法有**三类系统性假阳性** · 新发现 `_fully_pulled` 的「半个修复」

> **产出者**：Agent ｜ **写入时刻（进程自取，⛔ 非手写）**：`2026-10-15 02:33:39 +0800`
> **性质**：**只读**复跑 + 读码核实。⛔ 未改 `src/` · ⛔ 未改冻结件 · ⛔ 未写生产库 · ⛔ 未提交 · ⛔ 期货不碰。
> **触发**：Stop 钩子 ①（「检查全部为否/fail/败/伪…是否存在没有考虑其他因素、其他维度…」）。
> **为什么必须重跑**（准则 02 + 该件自己的话）：`FAILOPENS-CENSUS.md:54` 逐字 ——
> 「⚠ 每个数都来自上面那条方法的一次运行；⛔ 它们是**快照**，不是当前值 ⇒ **引用前重跑**」。

## §1 重跑读数（判据面与手法**逐字取自原件** `:9-11`）

| 量 | 09-25 原件 | **今天（本笔复跑）** | 差 |
|---|---|---|---|
| 判据面（仓根 `*.py` + `scripts/*.py` 顶层） | — | **1344** 文件 | — |
| 命中总数 | **25** | **29** | **+4** |
| A 声明有意 | 7 | **9** | +2 |
| B 有打印无声明 | 10 | **9** | −1 |
| C 静默候选 | 8 | **11** | +3 |
| 仓根 `*.bat` | 15 | **16** | +1 |
| 其中看 `errorlevel` | 4 | **4** | 0 |

⇒ ⭐ **名册非单调**：四天里**有闭（−）也有开（+）**，净 **+4**。⛔ 「08-25 的 25 条」**不能当现状用**。

复跑器：`logs/tmp/_goal1/rerun_failopens_census.py` · 落盘：`logs/tmp/_goal1/failopens_rerun_20261015.tsv`。
⚠ 按原件 `:27-30` **自陈的假阳性教训**，本笔把 A 词表**补上「静默」**（它自陈漏了这一个词 ⇒ 静默错分一类）。

## §2 ⭐ 本笔的核心发现：**手法**有三类系统性假阳性，⛔ 它的「C=8/11」**不是「8/11 个静默缺陷」**

> 原件 `:23` 自己逐字写着「**本表不是缺陷判决**」。本笔**复现并放大了**这条免责的真实含义 ——
> 它不只是「候选」，而是**分类器无法区分三种「非缺陷」形态**。以下三条**逐条喂了真样本**：

**(a) `if fail/err: return False` 的**守卫**会被判成 C** —— 例：`scripts/freshness_sentinel.py:1512 _push_fails() → False`。
读码：那是 `if not fails: return False`（**无失败 ⇒ 无需推送**），而其 docstring **逐字**声明
「⛔ **不推空集**」⇒ **声明有意的正确形态**。⭐ 分类器的 `if re.search("fail|err", test)` 命中 `fails` 这个**变量名**，
而 `return False` 在此处是**正确的短路**，⛔ 不是失败默认。

**(b) 谓词函数的 `False` 是【真答案】** —— 例：`scripts/_fix_memory_index_20261005.py:58 strict_utf8()`。
读码：`except UnicodeDecodeError: return False`。⚠ 但该函数**叫 `strict_utf8`** ⇒
`False` = 「**它不是严格 UTF-8**」= **函数要回答的那个问题本身**，⛔ 不是吞掉错误。
⇒ 分类器分不清「Error 被伪装成 False」与「**False 就是这个谓词的语义值**」。

**(c) 词表漏一个词 ⇒ 声明有意的站点落进 C** —— 例：`scripts/oauth_autoproxy.py:168 claim()`。
读码：首个 `except Exception: return False`（端口 bind 探测）**无打印** ⇒ 被归 C。
⚠ 而它的 docstring 逐字写着「⚠ 已被客户端占用则会失败 ⇒ **但那正是我们要的端口**」⇒
**声明有意**（A 类），只是我的 A 词表（`不阻断|fail-open|宁可|不拦|没有传感器|静默`）**认不出这句话**。

⭐⭐ **这三条不是新病 —— 是本笔复现了原件自己记下的那类病（`:27-30`「枚举词表时漏一个词，就会静默错一类」），
并多找到两类。** ⇒ 判据：**`FAILOPENS-CENSUS` 的 C 计数是「候选集大小」，⛔ 不是「缺陷数」**（准则 29：
判据粒度不得粗于事实粒度 ⇒ 它只能输出候选）。

## §3 三个**已核实闭合**（读码，⛔ 非靠 census）

| 站点 | 判 | 证据（读到的逐字） |
|---|---|---|
| `collect_etf_premium.py:46/52/55` | ✅ 已修（2026-09-28） | 三条 `return 0` → **`return -1`**，并写下危害「本表断更 5 天（09-18→09-28）**而无人知**」+ DeepSeek 的「响亮失败」处方。⚠ **另见 §4** |
| `collect_concept_boards_ths.py` `main()` | ✅ 已修（2026-09-26，账本 `W49`） | 返回值 `None` → **退出码**；docstring 补了口径caveat「未捕获异常仍会退 1 ⇒ 这条缺陷是『部分失败被报成成功』」 |
| `pull_itick_all.py:177`（= `_pid_alive`） | ✅ 已修（**三态**） | `except Exception: return None  # ⚠ 三态：⛔ 不是 False`，docstring 逐字解释「『未知』在两个方向上都是错的代理」 |

## §4 ⭐⭐ 新发现 A：那个 09-28 的修复，修的是**一个已退役的脚本** —— 而**教训确实传下去了**

⚠ `evening_collect.bat` 逐字（今天读）：**6 行独立命令**，⛔ 无 `&&`、⛔ 无 `if errorlevel`。
⭐ 而它的 ETF 那一行**已经不再调 `collect_etf_premium.py`**，改调 **`collect_etf_premium_nav.py`**
（REM 逐字：旧 IOPV 口径的上游 ~2026-09-18 死掉 ⇒ `etf_premium_daily` 冻结 ⇒ 2026-10-05 换口径）。

- ⛔ `collect_etf_premium.py` 现在**没有生产调用者**（全仓 grep：只剩自述 docstring + `freshness_sentinel.py:295` 的注释
  + `u_table_reprobe.py` 的复跑锚 + 一个测试）⇒ 09-28 的修复落在一个**此后被退役**的脚本上。
- ⭐ **但**：新脚本 `collect_etf_premium_nav.py` 的 docstring **`:37` 逐字引用同一条教训** ——
  「⭐ **响亮失败** —— 落 0 行必须**非零退出**（本仓实伤：三条 `return 0` 让某表断更 5 天而无人知）」，
  且**代码真的实现了**：`if not rows: print("⛔ 一行都没落…", file=sys.stderr); return 2`。

⇒ ⭐ 这是 ① 想要的**正面样本**（「本应该对、实际也对」）：**教训跨脚本传下去了**（反 准则 15 的坏形态）。
⚠ **未核**：`evening_collect.bat` 层**仍然一个退出码都不看** ⇒ 新脚本的 `return 2` **在调度面上依旧无人接**
（只进 `backup_log.txt`）⇒ **响亮失败响给谁听** —— 我没有量「有没有人在读那个 log」。

## §5 ⭐⭐ 新发现 B：普查**手法看不见** `return {}`/`None`/`[]`/`-1` ⇒ 它漏掉了 `_fully_pulled`（准则 16）

`rerun_failopens_census.py:41` 只认 `0`/`False`（+ `sys.exit(0)`）。⇒ ⭐ **`return {}` 对这把尺子是不可见的。**
`pull_itick_all.py:134-145` 的 `_fully_pulled()` 正是那个形状：

```python
def _fully_pulled() -> dict:
    """#164: 已确认「拉到源起点」的标的 → {symbol: ISO 时间}。…"""
    try:
        with open(FULLY_PULLED_JSON, encoding="utf-8") as f:
            return _json.load(f)
    except Exception:
        return {}          # ⚠ 本行【无任何注释】
```

**(1) 按【本文件自己的惯例】它不是有意如此**（准则 19）：同文件 `:186-188` 写着**同一条规则**的判例 ——
「`_already_in_index_daily` 的 fail-open 那一行**自带注释**…⇒ **那是声明过的设计选择**。本条**原文没有任何注释**
⇒ 按本文件自己的惯例，它**不是**有意如此」。⭐ 我**不是**在自定规矩，是在**套用文件自己写下的规矩**。

**(2) 它的读失败 = 整表回写清空**（Read-Modify-Write）：`_mark_fully_pulled() :155` 先 `d = _fully_pulled()`
⇒ 若读失败 `d={}` ⇒ `d[code]=…` ⇒ **原子写回** ⇒ 落盘文件**只剩这一个新的 code**。

**(3) 这把 `:152` 自己的话**打破：docstring 逐字「改原子后**最坏只丢本次一条**」——
⚠ 而**同一函数内的读通路**（`_fully_pulled()` → `{}` → 写回）产生的正是它**当初要防的那件事**
（`:151` 逐字「**整份清单丢失**（丢的不是一条，是全部）」）⇒ ⭐ **准则 17「半个修复」**：
原子写只堵住了**写**这条通路，**读**这条通路没堵，而两条路的**终态同形**。

**(4) 量到的杀伤半径**：`scripts/_itick_fully_pulled.json` 实测 **13375 B / 380 条** ⇒ 一旦命中，**清空 380 条**。

**(5) ⚠ 可达性（准则 27：不问「新鲜」，问「仍可达」）**：
- ⭐ **该线自 2026-09-19 起停**：`itick_daily` `MAX(trade_date)=2026-09-19`（103,837 行）·
  `_itick_fully_pulled.json` mtime = `Sep 19 12:34` ⇒ **同一日**，此后 26 天无写入。
- ⛔ 仓根**无 `.bat` 调它**；入口是运维脚本 `scripts/itick_restart_0805.py` / `preflight_0730.py`（可手动拉起）。
- ⇒ 本缺陷是**潜在（latent），⛔ 非活**（今天不可达）。⚠ **但「停」不是「删」** —— 脚本仍在 `scripts/`，
  一次手动/运维拉起即可达 ⇒ ⚠ **我说「潜在」不等于我判它免修**。

## §6 调度面（`.bat` 层）—— 与 09-25 同形

仓根 `*.bat` = **16** 个（09-25 为 15）。看 `errorlevel` 的仍 = **4**：`auto_run` · `backup_task` · `mairui_task` · `watchdog`。
⛔ **不看**的含新脚本 **`curriculum_daily.bat`** 与 **`evening_collect.bat`**。
⚠ 口径：`.bat` **不是**「失败返回成功值」的同一类缺陷 —— 它是**调用方不读退出码**，
即**上游已修好（§4）、下游不接** ⇒ 与 §4 的「响亮失败响给谁听」是同一件事的两面。

## §7 两个**窗口产物**（⛔ 不是变化 · 准则 16：量具双向都可能骗人）

`collect_macro.py:53` 与 `restart_and_verify.py:71` 从原件的 **B → 我的 C**。
⚠ 差 = 取段**窗口宽度**不同（原件用更宽的段，把段外的 `print` 也算进 B）。
⇒ ⛔ **不得**记成「这两个站点变坏了」。⭐ 同族提醒：`restart_and_verify.py` 在 `scripts/` 下（原件列为无前缀）。

## §8 阳性对照（准则 10：拿已知坏样本喂一遍，证明它会红）

原件 `:27-30` 自陈「A 词表漏『静默』⇒ `checklist_hook.py:81` 被错分进 C」。
本笔**只加了「静默」这一个词**，该站点**恰好从 C 移到 A** ⇒ **预测命中**，证明补词这一步**真的接线了**
（准则 09：⛔ 不是「我改了脚本」，是「它出现在输出里了」）。

## §9 判据（整节可复跑 · ⛔ 只读）

```bash
# (1) 复跑普查（应 判据面=1344 · 命中=29 · A9/B9/C11）
python -X utf8 logs/tmp/_goal1/rerun_failopens_census.py

# (2) ⭐ §5 的核心判据：`_fully_pulled` 的读失败默认，与其同文件已修函数的对照
grep -n "_fully_pulled\|_already_in_index_daily\|_pid_alive" scripts/pull_itick_all.py   # 读 :106-198 逐字
python -X utf8 -c "
import json,pathlib
d=json.load(open('scripts/_itick_fully_pulled.json',encoding='utf-8'))
print('清单条目 =',len(d))     # 应 380 ⇒ 这是(4)的杀伤半径
"

# (3) §4：修好的脚本已无生产调用者；新脚本继承了教训
grep -rn "collect_etf_premium" --include=*.bat --include=*.py . | grep -vE "^\./(docs|logs|tests)/|^\./collect"
grep -n "响亮失败\|return 2" collect_etf_premium_nav.py

# (4) §5(5) 可达性：该线停在 2026-09-19
python -X utf8 -c "
import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True)
print(c.execute('SELECT MAX(trade_date),MAX(collected_at) FROM itick_daily').fetchone())
"
```

## §10 局限 + 待裁（**可复制短句** · 用户 2026-10-08 规矩）

- ⚠ **未核（准则 08，⛔ 不写成结论）**：① §4 的「响亮失败响给谁听」—— 我**没量**有没有人在读 `backup_log.txt`；
  ② §5(5) 的「仍可达」我只证了**入口存在**（运维脚本 + 脚本在 `scripts/`），⛔ **没跑**那条拉起路径。
- ⚠ **时点量**：「停在 2026-09-19」「`filter`=0」等均为**查于本件写入时刻**，⛔ 非状态量。
- ⭐ 本笔**未**新增任何守卫/钩子/告警/自动动作（用户 09-29 纪律）。

**待裁（可复制短句）**：

> **`scripts/pull_itick_all.py` 的 `_fully_pulled()` 读失败返回 `{}` ⇒ 经 `_mark_fully_pulled` 回写成整表清空（380 条）：请批准把它改成与 `_pid_alive` 同款的三态（读失败 ⇒ 抛/返回哨兵，⛔ 不返回空 dict），或批准在 `:145` 补一句声明它是有意的 fail-safe。**

⚠ 为什么**要你点头**：它是 `scripts/` 下的**只读普查能证实的真缺陷**，但**改它 = 改运行路径**（在飞风险面），
⚠ 且该线**今天不可达**（§5(5)）⇒ 是否值得现在改、还是只补声明，**我不自行决定**。


## §11 ⭐⭐ 新发现 C：一条「链存活」探针的谓词**可由它自己满足** ⇒ 它**永远报「活」**（准则 06 / 18）

**触发**（2026-10-15 02:35:39 +0800）：Job B（cron `7a106088`）的 ② 步要求用
`Get-CimInstance Win32_Process` 匹配 `_train7b_student|_eval_ctrl8_arm|_eval_magnet_arm` 判链活否。
我照原样跑了一次，输出里**混进了我自己的那行 `bash -c`**（它的命令行**含这几个字面量**）。

**阳性对照（同一次运行，只换过滤条件）**：

| 口径 | 命中 | 是什么 |
|---|---|---|
| 原样（不加进程名过滤） | **6** | ⚠ 含 **4** 个 `bash.exe` ×3 + `powershell.exe` ×1 —— **探针自己的 shell 链** |
| `Name -match '^python'` 过滤后 | **2** | 真的 trainer 进程（`python.exe` ×2，同 args = venv 父 + Python311 子） |

**为什么这是缺陷（⛔ 不含「恰好今天是对的」）**：
- 探针的**命令行本身**含它要匹配的字面量 ⇒ **只要探针在跑，它的 shell 就在匹配集里** ⇒ 结果**恒 ≥1**。
- ⇒ Job B 的分支③「`C<5 且**链死** ⇒ 重启」**永不触发**：它**永远**读到「链活」。
- ⚠ 更坏的是**两个「活」看起来一样**：真活 / 假活 / 链已死 三种状态**折叠成同一个可观测值** ⇒
  ⭐ 这正是 准则 06「判据恒真」× 准则 18「单向守卫」× 准则 16「代理量双向错」的**同一形状**。

**判据（可复跑）**：

```bash
# 原样 ⇒ 会把自己算进去（今天 = 6）
MSYS_NO_PATHCONV=1 powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { \$_.CommandLine -match '_train7b_student|_eval_ctrl8_arm|_eval_magnet_arm' } | Measure-Object | Select-Object -ExpandProperty Count"
# 按进程名过滤 ⇒ 只数真 python（今天 = 2）
MSYS_NO_PATHCONV=1 powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { \$_.Name -match '^python' -and \$_.CommandLine -match '_train7b_student|_eval_ctrl8_arm|_eval_magnet_arm' } | Measure-Object | Select-Object -ExpandProperty Count"
```

**处置（⛔ 不改用户的 cron 指令文本）**：
- ⛔ **不**改写 Job B 的提示词（那是**用户投递的字符串**，重写 = 改用户的话）。
- ✅ 我**执行** Job B 时，用**按进程名过滤**的那一支 ⇒ 这是我的测量工具，改它是修量具。
- ⚠ **本次实测（2026-10-15 02:35:39 +0800）**：真 python = **2** ⇒ Job B 域 `C = 2/5`（`s20261015`/`s20261016` 有 adapter；
  `17/18/19` 无）· `M = 0/5` ⇒ ⇒ 分支为「链**活**（`_train7b_student.py --seed 20261017` 在跑）⇒ ⛔ 什么都不做」。
  GPU = 7666/8188 MiB · 100% ⇒ ⛔ 不并 GPU（准则：GPU 忙就等它自己 exit）。

**⚠ 本节的诚实边界**：我只证了「**原样写法**恒 ≥1」，⛔ **没有**跑「把链杀掉再看它是否仍报活」那一步
（⛔ 杀在飞训练进程 = 破坏性，不在授权面内）。⇒ 结论强度 = 「**已实测自匹配**」，⛔ 不是「已实测它会在链死时误报」。


### §6-bis ✅ 差集复核（2026-10-15 02:36:23 +0800）—— 把「16 / 4」从**沿用口径**升级为**本次实测**

⚠ §6 原写法只复述了 09-25 的「16 个 · 4 看」，⛔ **没做差集**。本笔补上 —— **逐文件数**「python 命令行数」与「守卫行数（`&&` / `||` / `if errorlevel`）」：

| 口径 | 读数 |
|---|---|
| 仓根 `*.bat` | **16** |
| 看 `errorlevel` | **4**（`auto_run` · `backup_task` · `mairui_task` · `watchdog`）|
| ⛔ 不看 | **12** |
| ⭐ 其中**含 python 命令行且守卫行 = 0** 的 | **10** 个 |
| ⭐⭐ **退出码结构性无人读的 python 调用** | **19** 条（`evening_collect` 一个就占 **6** 条）|

⇒ ⭐ 结论强度**上升**：不再是「12 个 `.bat` 不看 errorlevel」（弱：也许是它们本来就没调东西），
而是「**19 条 python 调用的退出码在 `cmd` 层结构上无法被读到**」—— 这是**数出来的**，⛔ 不是抄的。
⚠ 仍**未核**：这 19 条是「**无人读**」还是「**有人读 `backup_log.txt`**」—— ⛔ 我没量有没有人或程序在读那些 log。
