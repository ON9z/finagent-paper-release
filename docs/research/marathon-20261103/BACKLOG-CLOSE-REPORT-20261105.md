# 未收口项清理报告 —— 2026-11-05

**范围**：`docs/backlog-master-20260917.md` 全部未收口项。
**权威读数**：`python -X utf8 scripts/backlog_status.py`（仓自带的解析器，⛔ 本报告不含任何手搓正则的结果）。

## 0. 一句话结论

- **真实未收口 = 37 条**（不是任务下发时的快照数；快照里的 37 与本轮读数一致，但 461/462 曾因我的一次编辑变动过一次，见 §1.1）。
- **本轮实际收口 = 0 条**。
- **唯一一条「技术上已修好、但账本不能闭」的是 W10**：判据 ⑤ 的五条里，**4 条现跑通过**，第 5 条**结构性不可再复跑**（它要求仓根有 `.env`，而本条的目标正是把 `.env` 移出仓根）。把 W10 标 ✅ 会撞红仓里已有的闸 `tests/test_no_wrongly_closed_items.py`，**登记例外需要人裁**，故我把它**回退为 ⏳**并写清现状。

## 1. W10 —— 唯一一次收口尝试（已回退）

### 1.1 发生了什么

1. 我先用 `scripts/_ledger_edit.py update-cell --row '| **W10** |' --col 3 --set-lead ✅ --apply` 把 W10 标成已收口。输出：
   `OK update-cell row='| **W10** |' lead=✅ done=True (旧 done=False)`（时刻 `2026-11-05 13:09:16`，与写入同一条命令从 `date` 读）。
2. 当场跑 6 个账本闸 ⇒ **红了一条**：
   ```
   E           W10
   E       assert not ['W10']
   tests\test_no_wrongly_closed_items.py:1607: AssertionError
   FAILED tests/test_no_wrongly_closed_items.py::test_no_new_wrongly_closed - As...
   1 failed, 30 passed, 1 skipped in 5.64s
   ```
3. 查为什么：
   ```
   $ /c/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 scripts/audit_actions_queue.py | grep W10
   [W10]  AUDIT-S7.json / keep   账本：已不在未收口里
   ```
   审计 `docs/audit-staleness-20260925/AUDIT-S7.json` 对 W10 的 `action=keep`，其 `why` 的依据是 **整改前**的实测：`.gitignore:61` 命中、`git clean -X` 列表 334 项、其中含 `.env`。这些**今天已不成立**（§1.2 的 ①②）。但该闸的设计是：**审计判 keep 的行要收口，必须先把「审计已过期」登记进它的 `EXCEPTIONS` 表**（表在 `tests/test_no_wrongly_closed_items.py` 内，每行要写审计编号 + 过期类型 + 依据）。
4. **我没有改那张表**。理由：这是一张**约束我这次操作的闸**的例外表，由被约束方自己往里加一行来放行自己，是本仓明令防的形状（「闸门的参数不能给被闸门约束的那一方看」）；且任务的红线写着**本段不新增任何守卫/钩子/告警/自动动作**，改闸的例外表即便不算新增，也属于未获点名的治理改动。
5. 于是**回退**：用同一个工具 `update-cell --col 3 --allow-status-flip --apply` 把格子写回 `⏳`，并在格子末尾**追加**今天的实测记录（原文逐字保留，未删任何历史文字）。输出：
   `OK update-cell row='| **W10** |' lead=unchanged done=False (旧 done=True)`（时刻 `2026-11-05 13:11:48`，与写入同一条命令从 `date` 读）。
6. 回退后**重新跑 6 个闸 ⇒ 全绿**，计数回到 `461 / 37 / 132`（见 §2）。

### 1.2 W10 五条判据逐条现状（`2026-11-05 13:12:15` 现跑，只读）

| # | 判据原文（账本 W10 格 ⑤） | 现跑命令 | 原始输出 | 判 |
|---|---|---|---|---|
| ① | `git check-ignore -v .env` ⇒ 必须 rc=1 | `git check-ignore -v .env; echo rc=$?` | `rc=1`（无输出行） | ✓ |
| ② | `git clean -Xdn` 里数 `.env$` ⇒ 必须 0 | `git clean -Xdn 2>&1 \| grep -c '\.env$'` | `0` | ✓ |
| ③ | `pytest tests/test_env_file_is_durable.py -q` ⇒ 必须 9 passed | 同左 | `......... [100%]` / `9 passed in 1.47s` | ✓ |
| ④ | `_s487_env_migration_verify_20261105.py --moved` ⇒ 必须 E 结论 ✅ 通过 | 同左 | `B 导入后：{'DEEPSEEK_API_KEY': '有35字', 'TUSHARE_TOKEN': '有56字', 'ZZSHARE_TOKEN': '有64字', 'EM_API_KEY': '有35字'}` / `C 键存在性：{...: True, ...: True, ...: True, ...: True}` / `D secrets_dir = C:/Users/<USER>\AppData\Local\FinAgent\secrets` / `该目录下加载到：['...\.env', '...\.env.local']` / `E 结论：✅ 通过` | ✓ |
| ⑤ | `_s489_env_cut_20261105.py` ⇒ dry-run 应报「目标已存同内容」 | 同左 | `assert p.is_file(), "⛔ 源不存在：%s ⇒ 切割的前提不成立，停"` / `AssertionError: ⛔ 源不存在：C:/Users/<USER>\finagent\.env ⇒ 切割的前提不成立，停`，`rc=1` | ⚠ **结构性不可满足** |

**⑤ 为什么不是「没通过」**：该脚本第 1 条断言就要求**仓根存在 `.env` 与 `.env.local`**（`_s489_env_cut_20261105.py:65`），而 W10 的完成态**正是**把它们移出仓根。⇒ 这条判据与本条的完成条件**互相矛盾**，一旦本条做完它就**永远无法再跑**。它想证明的东西（「目标与源逐字节同内容」）用等价证据替代，且是**本轮现算、非转述**：

```
$ python -c "sha256 of secrets/.env, secrets/.env.local, quarantine file"
.env 1780 B sha=5db12af06607 · .env.local 1733 B sha=bda2c39b5890 · quarantine 199 B sha=8c34ca6d2a97
```

这三个前缀与账本 W10 格 `2026-11-05 00:28 ⓓ` 记录的 sha256 前缀**逐字相同**。

**旁证（只读）**：
```
$ ls -la .env .env.local
ls: cannot access '.env': No such file or directory
ls: cannot access '.env.local': No such file or directory
$ ls -la logs/quarantine/env-repo-root-20261105T125804.env
-rw-r--r-- 1 <USER> 197609 199 Nov  5 11:55 logs/quarantine/env-repo-root-20261105T125804.env
```
（今天 11:55 在仓根出现过的 199 B `.env`，已被隔离到上列文件；⛔ 未读内容、⛔ 未删、⛔ 未复制。）

### 1.3 W10 现在缺什么才能闭

**一句话给人的待裁项**：把 `AUDIT-S7#W10` 以 `AUDIT_STALE` 登记进 `tests/test_no_wrongly_closed_items.py` 的 `EXCEPTIONS` 表（依据 = §1.2 的 ①② 已反转），再把该行标 ✅。**在裁之前，本条维持 ⏳。**

另有一条**判据文本自身的缺陷**（照实记，不自行改判据）：⑤ 的第 5 条与本条完成态互相矛盾，是不可满足的写法。是否把它改成「目标侧 sha256 与登记值逐字相同」这类可复跑口径，归人裁。

## 2. 账本计数与 6 个闸（回退后的原始输出）

```
$ /c/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 scripts/backlog_status.py | head -20
📋 总账状态机 —— 630 项 / 已收口 461 / 未收口 37 / 无状态格(第三态) 132   (backlog-master-20260917.md)
⚠ 四值 unknown（格内无任何标记）= 90 条（其中【按旧判据仍算未收口】的 0 条）
   覆盖闭合：done 461 + open 37 + 无状态格 132 = 630（总项 630） ✓
```

```
$ /c/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -m pytest -q \
    tests/test_ledger_cell_counts.py tests/test_no_wrongly_closed_items.py \
    tests/test_closed_rows_have_evidence.py tests/test_ledger_status_marks_are_ambiguous.py \
    tests/test_backlog_no_duplicate_ids_within_section.py tests/test_backlog_uid_is_unique.py
..............s.................                                         [100%]
31 passed, 1 skipped in 6.50s
```

## 3. 37 条逐条判定

判定口径（三选一）：
- **需人裁** = 对象不是代码/数据事实，而是一个决定（做不做、采不采纳、口径怎么定）。
- **前置未成立** = 有一个**外部条件**没满足（时间未到、资源被占、数据为 0、服务没起），改代码解决不了。
- **技术可收口但本轮不动** = 对象是代码事实、确实仍坏，但修它要改**正在运行的脚本/生产代码**或**重跑存量数据**，超出本次「只读核验 + 账本收口」的授权。

| 编号 | 原文首句（截断） | 判定 | 本轮证据（命令 / 原始输出，或「未核」） | 我做了什么 / 为什么没做 |
|---|---|---|---|---|
| A135 | A8/#128 的【残留三条】 —— ⚠ 与 A8 的区别… | 需人裁 | 未核（本轮只读账本文本） | 三条各自可独立裁；其一是 `.env` 的加密/权限处置，属用户侧动作 |
| A80 | ⏰ 到期核查：N2 覆盖率地板的【审查条款】… | 前置未成立 | 账本写死到期日 `2027-03-31 或先到条件` | 时间未到 |
| A137 | ⭐ /goal 指令1 的落实载体：A 股线【否定结论】逐项复核… | 技术可收口但本轮不动 | 未核 | 账本自述「还剩两批且都还没开工」；是研究工作量，非一次核验能闭 |
| A95 | ⚠⚠ `factor_env_map.run()` 的生产者【跑不完】… | 前置未成立 | `src/agent/param_tuner.py:192 def _bt_for(h)` 存在（代码侧已补） | 运行前提是内存 >5GB；GPU/机器正被训练占满，本轮不起任何作业 |
| A87 | ⏰ 到期核查：时间门禁的 466 交易日 到期点… | 前置未成立 | 账本写 ≈`2028-08` | 时间未到 |
| #24 | 成本口径 B/C 未重跑(#362) | 技术可收口但本轮不动 | 未核 | 要重跑存量成本口径，属数据动作 |
| #45 | PEAD 补 `ann_date` 后重测 | 技术可收口但本轮不动 | 未核 | 要补数据 + 重测，属数据/研究动作 |
| #52 | 挂单无过期/自动作废机制 → 永久 `pending` | 需人裁 | `src/agent/trading_daemon.py:3031 _has_pending_buy(...)` 的 SQL 仍无年龄过滤（只读 grep） | 账本自述用户已裁「现在不做」；代码缺陷确认仍在（见 #955） |
| #53 | `sim_trades` 26 只净额≠0 但无持仓(未验证) | 需人裁 | 未核 | 账本记录的卡点是「启用前提」未决 |
| #951 | #95 子项①：`_force_liquidate_hunter` 的 `available_qty or total_qty` 回退… | 技术可收口但本轮不动 | `trading_daemon.py:2515: qty = int(pos.available_qty or pos.total_qty or 0)` 仍在（只读） | 改它 = 编辑正在运行的生产脚本，本段禁止 |
| #954 | #95 子项④：主力控盘 `conf` 调整未写回 `sig`… | 技术可收口但本轮不动 | `trading_daemon.py` 3919–3937 只改局部 `conf`（`-= 0.10` / `+= 0.05`），3988 的回写只覆盖 B→A 资金流升级 ⇒ 未写回 `sig["confidence"]`（只读） | 同上 |
| #955 | #95 子项⑤：`pending_orders` 无过期机制且 `_has_pending_buy` 无年龄过滤… | 技术可收口但本轮不动 | `trading_daemon.py:3031` 查询为 `... status='pending' AND direction='BUY'`，无时间条件（只读） | 同上 |
| #957 | #95 子项⑦：`_lot_size` 要求 688 板 200 股整数倍，与 `constraints.get_board_lot_rule` 不一致 | 技术可收口但本轮不动 | `src/simulation/execution_ledger.py:59 _lot_size` 对 688 返回 200、其余 100；`src/simulation/constraints.py:281 get_board_lot_rule` 对 688 返回 `(200, 1)`、8/4/9 返回 `(100, 1)`、其余 `(100, 100)` ⇒ 两处规则仍不一致（只读） | 同上 |
| 106 | 数据路中低 6 项(datalen=500 静默截断 / cache 淘汰算错 / itick min(t) / 残bar 缓存 / 北交所…) | 前置未成立 | 账本记录「北交所持仓 = 0」 | 触发前提是持有北交所标的；当前为 0 |
| A133 | ⭐ MC-4：本地 QLoRA 蒸馏（面④/⑤）—— 全量训练+评测已完，⛔ 四个端未收口 | 前置未成立 | 未核 | GPU 正被训练占满；⛔ 不起任何 GPU 作业 |
| A140 | ⭐ v5 格 B 成立，但「+67」里 +63 来自一个族… | 需人裁 | 未核 | D1 政策冻结期条目（A140–A161 同族），等口径裁决 |
| A141 | ⭐ D 组「只差 12」是含口径罚分的描述量… | 需人裁 | 未核 | 同上 |
| A144 | ⭐ 「A/A 是噪声地板」的撤回成立，但撤回后留下一个没人补的洞… | 前置未成立 | 未核 | 要重跑训练侧噪声（GPU 作业） |
| A145 | ⭐ 「没有做过量化损失的独立测量」是假的… | 需人裁 | 未核 | 结论口径待裁 |
| A146 | ⭐ 「K-906」的 906 是行数，不是独立题数… | 需人裁 | 未核 | 「并报义务」要求未上自动通路；要不要上归人裁 |
| A147 | ⭐ V1（P 组 ≥24/33）的抽样精度没有可信估计… | 需人裁 | 未核 | 同上 |
| A149 | ⭐ 契约条款级普查：评测 18 种写法 vs 训练 4 种、逐字交集 0… | 需人裁 | 未核 | 同上（互斥分桶要求未上自动通路） |
| A154 | ⭐ ghi 的「68.9%」复算不出来… | 需人裁 | 未核 | 判据不稳定，需重定判据 |
| A157 | ⭐ 「语料没教『最多 N 条 × search_news』⇒ 不会传 limit」被推翻… | 前置未成立 | 未核 | 账本自述「需要只动极性的单变量题面臂 · 尚未设计」 |
| A158 | ⭐ v3 格 D 的「未达标」成立，但判决句单引 p=0.320281 会读错三处… | 需人裁 | 未核 | 并报义务无自动通路 |
| A159 | ⭐ v6-p1 的 p=0.00739 是探索读数，⛔ 不是判决… | 需人裁 | 未核 | 观察池；「探索」标签无自动通路 |
| A160 | ⭐ §197.5 的「双尺并报」已补做… | 需人裁 | 未核 | 契约改写未预注册 |
| A161 | ⭐ 学生在 是否关联交易 这条轴上是「语义自洽」而不是「不会」… | 需人裁 | 未核 | 同上 |
| A177 | ⭐⭐ 账本「重号」= 裸 id 不是主键，⛔ 不是 44 个编号错误… | 需人裁 | 未核 | 账本自述「口径已定 · 实现未做」，是实现活，归主线程 |
| A179 | ⭐⭐ 分钟模型「考虑 n 种维度因素」= 重新设计立案… | 前置未成立 | 未核 | GPU 被占；M0① 已修并有负控，后续阶段要算力 |
| W59 | 框架 `docs/factor-composite-framework.md` §5.4… | 前置未成立 | 账本自述「机制已建，但该闸恒为 False」 | `exec_fills = 0/0`，闸无样本可判 |
| **W10** | 🔴🔴 新隐患：`git clean -X` 一条命令会删掉 `.env`… | **技术上已修好 · 账本被闸挡住** | §1.2 五条逐条现跑：4 条 ✓、第 5 条结构性不可满足 | 尝试收口 ⇒ 撞红 `test_no_new_wrongly_closed` ⇒ **已回退为 ⏳**，格子内追加了今天的实测；待裁项 = 登记 `AUDIT_STALE` 例外（§1.3） |
| W26 | ⚠ W24 的三条补正 + 一处我自己的措辞错误… | 需人裁 | 未核 | 账本自述「核实等级：分片实测…我未复跑」；要复跑分片的证据链 |
| W41 | A54 子项 E-1：Step 3.5 口径… | 前置未成立 | 未核 | 卡在 PIT 前提 + 实盘数据 |
| W57 | ⭐⭐ P3 普查的最重要结论（p3-census v2，我未独立复算、标转述）… | 技术可收口但本轮不动 | 未核 | 账本自述 ①「93 条未核的族定位」②「48 条…」都要逐条查登记簿+记忆库，是批量研究活 |
| W62 | ⚠⚠ 我又凭感觉写时刻，超前 15–25 分钟… | 需人裁 | 未核 | 另一半已裁「不建闸」；结构部分（`generated_at` 字段）要不要改归人裁 |
| W72 | ⚠⚠ llm-distill 四条预测的核对日到，但【四条里三条卡在同一个前提上】：ollama 不在跑 | 前置未成立 | 未核 | 服务未启动；启动它不在本段授权的「只读」范围内 |

**统计**：需人裁 17 条 · 前置未成立 11 条 · 技术可收口但本轮不动 8 条 · W10 单列 1 条 = **37**。

> ⚠ 诚实边界：上表「未核」二字是**字面意思**——本轮我只读了账本文本，**没有**去跑那些对象。只有 W10 与 #951/#954/#955/#957 是我这一轮**真的打开文件看过**的。⛔ 不把「账本这么写」当成「现状如此」。

## 4. ⛔ 我没做的与为什么

1. **没有收口任何一条。** 唯一修好的 W10 被仓里自己的闸挡住（§1），其余 36 条各自卡在「要人裁 / 前置未成立 / 要改生产代码或重跑数据」。
2. **没有改 `tests/test_no_wrongly_closed_items.py` 的 `EXCEPTIONS` 表。** 那是**约束我这次操作**的闸；由被闸的一方往里加一行放行自己，正是本仓防的形状。要加，得由人点名。
3. **没有为了让闸变绿而换标记。** W10 已修好，语义上该是 ✅；用 🧊「已裁决」或 📝「记录」会让它从「未收口」里消失，而那是**把没闭的闭掉**的另一种写法。所以选了**回退 + 在格子里写清现状**。
4. **没有修 #951 / #954 / #955 / #957。** 四处都只读确认「仍然坏」，但修它们要编辑生产脚本 `src/agent/trading_daemon.py` / `src/simulation/execution_ledger.py`，本段红线禁止编辑正在运行的脚本。
5. **没有跑任何 GPU 作业**（A133 / A144 / A179 因此未动）。
6. **没有碰期货相关内容**（W10 格子里点到的 5 个期货支线 + `src/data/market/futures_*.py` 一律未动、未解冻）。
7. **没有读 `DEEPSEEK_API_KEY` 的值**，只跑了只打键名/长度/sha256 的脚本。
8. **没有对生产库做任何写操作**（本轮只读查询；未开写连接）。
9. **没有 kill `backfill_idle.py`**、没有起停任何常驻进程。
10. **没有新增任何守卫 / 钩子 / 告警 / 自动动作。**
