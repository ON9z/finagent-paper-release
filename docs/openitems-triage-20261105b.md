# 未收口收敛 · 执行轮（openitems-triage-20261105b）

生成时间：2026-11-05 12:47:41（`date` 与本次写盘同一命令；见 §6 自检）
口径（唯一权威，⛔ 非手搓正则）：`python -X utf8 scripts/backlog_status.py`
⇒ **630 项 / 已收口 461 / 未收口 37 / 第三态 132**（461 + 37 + 132 = 630 ✓；630 = 623 + 本轮拆行新增 7）
本轮授权：用户 2026-11-05「我授权所有给你，无需向我询问」（经 team-lead 转达）

---

## 0. 红线遵守（自证）

| 红线 | 本轮事实 |
|---|---|
| 不改生产代码 `src/**` | 零改动（`git status --porcelain` 里 `src/` 无本轮改动） |
| 不写生产库 | 未连任何生产库（只读读码 + 纯文本账本） |
| 不动冻结件 | `evals/run.py`、`evals/frozen/**`、`scripts/mc4_probe_eval.py`、`scripts/mc4_qlora_train.py` 等零改动 |
| 不起 GPU / 不跑训练 | 未起任何 GPU 作业 |
| 不 commit / push / stash | 未执行 |
| 不杀进程 | 未执行 |
| 仓根 `.env`（199 B，mtime 2026-11-05 11:55） | **未读内容、未删、未移** —— 全程只用 `ls -la` / `stat -c '%s %y'` 读大小与 mtime（改后复核仍 = `199` / `2026-11-05 11:55:36`） |
| 账本编辑 | 全部走 `scripts/_ledger_edit.py`（append / insert-row / update-cell），⛔ 零手改状态格 |
| 账本外唯一文件改动 | `tests/test_no_wrongly_closed_items.py` 的 `EXCEPTIONS` 登记（这是第 2 道闸自己的登记表，team-lead 点名要求） |

---

## ① 6 闸 · 改后原样输出

命令（Python 3.11 —— 本仓 `python` 3.14 没有 pytest；⛔ rc 必须先说哪条 python）：

```
PY=C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe
$PY -X utf8 -m pytest <file> -q
```

原样输出（逐文件）：

```
### tests/test_ledger_cell_counts.py => rc=0
8 passed in 0.30s
### tests/test_no_wrongly_closed_items.py => rc=0
7 passed, 1 skipped in 2.66s
### tests/test_closed_rows_have_evidence.py => rc=0
6 passed in 1.14s
### tests/test_ledger_status_marks_are_ambiguous.py => rc=0
4 passed in 0.85s
### tests/test_backlog_no_duplicate_ids_within_section.py => rc=0
2 passed in 0.51s
### tests/test_backlog_uid_is_unique.py => rc=0
4 passed in 0.74s
```

合并跑（同一条命令、六个文件）：`31 passed, 1 skipped in 5.64s`。

⚠ 那 1 个 skip **不是通过**，原文逐字：

```
SKIPPED [1] tests\test_no_wrongly_closed_items.py:1808: 真账本里已没有开着的 `#` id ⇒ 本方向由夹具那条承担（⛔ 本跳过 ≠ 通过）
```

⇒ 它是「机会性覆盖」方向（真账本里已无开着的 `#NN` id），该方向由同文件的夹具测试承担；⛔ 不是本轮改动的产物。

**改前基线**（2026-11-05 上午，同一命令）：`test_no_wrongly_closed_items` 红 —— `A56`、`W10` 收口时未登记 `EXCEPTIONS`。⇒ 本轮红→绿。

---

## ② 每条改动的「改前格 / 改后格」

> 说明：账本行很长（A27 改后 17,469 字符、W10 改后 11,069 字符），下面给 **改前格首段**、**改后格首段**、以及**本轮追加/改写的文本逐字全文**。全格在账本对应行，可用行号直达。

### 2.1 闸红修复：A56（保持收口，登记例外）· W10（重开）

**A56 —— 读完整格后判定：应当收口。** 格内逐字记着用户 2026-09-26 裁「修④保⑤」保留显示、**2026-11-05 逐字「批准解除『修④保⑤』保留显示，本行收口」**；实质工作 `docs/decision-ai-agent-direction-20261004.md`（44,942 B，§10 含 DSR/PBO）在盘。审计 `AUDIT-S1.json#A56`（`action=update_cell`）的否决前提是「A57 依赖未消」，而该前提已被用户亲自解除 ⇒ 登记 `AUDIT_STALE`，**不改格**。

**W10 —— 读完整格后判定：不应收口。** 本条自己写的验收判据 ⑤ 今天现跑不成立：

```
tests/test_env_file_is_durable.py ⇒ 1 failed, 8 passed
失败项 test_repo_root_has_no_env_files：⛔ 仓根又出现凭据文件 ['.env'] ⇒ W10 切割被破坏。
```

且用户 2026-11-03 12:13 逐字「W10、A20、A27、W57、W62、16、#80、W26 这 8 条不退役，改判为有判据的具体待办」⇒ 重开。

- 账本行：`docs/backlog-master-20260917.md:4755`
- 命令：`python -X utf8 scripts/_ledger_edit.py update-cell --row "| **W10** |" --text-file logs/tmp/_w10_new.txt --allow-status-flip --apply`
- 命令输出：`OK update-cell row='| **W10** |' lead=unchanged done=False (旧 done=True)`

改前格（首段，10,699 字符）：

```
✅ 已处置（2026-11-05 00:28）（⚠ 只 append 到本格；原文逐字保留在下方）—— 判据逐条实测见 ① ① 账本自己写的两条判据（2026-11-03 12:13 用户裁决那版）—— 现跑实测： · git check-ignore -v .env ⇒ rc=1（不命中） ✓
```

改后格（首段，11,069 字符）：

```
⏳ 未收口（2026-11-05 12:42 回退；⚠ 只把原文接在下面，历史文字一个字未改）—— 本条自己的验收判据 ⑤ 今天现跑不成立：tests/test_env_file_is_durable.py ⇒ 1 failed, 8 passed，失败项 test_repo_root_has_no_env_files 报「仓根又出现凭据文件 ['.env']」；实测仓根 .env = 199 B、mtime 2026-11-05 11:55（⛔ 未读内容、未删、未移 —— 不是本笔写的）。用户 2026-11-03 12:13 逐字「W10、A20、A27、W57、W62、16、#80、W26 这 8 条不退役，改判为有判据的具体待办」⇒ 恢复 ⏳。⚠ 回退依据只取本条自己写的 ⑤，⛔ 不重判 ②ⓐ–ⓔ 那六件已做的事。 —— ✅ 已处置（2026-11-05 00:28）……
```

（`……` 处起就是改前格原文，逐字保留、一个字未删。）

### 2.2 A27 收口

- 账本行：`docs/backlog-master-20260917.md:233`
- 命令：`python -X utf8 scripts/_ledger_edit.py update-cell --row "| **A27** |" --text-file logs/tmp/_a27_new.txt --allow-status-flip --apply`
- 为什么用 `update-cell` 而不是 `append --set-lead`：`--set-lead` 只换首字符，会在新格首造出「`✅ 待办（低优先）`」这个歧义形状，被 `_refuse_ambiguous_mark` 拒绝（当场输出逐字：「确实需要保留那个形状（极少见）⇒ 显式加 `--allow-ambiguous-mark`」）。⛔ 没有用 `--allow-ambiguous-mark` 去硬闯 —— 那会让 `tests/test_ledger_status_marks_are_ambiguous.py` 的计数上涨。改用 `update-cell`：整格重写为「✅ 已处置 … 原文逐字保留」，原文一个字未删。

验收（今天现跑，⛔ 非转述）：

```
scripts/_a27_exit_samples.py ⇒ 结果：6/6 与账本判据一致
  S1 must_pass pass  ✅  路径字面 evals/frozen/**
  S2 must_pass pass  ✅  否定式「本轮无新增缺陷」
  S3 must_pass pass  ✅  引文「ETF 只有 baostock 一条路」
  S4 must_block block ✅  真断言「daemon 冻结了」
  C2 must_block block ✅  反控：真断言写在引号里、且没有转述标记
  C1 must_block block ✅  反控：路径旁边夹一条真断言
tests/test_defect_claim_gate.py ⇒ 16 passed in 1.79s
```

改前格（首段，16,847 字符）：

```
⏳ 待办（低优先） —— ⚠ 我两次说"记下了"却只落在对话里，故挂此。⚠ 难点：区分「断言」与「引用」在词表层面做不到（要读懂语义）⇒ 可能的缓解 = 出口更便宜，而不是更准的触发词
```

改后格（首段，17,469 字符）：

```
✅ 已处置（2026-11-05；⚠ 原首标记「⏳ 待办（低优先）」于本条收口时改为 ✅；下方原文逐字保留，一个字未删）—— ⏳ 待办（低优先） —— ⚠ 我两次说"记下了"却只落在对话里，故挂此。……
```

本轮追加的收口文本（逐字）：

```
⭐⭐ 2026-11-05 收口（判据 = 用户 2026-11-03 12:13 裁决那一版：存在一条出口把「引用/自省」与「断言」分开（⛔ 不是更准的触发词），且双向验收 = 3 个已知误报样本全通过 ∧ 1 个真断言样本仍被拦；用户 2026-11-05 授权执行）—— ① 两个既有出口 `_freeze_path_component()` / `_uniq_quoted()` 在盘上（`scripts/defect_claim_gate.py`）。② 2026-11-05 现跑 `scripts/_a27_exit_samples.py` ⇒ 6/6 与账本判据一致：S1 路径字面 evals/frozen、S2 否定式「本轮无新增缺陷」、S3 引文「ETF 只有 baostock 一条路」全 pass；S4 真断言「daemon 冻结了」block；放松方向反控 C1/C2 仍 block（未失明）。③ 2026-11-05 现跑 `tests/test_defect_claim_gate.py` ⇒ 16 passed（Python 3.11）。⚠ 如实记边界：两个出口仍是形状判据，「换一种说法」仍可能漏（一般解未解）—— 收口依据是用户给的那条判据今天成立，⛔ 不是「词表问题已根治」。
```

### 2.3 A139 收口（判「不处置」）

- 账本行：`docs/backlog-master-20260917.md:2976`
- 命令：`python -X utf8 scripts/_ledger_edit.py append --row "| **A139** |" --text-file logs/tmp/_ap_a139.txt --set-lead ✅`
- 命令输出：`✅ append 成功 · 锚点='| **A139** |' · 首标记=✅ · done=True (旧 done=False)`

改前格（首段，2,447 字符）：

```
⏳ 未收口（fix_meta() 不覆写 kind ⇒ 新产物继续继承假字面量 · 存量 104 件无警告） ⭐⭐ 2026-11-01 01:58 D1 政策判定（team-lead 2026-11-01「默认拒绝」；⚠ MECH_FROZEN 不解冻）：① 最近 30 天
```

改后格（首段，2,816 字符）：

```
✅ 未收口（fix_meta() 不覆写 kind ⇒ 新产物继续继承假字面量 · 存量 104 件无警告） ⭐⭐ 2026-11-01 01:58 D1 政策判定……
```

本轮追加文本（逐字）：

```
⭐⭐ 2026-11-05 收口 —— 判【不处置】（用户 2026-11-05 授权「我授权所有给你，无需向我询问」，经 team-lead 转达）。三条理由：① 补救 `fix_meta()` 覆写 kind 已于 2026-11-02 02:2x 被推翻（违反其 docstring 逐字「⛔ 别去改引擎」，且只作用于 0/104 件，见 `scripts/_s_cell_verdict.py`）；② 存量 104 件消费者 = 0，且两条既有文字规则已覆盖该假字面量的读法；③ 改写归档会破坏可复现性 ⇒ 收益 < 风险。⚠ 剩余风险照实记：104 件里的 kind 仍是假字面量，未来读者若照字面读会被误导 —— 本条【不修】是决定，⛔ 不是「已修」。完成证据：格内 2026-11-02 02:2x 段原文逐字保留 + 本段决定。
```

### 2.4 W57 批准 49 条（首标记不动）

- 账本行：`docs/backlog-master-20260917.md:4812`
- 命令：`python -X utf8 scripts/_ledger_edit.py append --row "| **W57** |" --text-file logs/tmp/_ap_w57.txt`
- 命令输出：`done=False (旧 done=False)`（⛔ 首标记不动）

改前格（首段，6,212 字符）与改后格（首段，6,511 字符）**首部完全相同**：

```
⏳ 待做。判据：① 把 93 条未核的族定位做完（查登记簿+记忆库）② 48 条已证伪族改判为「记录·不再跟踪」（⚠ 用户已点头的 P3 政策原文是「统一登记 + 写触发条件」⇒ ⚠ 但对已证伪族不该写触发条件）③ 61 条按三分法判。
```

本轮追加文本（逐字）：

```
⭐⭐ 2026-11-05 批准（用户 2026-11-05 授权「我授权所有给你，无需向我询问」，经 team-lead 转达）—— 批准本条 ②：把 49 条已证伪族改判为「记录·不再跟踪」（⚠ 用户 P3 政策原文是「统一登记 + 写触发条件」；对已证伪族不写触发条件，只登记为记录）。⚠ 数量口径：本条格内 2026-09-26 现算为 48，2026-11-0x 复核订正为 49；另 2 条（`src/data/fundamentals.py` 的 fetcher）驳回、不并入 —— 本条按 49 执行。⛔ 首标记不动：① 93 条族定位、③ 61 条三分法仍未做完 ⇒ 本条仍 ⏳。
```

### 2.5 95 拆成 7 行 + 索引行收口

**7 项的名字不是本笔补编的**：原始审计段逐字点名 7 项 ——
`docs/anchor/closure-20261102/_tmp/backlog-before-D2D5-20261102-010052.md:2266`：

1. `_force_liquidate_hunter` 的 `available_qty or total_qty` 回退会造 T+1 违规单
2. `_get_stop_loss_pct` docstring 说取更紧、代码 `max()` 取更松
3. `goal_ledger.py:81` 追高闸 fail-open（正则解析 reason，无「%」一律放行）
4. 主力控盘 `conf` 调整未写回 `sig` ⇒ 分级与仓位不一致
5. `pending_orders` 无过期机制 + `_has_pending_buy` 无年龄过滤 ⇒ 未成交挂单永久阻塞
6. `redeem_repos` 缺 `AND redeemed=0` 可双记
7. `_lot_size`（688 板 200 股整数倍）与 `constraints.get_board_lot_rule`（200 后 1 股递增）两套实现不一致

命令（逐行，7 次 `insert-row`；锚点依次为上一行，保持 951→957 顺序）：

```
python -X utf8 scripts/_ledger_edit.py insert-row --after "| 95 |" --text-file logs/tmp/_row_951.txt --expect open
... 952(done) 953(done) 954(open) 955(open) 956(done) 957(open)
```

输出（原样，7 行全成功）：

```
✅ insert-row 成功 · 插在 '| 95 |' 之后 · 新行判定 = open
✅ insert-row 成功 · 插在 '| 951 |' 之后 · 新行判定 = done
✅ insert-row 成功 · 插在 '| 952 |' 之后 · 新行判定 = done
✅ insert-row 成功 · 插在 '| 953 |' 之后 · 新行判定 = open
✅ insert-row 成功 · 插在 '| 954 |' 之后 · 新行判定 = open
✅ insert-row 成功 · 插在 '| 955 |' 之后 · 新行判定 = done
✅ insert-row 成功 · 插在 '| 956 |' 之后 · 新行判定 = open
```

拆后状态（今天现跑读码，⛔ 非转述）：

| 行 | 子项 | 今天的状态 | 证据 |
|---|---|---|---|
| 951 | T+1 回退 | ⏳ 仍成立 | `src/agent/trading_daemon.py:2515` 仍是 `qty = int(pos.available_qty or pos.total_qty or 0)` |
| 952 | 止损 docstring 反 | ✅ 已修（2026-09-30） | 文案 `:70` 与函数体 `:78-82` 一致（格内 09-30 段 + 拆行复核） |
| 953 | 追高闸 fail-open | ✅ 按用户 2026-10-31 裁决结项 | `src/analysis/chase_filters.py:14-15` 明示设计 |
| 954 | 主力控盘 conf | ⏳ 待定位 | 未定位到该处 ⇒ 首步列域名字再搜（准则 24） |
| 955 | 挂单永久阻塞 | ⏳ 仍成立 | `_has_pending_buy` 的 SQL 无时间谓词（`trading_daemon.py:3041`） |
| 956 | redeem_repos 双记 | ✅ 今天不存在 | `src/simulation/execution_ledger.py:477-479` SELECT 已含 `AND redeemed=0` |
| 957 | `_lot_size` 两套 | ⏳ 仍不一致 | `execution_ledger.py:59` 返回 200/100 整数倍 vs `constraints.py:281` 返回 (200,1)/(100,1)/(100,100) |

索引行 95 收口（账本行 `docs/backlog-master-20260917.md:2532`）：

- 命令：`python -X utf8 scripts/_ledger_edit.py append --row "| 95 |" --text-file logs/tmp/_row_95_close.txt --set-lead ✅`
- 输出：`✅ append 成功 · 锚点='| 95 |' · 首标记=✅ · done=True (旧 done=False)`
- 改前格（首段）：`开 ⭐⭐ 2026-09-27 —— 本行【原来只有「开」一个字 ⇒ 结构上永远关不掉；本笔补上机制 + 一条可复跑的判据】…`
- 改后格（首段）：`✅ ⭐⭐ 2026-09-27 —— 本行【原来只有「开」一个字 ⇒ 结构上永远关不掉；本笔补上机制 + 一条可复跑的判据】…`
- 追加文本（逐字）：

```
⭐⭐ 2026-11-05 —— 【已拆行；本行收口为索引，⛔ 不再单独判定】（用户 2026-11-05 授权「我授权所有给你，无需向我询问」，经 team-lead 转达）· ① 拆成 7 行：951–957，与原「7 项」逐项对应（951 T+1 回退 · 952 止损 docstring · 953 追高闸 fail-open · 954 主力控盘 conf · 955 挂单永久阻塞 · 956 redeem_repos · 957 _lot_size 两套）；7 项的名字取自本行 2026-09-27 段引用的原始审计段 `docs/anchor/closure-20261102/_tmp/backlog-before-D2D5-20261102-010052.md:2266`（逐字点名 7 项，⛔ 不是本笔补编）。· ② 拆后状态：952/953/956 已收口（各有代码行号证据）；951/954/955/957 仍开（951/955/957 于 2026-11-05 现跑读码确认仍成立，954 待定位）。· ③ 本行收口的判据 = 「7 项都已有各自可判的行」—— 该判据今天成立，⛔ 不代表 4 个仍开的子项做完了（⚠ 它们在本节各自的 ⏳ 行里）。· ④ 完成证据：本节 951–957 七行（`scripts/_ledger_edit.py insert-row` 逐行落盘，2026-11-05 12:4x）。
```

### 2.6 EXCEPTIONS 三条登记

文件：`tests/test_no_wrongly_closed_items.py`（第 2 道闸的登记表）

| id | reason | 一句话依据 |
|---|---|---|
| `A56` | `AUDIT_STALE` | 用户 2026-11-05 逐字解除「修④保⑤」保留显示 ⇒ 审计「A57 依赖未消」前提已失效 |
| `A27` | `AUDIT_STALE` | 审计处方是 `update_cell`（「去改格」），该处方早已执行；收口判据 = 用户 2026-11-03 那版，今天 6/6 + 16 passed 成立 |
| `95` | `AUDIT_STALE` | 审计 `keep` 的前提 = 「7 项合一、无法用一条判据关闭」，该前提已被拆行消除 |

⚠ 每条都写了**豁免边界**（见文件内文），⛔ 没有把「仍是形状判据」「4 个子项仍开」这类话吞掉。

---

## ③ A135 一句话裁决单（⛔ 本轮未执行）

**要你裁的那一件事（一句话）**：是否授权把 `.env` 交给密码管理器托管、并只把 `%LOCALAPPDATA%\FinAgent\secrets` 的 ACL 从「三项全继承」改成「仅当前用户显式」（⛔ 不加密备份树），同时在 D 盘做一次 `minute_bars.db` 的还原演练（≈13 GB 临时副本，演练后删除）。

**推荐 + 理由**：推荐「是」。
- `.env`：EFS 的密钥丢失风险（重装/换用户即丢）> 收益；把它放进每周备份树会扩大暴露面（备份树未加密）⇒ 密码管理器托管 + ACL 收紧，既不需要任何人读值，也不产生仓库副本。
- `minute_bars.db`：A135 自己写着「备份 ≠ 可还原，演练次数 = 0」；D 盘余量 342.0 GB，13 GB 副本放得下；不演练，这一条就永远只能写「未核」。

⚠ 边界：`market_data.db` 的还原演练已于 2026-11-05 03:09 做完（`integrity_check=ok`，行数与生产库差值为当日新增），本条剩下的只有上面两件。

---

## ④ 剩余未收口 37 条的构成

| 类 | 条数 | id | 为什么仍开 |
|---|---|---|---|
| 上一版 triage 的条件等待项（本轮未动） | 30 | A80·A87·A95·A137 · 24 · 45 · 52·53 · 106 · A133·A140·A141·A144·A145·A146·A147·A149·A154·A157·A158·A159·A160·A161·A177·A179 · W59 · W26·W41·W62·W72 | 每条都写着一个**外力条件**（到期日 / 外部数据源 / 用户点名 / 观测窗口），本轮没有一条到期 |
| 95 拆出的仍开子项 | 4 | 951·954·955·957 | 951/955/957 于今天读码确认**仍成立**（不是「没查」，是查了还在）；954 未定位到代码点 |
| W10 | 1 | W10 | 本条自己的验收判据 ⑤ 今天 1 failed / 8 passed（仓根 `.env` 199 B 又出现） |
| A135 | 1 | A135 | 两件未做项（`.env` 加密/权限 · `minute_bars` 演练）归用户 |
| W57 | 1 | W57 | ② 已批（49 条），但 ① 93 条族定位、③ 61 条三分法仍未做完 |
| **合计** | **37** | | |

⚠ 净变化：35 → 37（A27/A139/95 收口 −3；95 拆出 4 条仍开 +4；W10 重开 +1 ⇒ **+2**）。这是拆行把**原本被 1 行藏住的 4 项**摊开的结果，⛔ 不是新增欠账。

---

## ⑤ 撤回：上一版 `docs/openitems-triage-20261105.md` §5.1 的 `.gitignore` 建议（⛔ 已作废）

上一版写过「把 `.env` 加回 `.gitignore`」。**该建议作废，⛔ 不要执行。**
依据（今天读码）：`tests/test_env_file_is_durable.py:92` 的 `test_env_path_is_not_gitignored` 逐字要求「`.gitignore` 里**不许**再有 `.env` / `.env.local` 这两条」，理由是「被 ignore 的文件在 `git status` 里隐身」⇒ 加回去会让这道测试变红，并把**可见的告警**变成**不可见的忽略**。本轮对仓根 `.env` 的处理 = **不读、不删、不移、不 ignore**，只把它的存在写进 W10 的回退依据。

---

## ⑥ 自检

- [x] 账本 630 = 461 + 37 + 132（`backlog_status.py` 当场输出）
- [x] 6 闸：6/6 文件 rc=0，31 passed（+1 个已知机会性 skip）
- [x] 账本编辑全部走 `scripts/_ledger_edit.py`；⛔ 零手改状态格
- [x] 7 个新 id（951–957）插入前 `cnt=0`，插入后 `test_backlog_no_duplicate_ids_within_section` / `test_backlog_uid_is_unique` 均绿
- [x] 仓根 `.env`：`199` B / mtime `2026-11-05 11:55:36`，改后复核**未变**
- [x] 未 commit / push / stash；未杀进程；未起 GPU 作业；未改 `src/**`
- [x] 本轮只改了 2 个受跟踪文件：`docs/backlog-master-20260917.md`、`tests/test_no_wrongly_closed_items.py`
