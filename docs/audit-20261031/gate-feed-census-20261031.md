# 历史闸普查 —— 有多少闸从未被喂过已知坏样本（2026-10-31 · 只读）

> 对应 `docs/mc4-negative-result-audit-20261028.md` §二.3 第 1 条「历史闸普查（未做）」。
> ⛔ 本文件只登记，不修任何闸。逐闸数据见同名 `.csv`。

## 0. 判定规则（照字面执行）

- `yes` = 存在**一个具体的坏输入**被喂进这道闸，且**记录显示它红了**（测试里断言会抛 / rc≠0，或报告里贴了那次运行的输出）。必须给证据位置。
- `no` = 只有「正常输入能过」/ 只断言返回 True 的用例。**happy-path-only 算 `no`**。
- `unknown` = 看不出来。**没找到不等于 `no`**；`unknown` 行必须在 notes 里写检索方式。

## 1. 对象域清单（准则 24：先列名字，再 grep）

| 域 | 清单方式 | 实测 |
|---|---|---|
| `scripts/` | `ls scripts/` | 1,488 个条目，其中 `.py` **1,223** 个 |
| `scripts/` 名字像闸的 | `ls scripts/ \| grep -Ei 'check\|gate\|guard\|assert\|verify\|valid\|consist\|summary\|sentinel\|audit\|defect\|lint\|selftest\|precheck'` | **178**（其中 `_ask_deepseek_*` 5 个、`futures_cup*` 28 个） |
| 仓库根 `*.py` 名字像闸的 | `ls *.py \| grep -Ei ...` | **58**（绝大多数是 `check_today*.py` 这类一次性探针） |
| `evals/` 名字像闸的 | `ls evals/*.py \| grep -Ei ...` | **6** |
| `tests/` | `ls tests/ \| grep '^test_.*\.py$'` | **299** 个测试文件 |
| `tests/` 名字像闸的 | `ls tests/ \| grep -Ei 'gate\|guard\|consist\|sentinel\|reject\|refus\|block\|closed\|wired\|caliber\|contract\|visible\|audible\|bound\|scope\|three_state'` | **98** |
| `.claude/hooks/` | `ls -la .claude/hooks` | **不存在** |
| 用户级 hooks | `C:/Users/<USER>/.claude/settings.json` | **5 条**：SessionStart×3 · Stop×2 · UserPromptSubmit×1 |
| git hook | `.githooks/pre-commit`（`git config core.hooksPath` = `.githooks`） | 调用 3 个脚本闸 + 34 个测试闸 + `evals/run.py` |
| 计划任务批处理 | `ls *.bat` | 13 个（backup / watchdog / curriculum / evening / weekend ...） |
| `CLAUDE.md` / `docs/anchor/` | grep `闸\|gate\|guard` | 无**新增**闸名（点到的都是上面这些脚本） |

## 2. 检索命令（下一个人可原样重跑）

```bash
cd C:/Users/<USER>/finagent

# 域清单
ls scripts/ | grep -Ei 'check|gate|guard|assert|verify|valid|consist|summary|sentinel|audit|defect|lint|selftest|precheck'
ls tests/ | grep '^test_.*\.py$'
ls -la .claude/hooks ; cat C:/Users/<USER>/.claude/settings.json
grep -nE 'scripts/[A-Za-z0-9_]+\.py|tests/test_[A-Za-z0-9_]+\.py' .githooks/pre-commit | sort -u

# 一个闸有没有被喂过靶
grep -rnE '已知坏|坏样本|feed|喂靶|known.bad|pytest\.raises|rc\s*!=\s*0' tests/ scripts/ docs/
grep -nE 'selftest|--selftest' scripts/<gate>.py

# 自动化通路
grep -rn '<gate>.py' *.bat .githooks/ C:/Users/<USER>/.claude/settings.json scripts/check_pending.py
```

## 3. 汇总（每个比例都带分母）

| 指标 | 数 | 分母 |
|---|---|---|
| 入库的闸 | **73** | — |
| `has_known_bad_feed = yes` | **48** | 73（65.8%） |
| `has_known_bad_feed = no` | **12** | 73（16.4%） |
| `has_known_bad_feed = unknown` | **13** | 73（17.8%） |
| `on_automated_path = yes` | **54** | 73（74.0%） |
| **自动通路 且 未被证明会红（≠ yes）** | **19** | 54（35.2%） |

按 owner_area（73 条）：账本 24 · 其它 17 · MC-4 15 · A股数据 15 · 冻结与预注册 2。

### 3.1 未录入的域（并说明为什么）

- `scripts/` 的 178 个名字匹配里，**约 120 个是一次性探针 / auditor / `_ask_deepseek_*` 咨询稿**（只读打印，没有 rc 判决），不构成「闸」。
- 仓库根 58 个 `check_today*.py` 类：一次性人工探针，rc 不接任何通路。
- `scripts/futures_cup_*` 28 个：**期货线**（本次硬约束不碰；仅在 CSV 中不出现）。
- `scripts/_mc4_*` / `evals/_gen_*`：语料生成器，不是闸。

⇒ 「闸」的入表判据 = **有一个可失败的判决（rc≠0 / raise / reject），且是某个测试、某个钩子、某个批处理、或 `check_pending` 的消费者**。其余一律记在上一段。

## 4. ⚠ 最要紧的一类：自动通路上、但没被证明会红（19 条）

这 19 条会在**没人手动跑**的情况下执行，而仓库里没有「喂坏样本 → 它变红」的记录。

| # | gate_id | 判定 | 为什么它要紧 |
|---|---|---|---|
| 1 | `PRE-doc_consistency_check` | unknown | 在 `pre-commit:409 --strict` 上；全仓找不到对它的坏 doc 喂靶。数字闸一旦恒真，会静默放行错误文档数字 |
| 2 | `SENT-curriculum` | unknown | `curriculum_daily.bat:28` 每天跑；无 `--selftest`、无测试引用 |
| 3 | `HOOK-check_pending` | no | 每会话跑；接通的路径是**只报告、不改 rc**（`check_pending.py:1045` 自陈），所以「红」这个概念在该路径上不存在 |
| 4 | `TEST-integration_debt` | unknown | 在 pre-commit 34 名单里；`bad` 来自实时扫描，没有合成坏样本 |
| 5 | `TEST-backfill_source_visible` | unknown | 同上；只有对真实数据的反向断言 |
| 6 | `TEST-unattributable` | unknown | 同上 |
| 7 | `TEST-slippage_visible` | unknown | 同上 |
| 8 | `TEST-phantom_tasks` | unknown | 同上 |
| 9 | `TEST-llm_call_account` | unknown | 同上 |
| 10 | `TEST-pending_waiting` | unknown | 同上 |
| 11 | `TEST-prereg_wired` | no | 只断言「接进 check_pending」；哨兵自身另有行（`SENT-prereg_due` = yes） |
| 12 | `TEST-memory_stale_wired` | no | 只断言接线 |
| 13 | `TEST-scheduler_selfheal` | no | 只断言接线 |
| 14 | `TEST-dead_st_allowlist` | no | 只断言 allowlist 形状 |
| 15 | `TEST-backup_manifest` | no | 只有结构性反向断言 |
| 16 | `TEST-should_sell_wrapper` | no | 只断言 wrapper 完整 |
| 17 | `TEST-adx_bounded` | no | 只断言静态上界 |
| 18 | `TEST-precommit_list` | no | 元检查：名单里的名字存在 |
| 19 | `TEST-precommit_escapable` | no | 解析 hook 的 COMMIT BLOCKED 分支 |

> 读法：`no` 的 8 条里，多数是**结构/接线闸**——它们本来就不该被「喂坏样本」（例如 `test_precommit_list_entries_exist`）。真正值得升级的是 `unknown` 的 7 条（第 1–3、4–10 中带 unknown 者），因为它们**对真实数据下判决**，却没人证明过它们会对坏数据变红。

## 5. 我拿不准的判定（≤5）

1. **`PRE-doc_consistency_check` = unknown 而非 no。** 我只搜了 `tests/` 与 `scripts/_*.py`；若证据藏在 `docs/` 的某次运行记录里，我漏了。
2. **`TEST-*` 的 yes/no 主要靠 `pytest.raises` 与「已知坏」字面命中**，这是一种代理；一个用 `assert x == expected_bad_value` 写成的喂靶可能被我判成 no。
3. **`SENT-curriculum` 可能经 `restart_and_verify.py` 间接被喂过**，我没有读那条路径。
4. **`MC4-exam_v3/v4` 我判 yes**，依据是脚本内嵌 `selftest()` 每次运行都喂变异样本并 `return 1`；但我**没有找到一次贴出来的运行输出**——按最严口径，它们介于 yes 与 unknown 之间。
5. **`check_pending` 判 no** 是因为接通的那条路径只报告；若把 `--require-fresh` 接进入口，它应从 no 变 yes（`tests/test_deploy_freshness_gate.py` 已经双向喂过靶）。

## 6. 一句话结论

73 道入表闸里，**48/73（65.8%）有已知坏样本喂过的证据**；但**自动通路上仍有 19/54（35.2%）没被证明会红**，其中 7 条是「对真实数据下判决、却从没喂过靶」的 `unknown`——它们最接近审计文档 §二.3 想找的那一类。

---

## 7. 主控复核（2026-10-31 07:34，⛔ 非分身自报）

分身的这份产出**我不采信它的汇总表**，从 `.csv` 逐行重算了一遍（准则 02：转述必须复算）：

| 量 | 分身 §3 | 我从 CSV 重算 | 一致 |
|---|---:|---:|:--:|
| 行数 | 73 | **73** | ✅ |
| `has_known_bad_feed` | yes 48 / no 12 / unknown 13 | **48 / 12 / 13**（和 = 73） | ✅ |
| `on_automated_path` | yes 54 | **54 / 19**（和 = 73） | ✅ |
| 自动通路 且 未证会红 | 19 / 54 | **19 / 54** | ✅ |
| `owner_area` | 24·17·15·15·2 | **24·17·15·15·2**（和 = 73） | ✅ |
| id 唯一 / 空 id | — | **73 唯一 · 0 空** | ✅ |

⚠ **一个必须查的巧合**：表里出现了**两个 19** ——「自动通路 且 未证会红」= 19，
而「`on_automated_path = no`」也 = 19。**同数不同集**是本仓反复踩过的坑（同名分数可能是不同聚合）。
实测：`A(auto=yes, feed≠yes)` 与 `B(auto=no)` 的**交集 = 0** ⇒ 两个 19 是**不同集合**，巧合，⛔ 不是列取错了。
边际分布一并核过：`auto=no` 那 19 条里 feed 是 **yes 13 / no 2 / unknown 4**；
`auto=yes` 那 54 条里是 **yes 35 / no 10 / unknown 9** ⇒ 合计仍回到 48/12/13。

⇒ **结论：§3 的每一个数都可从 CSV 复算，可以进账本。**
⚠ 但《§4 那 19 条》的**逐条判定**我没有重核 —— 上面证明的是**汇总口径自洽**，
⛔ **不证明那 19 条每一条的 `has_known_bad_feed` 判定都对**。这两件事不能混。
