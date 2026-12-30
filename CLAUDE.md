# FinAgent Project Context

Chinese Financial Market Super AI Agent — A-share quantitative analysis & paper trading system.

> ## 交接（**2026-09-26 20:0x 更新**）—— **新窗口先读【第 0 份】**
>
> ⚠ 上一个窗口 `bdd4595b`（连续跑 4 天）**撞上模型 1M 上下文上限，打不开了**。
> ⭐ **本节的入口**（2026-09-26 两次订正 —— 原先只指向 09-25 那两份；⚠ 而 09-26 的作业单自称是入口却**不在自动加载的这份里**，⭐ **20:0x 已把它补为第 0 份**）：
>
> 0. ⭐⭐⭐ **`docs/anchor/`** —— **自主推进的【跨轮锚点 · O(1) 入口】**（⚠ 2026-09-29 建立，**取代**下面的旧锚点）：
>    ⭐⭐ **若本文件没被读到**（⚠ 有的 harness 不读 `CLAUDE.md`）⇒ ⭐ **读 `docs/anchor/RESUME.md`**：
>       ⚠ **它【自包含】，⛔ 不依赖任何别的文件**（2026-10-01 建，⭐ 含当前事实/开工三件事/硬规矩/断点）✓
>    ⭐ **接手就两步**：读 **`docs/anchor/NOW.md`**（当前状态，定长）⇒ 再读 **`docs/anchor/LATEST`** 指向的那一块
>    （`docs/anchor/handoff/NNNNNN.md`，**≤4KB**）。
>    ⭐ **实测成本（2026-09-29）**：接手读入 **1,609 字节**（⚠ 旧路径 = **993,873 字节** ⇒ **降 99.8%**）
>    **且不随轮次增长**（⚠ 旧锚点每轮 +5.2KB）✓
>    ⭐ 每轮结束用 **`python -X utf8 scripts/anchor_handoff.py append --from-file <块>`** 追加
>    （⚠ 它会**拒收**超 4KB 或缺 `round/now/next/risks` 字段的块 —— 已喂靶验证 rc=2）。
>    ⚠ **旧锚点没有删**，也**默认不读**：`docs/anchor/LEGACY.md` 是指向它的**指针**（[[work-style-tier-not-delete]]）。
> 0-legacy. ⭐⭐ **`docs/AUTONOMOUS-BRIEF-20260926.md`** —— **旧的跨轮锚点**（994 KB / 11,940 行 / 190 块）：
>    ⚠ **默认不读**（成本随轮次增长）。需要历史时：先 `grep -nE '^#{1,2} '` 列块骨架，**再决定读哪一块**。
>    它的**顶部**有一块 **「⚡ 三十秒接手」**，写着**当前状态 + 下一步 + 待裁 + ⛔ 不要重查的事**。
>    ⭐ **现状（20:0x 实测）**：§7 的 12 条已批准待办 **12/12 走完** · **未收口 201 项** · 本窗口 **16 笔提交**。
>    ⚠⚠ **那两行是 2026-09-26 20:0x 的快照 —— 数字已过期。**
>    ⭐ **2026-09-28 07:5x 实测**：**未收口 184 项 / 总项 535**（⭐ 权威 `python -X utf8 scripts/backlog_status.py`，
>      ⚠ ⛔ 别用手搓正则 —— 锚点 `:630` 逐字记着我手搓得过 184/182 **两次都错**）。
>    ⭐ 本锚点**每轮往末尾追加一块**，**最末块 = 当前状态** ⇒ 要现状就读文件末尾，⛔ 别信上面这行的数。
>    ⭐ **接手点**：先做 `docs/openitems-triage-20260926/gapfix-2.json` 的 **`by_risk.text_only`（17 条）**
>    （⚠ 每条开工前先 `grep` 账本那个对象 —— ⚠ 实测多条**早已收口**）。
>    ⚠ **与下面第 1 份的分工**（⛔ 别把「两套今天」撞在一起）：
>    **本锚点 = 我自己的状态机**（每轮开工第一眼读）· **`HANDOFF-20260926.md` = 当天踩过的坑**（要坑清单时读）
>    · **两份 `pending-decisions` = 等【用户】点头的事**（只在要裁决时读）。
> 1. ⭐⭐ **`docs/HANDOFF-20260926.md`** —— **09-26 白天的作业单**：
>    §1 有 **32 条坑**（⚠ 这是 2026-09-26 快照；该数会随当天继续增，⛔ 别当固定值 —— 以 `docs/HANDOFF-20260926.md` §1 的实际行数为准）· §3 待做顺序 · §5 口径/分解附条件 ·
>    ⚠ 含两条**会误导人的旧结论的订正**（见下）。
>    ⚠ **进度（20:0x）**：它的 §3① `text_only` 与 §3② 账本事实标注**都已完成**；§3④ 的 `later` 桶剩余项**全部受阻**（理由写在锚点里）。
> 2. **`docs/HANDOFF.md`** —— 09-25 那次交接的入口（资产在哪 · 哪些坑不要重复挖）。
> 3. ⭐ **`docs/pending-decisions-20260925.md`** —— **活入口：待用户裁的清单**（逐条可打钩）。
>    ⚠ **2026-09-26 夜订正**：`#170` 那条「一次只读对账会真对生产库做 DDL/ALTER」是**无条件**写法、与源码不符；
>    ⭐ 真形状 = **条件性安全**（三条 `ALTER` 各自带 `if 列不在` 守卫，而生产库那三列**实测都在**）
>    ⇒ ⛔ 不是「会写生产」，而是「**今天不会，而它的安全是借来的**」。**要你裁的那件事不变**。
> 4. **`docs/pending-decisions-20260926.md`** —— 09-26 新立的第二份待裁清单（两轴框架：动作域 × 风险/授权，**24 条**）。
>
> ⚠⚠ **一条 2026-09-26 必须知道的现状（否则会把预期行为读成故障）**：
> - ⭐ **「运行期没写日志」≠ 缺口** —— 先查**今天是不是交易日**。实测：**2026-09-25 是中秋节、09-26 是周六**
>   （本仓日历 `is_fallback=False`），而 09-24（交易日）那天有 **2521 行**输出、**13 个调度事件全触发**；
>   假期 **88 行 / 2 个**；周末 **18 行 / 0 个**。
>   ⇒ ⭐ 判据：**下「今天没有 X / X 停了」的结论之前，先问「今天是【什么日子】」**（交易日/假期/周末）。
>
> ⚠ **两条必须先知道的现状**（2026-09-25 实测，**仍然有效**）：
> - **两个账户的下单入口被代码闸死**：`src/simulation/paper_broker.py:27 FAST_TRACK_READ_ONLY = True`
>   （账户集 `{"main_paper","portfolio_2"}`，**故意不入 config**）⇒ **只产信号、不下单**。
>   ⇒ 任何「今天有没有成交」的问题，答案默认是「没有」；⛔ 别把 0 笔成交读成「通路坏了」。
> - **CLI 自动调度是死的**：`FinAgent_PreMarket` / `_PostMarket` / `_NightLearn` 三个计划任务
>   **全部 Disabled** ⇒ 下面那条 `schedule run-daily` **不会被自动触发**；
>   真正在跑的是进程内 `TradingScheduler`（`web_server`）。
>
> ✅ **已了**：`DEEPSEEK_API_KEY` **已于 2026-09-26 轮换**（⚠ **用户声明**，2026-09-26 两次 ——
> 我**无法独立验证**，因为验证要读那个值 ⇒ ⛔ 我不读）。
> ⭐ 它曾进过 `bdd4595b` 的 transcript 与 `<EXCLUDED_DATA_ROOT>\session-archive\` 的存档副本
> ⇒ ⚠ **一条我【未核】的**：轮换是否**包含在服务商侧吊销旧 key** —— ⛔ 我查不到（⚠ 验证要读值或查服务商控制台，两样我都做不了）⇒ ⭐ **所以「旧值已失效」这句【不能断言】**：⚠ 若只是【新增一把】而没吊销旧的，那两处副本里的旧值**仍是活的暴露面**。

## ⛔ 运行纪律（2026-09-29 用户点名四问后定 · ⚠ **改的是操作路径，⛔ 不是新闸**）

> ⚠ 来源：用户逐字点名「① TASK 占比太低 · ② MECH 效率太低 · ③ 需要减少回报次数 · ④ OTHER 占比高」
> ⇒ 分析 + 检索（⚠ **两条通路都坏了**：本地检索池 1/5 健康、直连 `curl` 三个全 `000`
> ⇒ ⛔ **不把「搜不到」写成「没有文献」**）+ 外部复核 `docs/audit-staleness-20260925/deepseek-mech-vs-task-20260929.md` ✓
> ⛔ **本段不新增任何守卫 / 钩子 / 告警 / 自动动作**（外部复核逐字：「人类点名问题 ≠ 解冻，
> 除非明确说『允许改机制』」）⇒ ⭐ **只约束【我自己的操作路径】** ✓

### A. 量具：`OTHER` 已改名 `UNJUDGED`，且它一超过 10% 比例就【无效】

⭐ `scripts/mechanism_self_service.py` 实测：**TASK 0.07 那个数【不可信】** ——
它的词表认不出任务面的落点措辞（「X 落地并收口」）⇒ 把它们全倒进第四类
⇒ ⭐ **手工口径 TASK ≈ 0.58**（43 笔逐条人读）✓
⇒ 现在：**`UNJUDGED > 0.10` ⇒ 打印「本次比例无效，不参与决策」+ 逐条列出标题原文** ✓
⛔ **⛔ 不许为了让它好看去扩词表** —— ⭐ 判不出就 **列出来给人读**（那才是诚实）✓

### B. 三条【操作路径】约束（治「订正我自己的机械性错误」占机制 44%）

⚠ 实测：一晚 8 笔订正，**全部绕过已有守卫** ⇒ ⭐ 杠杆是**减少我产出的错**，⛔ 不是加守卫 ✓

1. ⭐ **时刻：⛔ 不手写** —— 只从 `git log --date=format:%H:%M` 或**当场**的 `date` 读；
   ⚠ **读不到就不写**。⭐ 且 `date` 与那次写入**必须在同一个命令里**（⚠ 当晚犯了 4 次）。
2. ⭐ **要一个数之前，先问「谁已经产生过它」** —— 先跑**那个唯一产生它的地方**
   （⚠ 本仓常有的：`backlog_status.parse()` / `scripts/mechanism_self_service.py` /
   `logs/tmp/` 里前任留下的一次性工具）⇒ ⛔ **不另写一个尺子**。
   ⚠ **确实必须临时写** ⇒ ⭐ **先把命中的对象【原样打出来】读一遍，再下结论** ✓
   （⚠ 当晚 7 次提取器打滑，全部靠这一步当场抓住）
3. ⭐ **改账本：只走 `scripts/_ledger_edit.py`**（⛔ 不手改状态格、⛔ 不手工追加表格行）
   ⇒ 改完**当场跑那 6 个账本闸**（⚠ 当晚两次「闸红了半天我不知道」，代价=返工）✓
4. ⭐⭐ **提交前核【暂存区 + numstat】**（⚠ 2026-09-29 实伤）：`git add <路径>` 会**卷走那条路径上
   **所有**未提交的改动** ⇒ ⚠ 当晚一笔「A109」的提交里**夹带了上一轮「A43」的账本改动**（⚠ 同一条路径）
   ⇒ ⭐ 提交前必看两样：**① `git diff --cached --name-only`（⛔ 不得含别人的在飞）·
   ② `git diff --cached --numstat`（⚠ 行数与【本次改动量】对得上吗）** ✓
   ⚠⚠ **补充（2026-09-29 当晚又踩一次）**：⭐ **`git checkout -- <路径>` 是【从暂存区】恢复，⛔ 不是从 HEAD**
   ⇒ ⚠ 若那处改动**已经被 `git add` 过**，`checkout --` 会**把坏的那份又写回工作区**（⚠ 看起来"还原了"）✓
   ⭐ **正确顺序**：**先 `git reset -q HEAD <路径>`（撤出暂存区）⇒ 再 `git checkout HEAD -- <路径>`** ✓
5. ⛔⛔ **共享工作树上【禁用裸 `git stash`】**（⚠ 2026-09-29 差点出事）：本仓**多人/多会话共用**一棵工作树
   ⇒ ⭐ `git stash` 会把**所有人的在飞改动一起藏起来**（⚠ 当晚工作树上有**别人的三个文件**）
   ⇒ ⭐ **要「回到改动前」比一比** ⇒ ✅ 用 **`git show HEAD:<路径> > 临时文件`**（⛔ 不动工作树）
   或 **`git stash push -- <只我的路径>`**（⚠ 带路径 = 只藏我的）✓
   ⚠ 同族：本仓「**git 写操作必须隔离**」—— ⛔ 而 `stash` 就是一次**全局写操作** ✓

### C. 回报规则（③ 减少回报次数）

⚠ 实测：一晚 **10 个跨轮记录块 / 4.3 小时**（≈ 每 26 分钟一次）⇒ 人明确说「太多了」✓
⭐ **规则（事件驱动 + 上限）**：
- **A 需人裁决 / 授权** ⇒ 立即 · **B 安全 / 数据一致性 / 事故** ⇒ 立即 ·
  **D 阻塞 / 方向偏离** ⇒ 立即（⚠ 同因 4 小时 ≤1）
- **C 交付物落盘 / 任务完成 / 测试通过** ⇒ ⭐ **合并**（同任务 90 分钟合并 · 4 小时常规 ≤1）
- ⛔ **不属于 A/B/C/D ⇒ 对话里不开口**（⭐ 写进锚点块即可，⛔ **不在对话里复述一遍**）
- ⭐ **判据**：人需要知道的是「**是否需要他行动 · 风险 · 不可逆变化 · 方向偏离**」—— 其他不报 ✓
- ⚠ **复核**：若人主动追问变多、或漏裁决/漏风险 ≥1 ⇒ ⭐ **频率调高**（⛔ 不许一路降到听不见）

### D. 可证伪（⚠ 达不到就回滚，⛔ 不许靠「下次注意」）

· `UNJUDGED` 仍 >10% 或与人工复核差 >2 倍 ⇒ **修量具是错的** ⇒ 该量具**退役**，不用于决策
· 下一个**同长度窗口**「订正自己的错」**>4 笔**、或重复类不消失 ⇒ **B 的杠杆错** ⇒ 回滚
· 降到 ≤2 块 / 4.3h 后，若人追问 >1/天 或 漏裁决 ≥1 ⇒ **太低**，调高

## Project Info

- **Python**: `C:/Users/<USER>\AppData\Local\Python\pythoncore-3.14-64\python.exe`
  - ⚠ **2026-10-16 订正（用户裁定：以 Python 3.14.6 为准）**：旧宣告写的是
    `C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe`，**那不是** `python` 解析到的那一个。
    实测：`python -V` = **3.14.6** · `python -c "import sys;print(sys.executable)"` = 本行这条路径
    （`command -v python` → `…/WindowsApps/python` 是 shim）。⇒ 全仓 rc 读数按 **3.14** 解释；
    ⚠ 已知实伤：同一份未改动代码 **3.14→rc=0 / 3.11→rc=1**（浮点最后一位）⇒ 报 rc 必须先说「哪条 python」。
- **Data**: `<EXCLUDED_DATA_ROOT>/database/market_data.db`, `<EXCLUDED_DATA_ROOT>/minute_bars.db`
- **Web**: http://localhost:8888
- **LLM**: deepseek-flash (DeepSeek-V4.1-Flash, primary) via `DEEPSEEK_API_KEY` in `.env`

## Key Commands

```powershell
# Launch dashboard
python -m src.web_server

# Daily pipeline
# ⚠ 2026-09-25 实测：这条**不会被自动触发** —— 调它的三个计划任务
#   (FinAgent_PreMarket / _PostMarket / _NightLearn) 全部 Disabled。
#   手动跑仍可用；日常调度在进程内 TradingScheduler（web_server）里。
python -m src.main schedule run-daily

# CLI help
python -m src.main --help
```

## 联网检索（⚠ 2026-11-07 用户**第二次**点名）

⛔ **不用 wigolo**：本机引擎池实测常年 `healthy 1/5`（duckduckgo/wikipedia/marginalia soft-deadline
timeout、mojeek 403，只剩 bing），且会把多关键词**拆成单词**匹配，返回词典释义/同名期刊。

✅ **正确通路 = 盘上已有的 `logs/tmp/_ds_search.py`**（DeepSeek 官方 tools 接口）：

```bash
python -X utf8 logs/tmp/_ds_search.py search "<query>" [count] [--content]
python -X utf8 logs/tmp/_ds_search.py fetch  "https://..."
```

- 端点 `POST https://api.deepseek.com/v1/tools/search`（`query`/`count`/`need_content`）· `/v1/tools/fetch`（`url`）
- 键 `.env` 的 `DEEPSEEK_API_KEY`：⛔ **只打 `key_len`，不打值**（脚本自身已如此）
- ⚠ 该件被 `docs/` 下 **10+ 份文档按路径引用，却住在 `logs/tmp/`（临时区）** ⇒
  **挪动前必须先 `grep -rl "_ds_search" .`**
- ⚠ **检索空结果 ⛔ 不许写成「没有文献」**：先换通路，再换关键词，两条都试过才允许写「未检到」

## Available Skills

> ⚠️ **注册面分两类（2026-09-21 实测订正 —— 原话「不注册本地 skill」只对扁平型成立）**：
> - **扁平 `.md`**（下面列的那 17 个，如 `daily-check.md`/`finagent.md`）**未注册** ⇒
>   它们调不到 `Skill()`，**要直接 `Read .claude/skills/<name>.md`**。
> - **目录型**（`<name>/SKILL.md`）**已注册** ⇒ `banner-design` / `brand` / `design`(显示为 `finagent:design`) /
>   `design-system` / `slides` / `ui-styling` / `ui-ux-pro-max` 出现在系统提示里，**可以用 `Skill()` 调**。
> - 另有大量 gstack / superpowers 用户级 skill 已注册（`/browse` `/careful` `/guard` `/context-save`
>   `/context-restore` 等）—— **动手前先看系统提示的 skill 清单，别凭记忆说「没有」**。
> ⇒ 判据：`Skill('x')` 之前先确认 x 属于哪一类；扁平型**直接 Read**，别先试工具。
>
> 🔁 **skill 里的数字与行号必须自适应（2026-09-21 加；这条 skill 自己会违反，所以写在这里）**：
> - **任何「N 个因子 / N 条 / N 行 / N 万」都不许写死** —— 要么给**一行派生命令**，
>   要么显式标「**这是 <日期> 的快照**」。
>   ⚠ 实测：`factor-flip-rules.md` 写「33 因子全 FAIL、0 live」时，真值是 **44 因子 / 2 wired / 11 untested**；
>   `ready-check.md` 样例里的分钟线 **5,104,962** 实测已 **16,626,364**（3.3×）。
> - **引用代码一律 cite 符号名，行号只作附注**：`_check_stop_loss_portfolio_sqlite`
>   （`trading_daemon.py:2837`）而非裸 `trading_daemon.py:2591` —— 实测该处**已漂 +246 行**。
> - **判据**：`grep -nE "[0-9][0-9,]{2,} *(条|个|行|万|亿)" .claude/skills/*.md` 的**每一条**都能回答
>   「**这个数从哪来、怎么重算**」；答不出的就改成派生。
> - ⚠ **但带日期的历史实例要保留**（如 `coverage-audit.md` 的「2026-09-07 实锤：325 只(29%)」）——
>   **那是证据，不是当前基线**。**改的是「冒充当前值的旧快照」，不是「标明日期的历史事实」。**
> - ⚠⚠ **写进 skill 的派生命令，自己必须先原样跑一遍**（2026-09-21 实伤）：我一度写
>   `ls src/**/*.py | wc -l` 当判据 —— **bash 默认无 `globstar`，它静默返回空**，
>   而空输出看起来像「没有文件」。**⇒ 与「守卫从未触发」同族：静默失败与正常不可区分。**
>   非交互 shell 里用 `find <dir> -name '*.py' | wc -l` 或 `python -c "import pathlib as P;print(len(list(P.Path('src').rglob('*.py'))))"`。

- `/finagent` — Full project reference: architecture, module reference, CLI, pipeline stages, dual accounts, API endpoints, troubleshooting
- `/audit-liveness` — Mandatory liveness/self-heal lens for any FinAgent audit or守护/自愈改动 (crash vs freeze vs zombie vs silent-failure)
- `/daily-check` — 8-point daily operational status check (health/daemon/scheduler/trades/data/briefings/portfolio/dashboard)
- `/dashboard` — Dashboard data-source mapping & correctness/hallucination verification
- `/data-check` — Data coverage & freshness check (stock daily / minute bars / index)
- `/db-consistency` — Trades & DB cross-table consistency check (positions↔trades↔cash↔snapshots + phantom/after-close detection)
- `/data-pipeline` — Data source availability (money flow / dragon tiger / margin / block trade / fund holdings / valuation)
- `/data-storage` — Storage architecture, cache strategy, backup planning
- `/holding-check` — Dual-account holding duration & time-stop check
- `/learning-check` — Learning/reflection system check (memory DB integrity, T+N backfill health, phantom-memory contamination)
- `/hunter-pool` — Hunter (猎豹) no-trade / candidate pool diagnosis
- `/ml-training` — ML direction-prediction models (⛔ closed 08-30 — maintenance/history only, not for new alpha)
- `/factor-researcher` — LLM 研究员化 factor hypothesis propose/backtest/review loop + A1-A5 anti-cheating gates (the only live alpha lever)
- `/position-lifecycle` — Buy/sell code paths, stop-loss/prune/liquidation, table schemas
- `/ready-check` — 8-point pre-market readiness
- `/signal-check` — Signal generation & conflict/anti-hedging test
- `/trade-check` — Dual-account trading readiness

## Architecture

```
Data (akshare + Sina → SQLite) → Analysis (regime/technical/sentiment)
  → AI Agent (LLM + multi-strategy voting) → Simulation (paper trading + T+1)
  → Memory (vector embeddings + forgetting curve)
```

## Dual Accounts

| Account | DB Name | Capital | Role |
|---------|---------|---------|------|
| Hunter (猎豹) | main_paper | 50,000 | Intraday fast trading via TradingDaemon |
| Validator (鳄鱼) | portfolio_2 | 500,000 | Post-market deep analysis via AgentOrchestrator |
