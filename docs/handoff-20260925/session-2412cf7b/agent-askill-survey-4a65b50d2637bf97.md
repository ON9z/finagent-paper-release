# 分片报告：skill-survey

> 队：session-2412cf7b
> 描述：Map FinAgent skills and staleness
> 分身文件：`agent-askill-survey-4a65b50d2637bf97.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

调查完成。以下为结论。

---

## 1. 清单（已核）

**总数 = 30**：扁平 `.md` **23** 个 + 目录型 **7** 个。

**(a) 扁平 `.md`（23）** —— 全部位于 `C:/Users/<USER>\finagent\.claude\skills\*.md`
`audit-liveness` `chase-filter` `coverage-audit` `daily-check` `dashboard` `data-check` `data-pipeline` `data-storage` `db-consistency` `factor-flip-rules` `factor-researcher` `finagent` `fire-alarm-threshold` `holding-check` `hunter-pool` `learning-check` `miaoxiang` `ml-training` `negative-claim-gate` `position-lifecycle` `ready-check` `signal-check` `trade-check`

**(b) 目录型（7）** —— `<name>/SKILL.md`
`banner-design` `brand` `design` `design-system` `slides` `ui-styling` `ui-ux-pro-max`
（`ui-styling/` 另有 `LICENSE.txt`；`design/ design-system/ brand/ ui-ux-pro-max/` 带 `references/ scripts/ data/ templates/` 子目录）
判定依据：`find .claude/skills -maxdepth 2 -type f`，30 个 skill 入口文件无遗漏。

## 2. 注册状态（已核）—— 扁平 `.md` **一个都没注册**

| 证据 | 位置 |
|---|---|
| 本会话 Skill 清单只列出 7 个目录型（`design` 显示为 `finagent:design`），**0 个扁平 .md** | 本会话 system-reminder 的 skills 列表 |
| 明文记录实测 `Skill('daily-check')`/`Skill('finagent')` → `Unknown skill` | `finagent/CLAUDE.md:27-29` |
| settings.json 顶层键仅 `enabledPlugins / env / extraKnownMarketplaces / hooks / includeCoAuthoredBy`，**无任何 skill 注册键** | `C:/Users/<USER>\.claude\settings.json` |
| 项目 `.claude/` 下**只有** `skills/`，无 plugin manifest、无索引文件 | `find .claude -maxdepth 1` |
| 唯一已安装插件是 superpowers（`enabledPlugins` 只此一项） | `.claude/plugins/installed_plugins.json` |

**另有发现（已核）**：`C:/Users/<USER>\.claude\skills\finagent.md` 是项目副本 —— md5 与项目版**完全相同**（`76b3ceea189294968328d5f189291e34`，26174 B），mtime `2026-09-20 00:18`（项目版 `00:17`）。它同在用户级 skills 目录，**同样未注册**，属纯冗余。

结论：CLAUDE.md:27-29 的说法**成立**。注册面与磁盘的对应关系是「目录型 7/7 注册，扁平 0/23 注册」。

## 3. 陈旧度（已核 mtime；抽查方式见末）

**mtime（精确到秒）**

| skill | mtime | skill | mtime |
|---|---|---|---|
| trade-check | 2026-08-19 13:09:03 | coverage-audit | 2026-09-07 01:50:01 |
| position-lifecycle | 2026-08-24 21:16:14 | negative-claim-gate | 2026-09-07 12:32:18 |
| audit-liveness | 2026-08-24 21:17:10 | factor-flip-rules | 2026-09-17 09:10:39 |
| db-consistency | 2026-08-25 21:32:37 | fire-alarm-threshold | 2026-09-17 09:10:45 |
| learning-check | 2026-08-27 23:55:39 | data-pipeline | 2026-09-17 09:11:18 |
| hunter-pool / ready-check / signal-check | 2026-09-01 12:42:2x–39 | dashboard | 2026-09-17 09:12:46 |
| miaoxiang | 2026-09-05 22:09:33 | ml-training | 2026-09-17 09:12:56 |
| **daily-check** | **2026-09-20 00:17:35** | data-check | 2026-09-17 09:13:00 |
| **factor-researcher** | **2026-09-20 00:17:08** | data-storage | 2026-09-17 09:14:08 |
| **finagent** | **2026-09-20 00:17:20** | chase-filter / holding-check | 2026-09-17 09:14:2x–31 |
| 7 个目录型 SKILL.md | 全部 2026-08-13 23:56–23:58 | | |

**⚠ 引用已过期内容（已核，实测对撞）**

1. **`factor-flip-rules.md`（09-17）写「33 因子全 FAIL、0 live」，实际 `FACTORS`=44。**
   - `ast` 解析 `src/agent/factor_library.py` 的 `FACTORS` 字典字面量 = **44 键**（逐键列出核对）。
   - `factor_registry` 表实测 **46 行 = 28 dead + 5 observing + 11 untested + 2 wired**（只读 SQL 查询 `market_data.db`）。
   - 该文件「故『死→活』『活→死』的自动 A-flip **都不可能发生**」被证伪：新增 11 个 `untested` 正是可发生翻转的区间。
2. **`finagent.md:17` 把 `docs/factor-33-inventory-20260916.md` 当现行清单指针**；该 doc 头部自称 `FACTORS = 33 原子`（09-16 快照），已被 09-19 的 33→44 覆盖。`finagent.md:79` 的「33 原子因子全 FAIL」同样过期（有 09-16 日期限定，属半标注）。
3. **`holding-check.md`（09-17）行号漂移**：写 `trading_daemon.py:2591「持>10日且|盈亏|<3%」`，实测该行是 `except Exception as e:`；真实位置是 **`src/agent/trading_daemon.py:2837`** `if holding_days > 10 and abs(pnl_pct) < 0.03:`（漂移 +246 行）。同文件另一处 `intelligent_sell.py:282` **命中正确**。
4. **`ready-check.md`（09-01）分钟线计数严重过期**：写 `5,104,962 条`；`minute_bars` 表实测 **16,626,364 行**。`ml-training.md`（09-17）写 `15,634,167 条 (1563万)` 也已过期（同一方向）。
5. **`data-storage.md` 写 `daily_factor` 表「已有 15.6 万条」**；实测 **170,324 行**（≈17.0 万），轻微过期。

**抽查方式与覆盖（说明）**：
- 路径引用：**全量 23 个扁平文件**用正则抽 `docs|scripts|src|config|tests|tools|data/...` 与 `*.py|md|json|db` 引用，逐条 `os.path.exists`。**首轮报 73 处 miss 全为误报**（根目录相对路径，实际在 `src/*/` 子包）；改用全仓 1546 文件 basename 索引复核后，**真实缺失 = 0**。
- 反向假阳性：`scripts/check_summary_consistency.py` 首轮报 MISS，实为**存在**（`./scripts/check_summary_consistency.py`），原因是正则把前缀 `python ` 一起吞进文件名。**已纠正，未计入。**
- 交叉引用：全量扫描 23 个文件的 `/skill-name` 引用，无悬空（报出的 `/api/briefing`、`/api/daemon` 等是 HTTP 路由与 Python 除法，非 skill）。
- 行号/常量抽查：抽查 3 处（`trading_daemon.py:2591`、`intelligent_sell.py:282`、`execution_ledger.py:5`），1 处错、2 处对。`position-lifecycle.md` 的 `MIN_TRADE_VALUE >= 1100` **对**（`src/agent/trading_daemon.py` `MIN_TRADE_VALUE = 1100`）。
- `finagent.md` 的 `execution_ledger.py:5` 引用内容正确，但**裸文件名，真实路径是 `src/simulation/execution_ledger.py`**（非 `src/agent/`）。

## 4. 与 CLAUDE.md「Available Skills」的差异（已核，逐条集合比对）

段内列出 **17** 个（`CLAUDE.md:31-47`）。磁盘 30 个。

- **列了但文件不存在：0 个** ✅
- **磁盘有、未列出：13 个**
  - 扁平 6：`chase-filter` `coverage-audit` `factor-flip-rules` `fire-alarm-threshold` `miaoxiang` `negative-claim-gate`
  - 目录型 7：`banner-design` `brand` `design` `design-system` `slides` `ui-styling` `ui-ux-pro-max`（**全部未列出**）
- 即 17 + 13 = 30，账目闭合。

注：`finagent.md:18-20` 反向引用了 `/fire-alarm-threshold`、`/factor-flip-rules`、`backlog-master`，这些**不在 CLAUDE.md 列表里但确实在磁盘上**——CLAUDE.md 的清单是三处清单中最旧的一份。

## 5. 开源仓库侧（`D:\opensource-agent-lessons\`，只读）

- **`--agent` 取值**：`install/core.py:377-378` `supported_agents()` 返回 `["claude", "codex", "cursor", "generic"]`；`install/core.py:1076` `--agent` 默认 `"claude"`，`choices=supported_agents()`。
- **`--teams` 取值**（附带查到）：`always` / `ask` / `never`（`install/core.py:120-122`；`TEAMS_DEFAULT` 经 `re.search` 从已装文本回读，升级无损）。
- **`guidelines/` 文件数**：**14**（`01-measure-before-changing.md` … `14-edited-is-not-loaded.md`）+ `en/` 子目录同样 **14** 个，中英成对，无缺号。
- **`AGENTS.md` 版本**：`AGENTS.md:1` = `<!-- agent-lessons:BEGIN v1.1.0 teams=ask -->`。
- 未找到：仓库内与 FinAgent `.claude/skills/` 相关的任何安装/同步逻辑（该仓库只管 guidelines/hooks/AGENTS.md 注入，不管 skill 层）。

---

**skill 层现状：半腐**

判据：(1) **结构上健康** —— 30 个入口文件零缺失、跨引用零悬空、CLAUDE.md 无指向不存在文件的条目；(2) **但一半是死的** —— 23 个扁平 `.md` **0/23 注册**，只能靠人肉 `Read`，等于没有 skill 机制（这是环境既定事实，非腐坏）；(3) **内容层 5 处实测过期**，其中 `factor-flip-rules.md` 的「33 因子 / 翻转不可能发生」与 `ready-check.md` 的分钟线计数是**会误导行动**的过期（前者是判据级错误，不只是数字），而 09-19/09-20 的最新重写只覆盖到 `daily-check` / `factor-researcher` / `finagent` 三个文件，其余 20 个扁平文件停留在 08-19 ~ 09-17。

关键文件绝对路径：`C:/Users/<USER>\finagent\.claude\skills\`（30 个 skill）、`C:/Users/<USER>\finagent\.claude\skills\factor-flip-rules.md`（最陈旧判据）、`C:/Users/<USER>\finagent\CLAUDE.md:25-47`（清单段）、`C:/Users/<USER>\.claude\skills\finagent.md`（冗余副本）、`D:\opensource-agent-lessons\install\core.py:377,1076`。
