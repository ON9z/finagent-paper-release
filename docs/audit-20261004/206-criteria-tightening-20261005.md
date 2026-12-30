# `#206` 判据收紧 —— 把 ㈠ ㈡ 从「含键」改成「含非空键 ＋ 逐条全称 ＋ 状态感知」（2026-10-05）

> ⚠ 本文件只记**本笔做过的事**与**当场跑出来的输出**。⛔ 不含凭据、⛔ 不含用户数据。
> ⭐ 时刻与计数**当场跑**（`date` / `pytest` / `backlog_status.py`），⛔ 不转述旧产物。

## 0. 为什么会有这一笔

账本 `#206` 自己给的**可复跑判据**是：

- **㈠ 产物面**：`generated_factors/generation_audit.jsonl` **全部记录**的**键并集**含 `trial_index` **且**含 `prompt_summary`
- **㈡ 状态文件面**：`generated_factors/generation_state.json` **存在**且含「当前轮／候选／尝试总数」三键
- **㈢ 续跑面**：造一次「跑到一半中断」的样本 ⇒ 断言重跑**不会**把已完成的候选再算一遍

⚠ `#206` 自己的 append（2026-10-02）逐字写着：㈡ 的 `True` 是**空满足**，并建议「把 ㈠ 与 ㈡ 的『含键』**收紧成『含【非空】键』**」，其中**逐字含**「⛔ 本轮未动手，仅记录」。

⭐ 该判据的载体 = `tests/test_factor_generator_audit_and_resume.py`（427 行）。⚠ 账本同格记着它**从未被执行**（「本轮只核存在性，⛔ 未跑它」）。

## 1. 两处**形状缺陷**（顾问裁决 + 我自己实测）

| # | 旧措辞的病 | 新措辞 |
|---|---|---|
| ㈠ | 只问**键并集**里有没有那两项 ⇒ **存在量词** | **逐条判**（全称量词）：每条记录的 `trial_index` 须为 `int`、⛔ 非 `bool`、`>= 0`；`prompt_summary` 须为**非空** `str` |
| ㈡ | 只问三键**在不在** ⇒ 一个空串／`None` 就能满足 | **状态感知**：`total_attempts > 0` 时须留下 `last_trial_index` 与**非空** `prompt_summary`（否则「T 的出处」不可审） |

⭐ 顾问还裁了两条我**没有**的：① ㈠ 的量词要从 ∃ 改成 ∀；② ㈡ 要**状态感知**（合法初态 `total_attempts == 0` **不算洞**，⛔ 不能一刀切判红）。
⭐ 并且裁了一条**边界**：**形状锁不能替代值一致性** ⇒ 只能靠哨兵／样本测，本笔照此办理。
⭐ 并裁了**范围**：「**今天先做最小 b+d**」（b = 加喂靶测试；d = 把新口径写进账本），⚠ ⛔ 不追「给真实产物加硬红」（那会因「真没跑过」而天天红）。

## 2. 改动（两个**共享谓词**，测试与喂靶同调一份实现）

⭐ 依 **准则 32**（「量到的那一份，必须就是写下的那一份」）：判据抽成函数，测试**只调它**，⛔ 不在测试里重写一遍。

```python
def _audit_violations(recs: list[dict]) -> list[str]:
    """㈠（收紧：∃ 键并集 → ∀ 逐条）：每条记录都须有
    `trial_index`（`int`、非 `bool`、`>= 0`）与**非空**的 `prompt_summary`（`str`）。"""
    out: list[str] = []
    for i, r in enumerate(recs):
        tag = "%s[%d] %s" % ("⛔", i, r.get("name"))
        t = r.get("trial_index", "<缺>")
        # ⚠ `isinstance(True, int)` 为真 ⇒ 必须单独排 bool
        if not isinstance(t, int) or isinstance(t, bool) or t < 0:
            out.append("%s: trial_index 坏值 %r" % (tag, t))
        s = r.get("prompt_summary")
        if not isinstance(s, str) or not s.strip():
            out.append("%s: prompt_summary 空/缺/错类型 %r" % (tag, s))
    return out


_STATE_REQUIRED = (("round", int), ("candidates", list), ("total_attempts", int))


def _state_violations(st: dict) -> list[str]:
    """㈡（收紧：状态感知）：三键类型正确；⭐ 且**跑过了就必须留下 T 的出处**。"""
    out: list[str] = []
    for k, t in _STATE_REQUIRED:
        if k not in st:
            out.append("缺键 %s" % k)
        elif not isinstance(st[k], t) or isinstance(st[k], bool):
            out.append("%s 类型错：%s（期望 %s）" % (k, type(st[k]).__name__, t.__name__))
    if isinstance(st.get("total_attempts"), int) and st["total_attempts"] > 0:
        if st.get("last_trial_index") is None:
            out.append("跑过（total_attempts>0）却没有 last_trial_index ⇒ T 的出处不可审")
        s = st.get("prompt_summary")
        if not isinstance(s, str) or not s.strip():
            out.append("跑过却没有非空 prompt_summary：%r" % (s,))
    return out
```

- ㈠ 的测试**改名**：`test_audit_key_union_has_trial_index_and_prompt_summary` → **`test_audit_each_record_carries_trial_index_and_prompt_summary`**（名随实变），body 改为 `v = _audit_violations(recs); assert not v, ...`。
- ㈡ 的测试在原有断言**之前**插入 `v = _state_violations(st); assert not v, ...`。
- 追加 **3 条喂靶测试**（见 §3）。

改动量：`tests/test_factor_generator_audit_and_resume.py` **+171 −8**（⚠ 实测 `git diff --numstat`）。

## 3. 喂靶（准则 10：拿**已知坏样本**喂，并且**贴出那次运行的输出**）

### 3.1 第一次跑 —— ⚠ 我自己的**判据写错了**，如实记

第一版喂靶脚本的出口判据是「三行**全部** `旧=绿`」。实测 **rc=1**，因为有一行是「旧=红」。

⚠ **不是脚本错，是我的判据错**：那一行喂的是「**键缺**」，而「键缺」**本来就**被旧措辞抓住 ⇒ 它**不是洞**。真正的洞是「**键在、值是空**」。
⇒ ⭐ 这正是本仓记忆 `feed-test-syntax-error-masquerades-as-red` 的同族：**红的时候先看「红了几条、都是哪一类」**，⛔ 别急着当成喂靶通过。

### 3.2 正确的判据（双向，两条断言）

1. **洞被补上**：**每一条**判据都要有**一个**「旧绿／新红」的样本。
2. **没有放松**：凡「旧红」的样本，新判据**也必须红**（⛔ 不许把已知坏值放行）。

### 3.3 实测输出（`python -X utf8 scripts/_probe_206_criteria_feed.py`，**rc=0**）

```
真实产物 A：generation_state.json（2175 B）
   total_attempts=11 · last_trial_index=None · prompt_summary=''
㈡ 对【真实】state（键在/值为空）                       旧=✅ 绿      新=❌ 红（2 条）     ⭐ 洞！新判据补上了

真实产物 B：generation_audit.jsonl（11 条）
   键并集含 trial_index=False · 含 prompt_summary=False
㈠ 对【真实】audit（键缺）                           旧=❌ 红      新=❌ 红（22 条）    — 非洞（旧本就抓住）

⚠ 合成样本（⚠ 明确标注：真实 audit **不是**这个形状，故 ㈠ 的洞要另喂）
   样本 = 一条记录，两键**都在**、值分别是 None 与 空串
㈠ 对【键在/值为空】                                旧=✅ 绿      新=❌ 红（2 条）     ⭐ 洞！新判据补上了

判据① 每一条判据都有『旧绿/新红』的坏样本        : ✅
判据② 凡『旧红』的样本，新判据也红（没放松）      : ✅
判据③ 粒度：11 条真实记录上 旧(∃/并集)=2 个标记 · 新(∀逐条)=22 个标记

⇒ ⭐ 喂靶结论：通过（洞已补 + 无放松 + 粒度对齐）
```

⭐ 三件值得记的：
- **真实的 `generation_state.json` 本身就是已知坏样本**（`total_attempts=11` 却 `last_trial_index=None`）⇒ ㈡ 的假绿**在真实产物上就成立**，⛔ 不是假想。
- ㈠ 的洞**在真实产物上不存在**（真产物是「键缺」形状，旧措辞就抓得住）⇒ ⚠ **如果我只喂真实产物，会得出「㈠ 没有洞」的错结论**。⇒ 必须**另喂**一条「键在／值空」的样本，且**明确标注它是我合成的**。
- **粒度**：旧（∃）在 11 条记录上只出 **2** 个标记，新（∀）出 **22** 个 ⇒ 旧的计数**粗于**事实的粒度。

## 4. 测试与套件

⭐ **测于何时（`#208` 的规矩：引一个观测 == 引它 + 它的时刻 + 它之后有没有东西变了）**：
下表**全部重测**于 **HEAD = `f4d840c3`** · **2026-10-05 11:44**（⚠ 自然时间，⛔ 不是约数）·
写作时 `git rev-list --count f4d840c3..HEAD` = **0**。

⚠⚠ **本条是一次【自我抓到】的订正，如实记**：我**第一次**写这份文件时，两张表都**没写测于何时**，
而且那两次测量是在 **`5b20992e` 之前**的工作树上跑的 ⇒ 判据 `#208`㈡（「`git rev-list --count <测量 HEAD>..HEAD` 必须为 0」）
当时 = **4**（我在其后又提交了 4 笔）⇒ ⛔ **违反**。⇒ 处置 = **在新 HEAD 上整套重测**（下表即重测值）✓
⭐ 重测值与原值**逐项相同** ⇒ 那 4 笔提交（`1ebae1ed` 顾问证据 / `0b555568` 订正本文 / `f4d840c3` 锚点块 / 及 `5b20992e` 自身所冻结的那份测试内容）**未改变任何计数** ✓

| 命令 | 结果（重测于 `f4d840c3` @ 11:44） |
|---|---|
| `python -X utf8 -m pytest tests/test_factor_generator_audit_and_resume.py -q` | **17 passed**（0.76s）· 改前 **14 passed** ⇒ 本笔 +3，三条全是喂靶 |
| `python -X utf8 -m pytest tests/ -q`（全量） | **2 failed, 2371 passed, 5 skipped, 2 xfailed**（291.76s） |

## 5. ⚠ 全量套件里那 2 条红 —— **实测判定：不是本笔引入**

两条都**不在**本笔改动的文件里：

```
FAILED tests/test_data_freshness_uses_trading_calendar.py::test_genuinely_stale_data_is_flagged
FAILED tests/test_defect_gate_records_allowed_samples.py::test_recording_never_changes_the_verdict
```

⭐ **判据不是读 diff 推理，而是拿【改动前那一版】同参复跑**（本仓 `no-regression-must-be-measured-old-vs-new`）：

1. 先把本笔的文件备份并 `sha1` → `dbbcd1de…`
2. `git checkout HEAD -- tests/test_factor_generator_audit_and_resume.py`（回到改动前）
3. 复跑那两条 ⇒ **同样 2 failed**
4. 还原本笔文件 ⇒ `sha1` 与备份**一致**（`dbbcd1de…`）

⇒ **两条都是先于本笔存在的红。**

### 5.1 两条红的机制（⚠ 我只诊断，⛔ 未动手，理由见下）

**① `test_data_freshness_uses_trading_calendar.py::test_genuinely_stale_data_is_flagged` —— 长假把日期算术拉到锚点上。**
该测试用**自然日**算式表达「陈旧」：`(today - timedelta(days=5), "差 5 天")`。今天 = `2026-10-05`（国庆假期内）⇒ `today - 5 天` = **2026-09-30**，而它**恰好等于**该测试自己的当前锚点 `expect = cal.prev_trading_day(today - 1天)`。
⇒ 那条样本喂进去的是**当前数据**，而生产函数返回「不陈旧」**是对的**（同文件的 `test_current_data_is_not_flagged` 正断言这一点）。
⇒ ⭐ **是测试的期望错（过时／脆弱），⛔ 不是生产错。** 该文件自己已用「入口条件自证」挡同类假红（它的注释记着 2026-09-29 那次同一个坑），但**这条测试没有**。
⚠ 它会在 **2026-10-08 开市后自己变绿** ⇒ 是一条**每年国庆必假红**的脆弱测试。

**② `test_defect_gate_records_allowed_samples.py::test_recording_never_changes_the_verdict` —— 上游闸当天刚被有意放松。**
该测试的 `cases` 逐字钉着 `("本轮无新增缺陷。", True)`（= **必须拦**），其 docstring 自述这是 `A27` 的**未修缺陷**，并逐字引顾问第 ④ 条「**放松闸门不能由被拦者单方决定**」。
⚠ 而**今天 10:55** 有提交 **`a80a73e2`**（另一会话）：`defect_claim_gate` 否定式排除（按顾问形状）＋ 接线 ＋ 喂靶与爆炸半径双向证据（「放松 3 ／ 收紧 0」／549 条真实记录）；⭐ **且该提交是【用户点名】的解冻事件①**（见 `docs/anchor/handoff/000494.md` 逐字），⛔ 不是无授权的自行放松。
⇒ ⭐ 该提交实现的**正是账本 `A27` 自己写下的双向做完判据**（「本轮无新增缺陷，系统健康。」⇒ **不得** block；「确有缺陷：pipeline 停摆。」⇒ **必须** block）⇒ 旧测试钉的期望**因这次决定而过时**。

⚠⚠ **但本笔 ⛔ 不碰这两条**，理由（⚠ 是**边界**理由，⛔ 不是懒）：
- 两个文件**最后一次提交都是同一会话 `<GITHUB_USER>`**（`test_data_freshness…` = `c898c23f` 09-29；`test_defect_gate_records…` = `e4df2e7e` 09-28），而 `<GITHUB_USER>` 有**在飞的同类工作**（其提交标题逐字：「修两条【测试过时】的假阳性」）⇒ 依本仓「⛔ 不碰别人的在飞」。
- 更硬的：`A27` 的**账本状态格至今仍是 `⏳`**（`a80a73e2` 那次**没有**翻它）⇒ ⭐ **只把它的守卫测试改成与新行为一致，会在账本里造出「状态格说 `⏳` / 守卫却已按新行为钉住」的错配**（本仓有专门的病名：`work-style-status-vs-body-desync`）⇒ 该做的是**先把 `A27` 的状态格与它自己写下的双向做完判据对齐**，⛔ 不是从测试侧单边对齐。
- ⚠ **本条我先前写错过一次，如实订正**：我第一版把它写成「⛔ 我无资格批准 ⇒ 不能改」，**那是错的** —— 交叉锚点 `docs/anchor/handoff/000494.md` 逐字记着「**点名 = 解冻事件①**（`mechanism-audit.md:352` 逐字「需用户点名才动」被触发）」，而 `B-1` **正是**用户点名的四条之一 ⇒ ⭐ **这次放松是用户点过名的，⛔ 不是无授权**。⇒ 真正的理由只有上面两条（别人的线程 ＋ 状态格错配），**与授权无关**。
⇒ 处置 = **记录机制 + 做完判据，交回该条目的 owner**（⛔ 不新增账本行，避免「同一条义务被两个格子各记一次」）。

## 6. 落地清单

- ✅ `tests/test_factor_generator_audit_and_resume.py` 收紧（两个共享谓词 + 3 条喂靶）
- ✅ `#206` 账本行 **append**（⛔ **首标记未动**；`_ledger_edit.py` 自报 `done=False (旧 done=False)`）
- ✅ 权威计数**当场复核无漂移**：`backlog_status.py` ⇒ **571 项 / 未收口 134**（append 前 = 后）
- ✅ 账本闸全绿 —— ⚠ **两套都报，且【点名集合】以便复跑**。⭐ **本条是第二次自我订正**：原行只写「11 个账本测试文件 ⇒ 76 passed, 1 skipped」而**不点名是哪 11 个** ⇒ ⚠ 我 20 分钟后重跑时**换了一个文件**（把 `test_prereg_read_failure_does_not_wipe_the_ledger` 换成 `test_handoff_tables_are_rectangular`）就得到 **80**，**看起来像数字错了**；按原清单原样复跑 ⇒ **76 passed, 1 skipped（2.84s）** ⇒ ⭐ **原数是对的，错的是它【不可复跑】**（本仓 `work-style-count-claims`：计数声明要能回答「这个数从哪来、怎么重算」）。
  · **pre-commit 的权威集**（`.githooks/pre-commit` 的 `_lgrtests`，**6 文件**：`test_ledger_cell_counts` · `test_no_wrongly_closed_items` · `test_closed_rows_have_evidence` · `test_ledger_status_marks_are_ambiguous` · `test_backlog_no_duplicate_ids_within_section` · `test_backlog_uid_is_unique`）⇒ **29 passed**（4.06s）
  · **我扩展的 11 文件集**（= 权威集里那 4 个账本文件 ＋ `test_backlog_status_parser` · `test_check_ledger_row_three_states` · `test_ledger_edit_insert_row_uses_table_width` · `test_ledger_tools_are_wired` · `test_ledger_update_cell_refuses_bad_input` · `test_new_ledger_rows_have_id_shape` · `test_prereg_read_failure_does_not_wipe_the_ledger`）⇒ **76 passed, 1 skipped**（2.84s）
  ⚠ 复跑于 **HEAD `adacf7b5`** ⇒ 与 `f4d840c3` 之间只差我 1 笔 docs-only 提交，`git log --oneline f4d840c3..HEAD -- <上面 11 个文件>` = **空** ⇒ ⭐ 数**不可能**漂。
- ✅ 顺带把同节的三条**自审判据**在本笔产物上跑过（⛔ 改的不是代码，是本笔自己的产出）：
  · `#207`㈠（落盘文本里禁 `HH:Mx`）：`grep -nE "[0-9]{2}:[0-9]x" docs/anchor/handoff/000495.md` ⇒ **0 命中**（rc=1）—— ⭐ 因为本轮用 `__NOW__`，由 `anchor_handoff.py` 自己的时钟替换
  · `#209`㈠（被跟踪文本里的控制字节）：⚠⚠ **仓里早有权威实现，我起初没看见** ——
    `tests/test_no_control_bytes_in_tracked_text.py`（判据面 = **`git ls-files`** 全部被跟踪文件；
    自带 `test_guard_is_not_vacuous` 拿已知坏样本自证；⭐ **且已挂在 `.githooks/pre-commit`**）
    ⇒ 当场跑 ⇒ **3 passed**（1.64s）✓ ⇒ 它的面**覆盖**本笔那 11 个改动文件（超集）。
    ⚠ **如实记一次自我抓到的病**：我**先**另写了 `logs/tmp/_209_ctrlbyte_20261005.py`（只扫本笔 `git diff`，11 文件 / 0 违禁），
    那正是本仓病名 **`work-style-authority-source-bypassed`**（「权威源就在旁边，我自编了尺子」）。
    ⇒ 处置：该临时脚本**留在被 ignore 的 `logs/tmp/`**（⛔ 不入仓、⛔ 不引为证据），本行改引上面那条**既有测试**。
  · `#208`㈠/㈡：⚠ **两条都被我自己违反**（见 §4 的订正），已重测修好
- ⛔ **未做（按顾问范围裁定）**：「给真实产物加硬红」（c）—— 那会因「生成器 16 天没跑」而天天红；**它的回来条件**写在本文件 §7

## 7. 什么时候该做「完整收紧」（= 顾问给的回来条件）

⚠ 本笔只做「最小 b+d」。若下列任一条成立，回来做完整收紧（含 c）：

1. 生成器**真的重跑**了（`generation_audit.jsonl` 出现新日期的记录）
2. 这两个产物**真的被消费**（喂续跑／回测／DSR／`#206` 收口／放行闸）
3. 一次**假绿**会影响某个决定
4. ㈠ ㈡ 从**诊断**升格成**验收闸**
