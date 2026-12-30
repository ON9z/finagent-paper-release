# EV-A7 —— `#72` / `A7` 真实现状逐项复算（独立核验分片）

**核验时间**：2026-09-25 11:3x–11:5x（本机 <HOSTNAME>）
**工作目录**：`C:/Users/<USER>\finagent`
**方式**：全部数字**本分片现场跑出来**（准则 02：不转述任何他人/上一轮数字）
**只读声明**：本分片未改任何生产文件；唯一写入 = 本文件。未做任何 git 写操作。
⚠ 但我**跑过**两个 `_` 前缀的预备件脚本（`_verify_watchdog_72.py` 只写 `%TEMP%`；`_patch_watchdog_72.py` 无 `--apply`，只写预备件）——见 §1.9、§1.10。

---

## 0. 一句话结论（先给判）

⭐ **`#72` 不是「纯接线缺口 / 只差一句点名」。** 真实情形是**两条不同粒度的路线被混为一谈**：

- **窄路线**（= 账本 `:162` / `HANDOFF §5` / `decision-sheet:303`）：只把 `watchdog.bat` 的 4 处 `timeout.exe` 换成 `watchdog_ctl pace/budget`。这条路**确实已经 100% 备好且自证过**（我实跑 23/23 PASS，含「已知坏版本必须变红」）。
- **宽路线**（= `fix-plan-guardian.md §8.6` 逐字 / `fix-plan-72-stage2-checklist.md` A–F / 记忆 `finagent-a7-guardian-landing-state`）：`§8.6` 原文是「A7 的剩余 = §8.2 的第 2 阶段（**`watchdog.bat` 接线 + 上述各项**），且**必须一次性完成**」。「上述各项」= §8.3 的 socket 层（D1/D2/D3）+ §8.4（两个预算写清）+ §4 第 2–7 步（probe 退出码 3 / `.runtime_state.json` / `_daemon_frozen` 的 `grace_until` / `get_liveness` 口径统一）。

⇒ **两条路线不是互斥，是「第 1 阶段 vs 第 2 阶段」，而阶段 2 里窄路线只占 1 项（E）。**
⇒ 所以准确说法是：**「E 那一项只差点名；整个 #72 还差 7 项改动 + 1 个设计决定」**。
⇒ 账本 `:162` 与 `HANDOFF §5` 的错误性质**不是「事实错」，是「口径窄了一档」** —— 它们把 §8.6 的「+ 上述各项」丢了。详见 §5。

---

## 1. 逐条命令 + 实测输出

### 1.1 两份计划的真实关系（问题 1）

命令（读文件头，不看转述）：

```bash
sed -n '1,60p' scripts/watchdog_ctl.py
sed -n '1,90p' scripts/_patch_watchdog_72.py
sed -n '1,45p' scripts/_verify_watchdog_72.py
sed -n '145,190p' docs/fix-plan-guardian.md      # §8.1–§8.6
sed -n '92,112p'  docs/fix-plan-guardian.md      # §4 落地顺序
```

**实测（原文摘录，逐字）**：

| 出处 | 逐字 |
|---|---|
| `watchdog_ctl.py` docstring | 「本文件提供两件事，并且**必须先于任何其他守护改动落地**（§4 硬约束第 1 条：「`budget` 必须是所有其他改动之前就活着的安全网」）」 |
| `fix-plan-guardian.md:153` §8.2 | 「§4 第 1 条要求「`budget` 必须是所有其他改动之前**活着**的安全网」。但**「活着」= 被 `.bat` 调用**，而接线**必须改 `watchdog.bat`**…**⇒ 第 1 步只完成了「落盘」，不是「生效」。**」 |
| `fix-plan-guardian.md:187` §8.6 | 「**⇒ A7 的剩余 = §8.2 的第 2 阶段（`watchdog.bat` 接线 + 上述各项），且必须一次性完成。**」 |
| `fix-plan-guardian.md:100` §4-4 | 「**`watchdog.bat` 与第 3 步同批**（新的 probe 退出码 3 对旧 .bat 无意义，会被当成"不 OK"而重启，**语义倒置**）。」 |

**⇒ 答案：同一件事的两个阶段，不是两条互斥路线。**
`watchdog_ctl.py` 那条路 = **§4 第 1 步（落盘）**；`watchdog.bat` 接线 = **§8.2 第 2 阶段的第一步**；A–F 里除 E 之外的项 = §8.2 第 2 阶段的「上述各项」。

⚠ **唯一真冲突**：窄路线说「做完 E 就完事」，§8.6 逐字要求「E **+ 上述各项**、一次性完成」。两者不可同时为真。

---

### 1.2 §一 表「现状实测」列逐行复核（问题 2）

| # | 表中「现状实测」原文 | **我的实测** | 还成立? |
|---|---|---|---|
| **A** | `grep -c "return 3"` = **0** ⇒ 不存在 | `grep -c "return 3" scripts/watchdog_probe.py` → **`0`**（我通读全文：`except→return 2` / `frozen→return 1` / `return 0`，**无 3**） | ✅ **成立** |
| **B** | `grep -rl runtime_state src/ scripts/` = **0 命中** | `grep -rl "runtime_state" src/ scripts/ \| wc -l` → **`0`** | ✅ **成立** |
| **C1** | `_daemon_frozen()` 里 `_restart_exhausted`=False、`grace`=False；全仓 `grace_until`=False | `grep -rn "grace_until" src/ scripts/ \| wc -l` → **`0`**；`_daemon_frozen`（`web_server.py:1358-1371`）**函数体逐行读过**：只有 `_running` / `last_tick` / 300s 三个判据，**无 `grace`、无 `_restart_exhausted`** | ✅ **成立，且更严重 —— 见下** |
| **C2** | `get_liveness()` 只对 `_daemon_stopped_stale` 用了 `_post_market_active()`，`_daemon_frozen` 支没有 | `web_server.py:1021-1022` 逐字：`frozen = (_daemon_frozen(inst) or (_daemon_stopped_stale(inst) and not _post_market_active()))` ⇒ **`_post_market_active()` 只挂在后半支** | ✅ **成立** |
| **D1** | `src/` 里唯一命中 = `:1657` 的**注释** ⇒ 未实现 | `grep -rn "allow_reuse_address" src/ scripts/` → **1 命中，`web_server.py:1657`**，且它落在 `_port_already_serving()` 的 **docstring 里**（逐字「HTTPServer 默认 allow_reuse_address=True →…」）。**无任何赋值语句** | ✅ **成立** |
| **D2** | `grep -rn server_close src/ scripts/` = **0 命中** | → **`0`** | ✅ **成立** |
| **D3** | `grep -c "释放旧 socket"` = **1**（还在）⚠ §8.3 记的是 `:2886` ⇒ 已漂 +187 | → **`1`**，位置 `web_server.py:3073`（`server = None  # 下次循环重建 server(释放旧 socket, 避免 bind 冲突)`）；**3073 − 2886 = 187** ✔ 漂移量逐字吻合 | ✅ **成立** |
| **E** | 新 `.bat` 的 errorlevel 分支**只有** 0/1/2 + `pacefail` ⇒ code 3 那支缺 | 见 §1.3 | ⚠ **半成立**：`code 3` 确缺，但分支不止 0/1/2+pacefail —— 还有 `trip` / `budgetfail`。见下 |
| **F** | `trading_daemon.py` 本阶段无改动 | 本项是「无改动」，我未复核（不在问题清单内） | ⬜ 未核 |

**⚠ C1 我量到的比表格写的更重（新发现，表格没有）**：

```bash
grep -rn "restart_exhausted" . --include=*.py | grep -v "^./.git/"
```

输出**只有 `trading_daemon.py` 自己**（`:301` 注释 / `:304` 初始化为 `False` / `:363` 注释 / `:375` 置 `True`）+ 两个测试把它设为 `False`。
**`src/web_server.py` 里 `restart_exhausted` 零命中**（第二通路复核：`grep -rni "exhaust" src/web_server.py` → 空）。

⇒ ⭐ **`_restart_exhausted` 是一个「有文档声明、无任何消费者」的死旗标**：
`trading_daemon.py:301` 逐字声明「预算耗尽 → `_restart_exhausted` → **liveness 持续报 frozen** → 交进程级」，
而实现这句话的地方（`_daemon_frozen` / `get_liveness`）**从未读过它** ⇒ 声明的行为**不存在**。
⇒ 这比 checklist 的措辞「耗尽后**可能**报不 frozen」更硬：**是「一定不会、因为没人读」**。

**⚠ E 行计数不准（准则：计数纪律）**：prep 的 errorlevel 分支实测有 **5 类出口**（`goto :eof` 正常路径 / `trip` / `pacefail` / `budgetfail` / `hang`+`frozen`），文档写「只有 0/1/2 + pacefail」漏了 `trip`/`budgetfail`。**结论方向不变**（缺 code 3 是真的），但**描述与实物不符**。

---

### 1.3 `watchdog.bat` 对 `watchdog_ctl` 的引用 / 四处 `timeout.exe`（问题 2 末两条）

```bash
grep -c "watchdog_ctl" watchdog.bat      # → 0
grep -n  "timeout"     watchdog.bat
```

**输出**：

```
0
52:%SystemRoot%\System32\timeout.exe /t 10 /nobreak >nul
61:echo [%date% %time:~0,5%] Web server HUNG (liveness timeout) - killing and restarting...
62:echo [%date% %time:~0,5%] Web Server HUNG ... >> "%LOG%"
82:%SystemRoot%\System32\timeout.exe /t 3 /nobreak >nul
84:%SystemRoot%\System32\timeout.exe /t 10 /nobreak >nul
87:%SystemRoot%\System32\timeout.exe /t 60 /nobreak >nul
```

⇒ **引用 = 0 ✔；调用点 4 处 = `:52, :82, :84, :87` ✔ 与账本逐字吻合。**
⚠ 注意 `:61/:62` 也命中 `timeout` 但那是**字面词 "liveness timeout"**，不是调用点 —— 账本给的 `:52,82,84,87` **正确地排除了它们** ✔（这一条账本是对的）。

**`scripts/_watchdog_bat_v2.bat.prep` 有无 `code 3` 分支**：见 §1.4 的 diff 全文 —— **无**。prep 最高只判到 `errorlevel 2 goto hang` / `errorlevel 1 goto frozen`（`watchdog.bat:44-45` 原样保留），**没有 `if errorlevel 3` 或等价避让支**。

---

### 1.4 `watchdog.bat` vs `_watchdog_bat_v2.bat.prep` 的差异（问题 3）

```bash
diff -u watchdog.bat scripts/_watchdog_bat_v2.bat.prep
```

**sha256 / 体量（现场算）**：

| 文件 | sha256(前 16) | 字节 | 行 | 非 ASCII |
|---|---|---|---|---|
| `watchdog.bat`（现役） | `6fa6dbb1f8506a18` | 4091 | 88 | **0** |
| `scripts/_watchdog_bat_v2.bat.prep` | `05ba9da1ddf55db6` | 7625 | 160 | **0** |

**diff 归类（预备件相对现役件）**：

**多了什么（+76 行）**
1. `set CTL=C:/Users/<USER>\finagent\scripts\watchdog_ctl.py`（1 行）
2. `:down` 里新增 `call :prestart`（在 `start /min` **之前**）
3. `:killrestart` 里新增 `call :prestart` + 2 行说明注释（**在 taskkill 之前**）
4. 尾部一整个子程序块（约 +70 行）：`:prestart`（`for /f "tokens=1,2"` 取 `ALLOW`/`BACKOFF <sec>`/`TRIP`）、`:budget_backoff`、`:pace`、`:trip`、`:pacefail`、`:budgetfail`
5. 三条停止路径用 **`exit 1`**（⛔ 不是 `exit /b 1`），注释里写明理由（`exit /b` 只弹 `call` 帧 ⇒ 热循环原样回来）

**缺了什么（−4 行）**
- `:52 / :82 / :84 / :87` 四处 `%SystemRoot%\System32\timeout.exe /t N /nobreak >nul` **被替换**为 `call :pace N`（对应 diff 的 4 个 `replace` opcode）——**净删 4 行**。

**❌ 两者都缺（= 这 4 行 diff 之外，两份 .bat 都没有的东西）**
- **没有 `code 3` 分支** ⇒ 与 §1.2-E 一致。
- ⚠ **两份 .bat 都没有把 `runtime_state` / 盘后避让告诉 watchdog** ⇒ A/B 落地后必须同批改，否则 `if errorlevel 2 goto hang` 会把 3 读成「挂起」并杀进程（`fix-plan-guardian.md:100` + 账本 `:3406` 逐字警告）。

**"4×pace / 2×prestart" 的口径核对**：
`_verify_watchdog_72.py` 现场打印 `call :pace = 5 且 call :prestart = 2`。
⇒ **call site = 5 个 pace**（4 个替换点 + `:budget_backoff` 里 1 个 `call :pace %_BSEC%`），**2 个 prestart**。
⇒ checklist §一 表 E 行写「4×`pace` + 2×`prestart`」、§5.2 批 A 写「pace×5 + prestart×2」——**两个数都对，是两套口径**（4 = 替换点，5 = 调用点）。不算错，但**同一份文档里两处不同数**，复核者会歧义（同族教训：`work-style-citation-needs-symbol-not-line`）。

**可复现性（强证据）**：我现场重跑派生器并逐字节比对：

```bash
python scripts/_patch_watchdog_72.py --out /tmp/derived.bat
#  改前 sha256 6fa6dbb1f8506a18f5565e171b16b6aba7c116877b6061ffaa1671bbfe0dfee9  (88 行, 4091 B)
#  改后 sha256 05ba9da1ddf55db643c40ca345e84fd20d08ecf3ff95875b8be49781522b5b5f  (160 行, 7625 B)
cmp /tmp/derived.bat scripts/_watchdog_bat_v2.bat.prep  →  IDENTICAL to prep
```

⇒ ✅ **预备件可由派生器逐字节重建**（真耐久产物 = 派生器，不是那份 `.txt`/`.prep`）✔
⇒ ✅ **生产 `watchdog.bat` 未被触碰**：其现场 sha256 = `6fa6dbb1…` = 派生器记录的「改前」值 ✔
⇒ ✅ `EXPECT_APPLIED_SHA256`（`_patch_watchdog_72.py:92`）= `05ba9da1…` = prep 实测值 ✔（改后闸门数对得上）

---

### 1.5 `_patch_watchdog_72.py` 到底做什么 / 被打断会留下什么（问题 4 下半）

**读码实测（`_patch_watchdog_72.py:265-283`）**：

```python
    if a.apply:
        running = watchdog_running()
        if running:
            print("⛔ 拒绝 --apply：检测到 watchdog 正在运行：")
            ...
            return 2
        if after != EXPECT_APPLIED_SHA256:
            print("⛔ 拒绝 --apply：改后 sha256 与 EXPECT_APPLIED_SHA256 不符（内容漂了）")
            return 3
        SRC.write_bytes(out_text.encode("ascii"))
        print("✅ 已覆盖 %s（回退 = git checkout -- watchdog.bat）" % SRC)
        return 0
```

**逐条判定**：

| 问 | 实测答案 |
|---|---|
| 是不是「原地改生产文件」？ | ⚠ **`--apply` 时是**（`SRC.write_bytes` 直接覆盖 `watchdog.bat`）。**默认（无 `--apply`）不是** —— 只写预备件。 |
| 有备份吗？ | ⛔ **没有**。**无 `.bak`、无 `shutil.copy`、无 tmp+`os.replace`** ⇒ **非原子写**（先截断再写）。 |
| 回退是什么？ | 只有 **`git checkout -- watchdog.bat`**（脚本自己打印的）。✅ **独立核过可行**：`git rev-parse --is-inside-work-tree` → `true`；`git ls-files --error-unmatch watchdog.bat` → 命中（**tracked**）；`git status --porcelain watchdog.bat` → **空（clean）** ⇒ HEAD 版可恢复 ✔ |
| ⚠ 前提 | 回退**依赖 git 可用且 HEAD 仍是 `6fa6dbb1…`**。若在窗口内又有人提交了 `watchdog.bat`，`git checkout` 会退到**那个**版本，不是改前版。（本分片未做任何 git 写操作，只读核） |
| **被打断在任意一点留下什么？**（准则 03） | ⛔ **最坏形态 = `watchdog.bat` 被截断/半写。** 因为 `write_bytes` 非原子：在「已截断、未写完」之间崩溃/断电 ⇒ 文件残缺且**无备份可自动还原**。而 `watchdog.bat` **正被 PID 22728 执行中** —— cmd.exe 按字节偏移重读 `.bat`，读到半写的字节会**跳进垃圾**（`_verify_watchdog_72.py` 的 [G] 断言把这条**造出来过**，不是转述）。 |
| 有闸门挡住这个吗？ | ⚠ **有，但只挡「已跑起来」的情形**：`watchdog_running()` 用 PowerShell `Get-CimInstance … CommandLine -like '*watchdog.bat*'` 判在跑 ⇒ 在跑就 `return 2` 拒绝 ✔（**先查后写**，顺序正确）。`PowerShell` 查不出来时返回 `["<查不出来: …>"]`（**truthy**）⇒ 也是拒绝 = **fail-closed** ✔ |
| ⚠ 闸门的残余风险（**未核**） | ① **TOCTOU**：查完到写完之间有窗口，"刚好在那一刻被计划任务拉起"未被排除（我没有实测这个窗口的长度）。② 判据是**命令行**而不是心跳 —— 脚本自己的注释说这是故意的（准则 16：命令行是直接量，心跳是代理量）✔ 这一点它做对了。 |

⇒ **结论**：`--apply` 的**危险面是真实存在的**（非原子 + 无备份），回退只有 git 一条路；但**默认路径安全**，且闸门方向正确（fail-closed、先查后写）。
⇒ ⭐ **建议（留给队长，我不改）**：`--apply` 前先手抄一份 `watchdog.bat.bak-<ts>`（把它变成原子 + 可回退），或改成 tmp + `os.replace`。**这条不在 checklist 的 8 项里** —— 是本次复核新发现的第 10 项。

---

### 1.6 §四 窗口数字（问题 4 上半，逐字抄回）

`docs/fix-plan-72-stage2-checklist.md` §四 原文：

```
无看护空窗（disable 计划任务 → taskkill → apply → 静态复验 → 起新实例）≈ <10 秒
确认 + 回退余量 ≈ 70 秒   ⇒ 建议预留 3 分钟，硬上界 5 分钟（= 计划任务周期）
⛔ web_server 全程不受影响（watchdog 不拥有它，8888 不会断）
⚠ 限界：「新内容【生效】」在窗口内无法直接证实 —— 只有下一次真实重启、
   watchdog_ctl.py budget 被调用、.watchdog_state.json 出现时才算
```

**我独立核到的**：
- ✅ **「5 分钟 = 计划任务周期」成立**：`schtasks /query /tn FinAgent_Watchdog /v` 实测 `重复: 每: 0 小时， 5 分钟`（`重复: 截止: 持续时间: 87600 小时`，起点 2026/8/24 22:41:40，`计划类型: 一次性, 分钟`）。
- ✅ **`web_server` 不受影响**：PID 22728（`cmd /c watchdog.bat __hidden__`）是 PID 42044（`python -m src.web_server`）的**父进程**；watchdog 只 `start`/`taskkill` 它，**不持有 socket** ⇒ 8888 不会因 watchdog 停机而断 ✔
- ⛔ **未核**：`<10 秒` / `70 秒` 这两个数 —— 我**没有**做停机窗口演练（会动生产）。**原样转述 = 未核**。

⚠ **我现场发现的一条与窗口直接相关的机制（checklist/HANDOFF 都没写）**：
`watchdog.bat:27-33` 的单实例闸门是**心跳年龄**判据：

```bat
for /f ... ('powershell ... [int]((Get-Date) - (Get-Item '%LOCK%').LastWriteTime).TotalSeconds ...') do set _AGE=%%A
if %_AGE% LSS 180 exit /b 0
```

而计划任务**每 5 分钟（=300s > 180s）**就拉起一次 `watchdog_hidden.vbs`。
⇒ **读码推断（⚠ 未实测）**：`:trip` / `:pacefail` / `:budgetfail` 的 `exit 1` 只让**本次** watchdog 退出；`exit` 后心跳停更 ⇒ 180s 后 `.watchdog.lock` 年龄过期 ⇒ **下一次 5 分钟 tick 会拉起一个全新 watchdog**。
⇒ 也就是说 **`watchdog_ctl.py` 文档里写的「TRIP（watchdog 应整体退出、**交人工**）」与 prep 注释「`To recover: watchdog_ctl.py reset`」在**当前调度下不成立** —— 它会在 ≤5–10 分钟内被 OS 自动重启**。**（而 `.watchdog_state.json` 的重启时刻是 600s 滑窗，窗口一过预算自然回到 ALLOW。）
⇒ ⚠ **这条我只读了码，没造样本喂它**（准则 10）⇒ **标「未核/推断」**，不作结论。若成立，它是**第 11 项**：TRIP 的语义需要与计划任务周期一起定义。

---

### 1.7 PID 22728（问题 5）

```bash
tasklist /FI "PID eq 22728"
wmic process where "ProcessId=22728" get ProcessId,ParentProcessId,CommandLine
```

**输出**：

```
映像名称        PID           会话名      会话#      内存使用
cmd.exe         22728         Console     1          3,344 K

CommandLine="C:\Windows\System32\cmd.exe" /c C:/Users/<USER>\finagent\watchdog.bat __hidden__
ParentProcessId=14896
ProcessId=22728
```

**另一条通路复核（✅ 双向都指向同一答案）**：

```
<HOSTNAME>,"C:\Windows\System32\cmd.exe" /c ...\watchdog.bat __hidden__,14896,22728
<HOSTNAME>,"...\Python311\python.exe"  -m src.web_server,22728,42044
```

⇒ ✅ **PID 22728 **就是** `watchdog.bat` 本体**（`__hidden__` 参数 = 它跳过了自隐藏重启那一支，说明它是由 `watchdog_hidden.vbs` 拉起的）；它**是 `web_server`(42044) 的父进程**。
⇒ ✅ **HANDOFF §5 第 1 条「停 watchdog PID `22728`」的 PID 是对的** —— 我复核通过。
⚠ **但 HANDOFF §4「进程与窗口」表里 `web_server` pid `42044` 也 ✔ 对**（实测一致），且 §4 表**没有列 watchdog 22728**（它在 §5）。不算错，只提示：只看 §4 会找不到要停谁。
✅ **心跳佐证**：`.watchdog.lock` mtime = `2026-09-25 11:39:30`，当时 now = `11:40:01` ⇒ 年龄 31s < 180s ⇒ 与「22728 活着」一致 ✔

---

### 1.8 两个测试文件 collect/pass（问题 6）

```bash
python -m pytest tests/test_watchdog_budget.py  -q --no-header   # → 16 passed in 4.57s
python -m pytest tests/test_watchdog_liveness.py -q --no-header  # →  9 passed in 0.13s
python -m pytest tests/test_watchdog_budget.py  --collect-only -q # → 16 tests collected
python -m pytest tests/test_watchdog_liveness.py --collect-only -q # →  9 tests collected
```

| 文件 | collect | pass |
|---|---|---|
| `tests/test_watchdog_budget.py` | **16** | **16** |
| `tests/test_watchdog_liveness.py` | **9** | **9** |
| 合计（两文件同跑） | **25** | **25 passed in 3.84s** |

⇒ ✅ 账本 `:162` 写的「`tests/test_watchdog_budget.py`（16 passed）」**逐字吻合** ✔

---

### 1.9 ⭐ 预备件自证（我实跑，这是最强的一条证据）

```bash
python -X utf8 scripts/_verify_watchdog_72.py
# → 共 23 条断言：PASS 23 / FAIL 0      EXIT: 0
```

关键几条（**含双向夹逼与已知坏版本变红**，准则 05/10）：

```
[PASS] 已知坏版本上同一条判据**变红**     坏版本 timeout 调用点=4 pace=0 prestart=0
[PASS] ⚠ grep `timeout.exe` 会假红（注释里有这个词）   裸 grep=1 / 调用点=0
[A] [PASS] rc == 1（停机）  /  没杀进程、没起服务    kills=0 launched=0
[B] [PASS] ⭐ TRIP 时**没杀也没起**（预算在 kill 之前）  kills=0 launched=0
[C] [PASS] ⭐ 反证：killer 与 server 在这条里**确实会**≥1  kills=1 launched=1
[D] [PASS] rc == 1 且打了 fail-closed   /  没杀也没起   kills=0 launched=0
[F] [PASS] :down 那条重启路径也吃预算（2 条路径都覆盖）
[E] [PASS] 坏版本 6s 内 probe 轮数 >> 1（健康节拍应为 0~1）  probe=79 次/6s
[G] [PASS] 运行中编辑 ⇒ cmd.exe 执行了新字节里的字面片段   实执行的片段=["'xxxx' 不是内部或外部命令…"]
[G] [PASS] ⭐ 反证：不编辑时同一条判据**不出现**   命中='无'
```

**安全边界（脚本自己声明 + 我读码确认）**：只写 `%TEMP%`；把 `taskkill`/`py-spy`/`src.web_server`/`wscript`/真 `LOCK`/真 `PROBE`/真 `CTL` 全部换成无害替身。
**⇒ 我跑它没有触碰生产**（这也是我敢跑的理由）。

⇒ ⭐ **「E 那一项」（窄路线）确实是自证过的成品**：`watchdog_ctl.py` 有单元测试（16），`.bat` 接线有端到端喂靶（23 断言，含已知坏版本双测）。
⚠ **但这只覆盖窄路线** —— **它一条断言都没碰 `web_server.py` / `watchdog_probe.py` / `runtime_state`**（因为 E 本来就不含它们）。

---

### 1.10 盘中/盘后避让相关的两条旁证

```bash
grep -n "_t(15, 0)" src/web_server.py   # → 1411: return _t(15, 0) <= now.time() <= _t(16, 0)
grep -n "_post_market_running" src/web_server.py
python -X utf8 scripts/watchdog_ctl.py status
```

- ✅ checklist §5.3 说「兜底硬窗口只到 16:00（`web_server.py:1411`）」→ **实测 `:1411` 逐字吻合** ✔（`def _post_market_active` 在 `:1401`）
- ✅ **B 项（`.runtime_state.json`）为什么必须存在**：`_post_market_running` 是 **`web_server.py:1394` 的进程内全局**（`:2237` 置真 / `:3034` 复位），**从不落盘** ⇒ **独立进程 `watchdog_probe.py` 无法读到它** ⇒ 盘后避让确实需要新介质 ✔（B 成立）
- `watchdog_ctl.py status`（只读）实测：

```json
{"state_path": "…\\.watchdog_state.json", "state_exists": true, "count_in_window": 0,
 "window_sec": 600.0, "max_restarts": 6, "remaining_allow": 6,
 "last_budget": {"at": "2026-09-24 23:27:31", "decision": "RESET"}}
```

⇒ `.watchdog_state.json` **已存在**（105 B, mtime 09-24 23:27），是**别人**执行过 `reset` 留下的（`decision: RESET`）。⚠ **即在窄路线接线前，就有 agent 跑过 `watchdog_ctl.py reset`** —— 未造成生产影响（无非原子写风险之外的行为），但**这是「写了状态文件却没接线」的状态**（准则 09 同族）。**未核**它是谁跑的。

- 日志旁证（`watchdog.log` tail，**只读**）：`09-21 17:29/17:30/17:32/17:33/17:35` 有 5 次 restart（**2 分钟间隔** ⇒ 热转形态）；`09-25 02:03` / `09-25 08:00` 各一次。⇒ 与「无预算节拍会退化成热重启」一致，但 ⚠ **这是日志不是结果**，且**我未做因果归因**。

---

## 2. ⚠ 未核清单（凡我没实测的，一律标出）

| # | 未核项 | 为什么没核 | 谁该在何时核 |
|---|---|---|---|
| U1 | §四 的 `<10 秒` / `70 秒` 窗口数 | 需真停机演练（动生产） | 执行窗口前，由执行者实测 |
| U2 | **TRIP 会被 5 分钟计划任务自动重启**（§1.6） | 只读码，**没造样本喂它**（准则 10） | 想采用 TRIP 语义前，拿喂靶造一次 |
| U3 | `_patch_watchdog_72.py --apply` 的 **TOCTOU 窗口长度** | 需造竞态 | 若要把 `--apply` 用于生产，先量 |
| U4 | `.watchdog_state.json` 的 `RESET`（09-24 23:27）**是谁跑的** | 未查会话/日志 | 队长若关心状态文件被谁碰过 |
| U5 | checklist §一 表 **F 行**（`trading_daemon.py` 本阶段无改动） | 不在问题清单内 | — |
| U6 | `_verify_watchdog_72.py` 是否覆盖**真实** `watchdog_ctl.py budget` 阶梯 | 它自己声明「只验证控制流；预算阶梯由 `test_watchdog_budget.py` 覆盖」 | 已由 16 条单测覆盖，**可接受** |
| U7 | `HANDOFF §5 第 1 条`的「一句话点名」是否**充分** | 见 §5 —— 这是**判决**不是未核 | — |
| U8 | 账本 `:3406-3407` 与账本 `:162` 的**自相矛盾**是否已有人发现 | 我未搜全部 DIGEST | 队长 |

---

## 3. ⭐ 转述方（账本 / HANDOFF）错在哪

### 3.1 账本 `docs/backlog-master-20260917.md:162`（A7 行）

**它写**：「⇒ ⭐ **`#72` 是【纯接线缺口】**：`scripts/watchdog_ctl.py`（9469 B）与 `tests/test_watchdog_budget.py`（16 passed）**都已就绪，而 `watchdog.bat` 对 `watchdog_ctl` 的引用实测 = 0**，四处 `timeout.exe`（`:52,82,84,87`）原样还在 ⇒ 工具+测试齐备、无人调用（准则 09）。」

**核对结果**：**每一个「实测」数字都对**（9469 B ✔ / 16 passed ✔ / 引用=0 ✔ / `:52,82,84,87` ✔）。
**⇒ 错的是【口径】，不是【数字】**：
- ⛔ **把 §8.6 的「`watchdog.bat` 接线 **+ 上述各项**」里的「+ 上述各项」丢了**，只剩前半 ⇒ 由「§8.2 第 2 阶段」窄化成「接一根线」。
- ⛔ 因此「纯接线缺口」这个**定性词**不成立：缺口是 **1 项接线（已备好）+ 7 项改动（未做，其中 D1+D2 被方案自称「最高风险耦合」）+ 1 个设计决定（退出码 3 要不要做）**。
- ⛔ 它引「准则 09（接线≠生效）」来支持「纯接线缺口」——**引反了**：准则 09 说的正是「接线 ≠ 生效」，而这里**连线都没接、且线之外还有东西**；用准则 09 得当的话，结论应是「**不止接线**」。

### 3.2 ⚠ 账本**自己**在 `:3406-3407` 说了相反的话（**同一份文件内自相矛盾**）

```
3406:- 同理 **probe 退出码 3**：旧 `.bat` 的 `if errorlevel 2 goto hang` 会把它读成「挂起」⇒ **杀进程**，与「盘后避让」**语义完全倒置**。
3407:- **⇒ `(h)` liveness 诚实化 与 `.runtime_state.json`+退出码 3，都被「budget 接进 `.bat`」硬门控，而后者被「`watchdog.bat` 在跑」硬门控。**
```

⇒ 账本在 `:3407` **逐字承认** `(h)` / `.runtime_state.json` / 退出码 3 都是 `#72` 的一部分（被同一窗口门控），却在 `:162` 把 `#72` 说成「只剩接线」。**⇒ 两处必须择一为准。以 §8.6 逐字 + `:3407` 为准 ⇒ `:162` 该改。**

### 3.3 `docs/HANDOFF.md` §5 第 1 条

**它写**：「`A7`/`#72` 接线 | 一句**点名**：「停 watchdog PID `22728` → 改 `watchdog.bat` → 起」。⚠ `watchdog_ctl.py` + 测试 + `scripts/_watchdog_bat_v2.bat.prep` **都是成品**，**只差这一句**」

**核对结果**：
- ✅ **PID `22728` 正确**（§1.7 双通路复核）
- ✅ 「`watchdog_ctl.py` + 测试 + `.prep` 都是成品」**正确**（§1.8/§1.9）
- ✅ 「改 `watchdog.bat` 前必须先停 watchdog」**正确且必要**（§1.5 的 [G] 实证）
- ⛔ **「只差这一句」不成立** —— 它描述的**只是 E 那一项**（窄路线）。按 §8.6/`fix-plan-72-stage2-checklist` §一，同一窗口里还有 A/B/C1/C2/D1/D2/D3，且 §三 明写「**退出码 3 要不要做是设计决定，需用户定**」⇒ **「只差点名」与「还需一个设计决定」不可同时为真**。
- ⛔ **它有「半个修复」的风险**（准则 17）：若用户照 §5 点名「改 `watchdog.bat` 起」，**只换 `.bat` 不落 A/B/C** —— prep 本身**不含 code 3 分支**，所以**不会立刻语义倒置**（这一点 prep 是安全的：它没接一个不存在的退出码）；但**盘后中途被杀的老问题（09-15 15:46 `sim_daily_snapshots=0`）一点没修**，而交接文件会给人「#72 done」的印象。

### 3.4 `docs/decision-sheet-20260924.md:303`

**它写**：「**`#72` 接线** | 四处 `timeout.exe` → `watchdog_ctl pace N` + `budget` 门 + `:pacefail`（⚠ **设计与 CLI 已 smoke 过**，见 `A78`）」

⇒ ⚠ **与 §5/HANDOFF **同口径**（窄）**，且它**自己**在 `:300` 把 `D1` 直接等同于 `#72`（「`D1` = **`#72`**」）—— ⚠ **这一句与 `fix-plan-72-stage2-checklist.md` §一 冲突**（那里 `D1` = `allow_reuse_address=False`，是 `#72` 的**第 8 项之一**，不是全部）。**⇒ 三份文档三个口径**，这是本次复核认为**最该先统一**的一件事。

### 3.5 `docs/fix-plan-72-stage2-checklist.md`（相对最准，但两处要修）

- ✅ **§一 表的「现状实测」列 9 行，我复核下来 8 行成立、1 行（E）描述不全**（把 `trip`/`budgetfail` 漏了）⇒ **该表是可信的**（这条很重要：**不要因为账本错就否定它**）
- ⛔ **§一 说「8 项（A–F）」但表里有 9 行**（A/B/C1/C2/D1/D2/D3/E/F）——`F` 是「无改动」行 ⇒ 「8 项」= 可改动项数。**口径可辩，但表头与行数不一致**（计数纪律）
- ⛔ **§三 的设计决定（退出码 3）现在仍是【未决】**：我搜遍 `docs/` 未找到裁决记录（`grep` 退出码 3 / 避让 → 只命中账本 `:3406` 的**风险陈述**，**无裁决**）⇒ ⚠ **它不是「已有事实」，不能默认做或不做**
- ✅ **§5.5 拒绝做 ⑩ 的理由（「probe 现在没有 3，加了就是一条永远不成立的分支 = 死代码且注释会说谎」）我复核成立**：probe 实测无 3 ✔，prep 实测无 3 分支 ✔ ⇒ **两处一致，是自觉的默认拒绝，不是遗漏** ✔

---

## 4. 供队长用的最短判

```
#72 = 窄路线(E, 已成品+已自证) + 宽路线(A/B/C1/C2/D1/D2/D3) + 设计决定(退出码 3)
       ↑ 只差点名              ↑ 7 项未做, D1+D2 自称最高风险耦合        ↑ 未决
```

1. **若只做窄路线** ⇒ 可以说「E 接线完成」，⛔ **不能说「#72 完成」**；盘后被杀问题**一点没修**，且 `_restart_exhausted` 死旗标仍在。
2. **若做宽路线** ⇒ 必须在**同一个 watchdog 停机窗口**内 all-or-nothing（`§8.2` 硬警告：单独落 `(h)` ⇒ probe 0→1 ⇒ `_DAEMON_SPAWN_FAILS` 随进程死亡归零 ⇒ **无界 kill 风暴**）。⚠ 且**先要那个设计决定**。
3. ⭐ **账本 `:162` 与 `HANDOFF §5` 应予订正**（口径，非数字），依据 = 同文件 `:3407` + `§8.6` 逐字。

---

## 5. 本次复核产出的、**两边文档都没有**的 3 条

| # | 新发现 | 强度 |
|---|---|---|
| N1 | **`_restart_exhausted` 是有文档声明、**零消费者**的死旗标**（`web_server.py` 里 `exhaust` 零命中）⇒ `trading_daemon.py:301` 声明的「liveness 持续报 frozen」**从未实现** | **实测**（两通路 grep + 读码） |
| N2 | **`_patch_watchdog_72.py --apply` 非原子 + 无备份**，回退只有 `git checkout`；被打断在最坏点会留下**半写的 `watchdog.bat`**，而它正被 22728 执行 | **读码实测**（+ 回退可行性已核） |
| N3 | **计划任务每 5 分钟拉起 watchdog，而单实例闸门是 180s 心跳年龄** ⇒ `:trip`/`:pacefail`/`:budgetfail` 的「交人工」语义**可能被 OS 自动撤销** | ⚠ **读码推断，未喂样本**（U2） |

---

*本文件由独立核验分片 `EV-A7` 生成，2026-09-25 11:5x。所有数字为本机现场实测；未核项已在 §2 逐条标出。本分片未修改任何生产文件，未执行任何 git 写操作。*
