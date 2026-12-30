# 支线① · 第二批未收口项复核（2026-10-31 凌晨）

- 产出者：支线① `openitems-runner`（⚠ 本文件是**建议**，⛔ 不是收口决定；⛔ 本文件未改账本一个字）
- 范围：`docs/openitems-triage-20261029/CLOSURE-STATUS.csv` 里的未收口项，取 **9 条**本批没碰过的
  （第一批 = A88 A71 A62 A17 A107 A24 N5 A80 A87 A135 O4，本批一律不重复）
- 本批 9 条：**A20 · A109 · A31 · U4 · U8 · A41 · A26 · A79 · #199**
- ⚠ 所有证据均为**当场重跑**（命令与输出都在下面），⛔ 没有转述任何人的读数（含第一批）

## §0 口径（四值结论的定义 · 本文件按它打标）

| 取值 | 含义 |
|---|---|
| 可闭 | 该条自己写的判据**当场成立**，且没有更晚的行内段落把它推翻 |
| 仍挡 | 判据成立但收口动作被一条**明确归用户/外部依赖**的条款挡住（引原文） |
| 未到期 | 该条自带到期日，且今天没到 |
| 不属可闭（机制类） | 收口 = 改机制/改守卫/改判据形状，而机制面处于冻结期（⛔ 本批不动） |

⭐ 每条都读了**整行**（`backlog_status.parse()` 的 `status` 全文，非窗口），并在下面写明行尾有没有更晚的取代段。

## §1 结论表

| id | 四值 | 一句话 |
|---|---|---|
| A20 | 仍挡 | 存在性否定闸**在自动通路上**（main():881-882），16 passed；剩下的是「出口够不够」的判据形状，行内逐字「归用户」 |
| A109 | 仍挡 | 钩子确实不是全套（点名 10 个测试文件 / 全仓 298 个）；是否加强制闸归用户 |
| A31 | 仍挡 | 现算 661 文件 / 点名 463 / 未点名 198；待用户的只有「是否接受分层+不塞回」 |
| U4 | 仍挡 | 真缺口复核仍成立：`get_flow_by_codes` 全仓只有定义 + 判据脚本两处，⛔ 未接 daemon |
| U8 | 不属可闭（机制类） | 行内自陈「两条出口都不可用…机械地挂着」；再修 = 给已被覆盖的缺口加守卫 |
| A41 | 仍挡 | 量具仍在跑（664 文件 / 命中 137 行 / 带复验标记 19 行）；剩余是逐行人读，行内自陈「保持 🚧」 |
| A26 | 仍挡 | 开关已是 True（:88）但第二把锁（`.env` 无 IWENCAI key）仍关；A38 口径仍未定 |
| A79 | 仍挡 | 现算 13/3/3 = 19 页；矩形闸 25 passed；行内逐字 keep + K2「不许闭」 |
| #199 | 仍挡（⭐ 但其中一条子判据**已翻真**） | 行内「py-spy 无真超时」这一句**已不成立**（2026-10-06 已落 `watchdog_pyspy_dump.py`）；主对象「PID 归属」仍未做 |

⭐ **可闭 0 条**（本批）。下面每条的「闭的是哪一句」都写清了；没有一条能在本批由我判为可闭。

## §2 逐条证据

### A20 — defect_claim_gate 的三个盲区

**逐字判据（行尾 2026-10-07 段）**：
> 「复跑（四条，当场可跑）：grep -n "_CLAIM_ABSENCE_RE" scripts/defect_claim_gate.py · git log --format=%h%x20%ad%x20%s --date=short -S "_CLAIM_ABSENCE_RE" -- scripts/defect_claim_gate.py · sed -n '857,861p' scripts/defect_claim_gate.py · Python311 -m pytest tests/test_defect_claim_gate.py -q（实测 16 passed）」

**逐字阻塞（同行）**：
> 「⚠ 真残余【仍在】（⛔ 别读成「其实没问题」）：出口 _shows_where_looked 只要求 路径:行号 或 一个搜索面…⇒ 差在【出口的强度】…⇒ 要闭本行须先裁「出口够不够」（那是改判据 ⇒ 归用户）。」

**当场重跑**：
```
$ grep -n "_CLAIM_ABSENCE_RE" scripts/defect_claim_gate.py
168:_CLAIM_ABSENCE_RE = re.compile(
201:    实测不成立（见 `_CLAIM_ABSENCE_RE` 上方注释：加主语 4.6% / 去主语 8.8%，
205:    for m in _CLAIM_ABSENCE_RE.finditer(text):
$ git log -S "_CLAIM_ABSENCE_RE" --format='%h %ad %s' --date=short -- scripts/defect_claim_gate.py
b129f3f0 2026-09-23 治病: defect_claim_gate 加「存在性/能力否定」闸 + 喂靶（用户: 病发三次就治病）
$ sed -n '857,861p' scripts/defect_claim_gate.py
（⚠ 现在这里是「唯一性断言闸门」的文案 —— 行号已漂，⛔ 不是原判据的调用点）
$ python -m pytest tests/test_defect_claim_gate.py -q
16 passed in 1.87s   rc=0
```
**补做定位（因为 857-861 已漂）**：
```
$ grep -n "_absence_claim\|_shows_where_looked\|^def main" scripts/defect_claim_gate.py
197:def _absence_claim(text: str) -> list[str]:
211:def _shows_where_looked(text: str) -> bool:
795:def main() -> int:
881:    abs_ = _absence_claim(text)
882:    if abs_ and not _shows_where_looked(text):
```
⇒ ⭐ 闸**在自动通路上**（main 内 881-882），⛔ 不只是定义。行内 `:142` / `:857-861` 两个坐标都已漂（本笔实测 `:168` / `:881-882`）—— 结论不变，坐标须现查。

**四值 = 仍挡**。可闭的那一句 = 「存在性否定闸不在触发表」；它已不成立。阻挡的是行内自己写的「出口够不够 ⇒ 归用户」。

---

### A109 — 没有「提交前必须全套绿」的强制

**逐字判据**：
> 「⭐ 判据（可复跑）：python -X utf8 -m pytest tests/ -q --no-header ⇒ 本笔的 2205/0/284s 可当场复算（⚠ 数字会腐烂，⛔ 别抄）」

**逐字阻塞（行尾）**：
> 「⚠ 但「跑得起」⛔ 不等于「该跑」：本仓是多会话共用一棵工作树，⛔ 别人的在飞会在你跑的时候动 ⇒ ⭐ 全绿与否有一半不取决于提交者（这正是本行 09-26 那次的形态）⇒ 这一条仍归用户裁」

**当场重跑（结构面）**：
```
$ git config core.hooksPath
.githooks
$ ls -l .githooks/pre-commit
45581 字节 · mtime 2026-10-18T13:20     ← 行内记的是 41,563 字节（09-29 版本）
$ grep -nE "pytest +tests/? +|pytest +tests/ |tests/ -q" .githooks/pre-commit ; echo rc=$?
rc=1                                    ← 钩子里**没有**全套 pytest 行
$ grep -oE "tests/test_[a-z0-9_]+\.py" .githooks/pre-commit | sort -u | wc -l
10
$ ls tests/test_*.py | wc -l
298
```
**耗时面（⚠ 转述·未核 —— 本节唯一一个我没有复算的数）**：
> 来源 = 主控 2026-10-31 的实测，逐字：`Programs\Python\Python311\python.exe` · `-m pytest tests/ -q --no-header -p no:cacheprovider --tb=no` · 03:49:30 起跑 · **405.40s** · **2796 passed / 4 skipped / 2 xfailed** · **rc=0**；对照修之前同命令 = **9 failed / 2787 passed / 4 skipped / 2 xfailed / 417.94s**。

⚠ 我 03:55:49 用 **venv 的 python** 起过一次同命令（`train-qlora\Scripts\python.exe`，⚠ 它是启动器 ⇒ 进程表里两条同参 PID），**跑到 46% 被按主控要求停掉**（`taskkill /F /T`，理由：它在污染主控同期的一条内存实测）⇒ ⭐ 那次**没有** summary 行，它留下的 `rc=1` 是外壳在子进程被杀后写的，**⛔ 不是 pytest 的判定，⛔ 别当读数**。
⚠ 两个解释器不同 ⇒ rc 不可混用（本仓已有「同一份代码 3.14→rc=0 / 3.11→rc=1」的实伤记录）。

⇒ 「本仓确实没有一道提交前必须全套绿的强制」**当场成立**（点名 10/298）。⚠ 但钩子从 41,563 → 45,581 字节（10-18 改过），行内对它「只点名几个文件」的描述仍成立、逐字引用须现读。

**四值 = 仍挡**。可闭的那一句 = 「本仓没有提交前全套绿的强制」；事实成立。阻挡 = 行内自己把「是否做成强制」判给用户。

---

### A31 — 记忆库孤儿

**逐字判据**：
> 「⭐ 改成现算（本仓规矩「写命令，别写数字」）：python -X utf8 scripts/gen_memory_index.py --check —— ⭐ 那是唯一产生这三个数的地方。」

**逐字阻塞（行尾）**：
> 「⚠⚠ 卡在哪（⛔ 不写成已做）：审计判 verdict=stale · action=update_cell · k_rules=[K2,K9] ⇒ ⭐ 含 K2（待用户）⇒ 不可闭…待用户点头的只有一件事：是否接受「分层（MEMORY.md 精简 + 全量索引按需查 + 主动 grep）+ 不塞回」这一现状。」

**当场重跑**：
```
$ python -X utf8 scripts/gen_memory_index.py --check
记忆文件 661 个 / MEMORY.md 点名 463 / **未点名 198**    rc=0
```
⚠ 行内最后一次实测是 453 / 265 / 188（2026-10-02）⇒ 现为 661 / 463 / 198：文件 +208、点名 +198、孤儿 +10。
⭐ 三个数都涨，说明分层在**放慢但不止血**这一点仍成立；⛔ 本笔不据此改判据、不改生成器（机制面）。

**四值 = 仍挡**。可闭的那一句 = 「孤儿计数是旧快照」；行内早已改成现算命令并生效。阻挡 = K2「是否接受分层+不塞回」归用户。

---

### U4 — 资金流批量接口未接 daemon

**逐字判据 + 结论（行尾 2026-10-02 段）**：
> 「⭐ 真缺口复核（复算，⛔ 非转述）：get_flow_by_codes 全仓仍只有定义（src/data/money_flow.py:293）＋判据脚本自身（scripts/verify_money_flow_scaling.py:43）两处 ⇒ ⭐ 「批量 ulist.np/get 已实现但未接 daemon」今天仍成立 ✓」

**当场重跑**：
```
$ grep -rn "get_flow_by_codes" src/ scripts/ tests/
src/data/money_flow.py:370:    def get_flow_by_codes(self, codes: list[str]) -> dict[str, dict]:
scripts/verify_money_flow_scaling.py:4/40/43/69/71  （判据脚本自身）
（另有两处 __pycache__/*.pyc 二进制命中，非调用点）
$ grep -rn "verify_money_flow_scaling" src/ scripts/ tests/ .githooks/
（只有 __pycache__ 命中 ⇒ 那个判据脚本仍**零引用**）
```
⚠ 行内写的 `:293` 已漂到 **:370**（文件变长），结论不变。

**旁证（日频采集仍活）**：
```
SELECT COUNT(*), MAX(date) FROM money_flow_daily  →  (11493971, '2026-10-30')
```
（行内 09-27 记 11,361,723 / 09-24 ⇒ 现 +132,248 行、最新 10-30）

**四值 = 仍挡**。可闭的那一句 = 本行最初那句「资金流通道全死」——它早已被本行自己订正为「『全死』过强」，本笔再证一次。**整条不闭**：真缺口（接线）仍在，且首标记自写「保留，不关闭」。

---

### U8 — announcement_parser 长度/重复率判据

**逐字结论（行尾 2026-10-02 段）**：
> 「④ ⇒ ⭐ 结论：两条出口都不可用，且都不是「等你裁」⇒ 本行【机械地挂着】（与 10-01 结论一致），⛔ 本笔不改判、不加标记」

**逐字判据**：
> 「⑤ 可复跑判据（不变）：SELECT COUNT(*), SUM(ok=0), SUM(empty_content=1), SUM(finish_reason='length') FROM llm_calls WHERE ts >= date('now','-7 day')」

**当场重跑（`mode=ro`）**：
```
<EXCLUDED_DATA_ROOT>/database/agent_memory.db   llm_calls存在=0
<EXCLUDED_DATA_ROOT>/database/market_data.db    llm_calls存在=1
近 7 天: (1090, 0, 17, 32)        ← 总 1090 / ok=0 为 0 / 空响应 17 / 被截断 32
全表:    (10185, '2026-09-22 22:53:33', '2026-10-30 23:26:17')
```
（行内 10-01 记的近 7 天是 314 / 11 / 3 / 5 ⇒ 口径相同、窗口不同，⛔ 不可相减）

**四值 = 不属可闭（机制类）**。可闭的那一句 = 「处方已实现、且被更强的先行指标取代」——本笔的 17/32 读数与它不矛盾（空响应与被截断仍在发生，只是被 `check_pending.py` 的 `_reasoning_eaten` 先行指标覆盖）。⛔ 不闭：行内自陈两条出口都不可用（K1 的活没干 + 改审计 action 无方向），再补守卫 = 机制无穷。

---

### A41 — 环境/源的「性质断言」没有复验日

**逐字判据（行尾给命令，⛔ 不给数）**：
> 「⇒ 复跑：python -X utf8 scripts/_scan_nature_claims.py （⚠ 量具在，2026-09-23 落盘）。」

**逐字阻塞（行尾 2026-09-28 段）**：
> 「⑤ ⚠ 仍留着的（⚠ 如实写）：…A41 原意是「给这类断言一个【复验日】」—— 目前只对 github.com 那一条加了，⚠ 这一类还没有统一机制（⚠ 那属新立项，⛔ 不在本条范围）✓ ⛔ 所以本行【保持 🚧】」

**当场重跑**：
```
$ python -X utf8 scripts/_scan_nature_claims.py
扫描面：664 个 .md 文件
命中「性质断言且无复验标记」：137 行
⚠ 这些都是**候选**，不是判决
【对照】同类句子里**带**复验标记的：19 行
rc=0
```
（行内历史读数：116/374 → 120/407 → 119/403 → 118/435；⭐ 全部不同 ⇒ 行内「写命令别写数字」这条设计**按设计工作了**）

**判据在记忆里仍活着**：
```
$ grep -n "复验日" ~/.claude/.../memory/work-style-external-research-source-classes.md
108: 关于环境/源的"性质断言"（不可达/慢/易封/已死）必须带【复验日】…
118: 单次实测 + 无复验日 = 一条**没有到期日的判决**。
```

**四值 = 仍挡**。可闭的那一句 = 「github 不可达」这条具体危害 + 缺复验日；行内 09-28 自己已记「具体危害已修」。⛔ 整条不闭：剩余 137 行候选是**逐行人读**的活，行内自陈「保持 🚧」，且是否立「统一复验日机制」属新立项（归用户）。

---

### A26 — ai_select 默认关闭 → 已开但仍是空转

**逐字阻塞（行尾 2026-10-06 段）**：
> 「③ ⛔ 仍不闭的三条理由：㈠ 本行自写「⚠ 且开之前先答『LLM 出候选进同一套 10 闸门』的口径」⇒ ⭐ 那条口径属 A38 本体，至今未定…㈡ 模块自声明的硬前置含「双账户审计」，本笔只补到决策路径（鳄鱼）那一半 —— llm_call_log 仍只有 portfolio_2 值域（猎豹 0 行）…㈢ 首标记仍 ⏳」

**逐字判据**：
> 「④ 一行可复跑判据：grep -n "^AI_SELECT_ENABLED" src/agent/orchestrator.py ⇒ 应得 = True；⚠ 「它到底动没动」要另跑 .env 那条（见 A52），⛔ 这一条答不了 ✓」

**当场重跑**：
```
$ grep -n "^AI_SELECT_ENABLED" src/agent/orchestrator.py
88:AI_SELECT_ENABLED = True          ← 行内 10-06 记 :87（已漂 1 行，方向已知）
$ grep -c "IWENCAI_API_KEY" .env
0                                   ← 第二把锁仍关（只数不读值）
```
**旁证（本日新事实）**：A52 已于 **2026-10-31 用户裁「不采购，收口」**（账本 A52 状态格首句，`done=True`）⇒ 「第二把锁会不会自己松开」这件事**已定**：不会。⇒ A26 的「开关 True 但零行为变化」这一形态**不变**。

**四值 = 仍挡**。可闭的那一句 = 「要不要开 AI_SELECT_ENABLED」——用户 10-06 已答「开」并已落码。⛔ 整条不闭：A38 的合并口径仍未定 + 双账户审计只一半，首标记仍 ⏳。

---

### A79 — 「全集」是假的 + glob 漏掉的决策页

**逐字判据**：
> 「⚠ 判据可现算（⛔ 别引用本行的数）：python -c "import glob;print(len(glob.glob('docs/decision-*.md')),len(glob.glob('docs/decisions-*.md')),len(glob.glob('docs/pending-decisions-*.md')))"」

**逐字阻塞（行尾 2026-10-07 段）**：
> 「⑤ ⛔ 本条仍不闭（AUDIT-S3.json#A79 = keep + K2 ⇒ 按契约不许闭）：…㈡ 而本格⑥逐字的「入口即全部」仍归人（⛔ 本笔未新建任何「唯一入口」页，照格内⑥的告诫）；㈢ keep → 某值要能重审 action 的那一轮（⛔ 我不动该字段）。」

**当场重跑**：
```
$ python -X utf8 -c "import glob;print(len(glob.glob('docs/decision-*.md')),len(glob.glob('docs/decisions-*.md')),len(glob.glob('docs/pending-decisions-*.md')))"
13 3 3                       ← 并集 19 页（行内 10-02 记 11/2/3 = 16）
$ head -3 docs/decision-all-pending-20260927.md
# 待你裁决的清单【一个切片】—— 53 项
> ⚠⚠ **2026-10-02 订正：本页表头原写「待你裁决的【完整】清单」，⛔ 那个「完整」是假的（实测）**
$ python -m pytest tests/test_handoff_tables_are_rectangular.py -q
25 passed in 1.53s   rc=0    ← 行内 10-07 记 23 passed（测试自身长大了）
```

**四值 = 仍挡**。可闭的那一句 = 「并集动作无产物」（审计 keep 的 stated basis）—— 产物 2 件早在 2026-09-27 落盘（`docs/_decision-pages-index.md` + `scripts/_gen_decision_index.py`）。⛔ 整条不闭：行内逐字 keep + K2，且「入口即全部」是一个**人**才能定义的东西。

---

### #199 — watchdog 多实例 / py-spy 阻塞

**逐字阻塞（原首段）**：
> 「修法（未做，需设计 + 喂靶）：把「心跳新鲜度启发式」换成 PID 归属 —— 锁里记所有者 PID，启动时若该 PID（且命令行含 watchdog.bat）仍存活 ⇒ 退出；否则接管。」

**逐字判据（本行自己 2026-09-27 段给的）**：
> 「⭐ 本笔给一条可复跑的：⭐ 断言那份 .bat 里的 py-spy 调用带一个【真超时】…⭐ 判据 = 在 :killrestart 段里存在一个对本行点名的「阻塞」有效的上界（⚠ 而 --nonblocking 不是它 ⇒ ⭐ 所以这条判据当前不成立）✓」

**当场重跑**：
```
$ grep -n "py-spy\|pyspy\|killrestart" watchdog.bat
19:set DUMPER=...\scripts\watchdog_pyspy_dump.py
110:    REM py-spy runs under a REAL timeout (scripts/watchdog_pyspy_dump.py, backlog 199):
$ ls -l scripts/watchdog_pyspy_dump.py
4963 B · mtime 2026-10-06T11:23
$ grep -nE "timeout|Timeout|kill|wait\(" scripts/watchdog_pyspy_dump.py
48:DEFAULT_TIMEOUT = 20.0 · 71:proc.wait(timeout=timeout) · 73-77:超时后 taskkill /F /T
```
⇒ ⭐⭐ **行内那句「这条判据当前不成立」现在【不成立】了**：2026-10-06 已落一个**真超时**（20s，超时杀整棵进程树，退出码 3 = 让重启继续）。这条子判据**可闭**。

**进程面（只读；⚠ 自匹配已剔除）**：
```
$ wmic process get ProcessId,Name,CommandLine /format:csv | grep -i watchdog
cmd.exe /c ...\watchdog.bat __hidden__          PID 816    ← watchdog 本体
python.exe -X utf8 ...\scripts\watchdog_ctl.py pace 60  PID 12772  ← 本体自己的 helper
其余 4 条命中 = 本探测命令自己的 bash/grep 进程（⚠ 子串扫描会数到旁观者）
⇒ watchdog 本体 = 1 个（与行内 2026-10-01 读数一致）
```
**锁面**：
```
$ cat .watchdog.lock → heartbeat          ← ⚠ 仍是纯心跳，没有 PID
```

**四值 = 仍挡**。可闭的那一句 = 「py-spy 外呼没有真超时上界」——**已闭**（`scripts/watchdog_pyspy_dump.py`，2026-10-06，行内未记）。⛔ 主对象不闭：「把心跳新鲜度启发式换成 PID 归属」仍未做（锁里无 PID），且行内自己警告「改坏 = 夜里没人监督…必须喂靶」。

## §2.5 ⚠ 与既有点头单/裁决单的关系（本批顺手核出的**陈旧前提**，⛔ 本笔不改那两份文件）

本批 9 条里 7 条已被早前的点头单点过名。⭐ 下面 4 条是**按今天的实测**与那两句原文对不上的：

| 出处（逐字坐标） | 原文 | 今天实测 | 后果 |
|---|---|---|---|
| `NOD-SHEET-20261030.md:88` | 「`#199` 批准：停 3 个 watchdog。」（⚠ 该表标 **不可逆 = 是**） | watchdog 本体 = **1 个**（PID 816）+ 它自己的 helper（PID 12772，`watchdog_ctl.py pace`）。⛔ 「3 个」是 09-21 的形状，09-27/10-01 两笔已实测不复现 | ⭐ 若按这句点头并执行，执行者面对的**是唯一的监督者** ⇒ ⛔ 该句应改成「#199 批准：把心跳新鲜度换成 PID 归属（先喂靶）」，⛔ 不要保留「停 3 个」 |
| `NOD-SHEET-20261030.md:14` | 「`A20` 批准：给缺陷闸加回归锁。」 | `tests/test_defect_claim_gate.py` **已存在**，本笔实测 `16 passed` | 该点头句**已无对象**（锁已在）；A20 真未决的仍是行内那句「出口够不够」 |
| `NOD-SHEET-20261030.md:16` | 「`A41` 批准：性质断言须写复验日。」 | 该规则**已在记忆里**（`work-style-external-research-source-classes.md:108-118`），且已有 19 行带复验标记的对照 | 该点头句**对象已部分存在**；A41 真未决 = 要不要把它做成机制（⚠ 审计 D12 已判「无可行验收判据」，行内认同） |
| `ONE-PASS-TICK-20261031.md:54`（A26 选项 A） | 「选 A：**采购 IWENCAI key**（付费 API，归你）」 | **A52 今日已由用户裁定「不采购，收口」**（账本 A52 状态格首句，`done=True`） | 该选项**已死**；A26 只剩「维持现状 + 改账本措辞」这一条路 |

⚠ 两条边界：
1. 本笔**没有**改上述两份文件（它们是别人的产出），也**没有**改账本；
2. 上表只是「原文 vs 今天读数」，⛔ 不是「谁错了」的判决 —— 那两句在写下时可能都是对的（时点量）。

## §3 未做 / 判不了

1. **本批 9 条全部未改任何代码 / 未动账本 / 未写生产库**（只读 + `mode=ro`）。
2. **A109 的「全套绿」只是时点量**：本笔**没有**完成一次全套跑（起跑后 46% 被停，见该节）；引的是主控读数（⚠ 标注为**转述·未核**）。⭐ 无论哪个数都不能说明「本仓是绿的」（行内已写死这条教训）。
3. **A31 的 661/463/198 是生成器口径**，不是「真实记忆文件数」——行内已登记它的已知偏差（子目录不递归、`_backup_*.md` 混入）。本笔**未**重算这些偏差的影响量。
4. **#199 的 PID 归属方案**：本笔只核了「锁里有没有 PID」（没有），**未**评估「改成 PID 归属」的爆炸半径（行内要求喂靶「模拟一个卡死的在位者」）。
5. **判不了的一条**：A41 那 137 行候选中，本笔**没有**人读抽样去估真阳性率（行内历史估值 20–25%）⇒ ⛔ 本笔不说「精度变了」。

## §4 复跑命令（本批逐字用过的）

```
python -X utf8 scripts/backlog_status.py            # 权威未收口读数（本批开工时 580/375/73/132）
grep -n "_CLAIM_ABSENCE_RE" scripts/defect_claim_gate.py
grep -n "_absence_claim\|_shows_where_looked\|^def main" scripts/defect_claim_gate.py
git log --format='%h %ad %s' --date=short -S "_CLAIM_ABSENCE_RE" -- scripts/defect_claim_gate.py
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -m pytest tests/test_defect_claim_gate.py -q
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 -m pytest tests/ -q --no-header
    # ⚠ 本笔起过、跑到 46% 按主控要求停掉（污染同期内存实测）⇒ 本文件的 A109 耗时面用的是主控读数，标「转述·未核」
git config core.hooksPath ; grep -nE "pytest +tests/? +" .githooks/pre-commit
python -X utf8 scripts/gen_memory_index.py --check
grep -rn "get_flow_by_codes" src/ scripts/ tests/
SELECT COUNT(*), MAX(date) FROM money_flow_daily                       # mode=ro
SELECT COUNT(*), SUM(ok=0), SUM(empty_content=1), SUM(finish_reason='length') FROM llm_calls WHERE ts >= date('now','-7 day')   # market_data.db, mode=ro
python -X utf8 scripts/_scan_nature_claims.py
grep -n "^AI_SELECT_ENABLED" src/agent/orchestrator.py ; grep -c "IWENCAI_API_KEY" .env
python -X utf8 -c "import glob;print(len(glob.glob('docs/decision-*.md')),len(glob.glob('docs/decisions-*.md')),len(glob.glob('docs/pending-decisions-*.md')))"
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -m pytest tests/test_handoff_tables_are_rectangular.py -q
wmic process get ProcessId,Name,CommandLine /format:csv   # 筛 watchdog；⚠ 剔除探测自身
```

## §5 边界（两个分母，⛔ 别相减）

- 本批逐条复核 **9 条**（上表 9 行）
- 权威未收口 **73 条**（`backlog_status.py` 首行，2026-10-31 凌晨实测）
- `CLOSURE-STATUS.csv` **93 行**（2026-10-30 01:36 快照，⚠ 已过期 —— 其中 A52 等条目此后已由主线收口）
⇒ ⭐ 这三个数**互不相等**，各是不同口径；本文件只对**第一批没碰过的 9 条**负责。
