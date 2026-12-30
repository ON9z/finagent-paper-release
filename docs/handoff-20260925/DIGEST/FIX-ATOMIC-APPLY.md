# FIX-ATOMIC-APPLY —— `_patch_watchdog_72.py --apply` 改成原子写

- 授权范围（队长派单）：**只改** `scripts/_patch_watchdog_72.py`；报告落 `docs/handoff-20260925/DIGEST/FIX-ATOMIC-APPLY.md`。
- 改后文件：`scripts/_patch_watchdog_72.py`（335 行，sha256 `1fef06c37f6ff4762e469e4a5fb13b03ff6fbabe98e97dbad5f48a4a9fcb734a`）
- diff 体量：**+43 / -1**（`git diff --stat`，只动这一个文件）
- ⛔ 未做：git 写操作 · 未运行 `--apply` 改真文件 · 未启停进程 · 未碰 `watchdog.bat`
- 真 `watchdog.bat` 改前改后 **`6fa6dbb1f8506a18f5565e171b16b6aba7c116877b6061ffaa1671bbfe0dfee9`**（逐字节未变，§3[6] 实测）
- ✅ **复用结论（第二轮派单）**：本仓**没有**任何「按字节写」的原子写实现可复用（4 处 `os.replace` 全是 `json.dump` 绑定，**逐条读过**，见 §2.2）⇒ 自写；并**按仓库既有约定**定了 tmp 名（见 §2.2 末 + §3[2b]）。
- ✅ **已落库（收尾时实测，非我所为）**：另一分片已把它提交为 **`286395e`**「fix(watchdog/72): --apply 改成原子写 + 补持久回归锁（含变异体自证）」，**文件清单恰好两项** = `scripts/_patch_watchdog_72.py` + `tests/test_patch_watchdog_72_atomic.py`（⛔ **未**卷走 `watchdog.bat`、未卷走别人的在飞工作）。
  核对：`git show HEAD:scripts/_patch_watchdog_72.py | sha256sum` = **`1fef06c3…`** = 本报告 §2 记录的就是这份（即 `.tmp<pid>` 版）；`git show HEAD:watchdog.bat` = **`6fa6dbb1…`**（原样）；`git diff HEAD -- scripts/ tests/ watchdog.bat` 为空 ⇒ 工作区与 HEAD 一致。

---

## 0. 先读它自己声明的规矩（派单要求 1）—— 逐字抄

读的是文件头 docstring（`scripts/_patch_watchdog_72.py:1-78`）与 `--apply` 分支内的既有注释。**没有与本任务冲突的条文**，因此没有停下来报你。

`_patch_watchdog_72.py:21-25`（默认拒绝 + 闸门）逐字：

> ⚠ 本文件**默认只写预备件**（`scripts/_watchdog_bat_v2.bat.txt`），⛔ 不动 `watchdog.bat`。
> 要真正落地必须显式 `--apply`，而 `--apply` 自带「watchdog 在跑就拒绝」的闸门
> （理由见 `docs/fix-plan-guardian.md` §4「部署机制（强制）」：改 watchdog.bat 前必须
> 先停 watchdog —— cmd.exe 按字节偏移重读 .bat，边跑边改会跳进垃圾；该危害已实测复现，
> 见同目录 `_verify_watchdog_72.py` 的说明头）。

`_patch_watchdog_72.py:57-61`（用法）逐字：

> ```
> python scripts/_patch_watchdog_72.py                  # 只写预备件（默认，安全）
> python scripts/_patch_watchdog_72.py --out <path>     # 写到别处
> python scripts/_patch_watchdog_72.py --apply          # ⚠ 真正覆盖 watchdog.bat（有闸门）
> ```

`_patch_watchdog_72.py:309`（闸门顺序，改后行号；改前在 `:267`）逐字：

> `    # ── --apply 的闸门：先查，**再写**（顺序反了就会"写完才被拒"）──`

`_patch_watchdog_72.py:207-208`（判据观）逐字：

> `    # 自证：调用点计数 + 非 ASCII。⚠ 只 grep `timeout.exe` 会假红 —— 新版本的注释里`
> `    # 有这个词（grep 命中 != 代码存在）。判据必须落在**调用路径**上。`

**判读**：这三条合起来 = ① 默认不落地；② `--apply` 有前置闸门且**先查后写**；③ 判据要落在**调用路径**上。我只把「写」这一动作换成原子写，**闸门、顺序、默认拒绝、CLI、文案一字未动**。原文 §21-25 自己就点名了「边跑边改会跳进垃圾」——这正是本任务要修的那个危害，方向一致，不冲突。

⚠ 顺带记一笔：`_patch_watchdog_72.py:324` 的提示语「回退 = git checkout -- watchdog.bat」在换成 `os.replace` 后**依然成立**（`git checkout` 会重建目标文件，与是否原子写无关）⇒ 按派单要求 4「不要改文案」，**未动**。

---

## 1. 判因（改之前先量）

改前 `grep -n "write_bytes\|os.replace\|tmp" scripts/_patch_watchdog_72.py` 原样输出：

```
281:        SRC.write_bytes(out_text.encode("ascii"))
286:    target.write_bytes(out_text.encode("ascii"))
```

**读出来的三件事**：
1. `os.replace` **0 命中**、`tmp` **0 命中** ⇒ 没有任何原子写/暂存路径。
2. `:281` 是 `--apply` 的写点，**直接覆写生产文件** `watchdog.bat`（`SRC`，`:88`）。
3. `pathlib.Path.write_bytes` = `open(mode="wb")`（**先截断**）+ 写入 ⇒ 「已截断、未写完」之间存在**真实的中间态**，而这个中间态**正落在被 PID 22728 按字节偏移重读的文件上**。

主因定位：**故障面不是「写错了内容」，而是「写这个动作本身不是全有或全无」**（派单判据：被打断在任意一点 ⇒ 原状或新态，无中间态）。所以修的是写动作的**形状**，不是它的输入。

---

## 2. 逐项改动（文件:行 + 为什么）

| # | 位置 | 改动 | 为什么 |
|---|------|------|--------|
| 1 | `scripts/_patch_watchdog_72.py:83` | 新增 `import os` | `atomic_write_bytes` 需要 `os.getpid/os.fsync/os.replace/os.unlink`。（第一版还引过 `time`，改用 `.tmp<pid>` 命名后**已删掉**，不留死 import） |
| 2 | `scripts/_patch_watchdog_72.py:228-255` | 新增 `atomic_write_bytes(target, data)` | 见 §2.1 |
| 3 | `scripts/_patch_watchdog_72.py:323` | `SRC.write_bytes(...)` → `atomic_write_bytes(SRC, ...)` | **唯一**改动的调用点。**同一行、同一位置、同一入参**（`out_text.encode("ascii")`），只换写动作 |
| — | `scripts/_patch_watchdog_72.py:328`（非 apply 的预备件路径） | **未动** | 派单要求 3：`--apply` 之外**一字不动**。实测该路径产物 sha 仍是 `05ba9da1…`（§3[7]） |

`watchdog_running()` 闸门、`build()` 的四段替换与自证、`EXPECT_APPLIED_SHA256` 校验、`--out` 分支、所有 `print` 文案：**均未触碰**。

### 2.1 `atomic_write_bytes` 的形状与理由

```python
def atomic_write_bytes(target, data: bytes) -> None:
    target = pathlib.Path(target)
    tmp = target.with_name("%s.tmp%d" % (target.name, os.getpid()))
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
```

四个设计决定，各有一条判据：

1. **`tmp` 必须与 target 同目录**（`target.with_name(...)`，不是 `tempfile.gettempdir()`）。
   判据 = `os.replace` 的原子性**只保证同一卷**；跨卷时 Windows 上 `MoveFileEx` 退化成「拷贝+删除」= **非原子**（换到 %TEMP% 就等于没修）。已**钉成测试**：`tests/test_patch_watchdog_72_atomic.py::test_atomic_write_tmp_is_same_directory`。
2. **`flush` + `os.fsync` 在 `os.replace` 之前**。判据 = 否则断电/硬杀后可能留下**已改名但内容还在页缓存里的空/半文件** —— 把「半写」从 target 搬到了「改名成功但内容没落盘」，等于没修。
3. **`os.replace`（覆盖式原子改名），不是 `os.rename`**。判据 = Windows 上 `os.rename` 对已存在的目标**直接报错**（不存在「覆盖」语义）⇒ 用它会让 `--apply` 永远失败。
4. **`except BaseException` 里删 tmp**（清 `KeyboardInterrupt` 也走这里）。判据 = 准则 [13]「准入 ≠ 清理」—— 异常路径必须自己回收，否则每次失败留一个 tmp 在仓根。

⚠ **已知代价**（原子写的定义域边界，不是缺陷）：**硬杀**（`TerminateProcess`/超时被杀）时 `except` **没有机会跑** ⇒ 残留一个 `watchdog.bat.tmp<pid>`。**target 完好**（§3[2] 实测）。想连 tmp 都不留，就只能回到原地覆写。**残留物可被仓库既有回收器回收**（§2.2 末 + §3[2b]）。

### 2.2 ⭐ 复用调查（第二轮派单：「先查现成的，再决定自己写」）

**结论：仓里没有「按字节写」的原子写实现可复用 ⇒ 自写；但 tmp 名**按仓库既有约定**定。**

**① `src/utils/atomic_state.py`（队长点名）—— 不能复用，硬阻塞**：
`write_state(path, payload: dict, *, timeout_s)` 的写体是

```python
env = dict(payload); env[_V_KEY] = STATE_V; env[_CK_KEY] = checksum_of(payload)
...
with open(tmp, "w", encoding="utf-8") as f:
    json.dump(env, f, ensure_ascii=False)
    f.flush(); os.fsync(f.fileno())
os.replace(tmp, path)
```

⇒ 它**永远**输出「按 `json.dump` 序列化 + 平铺 `_v`/`_checksum` 信封」的文本，**没有任何接受裸 bytes 或写回调的参数**。拿它写 `watchdog.bat` 会把批处理脚本变成一个 JSON 对象（含 `_v`/`_checksum` 两个键），**sha 必然对不上** `EXPECT_APPLIED_SHA256`（`05ba9da1…`），而落地的 .bat 会**直接不可执行**。该模块自己的 docstring 第 1 行就限定它是「**状态文件**的原子写 / 校验和 / 跨进程锁 / 陈旧临时文件回收」。
⛔ 不是「不好用」，是**输出形态不同**（JSON 文本 vs 逐字节照抄）⇒ 不能复用。**未做**任何改造它的动作（❌ 不在授权面）。

**② 另外三处 `os.replace` 也不是候选**（逐条读过，不是只 grep）：

| 位置 | 形状 | 为什么不能用 |
|------|------|--------------|
| `scripts/watchdog_ctl.py:88-95` `_save_state(path, st)` | `path.name + ".tmp"` → `json.dump` → fsync → replace | 同样 `json.dump` 绑定；且是 **ctl 的私有函数**、入参是 dict。⚠ 附带发现：它的 tmp **没有 pid 后缀** ⇒ 按 §2.2③ 的回收器契约，**它自己的残留 tmp 回收器也认不出**（现状不一致，**不是我的改动引入的**，记录备考） |
| `scripts/pull_itick_all.py:149-163` | 同上，JSON 落 `FULLY_PULLED_JSON` | JSON 绑定 |
| `src/utils/cache.py:71` · `scripts/_fix_366_split_field.py:110` | 同上，cache / JSONL | JSON 绑定 |

⇒ 全仓 `grep -rn "def .*atomic"` 的**唯一** bytes 版就是本函数的 `scripts/_patch_watchdog_72.py:229`（我加的）。**不存在第二份字节级实现** ⇒ 不构成队长担心的「两套语义将来分叉」。

**③ ⭐ tmp 名：我**违背了派单的字面形态**（`.tmp-<pid>-<ts>`），改用仓库约定的 `.tmp<pid>` —— 有实测判据**：

本仓**已有**一个 tmp 回收器 `src/utils/atomic_state.py:207 cleanup_stale_tmps()`（用户 `#7` 逐字「清 `.tmp<pid>` 仅超时且 pid 不存在」）。它的**准入语法**是

```python
pat = _glob.escape(str(path)) + ".tmp*"
for f in _glob.glob(pat):
    m = re.search(r"\.tmp(\d+)$", f)      # ← .tmp 后必须紧跟数字且**到串尾**
    if not m:
        continue                          # 后缀不是 pid ⇒ ⛔ 不碰
```

而且「后缀不是 pid 的 ⇒ 不碰」是**它自己钉住的默认拒绝**（`tests/test_atomic_state.py:212 test_tmp_without_pid_suffix_is_untouched`，逐字注释「不是我们的东西不许删」）⇒ 这个窄语法是**有意的**，不是疏忽。

**把这三种名字喂给真回收器**（临时目录、`min_age_seconds=3600`、内嵌 pid 已确证死亡）：

```
reaper 删掉的 = ['watchdog.bat.tmp999999']

  watchdog.bat.tmp999999                               已被回收
  watchdog.bat.tmp-999999-1790309106016610300          留存（reaper 看不见）
  watchdog.bat.tmp999999-1790309106016610300           留存（reaper 看不见）
```

⇒ 派单建议的 `.tmp-<pid>-<ts>` 对仓库**唯一**的回收机制是**不存在**的：硬杀残留会**无人可回收**地累积，而那个回收器**每一秒都看起来在工作**（准则 13 的教科书形态）。**故改用 `.tmp<pid>`** —— 零新增调用点，就让既有回收器**结构上认得出**我的产物（§3[2b] 已把这条钉成断言）。
⚠ 代价与不变量：同进程内两次**并发**写会共用同一 tmp 名。本处是**单线程一次性**调用（`--apply`），且 `build()` 是纯函数 ⇒ 并发 apply 的产物**逐字节相同**、后写覆盖先写**无害**。
⚠ 顺带：这也是我**不给它加跨进程锁**的理由 —— `atomic_state.state_lock` 要防的是「丢失更新」，而这里不存在该语义（同上），加锁只会在仓根多留一个 `watchdog.bat.lock`。**未加**（也符合派单要求 4「不要顺手加」）。

**④ 复用到的既有资产（零代码改动）**：tmp 命名契约（`atomic_state.cleanup_stale_tmps` 的语法）+ 仓库既有的**持久回归守卫**（§4，另一个分片已建）。

---

## 3. 喂靶实测输出（派单要求 5）

**喂靶脚本**：`C:/Users/<USER>\AppData\Local\Temp\atomic_apply_probe.py`（可原样重跑；⛔ 在 `%TEMP%` 下，**不在仓里**）

**靶源** = `git show HEAD:watchdog.bat`（真内容落临时目录，**不是**工作区拷贝，也不碰真文件）：

```
靶源 = git show HEAD:watchdog.bat  sha256=6fa6dbb1f8506a18f5565e171b16b6aba7c116877b6061ffaa1671bbfe0dfee9  4091 B
  PASS 靶源 sha 与说明头记录的「改前 sha256」一致
  PASS 真 watchdog.bat 与 HEAD 一致
  PASS build() 产物 sha == EXPECT_APPLIED_SHA256
新内容 7625 B
```

**手法**：把模块的 `SRC` 重绑到临时靶文件，然后走**真实的 `main()` / 真实的 `--apply` 分支**（不是复刻逻辑），在写入链路的每一步注入异常。

### 方向 A：新写法 ⇒ 必须绿

```
[1] 新写法（atomic_write_bytes，真实 main()/--apply 分支）· 注入中断
  注入点 P1-during-write -> 抛: KeyboardInterrupt: SIMULATED INTERRUPTION during write (P1-during-write)
  PASS   P1-during-write 注入器确实触发了（否则下面两条是空满足）  FIRED=['P1-during-write']
  PASS   P1-during-write 靶文件仍是旧内容  sha=6fa6dbb1f850
  PASS   P1-during-write 靶文件不是新内容（反向夹逼）
  PASS   P1-during-write 异常路径把 tmp 清掉了（准则 13：不留累积）  left=[]
  注入点 P2-at-fsync -> 抛: KeyboardInterrupt: SIMULATED INTERRUPTION at fsync
  PASS   P2-at-fsync 注入器确实触发了（否则下面两条是空满足）  FIRED=['P2-at-fsync']
  PASS   P2-at-fsync 靶文件仍是旧内容  sha=6fa6dbb1f850
  PASS   P2-at-fsync 靶文件不是新内容（反向夹逼）
  PASS   P2-at-fsync 异常路径把 tmp 清掉了（准则 13：不留累积）  left=[]
  注入点 P3-at-replace -> 抛: PermissionError: SIMULATED INTERRUPTION at os.replace
  PASS   P3-at-replace 注入器确实触发了（否则下面两条是空满足）  FIRED=['P3-at-replace']
  PASS   P3-at-replace 靶文件仍是旧内容  sha=6fa6dbb1f850
  PASS   P3-at-replace 靶文件不是新内容（反向夹逼）
  PASS   P3-at-replace 异常路径把 tmp 清掉了（准则 13：不留累积）  left=[]

[2] 新写法 · 子进程在 fsync 处 os._exit(137)（真中断，没有清理机会）
  子进程 rc=137
  PASS   子进程确实被硬杀（rc=137）  rc=137
  PASS   靶文件仍是旧内容  sha=6fa6dbb1f850
  残留 tmp = ['t_hardkill.bat.tmp43976']（硬杀时清理跑不到；⚠ 这是原子写的已知代价，target 完好）
  PASS   恰好残留 1 个 tmp 且名为 .tmp<pid>（= 半写的那一份，没落在 target 上）  ['t_hardkill.bat.tmp43976']
  残留内容 7625 B（新内容 7625 B，target 完好 4091 B）

[2b] 互操作：本实现残留的 tmp 交给仓库已有的回收器
  残留 tmp = t_hardkill.bat.tmp43976（内嵌 pid=43976，子进程已 rc=137 退出）
  PASS   前置条件：回收器的 pid 判定必须**确证已死**（None=判不了 ⇒ 本格无效）  _pid_alive=False
  PASS   仓库已有回收器能**看见并回收**本实现的残留 tmp（零新增调用点）  removed=['t_hardkill.bat.tmp43976']
  PASS   反向：`.tmp-<pid>-<ts>` 形态对该回收器**不可见**（留存且不在 removed 里）  exists=True removed=[]

[3] 新写法 · 不注入 ⇒ 必须变成新内容，且不留 tmp
✅ 已覆盖 ...\t_ok.bat（回退 = git checkout -- watchdog.bat）
  PASS rc==0  rc=0
  PASS 靶文件 == 新内容  sha=05ba9da1ddf5
  PASS 无 tmp 残留  leftovers=[]

[4] 闸门顺序：先查后写
⛔ 拒绝 --apply：检测到 watchdog 正在运行：
     PID/CreatedAt: 22728 20260925...
  PASS watchdog 在跑 ⇒ rc=2 且靶文件未被触碰  rc=2
⛔ 拒绝 --apply：改后 sha256 与 EXPECT_APPLIED_SHA256 不符（内容漂了）
  PASS sha 漂了 ⇒ rc=3 且不写  rc=3
```

### 方向 B：旧写法 ⇒ 必须红（已知坏版本喂一遍）

```
[5] 对照组 —— 旧写法（`pathlib.Path.write_bytes` 原地覆写）· 同一中断
  抛: KeyboardInterrupt: SIMULATED INTERRUPTION during write (OLD-write_bytes)
  PASS   注入器确实触发
  PASS   旧写法下靶文件被**半写** —— 这就是「命令被打断」后的磁盘状态
        len 4091 -> 40（旧 4091 / 新 7625），尾 24B = b'nAgent Watchdog - keeps '
        ⇒ 此时 cmd.exe 重读 .bat 会读到**错位行**（正是说明头 §21-25 的判据）
  PASS   旧写法下也不是新内容（对照成立）
```

### 同一条断言 · 两种实现（双向夹逼）

```
[8] 同一条断言「中断后靶文件 == 旧内容」，在两种实现下的取值
      实现/注入点                     断言(intact)
      新 P1-during-write          True  ✔
      新 P2-at-fsync              True  ✔
      新 P3-at-replace            True  ✔
      旧 OLD-write_bytes          False ✘ ← 断言红（旧写法）
  PASS 旧写法下这条断言确实**红**（对照组有效，不是空跑）
  PASS 新写法下这条断言**全绿**
```

⚠ **第一版喂靶是假绿，被我自己的守卫抓出来了**（如实记录）：第一版拦截器闭包引用了作用域外的 `key` ⇒ `NameError` ⇒ 靶文件「没变」纯属**异常发生在写之前**，而不是原子性的功劳。是「**注入器确实触发了**」这一条断言（`FIRED == [tag]`）把空满足抓了出来。**这条守卫是必需的，不是装饰** —— 与准则 [10] 同族：`没跑` ≠ `通过`。

### 真文件硬核对（同一脚本 §6）

```
[6] 硬核对：真 watchdog.bat
  PASS 真文件逐字节未变
  PASS 真文件 sha 未变  6fa6dbb1f850
```

---

## 4. pytest 现测（派单要求 6）

```
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 -m pytest tests/ -q
1269 passed, 1 skipped, 1 xfailed in 140.94s (0:02:20)

"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 -m pytest tests/test_atomic_state.py -q
14 passed in 0.75s

"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 -m pytest tests/test_patch_watchdog_72_atomic.py -q
6 passed in 0.58s
```

⚠ **数变了，我先归因再报（不是转述基线）**：我 12:06 自量的基数是 **1263**，现在是 **1269**，差 **+6**。
归因**定量核对**：`tests/` 下**新增且未跟踪**的文件只有 `tests/test_patch_watchdog_72_atomic.py`（`??`，mtime 12:09），其 `^def test_` 计数 = **6**，`--collect-only` = 1271 = 1269+1+1 ⇒ **+6 全部来自它，无一来自我的改动**。
物理上也不可能是我的：`grep -rn "_patch_watchdog_72\|atomic_write" tests/` 唯一的命中就是那个新文件，而我的 diff 只落在 `scripts/_patch_watchdog_72.py`。
⚠ **该文件不是我写的**（另一个分片在 12:09 建的；它在 docstring 里逐字引用了我 §3 那条「第一版喂靶闭包 `NameError`」的教训 ⇒ 是读了我的报告后建的）。它**已通过**（6 passed），且**不依赖 tmp 名**（只断言「不留残留」）⇒ 我第二轮改 tmp 名**没有**破坏它。⛔ 我没有改它（不在我的授权面）。
⇒ **我第一轮报的 U2「本改动无持久守卫」已由这个文件关闭**：现在仓里有一条 L1（中断后 target 完好）+ L2（把实现换成变异体 ⇒ L1 必须翻假）的回归锁。

---

## 5. 未核清单

| # | 项 | 状态 | 卡点 |
|---|----|------|------|
| U1 | `os.replace` 在**真·生产时刻**（22728 已停、无任何进程持有 `watchdog.bat`）能否成功 | **未核** | 要停生产 watchdog 才能量；⛔ 授权禁止我启停进程。**间接证据**：`§3[3]` 在临时目录 `os.replace` 成功（rc=0），且无人持有时成功、有人持有时的反例见 U3 |
| U2 | 本改动无持久回归守卫 | ✅ **已关闭（非我所为）** | `tests/test_patch_watchdog_72_atomic.py`（6 passed，见 §4） |
| U3 | 目标文件被**别的进程持有**时 `os.replace` 会怎样 | **已实测** | 见 §6-a 与 §6-b |
| U4 | `.tmp<pid>` 的 pid 撞名（pid 复用） | **未核（推断）** | 顺序复用时同名 tmp 会被下一次 `open("wb")` 覆盖（无害）。撞名的**后果面止于 tmp**（两者都在 replace 之前）⇒ 不影响判据，但**未**做暴力枚举 |
| U5 | 残留 tmp 的**累积上界** | **已改善，仍半核** | 单次硬杀留 1 个（§3[2]），且**已实测可被既有回收器回收**（§3[2b]）⇒ 不再是「无人可回收的累积」。但「谁在什么时机调 `cleanup_stale_tmps("watchdog.bat")`」**仍未接**（⛔ 加调用点 = 范围蔓延，未做） |
| U6 | `docs/*.md` 的 M 状态 | **非我所为** | 期间 `lessons-taxonomy.md` → `backlog-master-20260917.md` 自己换过（别的 agent 在飞）；我全程只写 §0 列的两个文件 |
| U7 | `watchdog_ctl._save_state` 的 tmp 无 pid 后缀 ⇒ 既有回收器认不出**它自己**的残留 | **已读码确认，未修** | ⛔ `scripts/watchdog_ctl.py` 不在我的授权面。**记录备考**，建议另开一条 |

---

## 6. 我认为派单的判断有错 / 不完整的地方（附实测）

### 6-a 「原子写是纯改进，没有代价」—— 不完整，有一个**派单未提**的行为差异

同一个被其它进程**只读持有**的文件上，两种写法的结果**相反**（一手实测）：

```
os.replace over a file held OPEN FOR READ by another proc: PermissionError: [WinError 5] 拒绝访问。: '...\held.bat.tmp-x' -> '...\held.bat'
target now = b'OLD-ORIGINAL' len 130
old write_bytes under same hold: OK (len 120)
```

- 旧写法在这个条件下**成功**（`len 120`）—— 而「有进程正持有 `watchdog.bat`」**恰好就是 cmd.exe 执行中的样子**。即：**旧写法能在最危险的场景下"成功地"写进去**，这是缺陷的一部分，不是优点。
- 新写法**拒绝改名**，报 `PermissionError[WinError 5]`，target 完好。

⭐ **这条不是我一个人的观察，是仓库自己declared 且钉住的事实** —— `src/utils/atomic_state.py:26-30` 逐字：

> ## ⚠ 一个 Windows 上的硬约束：**锁的必须是旁路文件，不能是状态文件本身**
> `os.replace(tmp, path)` 在 Windows 上要替换的目标若**有打开的句柄**会直接失败
> （共享冲突）；而且在 POSIX 上 `replace` 换掉的是 inode —— 锁在旧对象上等于没锁。
> ⇒ 一律锁 `{path}.lock`（旁路），⛔ 绝不锁状态文件本身。已写成测试钉住。

**我的判断**：方向上 **fail-closed（拒绝）严格优于 fail-open（写进去）**，与闸门设计意图一致 ⇒ **改进而非回归**。
**但有一个我没权处理的下游后果**：`main()` 没有 catch，生产上会以**裸 traceback + 退出码 1** 呈现，而不像 `--apply` 其它拒绝路径那样打中文说明 + rc=2/3。按派单要求 4「不要改 CLI/文案」我**没有**加 handler。**建议**（待裁）：加 `except OSError` → 一句「目标被占用，未改动；请不要在 watchdog 运行时 apply」+ rc=4。**这是范围蔓延，我没做。**

### 6-b 「最坏留下半写的 `watchdog.bat`」**低估了旧写法的坏法**

旧写法的中间态不只是「半写」。`open(mode="wb")` **先截断成 0 字节**：中断若落在 `open()` 之后、第一次 `write()` 之前，留下的是**空文件**。我第一版喂靶里意外复现过一次 `len 4091 -> 0`。
判据意义：这**不改变结论**（`git checkout` 对 0 字节与半写都可用），但说明坏形态是「**0 字节 ~ 半写**」一整段，派单的措辞把这一段收窄成了一个点。

### 6-c 「不要顺手加备份」—— 同意，补一条边界

同意不加（备份会引入「备份本身不在原子事务里」的二阶问题，且 `git checkout` 已可用）。
但要写明：**`git checkout` 只在「目标是 git 跟踪且工作区干净」时才是回退**。`watchdog.bat` 当前满足（HEAD == 工作区，`6fa6dbb1…` 实测）。⇒ 若有人在 `--apply` 之后**未提交**又跑了别的改动，回退就变成「回到更早的态」而不是「回到 apply 前」。记录备考。

### 6-d 派单要求 3「`--apply` 之外一字不动」—— 我照做了，但这留下一个**同源的坏写点**

`scripts/_patch_watchdog_72.py:328` 的预备件路径**仍是**原地 `write_bytes`。而该文件自己的 docstring（`:70-72`）逐字说：

> ⇒ **判据 = 产物必须落在【不被 ignore】的路径上**，否则「已落盘」只是看着像：
>   `python scripts/_patch_watchdog_72.py` 可**逐字节**重新派生（已 `cmp` 验证），
>   所以**真正的耐久产物是本派生器**，不是那一份 .txt。

即：预备件路径**也被它自己视为耐久产物**。这个写点非原子 ⇒ 中断会留下**半写的预备件**，而半写的预备件**不会被任何人发现**（没有 sha 校验在读它、`git status` 也不显示内容错）。按派单我**没动**它。
**建议改**：同一个 `atomic_write_bytes` 也作用到 `:328` —— **复用同一个已验证函数**、量级是**一行**、风险低于新增 handler。**待你裁。**

### 6-e ⚠ tmp 名的**派单字面形态**与仓库既有回收器**不兼容**（详见 §2.2③）

派单给的是 `<target>.tmp-<pid>-<ts>`；仓库**唯一**的 tmp 回收器 `atomic_state.cleanup_stale_tmps` 的准入语法是 `re.search(r"\.tmp(\d+)$", f)`（**必须到串尾**），且「后缀不是 pid ⇒ 不碰」是它**钉住的默认拒绝**（`tests/test_atomic_state.py:212`）。三形态实测：只有 `.tmp<pid>` 被回收。
⇒ 我**改用 `.tmp<pid>`**（违背派单字面、遵仓库约定），理由与代价写在 §2.2③。**这是我唯一一处没有照字面执行的地方，请你确认。**

### 6-f 「先查现成的」这条铁律，在**本轮**没被派单自己执行

派单第一轮要我「不要 shutil.copy、自己写 tmp+os.replace」，第二轮才点出 `atomic_state.py`。实测**它在第一轮就存在**（commit `fbfe5a1`，09-25 02:07，比我第一轮动手早 ~10 小时）⇒ 若第一轮就带这条线索，能省一轮。
⭐ 更值一提的是：**全仓 4 处原子写全是 `json.dump` 绑定**（§2.2②），而 `watchdog_ctl._save_state` 的 tmp 连 pid 后缀都没有 —— **这个仓的「原子写」已出现 5 种手抄形状**（`atomic_state` / `watchdog_ctl` / `pull_itick_all` / `cache` / `_fix_366`），正是 `atomic_state.py` docstring 开头（`:3-10`）担心的「各漂各的」。
**建议**（超出我的授权面，仅记）：把「按字节原子写」也补进 `atomic_state`（如 `write_bytes_atomic(path, data)`），让 5 处归一 —— 但那是**新 API + 迁移 5 个调用点**，不是本分片该做的事。

---

## 7. 非 `--apply` 路径的行为不变（派单要求 3 的实测）

```
[7] 非 --apply 路径（预备件）行为不变
已写预备件: ...\prep_probe.bat.prep
（未加 --apply ⇒ watchdog.bat 未被触碰，符合默认拒绝）
  PASS 预备件字节 sha 仍 == 05ba9da1…  rc=0
   幂等性：再跑一次
  PASS 两次产物逐字节相同（幂等）

[7b] 已被 apply 过的文件上再跑一次 --apply（现状记录）
   SystemExit: PATCH ABORT: R2 命中 0 次（必须恰好 1 次）
   靶文件未变（仍 == 新内容）
  PASS   第二次 --apply 未破坏文件
```

- 派生器产物 sha 与仓里耐久件 `scripts/_watchdog_bat_v2.bat.prep` **逐字节相同**：`05ba9da1ddf55db643c40ca345e84fd20d08ecf3ff95875b8be49781522b5b5f`。
- **幂等性的准确口径**：`--out` 路径**幂等**（两次产物同字节）。`--apply` **不幂等**，但这是**改前就有的**性质（`build()` 在已被 apply 的内容上找不到 `R1_OLD/R2_OLD` ⇒ `SystemExit`），且**发生在写之前** ⇒ 第二次调用**不破坏文件**（实测）。我没有改变它。

---

## 附录：喂靶脚本

在 `C:/Users/<USER>\AppData\Local\Temp\atomic_apply_probe.py`（300+ 行，**不在仓里**）。重跑：

```
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 atomic_apply_probe.py
```

⚠ **此处不复制全文**：判据所需的证据是**上文 §3 的逐字输出**，不是那段脚本代码；而 §4 已有一条**进仓的**持久守卫（`tests/test_patch_watchdog_72_atomic.py`，含 L1+L2+变异体自证）来接替它。⇒ 那个 `%TEMP%` 脚本的角色已从「唯一守卫」降为「一次性一次性喂靶」，不再是耐久资产。

---

## 8. ⚠ 本报告自己就落在一条**被 ignore 的路径**上（收尾时实测发现）

```
$ git check-ignore -v docs/handoff-20260925/DIGEST/FIX-ATOMIC-APPLY.md
.gitignore:58:docs/handoff-20260925/	docs/handoff-20260925/DIGEST/FIX-ATOMIC-APPLY.md

$ git ls-files docs/handoff-20260925/DIGEST/ | wc -l   ->  0
$ ls docs/handoff-20260925/DIGEST/ | wc -l             ->  25
```

⇒ **`.gitignore:58` 整个 ignore 掉了 `docs/handoff-20260925/`** ⇒ 该目录 **25 个文件在盘上、0 个在 git 里**（含本报告与其它各分片的 digest）。
**后果**：这些「已交付」的证据只活在磁盘上；任何一次 `git clean -X` /「忽略文件清扫」会**一次性全部带走**，而 `git status` 里它们**从不出现**（连 `!!` 都不逐个提醒）⇒ **「已落盘」在这条路径上 = 看着像**。与 `_patch_watchdog_72.py:63-77` 记录的 `.txt` 被清扫事件**同族**。
**我没动它**（⛔ `.gitignore` 不在授权面）。**判据交队长**：若这些 digest 是交接资产 ⇒ `git add -f` 或把路径移出 `.gitignore:58`。
（对比：`scripts/_watchdog_bat_v2.bat.prep` 是 **tracked** 的 —— 同一个脚本的说明头已为 `.txt` 踩过这个坑，为 `.prep` 做对了选择。）

---

## 结论（一句话）

`--apply` 的写动作已从「原地截断+写」换成「同目录 tmp → flush+fsync → `os.replace`」：
**被打断在任意一点（含真·`os._exit(137)` 硬杀），`watchdog.bat` 要么是旧的、要么是新的，没有中间态**（实测 4 个注入点全绿，旧写法同一条断言红）；闸门/CLI/文案/预备件路径一字未动；tmp 名按仓库既有回收器契约定为 `.tmp<pid>`（残留可被既有回收器回收，已钉成断言）；pytest **1269 passed / 1 skipped / 1 xfailed**（= 自量基线 1263 **+ 另一分片新建的 6 条**，已定量归因）；真 `watchdog.bat` 逐字节未变。
