# 本轮结束时的挂起件（2026-10-30 21:2x · ⛔ 不是待办清单的替代品，只是「不许丢」）

## P1. ✅ **已落（2026-10-30 21:19）** 落 3 条「能闭」· 未收口 **93 → 90**（实测复算，⛔ 非推算）

执行：`_ledger_edit.py append --set-lead ✅` × 3（`--row "| H2 |"` / `"| 35 |"` / `"| 77 |"`）。
- 三条各返回 `done=True (旧 done=False)`，`python -X utf8 scripts/backlog_status.py` 首行复算 **90**。
- 账本闸：**81 passed / 1 failed**（`tests/test_anchor_handoff_byte_caliber.py`）—— ⚠ 那条红**先于**我的改动
  5.5 小时（handoff mtime 15:17 / 15:53 vs 我的 21:19），且在我从未碰过的目录里 ⇒ **不是回归**，
  详见下面 **P4**。
- ⚠ 归属提醒：账本文件长期处于未提交态（开工时即 ` M`，156+/43−），我的三段追加日后会被
  对该路径的 `git add` 一起卷走 —— 与 T4 同一种归属污染，⛔ 本轮不提交（commit 只在用户要求时）。

原始证据清单（仍可复跑）：

证据已在 `c-class-20261030.md`，且经我独立复核。**只差改格**，⛔ 不改任何源码。

| id | 复核依据（可复跑） |
|---|---|
| **H2** | `pytest tests/test_daemon_unscanned_has_a_duration_dimension.py -q` → 12 passed；`/api/health` 活路径经 `web_server.py:1496` 调 `daemon_unscanned_is_abnormal` |
| **35** | 同函数同测试；`trading_daemon.py:538` 注释逐字点名 `T-5/H2/#35`、`:550` 维护 `status_since` |
| **77** | `pytest tests/test_post_market_ttl_and_restart_exemption.py -q` → 10 passed；`watchdog.bat:65/78/87` 三处 guard |

⚠ **落之前必须重跑一遍那三条证据**（本件是 21:2x 的快照，⛔ 不许拿旧读数改格）。
⚠ 已知边界（**闭之前要不要写进格内，是一条裁决**）：77 在 `running_since is None` 时仍保守返回 True。

**落地方式（⛔ 不许手改）**：
1. `python -X utf8 scripts/_ledger_edit.py …`（按它自己的 `--help` 取参数，⛔ 不凭记忆写）
2. 改完**当场跑那 6 道账本闸**
3. 提交前核 `git diff --cached --name-only` 与 `--numstat`（本仓实伤：按路径 `git add` 会卷走该路径上所有未提交改动）

**到期**：下一个工作窗口（周末全天可做，⛔ 无静默时段限制）。

## P2. T4 补丁落地

前置条件：`git status --porcelain -- src/agent/trading_daemon.py` 为空。
现状：**脏**（用户 2026-10-30 逐字「等 src 静下来」）。
到期 **2026-11-06**：若届时仍脏 ⇒ 改走隔离路线（从 HEAD 建独立 worktree 里 apply + 复现），主树不动。
详见主线台账 `docs/mc4-experiment-ledger-20261028-eta-correction.md:§203.28`。

## P3. 44 条「用户裁决」待重判（⚠ 这条最可疑）

`c-class-20261030.md` 里 **44/69 = 64%** 被判「卡在用户裁决」。
⚠ 这个比例本身可疑：用户 `/goal` 已逐字授权「**我授权你在合法合规、数据许可、平台规则、沙箱、版本控制与评测闸门内自主裁决并执行，无需逐项询问**」。
⇒ 已派下一批：逐条问「**已有授权是否覆盖它**」，只把真正需要人点头的挑出来，其余按授权执行。

## P4. ⚠ 既有红：`docs/anchor/handoff/` 的 INDEX 字节数与盘上不符（**13 条**，先于本轮改动）

**判据命令**：`C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -m pytest tests/test_anchor_handoff_byte_caliber.py -q` ⇒ **rc=1**（真 rc，⛔ 不是管道的）。

**根因（已量，⛔ 不是推测）**：

| 文件 | 盘上 | INDEX 记 | 差 | INDEX ts | 文件 mtime | 间隔 |
|---|---|---|---|---|---|---|
| `handoff/002295.md` | 3214 | 3209 | +5 | 14:42:17 | 15:17:37 | 35 min |
| `handoff/002297.md` | 3582 | 3452 | +130 | 15:52:50 | 15:53:02 | **12 s** |

⚠ **不是**记忆里那条 CRLF 归一化假象 —— 那条预测「LF 口径 = 盘上 − 行数」，实测 002295 = 3186、
002297 = 3559，与 INDEX 记的 3209 / 3452 **三个数各不相同** ⇒ 是真漂移：**注册之后文件又被写过**，
INDEX 没跟上。002297 只差 12 秒，形状像**写者竞态**（先记 bytes 再落内容，或两个写者）。

**为什么本轮不动它**：`docs/anchor/` 属机制面（`MECH_FROZEN`）。要修需走 `MECH-THAW-20261030.md` 的
A 类（修静默失败）并带「已知坏样本必红」的判据。⛔ 本轮不顺手改。

**到期 / 核对方式**：下一个工作窗口，跑上面那条 pytest；仍红则按 A 类候选表立项
（候选：`anchor_handoff.py` 的 `_disk_bytes()` 与写入顺序是否同源 —— ⚠ 准则 32：量到的与写下的是否同一个函数）。

## 会计口径（⛔ 别把下面两个数相减）

- **B 类分母 28**（补丁索引口径，含 5 条已落地）
- **C 类 69**（含同 5 条）
- **并集** = 28 + 69 − 5 = 92，+ 未测 1 = **93**（本轮开工时的读数）
- **− 3**（P1 已落：H2 / 35 / 77）⇒ **90** = 现在 `backlog_status.py --open` 首行（2026-10-30 21:19 复算）
