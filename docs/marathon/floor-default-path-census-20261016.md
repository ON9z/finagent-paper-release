# 下界闸（`FACTS_FLOOR`）—— 逐包「默认通路」普查（2026-10-16）

**这份文件只做一件事：登记。⛔ 不含任何修复。**

- **要解决的问题**：`ext/<pkg>/run_*.py` 里那道理应拦住「事实被静默移除」的下界闸，
  **在哪个入口才真正被走到**？⇒ 下一个要复跑的人不必重新调查就知道**该带什么旗标**。
- **谁要的**：team-lead（Task D 收下后点名要「可复跑的字段，⛔ 别只留散文」）。
- **不修的裁决（lead 2026-10-16 逐字）**：本仓运行纪律明文「不新增任何守卫 / 钩子 / 告警 / 自动动作
  （除非用户明确『允许改机制』）」⇒ ⛔ 不给 `environment` 加下界检查、⛔ 不把旗标搬上默认通路；
  本表进**待裁清单**等用户点头。
  - ⭐ **2026-10-17 已作废（有出处）**：用户本轮逐字裁决第 7 条「下界比较随各包逐个接入默认入口，**
    不改任何阈值与分母**」⇒ 上面那条「⛔ 不修」**不再是当前有效理由**。落地与双向证据见
    `docs/marathon/AUDIT-20261017.md` 第 7 条 · `docs/anchor/handoff/001587.md`。
    ⚠ 本文件 **§1 的表仍保留 2026-10-16 的旧读数**（「默认通路不到 = 6 包」）—— 那是**当时**的
    测量记录，⛔ 不是现状；现状 = **7 包（含表外未测的 `coach`）已全部接上默认入口**。
- **⛔ 边界**：测量全程在**盘外**（内存里截 `FACTS`、内存里 patch 常量），**未改任何包内文件**。

---

## 1. 逐包一行（列 = lead 点名的四列 + 一列位置）

口径：**「默认入口」= `python -X utf8 run_<pkg>.py`，不带任何旗标**（`main([])`）。
「默认入口 rc」= **摘掉 1 条 fact 之后**的 rc（原样跑的 rc 全部是 0）。

⚠ **解释器（表中每一个 rc 都是它的判决）**：本表全部读数取自 **`python -X utf8` 在 PATH 上解析到的
Python 3.14.6**（`C:/Users/<USER>\AppData\Local\Python\pythoncore-3.14-64\python.exe`）；
旁证 = 测时 `docs/marathon/ext/*/__pycache__` 的 **39/39 个 pyc 全是 `cpython-314`**。
⚠⚠ 本仓 `CLAUDE.md` 的「Project Info」**原先写的是 Python311** —— ⛔ 那不是测这张表时用的那一个
（`python -V` 当场是 `3.14.6`）；⭐ **该处已订正**：`CLAUDE.md` 现按用户 2026-10-16 的裁定写
**Python 3.14.6**，与本表一致（⚠ 本行原先只说「它写着 Python311」⇒ 那句话已过期，故订正）。
⭐ rc **是解释器的判决，⛔ 不是包的属性**：同一份未改动的代码已实测
3.14→rc=0 / 3.11→rc=1（差在浮点最后一位）⇒ **引用任何一个 rc 都要连解释器一起引**。

⚠ **行号 = 测量时刻（16:34–17:08）的读数，随写入漂**（实测：一次写入就能让 `facts_coach.py` 的行号漂 2 行）
⇒ ⭐ **找落点请按符号名找，行号只当附注**。

| 包名 | 默认入口 rc（摘 1 条） | 下界行在默认通路？ | 需要哪个旗标 | 下界常量住在哪 / 比较在哪 |
|---|---|---|---|---|
| `durability` | **0** | **N** —— 只打 `10/10 facts PASS (floor 11)`（值打出来、⛔ 不比较） | `--coverage` | `run_durability.py:54 FACTS_FLOOR = 11`；比较 `:269` ∈ `check_coverage`（`:541` 进入） |
| `medicine` | **1** | **N** —— 只打 `denominators: facts=18 (floor 19)`；rc=1 来自别的闸 | `--coverage` | `run_medicine.py:50`；比较 `:208` ∈ `check_coverage`（`:410` 进入） |
| `environment` | **0** | **N** —— 只打 `denominators: facts=18 (floor 19) …` | `--coverage` | `run_environment.py:54`；比较 `:197` ∈ `check_coverage`（`:410` 进入）⚠ `main` 取 `set(argv[1:])` ⇒ CLI 直跑就是 `--coverage`，从 Python 调要**哑 argv 占位** |
| `assessment`（**默认入口**） | **2** | **Y** —— `[FAIL] FACTS             19 / 下界 20` | **无**（默认通路即到） | `run_assess.py:47`；比较 `:187 check_floors` ← `:262 check_coverage` ← **`run_suite:150` 就调它** |
| `assessment`（`--cov`） | **2** | **Y** | **无**（`--cov` = 只跑覆盖闸的廉价入口，`:553`） | 同上 |
| `psychology` | **0** | **N** —— 只打 `18/18 facts PASS (fail=0 skip=0 error=0; floor 19)` | `--selftest` | ⚠ 常量在 **`facts_psychology.py:919 FACTS_FLOOR = 19`**（⛔ 不在 run 里）；比较 `run_psychology.py:223` ∈ `check_coverage` |
| `race-tactics` | **0** | **N** —— 只打 `20/20 facts PASS (…; floor 21)` | `--selftest` | 常量在 **`facts_race_tactics.py:1391`**；比较 `run_race_tactics.py:262` |
| `recovery` | **0** | **N** —— 只打 `15/15 facts PASS (…; floor 16)` | `--selftest` | 常量在 **`facts_recovery.py:624`**（`:623` 自己声明「形状照 `medicine/run_medicine.py:50`」）；比较 `run_recovery.py:163` |
| `gear` | **2** | **Y** —— `^ denominator = 10 = len(F.FACTS), floor 11` + `!! fact count 10 < floor 11 …` | **无** | `run_gear.py:86`；比较 `:69` ∈ `run_suite`（默认通路本体） |
| `strength` | **2** | **Y** —— `facts registered: 9  (design floor 10)` + `rc=2  registered facts 9 < design floor 10 …` | **无** | `run_strength.py:76`；比较 `:86` ∈ `facts_registered()`（`:89 _floor_breach_rc`） |
| `biomechanics` | **2** | **Y** —— `!! fact count 16 < floor 17 …` | **无** | `run_biomechanics.py:50`；比较 `:177` ∈ `run_suite`（另一处 `:239` ∈ `check_coverage`） |
| `load-monitor` | **2** | **Y** —— `FACTS            : 17 (floor 18)` + `!! 计数闸下界被破坏（⛔ 相对量 N/N 会静默吞掉它）: ['facts 17 < floor 18']` | **无** | `run_loadmon.py:47`；比较在 `floor_violations()`（`:89`），**一处定义、两处调用**：`run_suite:186` · `check_coverage:238` |
| `periodization` | **2** | **Y** —— `^ 分母 = 21 = len(F.FACTS) ; 下界 floor = 22   !! 低于下界（少了 1 条）` | **无** | `run_periodization.py:40`；比较 `:128` ∈ `run_suite`（另一处 `:182` ∈ `check_coverage`） |
| `individual`（**17:2x 补测**） | **2** | **Y** —— `!! fact registration 18 / ran 18 < floor 19 (FACTS=18 FACT_ID=19) -- a fact was silently deregistered…` | **无** | 常量 = `run_individual.py` 的 `FACTS_FLOOR`（19）；比较 ∈ `run_suite`（`main` → `run_suite`），**另一处** ∈ `check_coverage`（`min(len(ids), len(F.FACT_ID))`，即 FACT_ID 面） |
| `nutrition`（**17:2x 补测**） | **2** | **Y** —— `!! fact registration 20 / ran 20 < floor 21 (FACTS=20 FACT_ID=21) -- a fact was silently deregistered…` | **无** | 常量 = `run_nutrition.py` 的 `FACTS_FLOOR`（21）；比较 ∈ `run_suite`（`main` → `run_suite`），**另一处** ∈ `check_coverage`（FACT_ID 面） |

**合计：默认通路即到下界 = 8 包**（assessment / gear / strength / biomechanics / load-monitor / periodization / **individual** / **nutrition**）；⚠ 后两个是 **17:2x 补测**进来的（第一版漏测，见下）。
**默认通路⛔不到 = 6 包**（durability · medicine · environment → `--coverage`；psychology · race-tactics · recovery → `--selftest`）。
⇒ 8 + 6 = **14 = 已测包数**（⚠ 分母是**实测出来的**，⛔ 不是声称的）。

⚠ **本表的作用域 = 已实测的 14 个包**：12 个（测时 16:34–17:08）+ 我自己那两个 `individual` / `nutrition`（**17:2x 补测**）。
⚠⚠ **`ext/coach/` ⛔ 不在表内** —— 它的文件是 **17:04–17:08** 才落盘的（晚于本次测量；作者当时仍在改），
它有 **`facts_coach.py` 的 `FACTS_FLOOR`**（常量值 = 13；⛔ 不引行号 —— 我测时它在 `:618`，作者继续写之后**已漂**），
比较在 **`run_coach.py` 的计数闸**（同一条 `if len(ids) < F.FACTS_FLOOR` 处）—— 但**本表未测它**（半成品上取的读数会立刻过期）。
⇒ 要用本表说「全部包」，必须先把 `coach` 补测进来，⛔ 不能拿 **14** 当「全部」。

### 1.1 ⚠ 订正：第一版的作用域句**多报了 2 个包**（声称 14、实测只有 12）

第一版逐字写「本表的作用域 = … 14 个包（这 12 个 + 我自己那 2 个 `individual` / `nutrition`）」——
⛔ **而脚本的 `PKGS` 只有 12 项、表里也没有这两行**（由 lead 在 17:14 复跑时翻出）。
⭐ 病名：**一个声称的分母没有被量**（正是本表要治的那条：「报一个数必须同时打出分母」——而分母自己没人测）。
⚠ 后果不是措辞问题：要进记忆的那条结论逐字是「默认通路即到下界的包 = **6 非 7**」，而「6」是**已测的 12 个**里的 6
⇒ 若这两包也到下界，「6」就不是 6，而是 **8**（⚠ 反过来也没人证过 `individual`/`nutrition` 是不是例外 —— **没测就是没测**）。

**订正动作（实测）**：把两包加进 `PKGS` 后**整跑**（17:2x，含 stage 2），读数见上表两行 ——
**两包都是 `rc=2` 且下界行在默认通路上**（`run_suite` 内；`main` → `run_suite`）⇒ **合计从 6 改成 8**。
⚠ 同一条判据触及的**每一处**都改了（自己枚举，⛔ 不只改被点名那一处）：`.py` 的 `PKGS` · `.py` docstring 的读数行 ·
`.py` 用法行 · 上表两行 · 合计两行 · 本作用域句 · §2.1 标题与正文 · §3 用法注释 · §3 新增这次 14 包整跑记录。
⚠ **未做**（写明）：这两包的 `rc=2` 是否**单归**下界 ⛔ **未做 FLOOROFF 验证**（只有 `assessment` 做了，见 §2.3）；
它们在摘 1 条后还各带 `error=1` 且 `check_coverage` 里有**第二处**（FACT_ID 面）比较 ⇒ ⚠ **可能过定**（准则 08：没测就写没测）。


---

## 2. 三个读数（每条都是实测，附逐字输出）

### 2.1 ⚠ 订正一：在**已测的 12 个包**里是 **6 包**不是 7 包（`assessment` 的默认入口也到下界）

⚠ 本节只说那 12 个；**`individual` / `nutrition` 补测进来之后，整表合计 = 8 包**（见 §1.1）。

我上一轮对 lead 说过「7 包下界只在旗标后可达」，把 `assessment` 算了进去 —— **实测是错的**。
`run_assess.py` 的调用链是 `run_suite:150 → check_coverage → :262 check_floors`，所以**默认入口就到**：
默认入口摘 1 条 ⇒ **rc=2**，并打印 `[FAIL] FACTS             19 / 下界 20`。
我上一轮之所以误判，是因为 pass 2 我为它挑了 `--cov` 当入口 —— ⛔ **「我用了某个旗标才红」⛔ 反推不出「不带旗标就不红」**。
⇒ 判据：**通路归属要读调用链 + 在默认入口实测**，⛔ 不能从相邻那次带旗标的测量里推。

### 2.2 ⭐ 最坏的形态：**默认通路把下界的【值】打出来，却⛔不比较它**

下列 6 个包（= 合计里「默认通路⛔不到」的那 6 个）的默认入口都会在输出里打出 `(floor N)` 这类**横幅**，而下界**判决**⛔ 不在通路上：

```
durability    10/10 facts PASS (floor 11)                                  rc=0   ← 横幅里就有 floor 11
medicine      denominators: facts=18 (floor 19) | VOCAB=65 … (floor 11)    rc=1（来自别的闸）
environment   denominators: facts=18 (floor 19) laws=21 …                  rc=0
psychology    18/18 facts PASS   (fail=0 skip=0 error=0; floor 19)          rc=0
race-tactics  20/20 facts PASS   (fail=0 skip=0 error=0; floor 21)          rc=0
recovery      15/15 facts PASS   (fail=0 skip=0 error=0; floor 16)          rc=0
```

⇒ ⛔ **「输出里有 `floor N`」⛔ 不等于「下界闸在跑」** —— 读输出的人会以为它生效了。
（`environment` 这一格是「静默移除」那个洞**本身**的活样本：`run_environment.py:163` 的 `run_suite` 没有任何下界检查。）

### 2.3 `assessment` 默认入口的 rc=2 是**过定**的；`--cov` 入口才是干净判决

| 入口 | 原样 | 摘 1 条 | 摘 1 条 + **下界关掉**（内存 patch 成 1） | 结论 |
|---|---|---|---|---|
| 默认入口 | 0 | **2** | **1**（仍红） | rc=2 **不归下界**：摘掉的那条是 `A14` noop 对照的**见证人** ⇒ 残红来自双向负控 |
| `--cov` | 0 | **2** | **0** | **下界独占承重** |

⇒ 判据：**同一条闸在两个入口可以有两个答案** —— 报的时候两个都写，⛔ 不要只留一个。

**逐字复跑证据**（2026-10-16 16:59–17:0x，`run_assess.py` 默认入口，内存里 `F.FACTS.pop()`：
摘掉的是**最后一条** = `a20_tt_field_recovery_is_a_protocol_input`，⛔ 不是 A14）：

```
GOOD rc=0  |  BAD rc=2  |  BAD+FLOOROFF rc=1  |  RESTORED rc=0        （两次独立运行，同结果）

GOOD       : A14    2   2    2    1     1     True    True      True  A20        ← witness 那一格 = A20
GOOD       : ⭐ 三条件全过的事实: 20/20  (⛔ 未全过 = [])
BAD  :153  : [FAIL] FACTS             19 / 下界 20   ⇒ 少了 1 条，而**比值型**的闸看不见这件事
BAD  :195  : ⭐ 三条件全过的事实: 18/19  (⛔ 未全过 = ['A14'])                        ← 受害者 = A14
BAD  : 64  : ctl: bad_input_count=2 reddened_count=2 (FAIL 2) | noop_count=1 noop_green=1 |
             reddened=True noop_ok=True perturbation_real=False                    ← witness 那一格**空了**
BAD+FLOOROFF: 整份输出里 `[FAIL]` **一行都没有**（`[FAIL] FACTS 19 / 下界 20` 消失）
BAD+FLOOROFF:195: ⭐ 三条件全过的事实: 18/19  (⛔ 未全过 = ['A14'])                    ← 残红**照旧**
BAD+FLOOROFF:197: ⭐ perturbation_real=False ⇒ 那条 no-op 是空喂或顺带弄红了别处 ⇒ 它的绿是恒真/不惰性
```

⇒ 机制**实测**到位：`A20` 是 `A14` 那条 no-op 的**唯一见证**（GOOD 的 witness 格逐字 = `A20`）；
摘掉它 ⇒ A14 的 no-op 再也动不了任何**别的**事实 ⇒ `perturbation_real=False` ⇒ 「三条件」判 rc=1，
**与下界无关**；同时下界那行**随常量消失** ⇒ 默认入口的 rc=2 由**两道闸**共同承担 ⇒ 「过定」。

### 2.4 旁证（实测逐字，同一份输出里两个数不一致）

`durability` 摘 1 条那一次（`len(F.FACTS) = 10`）的输出里**同时**有：

```
⭐ 三条件全过的事实: 11/11 (floor 11)  (⛔ 未全过 = [])
10/10 facts PASS (floor 11)   (fail=0 skip=0 error=0)
```

⇒ `:205` 那一行数的**不是** `FACTS` 那张表（另一面仍是 11 条）。
本行只**登记**这个观察，⛔ 不对「它读的是哪张表」下结论。

---

## 3. 可复跑

测量时刻（脚本自打）：**2026-10-16 16:34:10 起，16:39:01 完**（一个进程跑完 12 行，每行 3 次运行）。
各包 `*.py` 的 mtime 当时**全部 ≤ 15:42:41** ⇒ 表里每一行对着的就是**当前盘上这份字节**
（团队当时在并发改包：`facts_gear` 15:17 · `run_psychology` 15:28 · `run_race_tactics` 15:42）。

```bash
cd C:/Users/<USER>/finagent
python -X utf8 docs/marathon/floor-default-path-census-20261016.py                # 第 1 段（14 包）+ 第 2 段
python -X utf8 docs/marathon/floor-default-path-census-20261016.py --assess-only  # 只跑第 2 段（assessment · 约 1 分钟）
```

⚠ 探针本体上一版在 `C:\tmp\`（**仓外、会被清**）⇒ 脚本已落进仓内
（`docs/marathon/floor-default-path-census-20261016.py`，与 §4 内联那份**逐字相同**，已比对）且**已复跑过一次**。

### 3.1 复跑复核（同一脚本 · 从仓内路径跑）

**2026-10-16 16:40:13 起，16:47:49 完**：12 行的 rc **与 §1 表逐行相同** ——
（⚠ as-of：**那次脚本的第 1 段还是 12 项**；17:2x 起 `PKGS` = 14 项，见 §3.2）

```
GOOD 全 = 0
BAD  = durability 0 · medicine 1 · environment 0 · assessment 2 · psychology 0 · race-tactics 0
     · recovery 0 · gear 2 · strength 2 · biomechanics 2 · load-monitor 2 · periodization 2
RESTORED 全 = 0
```

⇒ 表里每一行都不是**一次**的读数（脚本自带时刻、两次独立进程、两次都逐行相同）。

⚠ 第 2 段（§4.1）另有一次独立运行：**17:03:09**，两行（默认入口 / `--cov`）与 §2.3 的读数相同。

⚠ **折进第 2 段之后又整跑过一次**（17:03:36–17:08:4x）：**当时脚本的第 1 段 12 行**与**折之前那一版**逐行比对 = **12/12 相同**
（`durability 0/0 · medicine 0/1 · environment 0/0 · assessment 0/2 · psychology 0/0 · race-tactics 0/0 ·
recovery 0/0 · gear 0/2 · strength 0/2 · biomechanics 0/2 · load-monitor 0/2 · periodization 0/2`）
⇒ 「加了第 2 段」⛔ 没有动第 1 段的行为（**拿改动前那一版同参实测比状态**，⛔ 不是读 diff 推理）。

⛔ 它**不是**守卫 / 钩子 / 告警，只是测量脚本；⛔ 不写盘、不改包。

### 3.2 补测两包后的整跑（14 包 · 含第 2 段）

**2026-10-16 17:20:26 起，17:27:04 完**（脚本自打的第 1 段起始时刻 / 输出文件 mtime），解释器同 §1 表头（3.14.6）：

```
pkgs seen: 14          GOOD 全 = 0        RESTORED 全 = 0
BAD = 0 / 1 / 0 / 2 / 0 / 0 / 0 / 2 / 2 / 2 / 2 / 2 / 2 / 2
      durability · medicine · environment · assessment · psychology · race-tactics ·
      recovery · gear · strength · biomechanics · load-monitor · periodization ·
      individual · nutrition
⇒ BAD==2 的包数 = 8 / 14（逐包计数，由这次输出直接解析，⛔ 非手抄）
```

⚠ **前 12 项的 rc 与 lead 在 17:14 的独立复跑逐格相同**（他报的序列 `0/1/0/2/0/0/0/2/2/2/2/2` 与上表前 12 项一致）
⇒ 新加的 `individual` / `nutrition` 是**唯一**的变化，⛔ 不是「整表重来一遍」。
⚠ 第 2 段（assessment）读数与 §2.3 **逐字相同**（`GOOD=0 BAD=2 BAD+FLOOROFF=1 RESTORED=0` 等），未被这次改动影响。
⚠ 「BAD==2 ⇒ 下界行在默认通路上」是**可达性**读数；⛔ 它**不等于**「这条 rc 单归下界」（只有 assessment 验过，§2.3）。


## 4. 探针脚本（内联全文，纯 ASCII）

```python
"""Default entry, no flags.  Per package: GOOD rc, then 1 fact removed -> rc + any
floor-ish line.  Nothing is written to disk; tuple registries are rebound in memory.

Measured 2026-10-16 16:34-16:47 (12 pkgs): durability 0 / medicine 1 / environment 0 /
assessment 2 / psychology 0 / race-tactics 0 / recovery 0 / gear 2 / strength 2 /
biomechanics 2 / load-monitor 2 / periodization 2   (every RESTORED run = rc 0)

Added 17:2x, measured then: individual 2 / nutrition 2   -> 14 pkgs measured in total.
Of those 14, the DEFAULT entry reaches the floor for 8; coach is NOT measured (see the
census md).  The first pass named individual/nutrition in its scope sentence without
measuring them -- the sentence was promising two rows the run never produced.

NOTE: measurement script only -- NOT a guard / hook / alarm.  It sets NO exit-code
semantics: read the printed verdict lines, NOT rc (this script always exits 0).
Run with python -X utf8  (package output contains CJK).

INTERPRETER: every rc in this file's docstring and in the companion census md was measured
with `python -X utf8` as resolved on PATH = Python 3.14.6
(C:/Users/<USER>/AppData/Local/Python/pythoncore-3.14-64/python.exe);
corroborated by ext/*/__pycache__ = 39/39 cpython-314 at 2026-10-16 17:1x.
rc IS THE VERDICT OF THIS INTERPRETER, not a property of the package: the same unmodified
code has been seen to give rc=0 on 3.14 and rc=1 on 3.11, differing on the last
floating-point bit.  Name the interpreter whenever you quote an rc.

Usage
  python -X utf8 floor-default-path-census-20261016.py                # stage 1 (14 pkgs) + stage 2
  python -X utf8 floor-default-path-census-20261016.py --assess-only  # stage 2 only (~1 min)

Stage 2 answers the two-entry question for `assessment`: is the floor the SOLE cause of
the red, or is rc=2 over-determined by a second gate?  Method (same as stage 1, off-disk):
GOOD / BAD (pop the LAST fact) / BAD+FLOOROFF (patch FACTS_FLOOR to 1 in memory).
`--cov` is the flag that reaches the coverage-only entry; the default entry reaches the
same floor via run_suite -> check_coverage -> check_floors.
"""
import contextlib, importlib, io, os, re, sys, datetime
ROOT = r"C:/Users/<USER>\finagent\docs\marathon\ext"
PKGS = [("durability", "facts_durability", "run_durability"),
        ("medicine", "facts_medicine", "run_medicine"),
        ("environment", "facts_environment", "run_environment"),
        ("assessment", "facts_assess", "run_assess"),
        ("psychology", "facts_psychology", "run_psychology"),
        ("race-tactics", "facts_race_tactics", "run_race_tactics"),
        ("recovery", "facts_recovery", "run_recovery"),
        ("gear", "facts_gear", "run_gear"),
        ("strength", "facts_strength", "run_strength"),
        ("biomechanics", "facts_biomechanics", "run_biomechanics"),
        ("load-monitor", "facts_loadmon", "run_loadmon"),
        ("periodization", "facts_periodization", "run_periodization"),
        # added 2026-10-16 17:2x -- the two packages built on this line, which the
        # first pass named in the scope sentence but never measured.  Appended, so the
        # 12 rows above stay comparable with the 16:34/16:40/17:03 runs.
        ("individual", "facts_individual", "run_individual"),
        ("nutrition", "facts_nutrition", "run_nutrition")]
KW = re.compile(r"floor|\u4e0b\u754c|FLOOR")   # CJK escaped: this file stays pure ASCII


def call(entry, argv):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc = entry(list(argv))
        return rc, buf.getvalue(), None
    except SystemExit as e:
        return (e.code if isinstance(e.code, int) else 1), buf.getvalue(), None
    except BaseException as e:
        return None, buf.getvalue(), f"{type(e).__name__}: {e}"


def stage1():
    print("stage 1 measured at", datetime.datetime.now().strftime("%H:%M:%S"), flush=True)
    for pkg, fmo, rmo in PKGS:
        d = os.path.join(ROOT, pkg)
        sys.path.insert(0, d)
        for m in (fmo, rmo):
            sys.modules.pop(m, None)
        F = importlib.import_module(fmo)
        RUN = importlib.import_module(rmo)
        rc_g, out_g, ex_g = call(RUN.main, [])
        print(f"\n{'=' * 76}\n[{pkg}]  default entry (no flags)\n{'=' * 76}", flush=True)
        print(f"  GOOD  rc={rc_g} exc={ex_g}", flush=True)
        if isinstance(F.FACTS, list):               # list: pop is fine
            saved = F.FACTS.pop()

            def undo():
                F.FACTS.append(saved)
            how = "list.pop"
        else:                                       # tuple: rebind the module attribute
            saved = F.FACTS
            F.FACTS = F.FACTS[:-1]

            def undo():
                setattr(F, "FACTS", saved)
            how = "tuple.rebind"
        n_bad = len(F.FACTS)
        rc_b, out_b, ex_b = call(RUN.main, [])
        flo = [l.strip() for l in out_b.splitlines() if KW.search(l)]
        print(f"  BAD   rc={rc_b} exc={ex_b}  ({how}, n={n_bad})", flush=True)
        for l in flo[:8]:
            print(f"      FL> {l[:150]}", flush=True)
        if not flo:
            print("      FL> (no floor-ish line at all)", flush=True)
        undo()
        rc_r, _, _ = call(RUN.main, [])
        print(f"  RESTORED rc={rc_r}", flush=True)
        sys.path.pop(0)
        for m in (fmo, rmo):
            sys.modules.pop(m, None)


def stage2_assess_overdetermined():
    """assessment only: default entry vs --cov.  Prints rc triples + the mechanism lines."""
    print("\n" + "=" * 76)
    print("stage 2 -- assessment: is the floor the SOLE cause, or is rc=2 over-determined?")
    print("measured at", datetime.datetime.now().strftime("%H:%M:%S"), flush=True)
    print("=" * 76, flush=True)
    sys.path.insert(0, os.path.join(ROOT, "assessment"))
    for m in ("facts_assess", "run_assess"):
        sys.modules.pop(m, None)
    F = importlib.import_module("facts_assess")
    RUN = importlib.import_module("run_assess")
    floor0 = RUN.FACTS_FLOOR

    def pick(out, pat):
        for l in out.splitlines():
            if re.search(pat, l):
                return l.strip()[:170]
        return "(no such line)"

    for argv, tag in (([], "default entry"), (["--cov"], "--cov")):
        rc_g, out_g, _ = call(RUN.main, argv)
        saved = F.FACTS.pop()
        removed = getattr(saved, "__name__", str(saved))
        rc_b, out_b, _ = call(RUN.main, argv)
        RUN.FACTS_FLOOR = 1
        rc_o, out_o, _ = call(RUN.main, argv)
        RUN.FACTS_FLOOR = floor0
        F.FACTS.append(saved)
        rc_r, _, _ = call(RUN.main, argv)
        if rc_b == 2 and rc_o == 0:
            verdict = ("floor IS the sole cause: with the constant off, rc goes back to 0"
                       " -> READ THE rc=0 AS 'floor load-bearing' (clean here)")
        elif rc_b == 2 and rc_o not in (0, None):
            verdict = (f"OVER-DETERMINED: rc stays {rc_o} with the constant off"
                       " -> the red does NOT belong to the floor alone")
        else:
            verdict = f"UNEXPECTED (BAD rc={rc_b}) -- investigate before quoting this row"
        print(f"\n  [{tag}]  removed last fact = {removed}")
        print(f"    GOOD={rc_g}  BAD={rc_b}  BAD+FLOOROFF={rc_o}  RESTORED={rc_r}")
        print(f"    floor line in BAD? {'YES' if '[FAIL] FACTS' in out_b else 'no'}"
              f"   | still there with the constant off?"
              f" {'YES' if '[FAIL] FACTS' in out_o else 'NO'}")
        print(f"    GOOD        : {pick(out_g, r'^ *A14 ')}")
        print(f"    BAD         : {pick(out_b, '\\[FAIL\\] FACTS')}")
        print(f"    BAD+FLOOROFF: {pick(out_o, '\\[FAIL\\] FACTS')}")
        print(f"    BAD         : {pick(out_b, '\u4e09\u6761\u4ef6\u5168\u8fc7')}")
        print(f"    BAD+FLOOROFF: {pick(out_o, '\u4e09\u6761\u4ef6\u5168\u8fc7')}")
        print(f"    BAD+FLOOROFF: {pick(out_o, 'perturbation_real=False')}")
        print(f"    -> {verdict}")
    sys.path.pop(0)
    for m in ("facts_assess", "run_assess"):
        sys.modules.pop(m, None)


if __name__ == "__main__":
    if "--assess-only" not in sys.argv[1:]:
        stage1()
    stage2_assess_overdetermined()
    print("\n(measurement script: exits 0 regardless -- the verdict is the printed line)")
```

### 4.1 第 2 段（assessment 过定段）—— 预期输出（逐字，2026-10-16 17:03:09）

判据 = **看 rc 三元组 + 下界那行在不在**：`BAD+FLOOROFF` 回 0 ⇒ 下界**独占承重**；仍非 0 ⇒ **过定**（红不归下界独占）。⛔ 本脚本**不设 rc 语义**（恒退 0）—— 判决**只在打印的那一行里**读。

```

============================================================================
stage 2 -- assessment: is the floor the SOLE cause, or is rc=2 over-determined?
measured at 17:03:09
============================================================================

  [default entry]  removed last fact = a20_tt_field_recovery_is_a_protocol_input
    GOOD=0  BAD=2  BAD+FLOOROFF=1  RESTORED=0
    floor line in BAD? YES   | still there with the constant off? NO
    GOOD        : A14    2   2    2    1     1     True    True      True  A20
    BAD         : [FAIL] FACTS             19 / 下界 20   ⇒ 少了 1 条，而**比值型**的闸看不见这件事
    BAD+FLOOROFF: (no such line)
    BAD         : ⭐ 三条件全过的事实: 18/19  (⛔ 未全过 = ['A14'])
    BAD+FLOOROFF: ⭐ 三条件全过的事实: 18/19  (⛔ 未全过 = ['A14'])
    BAD+FLOOROFF: ctl: bad_input_count=2 reddened_count=2 (FAIL 2) | noop_count=1 noop_green=1 | reddened=True noop_ok=True perturbation_real=False
    -> OVER-DETERMINED: rc stays 1 with the constant off -> the red does NOT belong to the floor alone

  [--cov]  removed last fact = a20_tt_field_recovery_is_a_protocol_input
    GOOD=0  BAD=2  BAD+FLOOROFF=0  RESTORED=0
    floor line in BAD? YES   | still there with the constant off? NO
    GOOD        : (no such line)
    BAD         : [FAIL] FACTS             19 / 下界 20   ⇒ 少了 1 条，而**比值型**的闸看不见这件事
    BAD+FLOOROFF: (no such line)
    BAD         : (no such line)
    BAD+FLOOROFF: (no such line)
    BAD+FLOOROFF: (no such line)
    -> floor IS the sole cause: with the constant off, rc goes back to 0 -> READ THE rc=0 AS 'floor load-bearing' (clean here)

(measurement script: exits 0 regardless -- the verdict is the printed line)
```

⚠ `--cov` 那几行 `(no such line)` 是**预期**的：`--cov` 只跑覆盖闸，⛔ 不跑 facts/负控，所以那里没有 `三条件全过` / `perturbation_real` 的行 —— ⛔ 不是脚本坏了。

⛔ **别删 `ext/*/__pycache__`**（本脚本 import 会生成）：它不是本脚本的对象、删了会**重建**，而删除本身是**共享树上的写操作** ⇒ team-lead 2026-10-16 裁定「**留着**」。

---

## 5. 本件自身的两处自伤（准则 28 家族）· 以及它们各自的判据

⚠ 两处都发生在 2026-10-16 收尾改这个文件时，**都是我自己造的**，且都不是「手滑」而是**机制**；两处**都是被读回抓住的，⛔ 不是被「成功信号」抓住的**。

**①（加解释器块那次）非 raw docstring 里写反斜杠路径 ⇒ 模块不可编译。**
`.py` 头部的 `"""…"""` 里写了 `C:` + 反斜杠 + `Users…`，`\U` 被 Python 当 unicode 转义读 ⇒
`SyntaxError: (unicode error) 'unicodeescape' codec can't decode bytes … truncated \UXXXXXXXX escape`。
⚠ 交付物**一度处于不可导入状态**（而改动本身「看起来」只是加了段说明）。
判据：**改完 `.py` 必须当场 `py_compile`**（这次就是它抓到的）。修法：路径写**正斜杠**，或用 raw docstring。

**②（同一批，把 3 处 CJK 字面量改成转义那次）`\\u` 被中间层吞成 `\u` ⇒ 「转义」把 CJK 换成了 CJK。**
我经 heredoc 传入的双反斜杠到达 Python 时已是**单**反斜杠 ⇒ 那个字面量求值 = **真的「下」字**
⇒「替换」把 CJK 换成了一模一样的 CJK：**盘上一个字节都没变，而整条链路报的全是成功**
（`assert` 计数通过、md 重同步 `IDENTICAL: True`、`py_compile` 也过）—— 它**看起来完全正常**。
判据（两条，缺一不可）：
- (a) **断言要问「盘上那个值」**：改写后**从磁盘读回**，断言**非 ASCII 字符数 == 0** —— ⛔ 不是断言「替换那段代码跑过了」；
- (b) ⚠ **量具本身也要防**：在 `repr` / `unicode_escape` 渲染下，**转义文本 `下` 与真字「下」打印出来完全相同**
  ⇒ 用「看一眼输出」判这件事**结构上判不了**，要看**类型/编码**（如 `"下".encode() in raw_bytes`）。

修法：⛔ **别让「含中间层自己要解释的字符」的文本经过那个中间层** —— 用 `chr(92)` 拼出反斜杠，源文本里一个反斜杠都不写
（这次也是改用**编辑器写入口**而非 heredoc 才落地的）。

### 5.1 收尾时的实测（as-of 2026-10-16 17:3x）

```
.py        : 168 行 · 非 ASCII 字符 = 0 · py_compile 通过
md 围栏块  : 与盘上 .py 逐字节相同 = True
md         : 0 个 CR · 0 个控制字节
```
