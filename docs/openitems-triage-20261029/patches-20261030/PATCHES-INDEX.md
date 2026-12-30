# B 类「补丁件」索引 · 2026-10-30（支线① · 冻结态）

> **状态：MECH_FROZEN 生效中。** 本目录只产出补丁件：⛔ 未应用任何补丁、⛔ 未改 `src/**`、⛔ 未改账本、⛔ 未提交。
> 唯一 diff（`T4.diff`）只做过只读校验：`git apply --check docs/openitems-triage-20261029/patches-20261030/T4.diff` → **rc=0**（未落地）。
> 冻结依据（已对原文）：`docs/anchor/MECH-FROZEN.md:13` 逐字「**只有三类解冻**：**① 人类明确指令 ② 可复现的任务阻塞 ③ 安全 / 数据一致性 / 错误落盘事故**」；判例原文在 `CLAUDE.md:68` 与 `docs/anchor/MECH-THAW-20261030.md:16`：「**人类点名问题 ≠ 解冻，除非明确说『允许改机制』**」。
> ⚠ 同一天本仓**另有一份** `docs/anchor/MECH-THAW-20261030.md`（v6 线第 10 次解冻：用户逐字「允许改机制」，范围由该会话自划为效率类，§3.3 红线不变）。本任务收到的指令是「⛔ 一律不落地、不改任何源码」⇒ 对补丁件仍是冻结态：9 条 `new_mechanism` 不在任何效率授权内，其余也各自需要裁决。

## 0. 三个数（反算命令见 §3）

| 数 | 值 | 说明 |
|---|---:|---|
| 有补丁 | **1** | `T4.diff`（唯一一条 <20 行、根因确定、可只读复现） |
| no_patch | **27** | 含 5 条「已经落地」与 22 条「不能/不该在此刻成补丁」 |
| 其中 `new_mechanism` | **9** | 6 / N5 / U4 / O4 / 4 / 16 / 40 / #163 / #199 —— **即使有人补出 diff 也不许应用** |
| 分母 | **28** | 上一轮 triage 报的 B 类条目数 |

- 1 + 27 = 28 ✓ · `new_mechanism` 9 条全部落在 no_patch 内（0 条有补丁）。
- ⚠ **一处必须同时打出的订正**：28 条里 **5 条（H2 / 35 / 57 / 77 / #80）本轮复核为「代码已落地」**（证据在各行）⇒ 实际仍需补丁的条目 = **23**。
  ⛔ 分母不偷改：本索引仍按上轮口径打 **28**，订正另列。
- `freeze_class` 判据（统一一句话）：**这个改动会不会让系统多做一件它原本不做的事？** 会 = `new_mechanism`；只是让一条本来就该通的路径不再崩 = `bug_fix`；两者都不是或尚未定 = `undecided`。

## 1. 逐条（28 条，按上轮 B 清单原序）

### 6
- 一句话: 前向影子只有闸，没有影子表与写者，前向样本从未产生。
- 处置: `no_patch` —— 需新建表 + 每交易日写者，属新机制；补丁形态无法诚实表达（一个 diff 同时改动 schema 与写者）。
- freeze_class: `new_mechanism`
- 判据: 会 —— 系统会多出「每交易日写一行影子样本」这件它现在不做的事。
- repro:
  ```
  python -X utf8 -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print('shadow_tables=',c.execute('''SELECT COUNT(*) FROM sqlite_master WHERE name LIKE '%shadow%'''').fetchone()[0])"
  ```
  → `shadow_tables= 0`；另 `ls src/agent/*shadow*` 只有 `forward_shadow_gate.py`（无写者）。
- expected_after: 连续 5 个交易日影子表行数 > 0，且生产代码里有 1 处消费（现在消费 = 0）。
- risk: 中 —— 新增写者会给分析线加一条每日动作与一张新表；写错会污染回测输入面。

### A41
- 一句话: 记忆/文档里 137 行「性质断言」没有复验日。
- 处置: `no_patch` —— 写入面在 `memory/` 与 `docs/`（不是 `src/**`），且属记录制度变更，需授权。
- freeze_class: `undecided`
- 判据: 未定 —— 给断言加「复验日」不改运行行为，但记忆是全局生效的（改错会误导之后所有会话），够不上纯 `bug_fix`。
- repro:
  ```
  python -X utf8 scripts/_scan_nature_claims.py
  ```
  → `命中「性质断言且无复验标记」：137 行`；`【对照】同类句子里带复验标记的：19 行`（rc=0）。
- expected_after: 137 行的每一条带（复验日 + 判据），或显式标为历史快照。
- risk: 低（运行面） / 高（认知面）—— 不动代码，但记忆是跨会话的权威输入。

### A95
- 一句话: `factor_env_map.run()` 跑不完：每个因子新建一个 backtester，`_data` 缓存挂在实例上 ⇒ 44 次全表载入。
- 处置: `no_patch` —— 修法要动类结构（缓存提为模块级/跨实例），不是 <20 行的局部改；且复现要 7–8 GB。
- freeze_class: `bug_fix`
- 判据: 不会 —— 只让一条本来就该跑完的路径跑完，不新增动作。
- repro: `unverified`（诚实标注）—— 复现需 44 次全表载入、约 7–8 GB 常驻，会挤占正在跑的 daemon 与本机内存；本轮**不跑**。静态证据：`src/agent/factor_backtester.py` 的 `_data` 挂在实例上，`factor_env_map.run()` 逐因子新建实例。
- expected_after: 同参跑一次 `run()` 能结束并落 `docs/factor-environment-map.json`。
- risk: 中 —— 缓存若被提升为共享可变对象，44 个因子之间会互相串场（错值比慢更坏）。

### N5
- 一句话: `docs/factor-environment-map.json` 停更且零消费者。
- 处置: `no_patch` —— 依赖 A95 先修；产物去留（接消费 vs 作废）需裁定。
- freeze_class: `new_mechanism`
- 判据: 会 —— 接消费 = 新增一条读路径；删产物 = 不可逆。
- repro:
  ```
  ls -l docs/factor-environment-map.json
  grep -rln "factor-environment-map\|factor_environment_map" src --include=*.py | grep -v factor_env_map.py | wc -l
  ```
  → `297989 B · 2026-10-17 14:33`；生产方之外命中 **0**。
- expected_after: A95 跑完后，产物被至少 1 处生产代码读取，或被明文作废。
- risk: 低 —— 只是文档/产物；但「接消费」会改变下游因子环境判定。

### N6
- 一句话: `or 0` 家族：`src/**` 293 处把「缺失」当合法 0。
- 处置: `no_patch` —— 类级口径未定（哪些文件允许、哪些禁止），逐文件改才是正解。
- freeze_class: `undecided`
- 判据: 未定 —— 有的改法是「缺省改成报错」= 新行为；有的只是补默认值。
- repro:
  ```
  grep -rnE '\bor 0\b' src --include=*.py | wc -l
  ```
  → `293`（与 `grep -rcE` 逐文件加总同为 293；原条写的 597 是含 tests/scripts 的另一口径）。
- expected_after: 先落一张「文件 × 允许/禁止」表，再按表改；改完命中数按表下降。
- risk: 低 —— 但改错会把合法缺省变成异常，把安静路径变成崩溃。

### U4
- 一句话: 批量资金流 `get_flow_by_codes` 已实现，但 daemon 从未调用。
- 处置: `no_patch` —— 接线 = 新机制（daemon 会新增一类实时外部请求）。
- freeze_class: `new_mechanism`
- 判据: 会 —— daemon 每 tick 多打一次批量接口（现在 0 次）。
- repro:
  ```
  python -X utf8 -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print(c.execute('''SELECT date,COUNT(*) FROM money_flow_daily GROUP BY date ORDER BY date DESC LIMIT 3''').fetchall())"
  grep -rn "get_flow_by_codes" src --include=*.py
  ```
  → `2026-10-30 5193 / 10-29 5195 / 10-28 5193`；`get_flow_by_codes` 只在 `src/data/money_flow.py:370` 定义（daemon 调用 0）。
- expected_after: daemon tick 内调用批量接口，且 `scripts/verify_money_flow_scaling.py` 结论为「缩放一致」。
- risk: 中 —— 新增实时请求频率，撞限频会连带影响同进程的行情拉取。

### H2
- 一句话: 账本记「web_server.py:1191 守护未扫描」—— 该地址现在是 `get_today_trades_for_review()`；守护已按符号重写并接线。
- 处置: `no_patch: already_landed` —— 代码已在；**剩下的是账本状态格未改**（属 C 类动作）。
- freeze_class: `bug_fix`
- 判据: 不会 —— 只是让本来就该报的「未扫描」异常报出来。
- repro:
  ```
  grep -n "daemon_unscanned_is_abnormal\|TRADING_SCAN_GRACE_S" src/web_server.py
  ```
  → `:1298 TRADING_SCAN_GRACE_S = 600` · `:1301 def daemon_unscanned_is_abnormal(...)` · `:1496 elif daemon_unscanned_is_abnormal(d): score -= 15; issues.append("守护未扫描")`。
- expected_after: 已达成（`trading_daemon.py:538-550` 维护 `status_since`，注释逐字点名 `T-5 / H2 / #35`；回归 `tests/test_daemon_unscanned_has_a_duration_dimension.py` 在）。
- risk: 低（已落地）；⚠ 剩余风险在账本侧：若不改格，会一直以「未收口」计价。

### O4
- 一句话: 概念采集被计划任务打断仍记 rc=0；进度表停在 2026-09-13。
- 处置: `no_patch` —— 「业务完成」判据是新机制，且改的是计划任务/调度面。
- freeze_class: `new_mechanism`
- 判据: 会 —— 系统会多一条「进度表是否推进」的完成判据/告警。
- repro:
  ```
  python -X utf8 -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print(c.execute('''SELECT MAX(updated_at),COUNT(*) FROM _concept_board_progress''').fetchone())"
  ```
  → `('2026-09-13 00:22:25', 375)`（截至 2026-10-30 已 47 天未更新）；同任务 `schtasks` 10-29 23:30 `rc=0`。
- expected_after: 「进度表 updated_at 前进」成为完成判据；停更会报出，而不是 rc=0。
- risk: 中 —— 改计划任务/判据；误报会淹没真告警。

### T4
- 一句话: sqlite 分支的 `PaperPortfolio` 从不建 `_session`，`trading_daemon.py:2211` 的 `pf._session.commit()` 会 AttributeError。
- 处置: **有补丁** —— `T4.diff`（+5/−1，未落地；`git apply --check` rc=0）。
- freeze_class: `bug_fix`
- 判据: 不会 —— 只是让一条本来就该通的 commit 路径不再崩。
- repro:
  ```
  "C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 -c "import sys;sys.path.insert(0,'.');from src.simulation.portfolio import PaperPortfolio;p=object.__new__(PaperPortfolio);p._use_sqlite3=True;print('hasattr(_session)=',hasattr(p,'_session'));p._session.commit()"
  ```
  → `hasattr(_session)= False` + `AttributeError: 'PaperPortfolio' object has no attribute '_session'`（rc=1）。
  ⚠ 必须用 3.11：3.14 下 `import` 就缺 `sqlalchemy`（`ModuleNotFoundError`），测不到目标缺陷；且用 `object.__new__` 绕过 `__init__`，**不写库**。
- expected_after: 同命令不再抛；sqlite 路径改走 `_conn.commit()`，ORM 路径保持 `_session.commit()`。
- risk: 低 —— 只影响 sqlite 分支一次提交；⚠ 语义差异：`_conn.commit()` 提交整条连接上的事务（同连接若有别的未提交写会被一并提交）。

### 1
- 一句话: `observation_factor_pnl` 近日只有 10–12 行/日；09-24 整场失败没有收口证据。
- 处置: `no_patch` —— 根因未定位（需复跑 09-24 同参失败样本）。
- freeze_class: `undecided`
- 判据: 未定 —— 若是互斥覆盖，修法会改变写入口径；若是采集失败，修法是重试。
- repro:
  ```
  python -X utf8 -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print(c.execute('''SELECT date,COUNT(*) FROM observation_factor_pnl GROUP BY date ORDER BY date DESC LIMIT 4''').fetchall())"
  ```
  → `2026-10-30 10 / 10-29 12 / 10-28 12 / 10-27 12`。
- expected_after: 复现 09-24 失败并留输出；或连续 N 日行数稳定后把「N 日」写成判据。
- risk: 中 —— 动 PnL 写入口径会重算历史 pnl，直接影响因子判决。

### 4
- 一句话: `factor_registry.seed()` 只有 CLI 调用，scheduler 无接线。
- 处置: `no_patch` —— 加每日 seed = 新机制。
- freeze_class: `new_mechanism`
- 判据: 会 —— 系统每天多一次写注册表的动作。
- repro:
  ```
  grep -rn "seed(" src/agent/factor_registry.py
  grep -c "seed" src/agent/scheduler.py
  ```
  → `factor_registry.py:617` 一处 `print(seed(), ...)`（CLI）；`scheduler` 命中 **0**。
- expected_after: 每日 seed 执行并留 last_sync；或明文裁「只走 CLI」。
- risk: 低/中 —— 前提是 seed 幂等；未证幂等前接线可能重复插行。

### 16
- 一句话: 14 张观察表的 cadence 未逐表定义，`policy_events` 已停在 2026-10-19、`plate_boom` 停在 10-28。
- 处置: `no_patch` —— 需先定义逐表 cadence 与 freshness 判据（新机制）。
- freeze_class: `new_mechanism`
- 判据: 会 —— 新增 freshness 判据/告警。
- repro:
  ```
  python -X utf8 - <<'PY'
  import sqlite3
  c = sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro', uri=True)
  ts = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'observation_%'")]
  for t in ts:
      print(t, c.execute('SELECT MAX(date) FROM %s' % t).fetchone()[0])
  PY
  ```
  → `observation_policy_events 2026-10-19` · `observation_plate_boom 2026-10-28` · `daban_opportunity / sentiment / overseas_macro 2026-10-30`。
- expected_after: 每表有 cadence 与「到期未更新」判定。
- risk: 低 —— 只加判据；但阈值定错会每天误报。

### 35
- 一句话: 同 H2（开盘固定 −15 的那条守护）—— 已按符号重写并接线。
- 处置: `no_patch: already_landed` —— 剩账本状态格（C 类）。
- freeze_class: `bug_fix`
- 判据: 不会。
- repro:
  ```
  grep -n "status_since" src/agent/trading_daemon.py
  ```
  → `:538` 注释逐字「账本 T-5／H2／#35（2026-10-01）：维护 status_since」· `:550 self._status["status_since"] = time.time()`。
- expected_after: 已达成。
- risk: 低（已落地）。

### 40
- 一句话: 概念采集打断记 rc=0（与 O4 同根）。
- 处置: `no_patch` —— 同 O4。
- freeze_class: `new_mechanism`
- 判据: 会。
- repro: 同 O4（`_concept_board_progress` MAX(updated_at) = `2026-09-13 00:22:25`）。
- expected_after: 同 O4。
- risk: 中。

### 42
- 一句话: valuation 回补在跑，但覆盖率从未与分母一起验收。
- 处置: `no_patch` —— 需要一次覆盖率报表（一次性只读查询），不是代码缺陷。
- freeze_class: `undecided`
- 判据: 未定 —— 报表本身不改行为；若之后加验收闸才是新机制。
- repro:
  ```
  python -X utf8 - <<'PY'
  import sqlite3
  c = sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro', uri=True)
  print('valuation_daily', c.execute("SELECT date, COUNT(*) FROM valuation_daily GROUP BY date ORDER BY date DESC LIMIT 3").fetchall())
  print('stock_daily', c.execute("SELECT COUNT(*) FROM stock_daily WHERE date='2026-10-30'").fetchone())
  PY
  ```
  → `valuation_daily 2026-10-30: 50 行`；`stock_daily 2026-10-30: 7113 行`。⚠ 两个分母不同（50 是 valuation 表的当日行数，7113 是行情当日标的数）——⛔ 不许直接相除掉结论。
- expected_after: 一张「覆盖率 = 分子/分母（各自口径写明）」报表落盘，并定义验收阈值。
- risk: 低 —— 只读报表；验收闸落地才动行为。

### 57
- 一句话: replay 的「猎豹固定池」已补轮转——`hunter_visible_pool(day, decision_time)` 与 parity 测试都在；剩「跑 replay 验证」。
- 处置: `no_patch: already_landed` —— 代码已在（`src/replay/universe.py:16` 逐字「2026-10-06 —— 补轮转【已实现】（账本 57）」）。
- freeze_class: `bug_fix`
- 判据: 不会 —— 显式传 `decision_time` 才启用轮转，默认行为未改。
- repro:
  ```
  grep -nE "^def (hunter_visible_pool|scanned_batch_indices|rotation_batch_index|is_full_scan_tick)" src/replay/universe.py
  ls tests/test_replay_rotation_parity.py
  ```
  → `:210 / :215 / :220 / :334` 四个函数都在；parity 测试文件在。
- expected_after: 用 `decision_time` 跑一轮 replay 并留产物；或账本明写「代码已落、只差跑数」。
- risk: 高（若强行全量启用）—— 轮转纳入会改变所有历史 replay 结论；默认关闭正是为了不悄悄改口径。

### 77
- 一句话: 盘后窗口无上界 —— 现在有 `POST_MARKET_TTL`，watchdog 三条重启路径都过 `post_market_guard`。
- 处置: `no_patch: already_landed`。
- freeze_class: `bug_fix`
- 判据: 不会 —— 加的是「超时后不再豁免」，让重启路径恢复工作。
- repro:
  ```
  grep -n "post_market_guard" watchdog.bat
  grep -n "POST_MARKET_TTL\|_post_market_running_since" src/web_server.py
  ```
  → `watchdog.bat:65/78/87` 三处调用 `:post_market_guard`（`:179` 定义）；`web_server.py:1760 POST_MARKET_TTL`、`:1735 _post_market_running_since`。
- expected_after: 已达成（标志超时 ⇒ 不再豁免 + 告警）。
- risk: 低（已落地）；⚠ 剩余：`_post_market_running_since is None` 时仍保守返回 True（老路径不记时间戳）。

### 95
- 一句话: 「交易路中低 7 项」无逐项回归。
- 处置: `no_patch` —— 7 个子项各要一条口径，不是单一 diff。
- freeze_class: `undecided`
- 判据: 未定。
- repro:
  ```
  python -X utf8 -c "import sys;sys.path.insert(0,'scripts');import backlog_status as b;t=[(i['status'] or '')+' '+(i.get('evidence') or '') for s in b.parse()['sections'] for i in s['items'] if str(i['id'])=='95' and not i['done']];print('len=',len(t[0]),'判据=',t[0].count('判据'))"
  ```
  → `len= 3716 判据= 9`（⚠ 上一轮 triage 写「13 处」是另一把尺子；本索引统一用 status+evidence）。
- expected_after: 7 子项各有回归或明文作废。
- risk: 中 —— 7 项分散在交易关键路径。

### 127
- 一句话: 「读状态失败 ⇒ 静默默认值」是类级缺陷，只修过 2 处。
- 处置: `no_patch` —— 先普查再逐条修（>20 行）。
- freeze_class: `undecided`
- 判据: 未定 —— 改法可能是「改成报错」= 新行为。
- repro:
  ```
  grep -rn 'json\.loads' src --include=*.py | wc -l
  ```
  → `81`（⚠ 上一轮写 128 是含 `json.load(` 的另一口径；含 `json.load(` 时 = 124；`scripts/**` = 970，上一轮写 992 同属口径差）。本索引统一用 `json.loads`、`src/**`。）
- expected_after: 普查表列出每处「失败时怎么办」，按表修。
- risk: 高 —— 改错会把安静的活动路径变成异常路径。

### 106
- 一句话: 「数据路中低 6 项」是 6 个独立缺陷。
- 处置: `no_patch` —— 无单点补丁。
- freeze_class: `undecided`
- 判据: 未定。
- repro:
  ```
  python -X utf8 -c "import sys;sys.path.insert(0,'scripts');import backlog_status as b;t=[(i['status'] or '')+' '+(i.get('evidence') or '') for s in b.parse()['sections'] for i in s['items'] if str(i['id'])=='106' and not i['done']];print('len=',len(t[0]),'判据=',t[0].count('判据'))"
  ```
  → `len= 53495 判据= 60`（上一轮写 70，同属口径差）。
- expected_after: 6 子项各一条判据。
- risk: 中。

### 123
- 一句话: 脚本重复/死脚本无回收：`scripts/*backfill*.py` 33 个，资金流写入方 11 个（见 §5 探针）。
- 处置: `no_patch` —— 删除不可逆，需用户裁；合并会改行为。
- freeze_class: `undecided`
- 判据: 未定 —— 删 = 少做；合并 = 可能改行为。
- repro:
  ```
  ls scripts/*backfill*.py | wc -l
  ```
  → `33`（上一轮写 34：`ls scripts/*backfill*.py` 与 `find scripts -maxdepth 1 -name '*backfill*.py'` 同为 33；34 不复现）。
- expected_after: 清单带 owner + 删/合决定。
- risk: 中 —— 误删唯一写入方会断数据路。

### #163
- 一句话: 简报路径空响应无重试——近 12 条里 4 条正文 < 200 字。
- 处置: `no_patch` —— 加重试 = 新行为；且要动 `llm_client` 的失败终态，跨函数。
- freeze_class: `new_mechanism`
- 判据: 会 —— 失败路径会多一次外部调用（可能还要加降级）。
- repro:
  ```
  python -X utf8 - <<'PY'
  import sqlite3
  c = sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro', uri=True)
  rows = c.execute("SELECT date, LENGTH(market_summary) FROM daily_briefings ORDER BY date DESC LIMIT 12").fetchall()
  print(rows); print('short(<200):', sum(1 for _, n in rows if (n or 0) < 200), '/', len(rows))
  PY
  ```
  → `short(<200): 4 / 12`。
- expected_after: 短正文占比下降，且失败/空响应落表可数。
- risk: 中 —— 重试会放大外部调用成本与限频风险。

### A131
- 一句话: LLM 调用点不传 `task`：全表 7,172 / 10,183（70%）为 NULL。
- 处置: `no_patch` —— 调用点分散，`caller` 推断属设计（不能靠猜栈帧）。
- freeze_class: `undecided`
- 判据: 未定 —— 只补标签不改行为；但「默认 task = 谁」需要设计。
- repro:
  ```
  python -X utf8 -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print(c.execute('''SELECT COUNT(*) FROM llm_calls WHERE task IS NULL''').fetchone(), c.execute('''SELECT COUNT(*) FROM llm_calls''').fetchone())"
  ```
  → `(7172,) (10183,)`。
- expected_after: 新调用 100% 带 `task`（或落 `origin`），历史 NULL 有处置说明。
- risk: 低（统计口径）；但若用默认值硬填会造成「看起来分了类」的假账。

### #80
- 一句话: scheduler 缺存活探针 —— `loop_stuck` / `missing_today` 已接进 health。
- 处置: `no_patch: already_landed`。
- freeze_class: `bug_fix`
- 判据: 不会 —— 把已经算出的状态接进 health，不新增动作。
- repro:
  ```
  grep -n "loop_stuck\|missing_today" src/web_server.py
  ```
  → `:1369 if (s or {}).get("loop_stuck")` · `:1374 _missing = (s or {}).get("missing_today") or []`；来源 `src/agent/scheduler.py:1185/1187`。
- expected_after: 已达成；剩「是否要独立告警（不只是 health 扣分）」待裁。
- risk: 低（已落地）。

### #199
- 一句话: 多 watchdog 并存 —— 今日实测 1 个；PID 归属修法未做。
- 处置: `no_patch` —— PID 归属 = 新机制（启动时判定归属/杀旧）。
- freeze_class: `new_mechanism`
- 判据: 会 —— watchdog 启动时多一步归属判定，必要时杀旧进程。
- repro:
  ```
  "C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 -c "import psutil,time;w=[p for p in psutil.process_iter(['pid','name','create_time','cmdline']) if p.info['name'] and p.info['name'].lower()=='cmd.exe' and any('watchdog.bat' in str(x) for x in (p.info['cmdline'] or []))];print('watchdog_cmd_procs=',len(w));[print(p.info['pid'],'age_h=%.2f'%((time.time()-p.info['create_time'])/3600)) for p in w]"
  ```
  → `watchdog_cmd_procs= 1` · `816 age_h=19.85`。
  ⚠ 探针自伤记录：不过滤 `name=='cmd.exe'` 时第一次跑出 5 条，其中 4 条是**我自己这条命令**（命令行里含 `watchdog.bat`）—— 与原条同族的「查询自身被匹配」。
- expected_after: 并存时能被识别并只留 1 个（且不杀错）。
- risk: 中 —— 杀错进程 = 杀掉唯一的 watchdog。

### W10
- 一句话: `git clean -X` 会删 `.env`（`.gitignore:61`，且 `.env` 不在 git 历史里）。
- 处置: `no_patch` —— 运维/凭证动作（移仓外或纳入备份），需授权。
- freeze_class: `undecided`
- 判据: 未定 —— 移文件不改运行行为，但动 `.env` 就是动凭证。
- repro:
  ```
  grep -n "^\.env$" .gitignore
  git rev-list --all --objects | grep -cE '(^| )\.env$'
  ```
  → `61:.env`；`0`。
- expected_after: `.env` 在仓外（或受保护/有备份），`git clean -X` 不再可能删到它。
- risk: 中 —— 动 `.env` 可能弄坏正在跑的进程的凭证加载。

### W29
- 一句话: `stock_daily_qfq` 当日静默缺行。
- 处置: `no_patch` —— 根因未定位（当日写入路径未查）。
- freeze_class: `undecided`
- 判据: 未定 —— 补写路径可能是「重跑回补」也可能是「修写入逻辑」。
- repro:
  ```
  python -X utf8 scripts/_check_qfq_completeness.py --days 3
  ```
  → `2026-10-30 5985/6932 = 0.8634 🔴` · `10-29 6931/6931 = 1.0000 ✅` · `10-28 6929/6929 = 1.0000 ✅` · `阈值 = 0.995 · FAIL 1/3` · `rc=0`（⚠ 脚本 rc 恒 0，判据在 stdout）。
- expected_after: 同命令 3/3 通过（或缺行日有明文豁免）。
- risk: 中 —— 补写 qfq 会改次日信号与回测输入。

### W50
- 一句话: `df.attrs` 的 `source`/`adjust` 标记：写 5 处、回读 4 处（其中 adjust 回读 1 处，在写入方自己内部）。
- 处置: `no_patch` —— 「读 vs 删」未裁；且原「只写不读」复算不成立。
- freeze_class: `undecided`
- 判据: 未定 —— 在消费点读标记会改变计算（可能 = 新行为）；删标记则少做。
- repro:
  ```
  grep -rn '\.attrs\[' src --include=*.py | wc -l
  grep -rn '\.attrs\.get(' src --include=*.py
  ```
  → 写 `5`；读 `4`：`baostock_client.py:707`、`sina_client.py:1568/1602`、`source_chain.py:132`（最后一个在 docstring 里）。
  ⚠ 订正：上一轮 triage 写「读 0 处」是错的；按本命令复算为 4。
- expected_after: 要么在计算路径显式读 `adjust`/`source`，要么删掉只写标记并在文档写明「不可依赖」。
- risk: 低 —— 口径标记；但读错会让「未标记」被当成默认主源。

## 2. 本文件与探针自身的错误（已修 + 重跑）

- **探针路径错误已修**：`logs/tmp/_ct/tr_probe_fs_20261030.py` 的 `[211]` / `[80]` 原用错误相对路径（`check_pending.py`、`src/scheduler.py`），改为 `scripts/check_pending.py`、`src/agent/scheduler.py`（含 `ROOT / ...` 三处）。
  修完重跑的那两行现在是 **OK**：
  - `[211] scripts/check_pending.py=92465 scripts/backlog_status.py=42751 docs/anchor/MECH-FROZEN.md=29861`
  - `[80] scheduler_exists=True hits_liveness=8 hits_probe=3`
- **读数订正（本轮复算，口径写在各自行内）**：
  1. H2 / 35 / 57 / 77 / #80 —— 上轮记为「仍开」，本轮按 `grep` 复核为**代码已落地**（详见各行）。
  2. W50「读 0 处」→ 4 处（`.attrs.get(`）。
  3. `scripts/*backfill*.py` 34 → **33**。
  4. 95/106/127 的「判据处数」13/70/16 → **9/60/40**（统一用 `status + evidence`）。
  5. 127 的 `json.loads` 128 → **81**（`src/**`，`json.loads` 单独计数；含 `json.load(` 时 124）。
- 以上订正**未改动**上一轮文件里的原始行（留痕），只在本索引按复算值落盘；`triage-run-20261030.md` 的分类计数已同步（B 28→23 / C 64→69）。

## 3. 反算（三个数必须能从目录里的文件数出来）

```
cd docs/openitems-triage-20261029/patches-20261030
ls *.diff | wc -l                                        # 有补丁 = 1
grep -c '^- 处置: \*\*有补丁\*\*' PATCHES-INDEX.md       # 有补丁（按条目数）= 1 ⇒ 与上一行互校
grep -c '^- 处置: `no_patch' PATCHES-INDEX.md            # no_patch = 27（前缀匹配，含 already_landed 的 5 条）
grep -c '^- freeze_class: `new_mechanism`' PATCHES-INDEX.md   # new_mechanism = 9
grep -c '^### ' PATCHES-INDEX.md                         # 分母 = 28
```

⚠ 第一条曾写成 `ls T4.diff`（只数一个具名文件 = 恒真），改成 `ls *.diff`；`no_patch` 曾写成带收尾反引号的精确匹配（会漏掉 5 条 `` `no_patch: already_landed` `` ⇒ 打出 22），改成前缀匹配后 = 27。

实测输出（本文件落盘后跑的）：

```
1
1
27
9
28
```

一致性断言：`1 + 27 == 28` ✓ · `new_mechanism` 9 条全部 `no_patch` ✓ · 目录里 `.diff` 文件数 = 1 = 有补丁数 ✓。

## 4. 不做什么（纪律）

- ⛔ 不应用 `T4.diff`、⛔ 不改 `src/**`、⛔ 不 commit、⛔ 不新增守卫/钩子/告警/定时任务。
- ⛔ 不碰期货（红线①）· ⛔ 不杀/重启 A 股线进程 · ⛔ 不编辑任何正在运行的脚本 · ⛔ 不写主线台账/`docs/anchor/`。
- 本目录文件是**输入给人类裁决的补丁件**，不是「已修」的声明。

## 5. 落地状态（team-lead 2026-10-30 21:0x 追加 · ⚠ 本节刻意不使用第 0/1 节的计数字面，避免污染其统计口径）

- **T4 暂缓落地**。依据：用户 2026-10-30 逐字裁定「**等 src 静下来**」。
- 实测现状：`git status --porcelain -- src/` = **34** 个已修改未提交文件；但 `find src -type f -newermt "2026-10-30 15:00"` = **0**
  ⇒ 「有人**正在**改」不成立；这 34 个是长期悬置状态。真正风险是**归属污染**（T4 会与别人的未提交改动混在一起，将来按路径 `git add` 被一起卷走）。
- **落地前置条件（收窄到单个文件）**：`git status --porcelain -- src/agent/trading_daemon.py` 为空。
  ⛔ 不得放宽成「整个 `src/` 干净」——那 34 个可能长期不干净，该条件会恒假，T4 将无声消失。
- **到期 2026-11-06**：若届时仍脏，改走隔离路线（从 HEAD 建独立 worktree 里 apply + 复现），主树不动。
- 其余条目：**仍待人类裁决**，本目录未做任何落地。
- 逐条记录见主线台账 `docs/mc4-experiment-ledger-20261028-eta-correction.md:§203.28`。
