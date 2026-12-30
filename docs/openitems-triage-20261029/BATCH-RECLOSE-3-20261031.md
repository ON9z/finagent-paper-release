# 支线① · 第三批未收口项复核（2026-10-31 · 只读）

> **生成时刻 `2026-10-31 12:15:13`（由 `date` 在写本文件前单独打出，⛔ 未手写）**
> 产出者：支线① `openitems-triage`。⛔ 未改账本 · ⛔ 未改任何源码 · ⛔ 未 commit/add/stash · ⛔ 未写任何生产库（一律 `mode=ro`）。
> 权威读数（本批开工与收工各跑一次，同一命令）：`python -X utf8 scripts/backlog_status.py` ⇒ **总 581 / 已收口 376 / 未收口 73 / 无状态格 132**（两次逐字相同）。
> ⚠ 与团队给的 12:05 基线 **581/376/73/132 完全一致 ⇒ 本批净变 = 0**。
> 本批**不碰**第三态 132 条（不在范围）。

## §0 口径（先写死）

| 取值 | 含义 |
|---|---|
| 可闭 | 该条自己写的判据**当场成立**，且没有更晚的行内段落把它推翻 |
| 仍挡 | 判据成立/不成立但收口动作被一条**明确归用户或外部**的条款挡住（引原文） |
| 未到期 | 该条自带到期日，且今天没到 |
| 判不了 | 缺量具/缺对象，**⛔ 不写成「已修」** |

⭐ 每条都读了**整行**（`backlog_status.parse()` 的 `status` 全文，非窗口），并在下面写明行尾有没有更晚的取代段。
⚠ **本批新增的一条硬约束（教训来自本批自身）**：引用「行内逐字」前，必须确认所引段**没有被更晚的 append 取代** —— 见 §2.5 的 A71。

## §1 结论表（11 条）

| id | 判成 | 一句话（当场读数） |
|---|---|---|
| **A71** | ⛔ **不可闭（⚠ 撤回第一批的「建议关」）** | 行尾 **2026-10-31 05:0x** 段逐字「本笔仍不改首标记（⑥㈡ 只答到「结构分解」这一层）」；第一批（生成于 **03:03:51**）读的是更早的段 ⇒ 那是**时点量**，不是现状 |
| A95 | 仍挡（等解冻） | 生产者产物 `docs/factor-environment-map.json` 现为 **48 因子 / 0 error / mtime 2026-10-17T14:33**（已跑过一轮）；但格内逐字「**本条仍不闭：⑤⑴ 那条「h 无关列预计算」仍未做**」⇒ 属机制面 |
| T4 | 仍挡（等外部） | 前置「`src/agent/trading_daemon.py` 静下来」**未满足**：`git status --porcelain` ⇒ ` M src/agent/trading_daemon.py` |
| W72 | 仍挡（等外部） | 三条的前置「ollama 在跑」**未满足**：`127.0.0.1:11434` 连接超时（CLOSED） |
| N6 | 仍挡（等用户） | `src/` 下 `or 0` 家族**现算 293 处**；上一轮 `probe5_20261030.py` 量得 **292** ⇒ **+1**（⚠ 该 292 出自上一轮的探针，⛔ 不是账本格里的数 —— 格内只写「不盲改 **597** 处」，且明说那是【全仓】域）。改哪一批归用户 |
| A86 | 部分前提已变（整条仍不闭） | **id 形状校验已存在**：`tests/test_new_ledger_rows_have_id_shape.py` ⇒ 3 passed / 1 skipped（skip = 暂存区无新增账本行）；剩余那半 = **重号**（格内逐字「**重号那半要闭需先决定「是否单独立项」…⇒ 这是【记录结构】决定**」，⛔ 不单方面闭） |
| 42 | 仍挡（等用户） | 本行自定的子判据 `stock_daily_qfq` 四列非空数 = **11,750,646 / 9,057,533 / 11,110,374 / 11,182,429 / 11,182,429**（全 > 0）⇒ 该子判据**近恒真**；行内自写完整可闭判据 `verdict=stale ∩ 无订正标记` ⇒ 本格带订正标记 ⇒ 本就被排除 |
| 52 | 仍挡（等用户） | 判据当场：`pending_orders` = cancelled **68** / filled **81** / pending **0**；超 1 天 **0**；`tests/test_pending_orders_have_age_visibility.py` ⇒ **2 passed**。剩余唯一决定 = 「该不该有一刀切作废策略」（口径） |
| W59 | 仍挡（等外部） | 格内逐字「**SELECT COUNT(*) FROM exec_fills ⇒ 0 行**」，证据类别「**30 笔，总样本 ≥200**」⇒ 实测 **0/200** ⇒ 该闸恒为 False 是**正确行为**，不是缺陷 |
| A133 | 仍挡（等外部/等用户） | 剩余三件仍未跑：B 臂（Dolly）· 160 次老师调用 · P3 标注 60+30 ⇒ 三者都吃预算/外部 |
| 40 / O4（同一对象） | 仍挡（潜伏·触发条件未发生） | `LastTaskResult` 全仓**唯一命中 37 处**（口径见 §2；`src/` 内 **0 处**），逐条归类 = 注释/docstring/`.bat` 稿/`logs/tmp/` 扫描件 ⇒ **生产读取点仍 = 0**（行内触发条件 = 读取点 0→≥1 未发生） |

⭐ **可闭 0 条**（本批）。这不是「没找」：本批 11 条逐条跑了各自的判据命令，读数都贴在 §2。

## §2 逐条证据

### A71 —— ⛔ 不可闭（**撤回第一批的「建议关」**）

**第一批（`BATCH-RECLOSE-20261031.md`，生成于 2026-10-31 03:03:51）逐字**：
> 「其唯一写明的不闭理由『复核未完成』已被 2026-10-06 自己标为『已完成』，且本批复跑了判据命令」⇒ **建议关**

**本批实测（同一行、账本第 297 行、行尾逐字）**：
```
📌 2026-10-31 05:0x —— ⑥㈡ 的量出来了：三条「输入为什么变」里有两条被否，剩下的那一条结构性答了
…
⑦ 全文 docs/audit-20261031/A71-panel-census-20261031.md；⛔ 本笔仍不改首标记（⑥㈡ 只答到「结构分解」这一层）
```

**判读**：
- 第一批读的是 **03:03 之前的行内段**；该行在 **05:0x** 又追加了一段，且**逐字说仍不改首标记**。
- ⇒ 第一批的结论在它写下那一刻**是对对象的**（时点量），但今天拿它去执行 `_ledger_edit.py --set-lead ✅` 会**闭一条行内明说不闭的条目**。
- ⭐ 这是「append-only 文档：引某一节前先读【晚于它的】节」的实例；也是「一个刚做完的测量是时点量，不是状态量」。
- **本批结论**：A71 **不可闭**。若主控已按第一批排队，⛔ 请先撤销那一项。

### A95 —— 仍挡（⑤⑴ 未做）

```
python -X utf8 -c "import json;d=json.load(open('docs/factor-environment-map.json',encoding='utf-8'));f=d['factors'];print(len(f),len(set(x['factor'] for x in f)),sum(1 for x in f if x.get('error')))"
# 48 48 0
ls -l --time-style=long-iso docs/factor-environment-map.json
# 297989  2026-10-17 14:33
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -c "from src.agent.factor_library import FACTORS;print(len(FACTORS))"
# 61   （差的 13 个全是 fpit_* = 2026-10-31 才加入的）
```

- ⇒ 行内 2026-09-30 问的「①给足时间/内存会不会跑完」**至少有过一次完整的 48/48、0 error 产物**（10-17）；但那次是否**单轮**跑完，产物里没有 run 元数据 ⇒ **⛔ 不能断言**。
- ⛔ 仍挡：行内逐字「本条仍不闭（⑤⑴ 未做 + ① …仍未核）」；⑤⑴ 是改 `factor_backtester` 的列预计算 ⇒ **机制面（MECH_FROZEN）** ⇒ 需解冻事件。
- ⚠ 本批**未跑**生产者（峰值内存 > 2 GiB，违反本批资源约束）。

### T4

```
$ git status --porcelain -- src/agent/trading_daemon.py
 M src/agent/trading_daemon.py
```

- ⇒ 前置「等 src 静下来」（用户 2026-10-30 逐字）**未满足**。
- 到期 **2026-11-06**：若届时仍脏 ⇒ 走隔离 worktree 路线（行内已写）。

### W72

```
port_11434=CLOSED TimeoutError
```

- ⇒ 四条里三条仍卡在同一前置（行内逐字「ollama 不在跑」）⇒ 未变。

### N6

```
$ grep -rn --include=*.py -E '\bor 0\b' src/ | wc -l
293
```

- 上一轮 `probe5_20261030.py`（2026-10-30）量得 `src/` **292** ⇒ 现 **293，+1**（不改判决）。
  ⚠ 归属性订正：**292 不在账本格里** —— 格内只写「不盲改 **597** 处」且标明那是【全仓】域。两者**域不同，⛔ 不可相减**。
- 且本条已修的那条主路径带回归锁 `tests/test_pre_close_fabricated_zero.py`（10 条）。
- ⇒ 剩余 = **选哪一批改**，属口径 ⇒ 归用户。

### A86

```
$ ls tests/ | grep -iE "id_shape|wrongly_closed|duplicate_ids"
test_backlog_no_duplicate_ids_within_section.py
test_new_ledger_rows_have_id_shape.py
test_no_wrongly_closed_items.py
$ pytest tests/test_new_ledger_rows_have_id_shape.py -q -rs
s...                                                                     [100%]
SKIPPED [1]: 本次没有暂存对账本的新增行 ⇒ 本判据不适用
3 passed, 1 skipped
$ pytest tests/test_backlog_no_duplicate_ids_within_section.py -q
..                                                                       [100%]
2 passed
```

- ⇒ 「无 id 形状校验」这半**已不成立**（校验在，且喂靶断言自证非恒绿）。
- ⛔ 整条仍不闭：行内要闭的那半 = **重号 id**，且逐字「要闭需先决定『是否单独立项』…这是【记录结构】决定 ⇒ 归用户」。
- ⚠ `1 skipped ≠ 通过`（本仓口径）—— 它跳是因为**暂存区当前无新增账本行**，不是判据失效。

### 42

```sql
SELECT COUNT(*), COUNT(pe_ttm), COUNT(pb), COUNT(total_mv), COUNT(circ_mv) FROM stock_daily_qfq;
-- 11750646 | 9057533 | 11110374 | 11182429 | 11182429
```

- 行内给的「通过条件 = 四列非空数均 > 0」**成立**，但它**在写下那天就已成立**（基线 11,481,947 / 9,002,098 / 11,031,455 / 11,102,708 / 11,102,708）⇒ ⭐ 这是一条**近恒真判据**，不构成收口证据（本仓「定义出来的恒等式不能当守卫」）。
- 行内自写完整可闭判据 = `verdict=stale ∩ 格内无订正标记 ∩ 仍算未收口`；本格有 09-25/09-26 两处订正标记 ⇒ **结构上被排除在可闭之外**。
- ⇒ 归用户：要不要**重新给这条一个能红的判据**（例如「pe_ttm 覆盖率跌破 X%」而不是「> 0」）。

### 52

```sql
SELECT status, COUNT(*) FROM pending_orders GROUP BY status;
-- cancelled | 68 ; filled | 81      （pending = 0）
SELECT COUNT(*) FROM pending_orders WHERE status='pending' AND created_at < datetime('now','-1 day');
-- 0
```

```
$ pytest tests/test_pending_orders_have_age_visibility.py -q
..                                                                       [100%]
2 passed
```

- 行内的可见性闸**在且绿**，且带反空满足（先断言历史行 ≥50，实测 149）。
- ⇒ 剩余唯一决定 = 「要不要加一刀切作废策略」（行内自陈跨日 pending 是设计）⇒ 归用户。

### W59

```sql
SELECT COUNT(*) FROM exec_fills;                 -- 0
SELECT COUNT(slippage_bps) FROM exec_fills;      -- 0
```

- 行内重开条件逐字「`exec_fills` ≥ 200 且 `slippage_bps` 非空行 ≥ 200」⇒ **未满足**（0/200）。
- ⇒ `CAPACITY_MIN_AMOUNT` 闸恒为 False 是**行内裁定的正确行为**，不是待修的缺陷。

### A133

- 行内剩余三件（逐字）：B 臂（Dolly）· 160 次老师调用 · P3 标注 60+30。
- 2026-10-14 段已把「160 次未跑」订正为「已跑 1 次（旧版）+ 现版未跑」，且产物**零消费者**（先接消费者再重跑）。
- ⇒ 吃预算 + 需接一条新读路径 ⇒ 归用户/外部。

### 40 / O4（同一对象）

```
$ grep -rn "LastTaskResult" --include=*.py --include=*.bat --include=*.ps1 . \
  | grep -v update_closure_3_20261031.py | awk -F: '{k=$1":"$2; if(!(k in s)){s[k]=1;n++}} END{print n}'
37
$ grep -rn "LastTaskResult" --include=*.py src/ | wc -l
0
```
⚠ **口径订正（本批自己的错，当场量出来的）**：本报告初版写「40 处」，那是我用 `src/ scripts/ .` **三个路径同时扫**得到的 —— ① `scripts/` 被扫了**两遍**（3 行重复）· ② 我自己的 `logs/tmp/_ct/update_closure_3_20261031.py` 里因为写了本条的复核文本而**多出 4 处**（⛔ 输出物落进了它自己的扫描域）。
⇒ 可复算的唯一数是 **37**（仓根单次扫描、按 path:line 去重、排除本批写入器）；`src/` 内 **0**。
逐条归类不变：注释 / docstring / `.bat` REM / `logs/tmp/` 扫描件 / 咨询稿。

- ⇒ 生产**读取点仍 = 0**；触发表逐字「读取点从 0 变成 ≥1」**未发生**。
- ⇒ 保持 `开`（审计 `action=keep`）是正确形态；⚠ 它属「被一个默认值挡着的隐患」，⛔ 不是「已出事的缺陷」。

## §2.5 ⚠ 本批新增的一条**安全提醒**

| 出处 | 第一批原文 | 本批实测 | 后果 |
|---|---|---|---|
| `BATCH-RECLOSE-20261031.md` §3 | 「A71 … **建议关**」（生成 03:03:51） | 同一行在 **05:0x** 追加「仍不改首标记（⑥㈡ 只答到结构分解）」 | ⛔ 若照第一批执行，会**闭一条行内明说不闭的条目** ⇒ 请撤销该项 |

⚠ 边界：本批**没有**改第一批文件（那是别人的产出），也**没有**改账本。上表是「原文 vs 今天读数」，⛔ 不是「谁错了」的判决 —— 第一批在 03:03 **对当时的那一行是对的**。

## §3 未做 / 判不了

1. 本批 11 条**未改任何代码 / 未动账本 / 未写生产库**（只读 + `mode=ro`）。
2. **A95 生产者未跑**：需 ~5–8 GB 内存，本批上限 2 GiB ⇒ 记 `blocked: 等 R1 退出`。
3. **A71 的 ⑥㈡ 未复核**：那是它自己 05:0x 段的未完项，本批只核「它说不闭」，⛔ 不复核它的结论。
4. **42 的 pe_ttm 覆盖率 78.4%（9,057,533/11,750,646 = 77.1%）vs pb 94.6%** 的原因**未量**（行内也标未核）。
5. **N6 的 293 与上一轮探针的 292 差 1** 未定位到具体新增行（可能是有意新增）；⚠ 且 `N6` 在账本里有**两条**行（431 = `or 0` 家族 / 3401 = 本条，后者的格内自己写明这件事）—— 本批按一条计。

## §4 复跑命令（本批逐字用过的）

```bash
python -X utf8 scripts/backlog_status.py
git status --porcelain -- src/agent/trading_daemon.py
python -X utf8 -c "import socket;s=socket.socket();s.settimeout(1.0);s.connect(('127.0.0.1',11434))"
grep -rn --include=*.py -E '\bor 0\b' src/ | wc -l
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -m pytest tests/test_new_ledger_rows_have_id_shape.py tests/test_pending_orders_have_age_visibility.py tests/test_backlog_no_duplicate_ids_within_section.py -q -rs
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -m pytest tests/test_ledger_cell_counts.py tests/test_no_wrongly_closed_items.py tests/test_closed_rows_have_evidence.py tests/test_ledger_status_marks_are_ambiguous.py tests/test_backlog_no_duplicate_ids_within_section.py tests/test_backlog_uid_is_unique.py -q
# SQL（全部 mode=ro）：stock_daily_qfq 五列计数 / pending_orders 状态分布 / exec_fills 两计数
python -X utf8 -c "import json;d=json.load(open('docs/factor-environment-map.json',encoding='utf-8'));print(len(d['factors']))"
grep -rn "LastTaskResult" --include=*.py --include=*.bat --include=*.ps1 .   # ⚠ 只扫仓根一次，⛔ 不要写 "src/ scripts/ ."（scripts/ 会重复计）
```

⚠ 解释器：本批 pytest 全部用 **`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`**（3.11，带 pytest）；`python` = 3.14.6（无 pytest）。⛔ 两把解释器的 rc 不可混用。

## §5 边界（两个分母，⛔ 别相减）

- 本批逐条复核 **11 条**（上表 11 行；对应 CSV **12 行**，因为 `40` 与 `O4` 是**同一对象的两行**）
- 权威未收口 **73 条**（`backlog_status.is_open_item()`，与 `backlog_status.py` 首行 `未收口 73` 同源；本批开工与收工两次同值）
- ⚠ `CLOSURE-STATUS.csv` 现 **93 行**（本批更新了其中 12 行的字段，**未增删行**）

### ⚠ §5.1 对账副产物：这一轮**没有**修的一个缺口（先报，不擅动）

本批把 CSV 与权威集合按 `is_open_item()` 对了一遍（**当场跑，⛔ 不是转述**）：

```
csv_stale（CSV 有、权威已不收口）: 22 条
  #170 #199 #201 #202 #207 #208 #209 #210 #211  35  6  77  A132 A3 A43 A52 A88 A93 H2 T7 U4 U8
csv_missing（权威未收口、CSV 无行）: 2 条
  A135  A137
```

- ⇒ ⭐ **CSV 是 2026-10-30 的快照，不是活视图**：它 93 行 vs 权威 73 条，**两个分母都对，⛔ 不许相减当增量**。
- ⛔ 本批**未删**那 22 行、**未补**那 2 行 —— 删行不可逆、补行会改这个文件的「一条一行」语义，**都超本批授权**。
- 可复制句：「CSV 裁：**按 `is_open_item()` 重建 `CLOSURE-STATUS.csv`** —— 删 22 条已不收口的行、补 A135 / A137 两行；重建前先 `cp` 一份 `CLOSURE-STATUS.csv.bak-20261031`。」
  ⚠ 若不裁：该文件每轮都会**越飘越远**，而它**看起来一直是一份完整的清单**（正是「账本污染 = 全序列对账」那一族）。

## §6 收工验收（本批最后一次跑的读数，⛔ 不是推算）

```
python -X utf8 scripts/backlog_status.py
  -> 581 项 / 已收口 376 / 未收口 73 / 无状态格(第三态) 132     （与本批开工逐字相同）

C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -m pytest
  tests/test_ledger_cell_counts.py tests/test_no_wrongly_closed_items.py
  tests/test_closed_rows_have_evidence.py tests/test_ledger_status_marks_are_ambiguous.py
  tests/test_backlog_no_duplicate_ids_within_section.py tests/test_backlog_uid_is_unique.py -q
  -> 31 passed in 5.69s    rc=0     （6 个账本闸，全绿）

ls -l --time-style=long-iso docs/backlog-master-20260917.md
  -> 2026-10-31 09:09     （早于本批 12:15 开工 ⇒ 本批未写账本，有 mtime 可证）
```

⚠ rc 归属：上面 `rc=0` 取自 **pytest 那条管道的第一段**（`${PIPESTATUS[0]}`），⛔ 不是 `tail` 的。
⚠ 解释器：pytest 用 **Python 3.11**；`backlog_status.py` 用 **`python` = 3.14.6**。⛔ 两把解释器的 rc 不可混用。
