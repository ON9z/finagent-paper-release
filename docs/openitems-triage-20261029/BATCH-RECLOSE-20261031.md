# BATCH-RECLOSE-20261031 —— 「当初挡住它的东西，现在还挡着吗」复核批（只读）

> **生成时刻 `2026-10-31 03:03:51 CST`（由 `date` 单独打出，⛔ 未手写）**
> 支线①·批次 1。⛔ 未改账本 · ⛔ 未改任何源码 · ⛔ 未 commit · ⛔ 未写任何库（一律 `mode=ro`）。
> 权威读数（本批开工时现跑）：`python -X utf8 scripts/backlog_status.py` ⇒ **总 580 / 已收口 373 / 未收口 75 / 无状态格 132**。
> 本批**不碰**第三态 132 条（不在范围）。

## 0. 本批口径（先写死）

- 只选**账本自己写过结清判据**或**判据可当场复算**的条目，⛔ 不选「要人点头才动」的。
- **「实测」= 本批跑過的命令输出**；**「推断」= 从实测再走一步**；**「判不了」单列**，⛔ 不写成「已修/已闭」。
- ⚠ 引用账本行前，**读的是该行末段（晚于被引段）**——本批 11 条全部读了行尾（A88 行尾 10-16、A71 行尾 10-06 均晚于各自被引段）。

## 1. 结论表（11 条）

| id | 判成 | 一句话 |
|---|---|---|
| **A88** | ⭐ **其自定结清判据已满足** | §五 各节仍无「MinBTL 输入端 = DSR 自助置信下界」这条口径 ⇒ 按用户 2026-10-16 的 (b) 结清 |
| **A71** | ⭐ **其自定阻塞（复核未完成）已完成** | 两次运行都走到脚本自己的完成行；产物与日志都在盘上 |
| A62 | **判据仍真（未变假）** | `src/` 生产侧仍 0 处传 `sigma_eta`；但本条自陈「常驻判据·⛔ 不是待办」⇒ 属**归类**问题，不是收口 |
| A17 | **仍挡** | `CALENDAR_RULES` 仍只有 `itick_daily`（源已到期）⇒ 「每日该有的源」仍未进来 |
| A107 | **仍挡** | 含 `127` 的 APPLY 只有 1 份（另 1 份是副本），判决仍是 `keep`，无更晚重裁 |
| A24 | **仍挡** | `gh auth status` rc=1（未登录）；「加不加 Release 检查」仍是产品取舍 |
| N5 | **半闭** | 生产方产物已到 2026-10-17（**md 也更新了**，与旧记载不同）；生产方之外消费者仍 **0** |
| A80 | **未到期** | 到期点 = 日历日 2027-03-31 |
| A87 | **未到期** | 到期点 = 466 交易日 ≈ 2028-08 |
| A135 | **三条残留已全部实测（③ 做了文件级演练）** | ①② 属实；③ 不再「从未做过」，但**不是**完整还原 |
| O4 | **不属可闭** | 剩余半 = 「加不加返回码守卫」= 机制 ⇒ MECH_FROZEN |

## 2. 逐条证据

### A88 —— 自定结清判据（用户 2026-10-16 裁 (b)）

判据原文（行尾 2026-10-16，逐字）：
> 「`grep -n "MinBTL" docs/design-llm-factor-5layer-20260923.md` ⇒ 若 §五 各节**仍无**该口径 ⇒ 本条按「要求随 §四 被取代」结清」

```bash
grep -n "MinBTL" docs/design-llm-factor-5layer-20260923.md
# 198 199 200 202 248 | 318 360 368 388
awk 'NR>=251 && /^#/ {print NR": "$0}' docs/design-llm-factor-5layer-20260923.md
# 251 # 五、… 本节取代 §一/§三/§四   … 381 ## 六、§四（v7）的状态  ⇒ §五 = 251–380
grep -n "自助置信下界\|输入端口径" docs/design-llm-factor-5layer-20260923.md
# 202:**MinBTL 输入端**：用 **DSR 自助置信下界（如 5% 分位）**  ← 全文唯一，且 :202 ∈ §4.3（§四）
sed -n '383p' docs/design-llm-factor-5layer-20260923.md
# ⚠ **§四 的架构表已被 §五 取代**
```

- §五 内的 4 处 `MinBTL`（318 §5.5 阈值机制 / 360 §5.10 不得引用 / 368 §5.11 转述 / 388 §5.11 主语纠错）**没有一处是「输入端口径」**。
- **判据非恒真的对照**：同一把 grep 在 `:202` **能**命中「自助置信下界」⇒ 空的是「§五 里的该口径」，⛔ 不是模式写错造成的空。
- ⚠ **两种读法都写出来**（⛔ 不替主控挑）：
  - 读法 A（对对象）：口径 = 「用 DSR 自助置信下界当 MinBTL 输入端」⇒ §五 无 ⇒ **判据满足**。
  - 读法 B（对字面 grep）：若把「该口径」读成「MinBTL 这个字样」⇒ §五 有 4 处 ⇒ 判据不满足。
  - ⚠ 行内 2026-10-16 ⑤⑥ 逐字区分了「机制（在）vs 口径（不在）」⇒ 我采**读法 A**，但把读法 B 留在这里。

> ⚠ **2026-10-31 04:0x 订正（准则：就地加订正，⛔ 不删原文）**：上面「§五 内的 **4 处**」**数是错的，应为 3 处**。
> 我当场复算：`grep -nE "^#{1,3} *(五|六)、" docs/design-llm-factor-5layer-20260923.md`
> ⇒ `251:# 五、…` / `381:## 六、§四（v7）的状态` ⇒ §五 = **:251–:380**。
> `grep -n "MinBTL" …` 区间内命中 = **318 / 360 / 368**；
> **`:388` 落在 §六**（它也是 :381 之后），⛔ 不属于 §五。
> ⇒ 结论**不变**（§五 仍无「输入端口径」；读法 A/B 都不翻转），变的只有那个计数、以及 :388 在行内被标成 §5.11 是错的。
> ⚠ 来源：主控 2026-10-31 指出该数为 3；本笔**未直接采信**，按上面两条命令自己重算后确认。

### A71 —— 自定阻塞「复核未完成」

```bash
python -X utf8 -c "import json,pathlib;d=json.loads(pathlib.Path('logs/tmp/accrual_neut_rerun_20261006.json').read_text(encoding='utf-8'));print(len(d['rows']),'rows elapsed',d['elapsed_s'],[r['neut_t'] for r in d['rows']])"
# 3 rows elapsed 681.2 [1.8809951308454553, 2.0562302545377853, 2.1935621988389062]
python -X utf8 -c "import json;d=json.load(open('generated_factors/accrual_neut.json',encoding='utf-8'));print(len(d['rows']),'rows elapsed',d['elapsed_s'],[r['neut_t'] for r in d['rows']])"
# 3 rows elapsed 690.6 [2.212920354554041, 2.27577947678932, 2.2389372319523124]
ls -l --time-style=+%Y-%m-%dT%H:%M logs/tmp/accrual_rerun_20261006.stdout logs/tmp/accrual_neut_rerun_20261006.json generated_factors/accrual_neut.json
# 1011 / 2545 / 2542 B，均为 2026-10-06
```

- 行内逐字：「本条不闭 —— 复核未完成」⇒ 「**已完成**」（2026-10-06 那一笔）。
- ⚠ **边界（⛔ 不许读宽）**：两次运行**结果不同**（681.2 vs 690.6 s；neut_t 3/3 vs 2/3），行内已定性为「输入变了」而非因子翻转；**跑完 ≠ 通过**（两跑 `verdict` 全 FAIL）。
- ⚠ 行尾仍留两点「未核」（内存观测 / 输入为何变）—— 它们**不是**本条原阻塞，但主控若要「全清」需一并裁。

### A62 —— 证伪判据仍为假

```bash
grep -rn "sigma_eta\s*=" --include=*.py src/ ; echo "rc=$?"     # rc=1（0 命中）
grep -rn "sigma_eta\s*=" --include=*.py tests/ | head          # tests/test_d5_execution_gate.py:50/259/274/302（尺子活着）
grep -rn "d5_execution_gate\|D5Input\|d5_gate" --include=*.py src/ scripts/ | grep -v "^src/simulation/d5_execution_gate.py"
# 0 行 ⇒ 该模块在生产侧 0 调用点
```
- ⇒ 「一旦非测试代码开始传 `sigma_eta` 就变假」**仍未触发**。
- ⚠ 附带的**未登记事实**（⚠ 只记，不据以改任何东西）：`src/simulation/d5_execution_gate.py` 在 `src/`+`scripts/` 里**没有生产调用方** —— 即 D5 执行层门禁目前只在测试里被驱动。

### A17 —— 仍挡

```bash
grep -n "CALENDAR_RULES" -A3 scripts/freshness_sentinel.py
# 318:CALENDAR_RULES = [ ("itick_daily", "trade_date", 3, ...) ]   ← 只有一项
grep -n "_expired_source_note" -A4 scripts/freshness_sentinel.py
# 332: `itick_daily` 的源 2026-09-19 到期（用户 09-19 告知 + token 实测 401）
```
- ⇒ 「等某个『每日该有』的源进来」**未发生**。

### A107 —— 仍挡

```bash
grep -rln '"id": *"127"' docs/**/APPLY-*.json
# docs/audit-staleness-20260925/APPLY-G5.json   (mtime 2026-09-25T14:07)
# docs/handoff-20260925/DIGEST/APPLY-G5.json    （副本）
# 两份判决均为 keep ['K5']；无晚于 2026-09-25 的重裁
```
- ⇒ 与 `#127` 一起裁的条件**未达成**。

### A24 —— 仍挡

```bash
gh auth status > /tmp/ghout.txt 2>&1; echo "rc=$?"     # rc=1
# You are not logged into any GitHub hosts.
```
- ⇒ 「gh 这条通路不通」成立（与 2026-10-02 一致）；待裁的仍是「加不加 Release 检查」这一条产品取舍。

### N5 —— 半闭（⚠ 有一处状态已变）

```bash
ls -l --time-style=+%Y-%m-%dT%H:%M docs/factor-environment-map.json docs/factor-environment-map.md
# 297989  2026-10-17T14:33  .json
#   7711  2026-10-17T14:33  .md      ← ⚠ 旧记载说 md 停在 2026-09-11，现已同刻更新
grep -rn "factor-environment-map\|factor_environment_map\|factor_env_map" --include=*.py src/ scripts/ | grep -v "factor_env_map.py:"
# 只有两处注释/docstring（param_tuner.py:166、_ask_deepseek_bt_reuse.py:23）⇒ 生产侧消费者 = 0
python -X utf8 -c "import json;d=json.load(open('docs/factor-environment-map.json',encoding='utf-8'));f=d['factors'];print('n_factors',len(f),'errors',len([x for x in f if x.get('error')]))"
# n_factors 48 errors 0
grep -n "env_map\|envmap\|factor-environment" src/agent/scheduler.py src/web_server.py > /tmp/g.txt 2>&1; echo "rc=$?"   # rc=1（0 命中）
```
- ⇒「零消费者」**仍成立**；「未接线」**仍成立**（调度器 0 命中 ⇒ 只能手跑 ⇒ 会再停更）；产物本身完好：**48 个因子 / 0 error**，最后落盘 = 2026-10-17（距今 14 天）。

### A80 / A87 —— 未到期

```bash
date "+%Y-%m-%d %H:%M:%S %Z"     # 2026-10-31
```
- A80：到期点 = 日历日 2027-03-31（行内 ⑦ 逐字）⇒ 未到；且其触发点②已结清。
- A87：到期点 = 466 交易日 ≈ 2028-08（行内）⇒ 未到；⚠ 「用本仓日历算不出来」（上界 2026-12-31）仍未核。

### A135 —— 三条残留全部实测 + ③ 做了文件级演练

工具：`docs/openitems-triage-20261029/_drill_backup_20261031.py`（只读；`mode=ro`）。运行 rc=0。

① **覆盖面**（属实）：
```bash
sed -n '34,41p' backup_data.py
# BACKUP_ITEMS 4 项：<EXCLUDED_DATA_ROOT>\{models, database\agent_memory.db, database\market_data.db, minute_bars.db}
# ⛔ 无 docs/ scripts/ src/ .env
ls -l --time-style=long-iso .env     # 1780 B @ 2026-10-16 22:43（项目根，不在任何 BACKUP_ITEMS 内）
ls $BACKUP/20261030_160809 | grep -iE "docs|scripts|src|\.env"   # 无
```
⚠ 手工快照 `<EXCLUDED_DATA_ROOT>/docs-archive-20261030` 仍在：**5100 个文件**（旧记 5099）。

② **minute_bars 只周五**（属实）：
```bash
cat backup_task.bat   # 末尾：if DayOfWeek==Friday ⇒ backup_data.py --all + vacuum_db.py
python -X utf8 -c "…扫 10 份 manifest…"
# 20261023_160300 skipped · 20261023_160549 13179.8 MB（周五）
# 20261024..20261029 全 skipped · 20261030_160809 13216.4 MB（周五）
```
- ⇒ 两个周五之间最多约 6 天只有活盘一份；`FinAgent_Backup` 每天 15:30 跑（`schtasks /query`：上次 2026-10-30 15:30:01 · 上次结果 0 · 下次 2026-10-31 15:30）。

③ **恢复演练（本批做了「文件级」，⛔ 不是完整还原）**：
```
1) manifest 声称 vs 盘上实字节：22 个 项-文件 全部 OK，drift = 0
2) 最新周备份 20261030_160809：
   agent_memory.db 表 1 · quick_check = ok
   market_data.db 表 113 · minute_bars.db 表 14
3) 备份 vs 活库同名表：
   market_data  113 vs 113 表，无单边表；42 张行数不同（最大 stock_daily_qfq 11,744,660 vs 11,750,646）
   agent_memory 1 vs 1；agent_memories 1042 vs 1049
   minute_bars  14 vs 14；futures_minute 57,214,526 vs 57,237,597（其余 3 张小差异）
```
- ⇒ 备份件**可打开、结构与活库一致、行数差只朝「活库更新」的方向**；manifest 与盘上字节**逐项吻合**。
- ⚠ **诚实边界**：① 没有真正「另起一个实例从备份启动」；② `market_data.db`/`minute_bars.db` 未跑 `integrity_check`（17 GB / 13.9 GB，未在本批时间窗内）；③ 未验证「从备份恢复后服务能跑」。⇒ 本批只把 ③ 从「从未做过」推进到「文件级已验」，**⛔ 不写成「恢复演练已完成」**。

### O4 —— 不属可闭

行尾（2026-10-02 那一笔）逐字：「本行剩余半（要不要加「按返回码判完成」的那道守卫）确实住在 `longrun_sentinel.py` = **机制** ⇒ MECH_FROZEN ⇒ 归属不变（需解冻事件）」。
⇒ ⛔ 本批不动。

## 3. 建议可关（⚠ 建议，不是判决）

| id | 建议 | 理由（一句话） | 主控要做的动作 |
|---|---|---|---|
| **A88** | **建议关** | 用户 2026-10-16 已裁 (b) 并写下结清判据；本批实测该判据成立（§五 无该口径） | `_ledger_edit.py append --set-lead ✅`（按它自己的 `--help`），并在格内 append 本批的两条命令 |
| **A71** | **建议关** | 其唯一写明的不闭理由「复核未完成」已被 2026-10-06 自己标为「已完成」，且本批复跑了判据命令 | 同上；⚠ 建议同时把「跑完≠通过（两跑 verdict 全 FAIL）」写进格内 |

⚠ **不建议关**（判据未成立或有具名外部残余）：A62（属归类）· A17 · A107 · A24 · N5（半）· A80 · A87（未到期）· O4（机制）· A135（三条待裁）。

## 4. 没动 / 判不了的（⛔ 不写成「已修」）

- **A62**：它自陈是「常驻的可证伪判据，⛔ 不是待办」⇒ 该做的是**归类**（移出 open），不是收口；归类口径属账本口径 ⇒ 归主控/用户。
- **N5**：「要不要让产物有消费者」= 接一条读路径（新机制）或作废产物（不可逆）⇒ 需裁。
- **A135 ③**：完整还原演练（另起实例 + integrity_check + 服务验证）本批**未做**，也**未估时**。
- **A135 新增的一条风险（⚠ 未核，只记）**：`--all` 周备份块在 `backup_task.bat` 里排在**每日备份之后**；文件自述任务上限 `PT2H`、且历史上出现过 4h11m 的一次（09-21）。⇒ **周五若每日那一步超 2h，周备份会静默不跑**。本批**未量**各次耗时，⛔ 不主张它已发生。

## 5. 复跑（原样）

```bash
python -X utf8 scripts/backlog_status.py
python -X utf8 docs/openitems-triage-20261029/_drill_backup_20261031.py
grep -n "MinBTL" docs/design-llm-factor-5layer-20260923.md
grep -rn "sigma_eta\s*=" --include=*.py src/ ; echo rc=$?
grep -rln '"id": *"127"' docs/**/APPLY-*.json
gh auth status > /dev/null 2>&1; echo rc=$?
```

## 6. 边界

- 本批产物只有两个文件：本文件 + `_drill_backup_20261031.py`。二者都在 `docs/openitems-triage-20261029/` 内。
- ⛔ 未改 `docs/backlog-master-20260917.md`（一个字都没动）· ⛔ 未改任何源码 · ⛔ 未 commit / add / stash。
- ⛔ 未碰期货 · ⛔ 未起训练 / GPU · ⛔ 未杀进程 · ⛔ 未打印任何 key 值。
- **两个分母**（⛔ 不相减）：本批逐条复核 **11 条**（A88 A71 A62 A17 A107 A24 N5 A80 A87 A135 O4）· 当前 `--open` = **75**（另 132 条第三态不在本批范围）。
