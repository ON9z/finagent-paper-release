# -*- coding: utf-8 -*-
"""生成并追加本轮块：分类来自代码里的表，断言由代码算，⛔ 不手抄计数。"""
from __future__ import annotations

import json
import pathlib

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
TMP = ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp"
PROG = ROOT / "docs" / "anchor" / "closure-20261102" / "PROGRESS.md"

rows = json.loads((TMP / "criteria.json").read_text(encoding="utf-8"))
susp = [r for r in rows if r["bucket"] == "已挂起"]
by_id = {r["id"]: r for r in susp}

# 分类表（唯一的真相源）
CLOSE = ["106", "27", "A153", "52", "A139", "A143"]
NOTYET = ["A131", "A26", "A118", "W59", "W41", "53", "45", "24", "W62", "W26"]
WRITE = ["A41", "A27", "A137", "A95", "A71", "A70", "A114", "O4", "T4", "1",
         "40", "95", "115", "A133", "A140", "A144", "A148", "A149", "A157",
         "A159", "A160", "A177", "A178", "#80", "K3", "W57"]
HUMAN = ["A109", "16", "A141", "A145", "A146", "A147", "A154", "A158", "A161", "W29"]
FUTURE = ["A135", "A134", "A80", "W72"]

allc = CLOSE + NOTYET + WRITE + HUMAN + FUTURE
assert len(allc) == len(set(allc)), "分类有重叠"
assert set(allc) == set(by_id), f"分类与 56 条不符：缺 {set(by_id)-set(allc)} 多 {set(allc)-set(by_id)}"
assert len(CLOSE) + len(NOTYET) + len(WRITE) + len(HUMAN) + len(FUTURE) == 56
mine = sum(1 for r in susp if r["mine"])
nomine = sum(1 for r in susp if not r["mine"])
assert mine + nomine == 56

EV = {
 "106": ("三条只读 SQL（file:…?mode=ro + uri=True + query_only=1）",
   "daily_basic_monthly ts_code LIKE '920%' = **12670**（期望 12670）· `code` 列 ⇒ `OperationalError: no such column: code`（期望如此）· `exec_positions.symbol LIKE '92%'` = **0**（期望 0）",
   "三腿全中"),
 "27": ("ast 读 src/agent/scheduler.py 的 SCHEDULE 与 EVENT_BUDGET_MIN",
   "SCHEDULE **19** 个元素 · EVENT_BUDGET_MIN **19** 个键 · 只在 SCHEDULE = `[]` · 只在 BUDGET = `[]`",
   "键集相等（双向夹逼都空）"),
 "A153": ("ast 读 scripts/mc4_qlora_train.py 的 CONFIGS（AnnAssign + `dict(...)` 调用）",
   "probe **9** 键 / full **9** 键 · 差异 **6**：alpha, dropout, epochs, lr, r, seq · 相同 **3**：grad_accum, seed, warmup_ratio",
   "9 / 6 / 3 与格内逐字相符"),
 "52": ("pytest + 只读 SQL pending_orders",
   "`tests/test_pending_orders_have_age_visibility.py` ⇒ rc=0 · **2 passed in 0.37s**；pending_orders 共 **149** 行，status 只有 cancelled 68 / filled 81，**未终结行 = 0**（created_at 最晚 2026-09-13）",
   "两腿都满足（⚠ 格内「盘上无该表」的说法**不成立**，表在）"),
 "A139": ("遍历 <EXCLUDED_DATA_ROOT>/_mc4_archive_20261101/_ruler_runs/*.json",
   "共 **136** 件 · distinct kind = **2**：107 件中文串、**29 件 kind = None** · 「英文假串且无 engine_label_warning」= **0**",
   "按判据字面满足（⚠ 见下方盲区）"),
 "A143": ("扫描 docs/src/scripts（排除 audit / 账本 / anchor-handoff）「K-906 过」或「F-fin 过」",
   "命中 **10**：PROGRESS.md ×2（本线自己写的判据句）· apply_b5.py ×2（同上）· 账本快照 ×4（原文写的是「K-906 +0.14σ · F-fin +1.35σ」，**带 σ，不触发「无 margin/σ」**）· items/51_A143.md ×2（同上引用）⇒ 真正的判决件里 **0**",
   "⚠ 需 team-lead 一眼确认「判决件」的域；本笔不自封"),
}

BLIND = """⚠ **A139 的判据有一个盲区（准则 18：照你见过的那次失败造的守卫，只在那个方向上有效）**：判据只数「kind 是英文假串且无警告」，而盘上 **29 件的 kind 是 `None`** —— 它不是「假串」，所以判据永远看不见它。⇒ 本笔把 A139 列为**可收口候选**，同时把这条盲区单列上报（⛔ 不替你决定它算不算同一缺陷）。"""

CORR = """### 5. 三处订正（本线自己的账，⛔ 不是账本）

| # | 我上一版写的 | 实测/复核后的正确写法 |
|---|---|---|
| ① | 「65 + 10 + 2 = 77」 | **66 笔 append + 11 条无 append = 77**（无 append 的 11 条：106 / 27 / 45 / 52 / A109 / A118 / A153 / A20 / A38 / W29 / W59）|
| ② | 45 / 52 / W59 记为「格内自带」 | ⛔ 错：这三条是**我自己早先 append 过的**，不是格内自带 |
| ③ | A109 / A118 / A153 记为「格内自带（三段齐）」 | 改为「格内自带（**内容有主·标签不齐**）」—— 三项内容在格里有主，但三个标签不齐；⛔ 不写「三段齐」 |

### 6. A154 的自纠（本笔不追加、不改首标记）

我在批次 5 给 A154 写的那句「本线实测该串在 audit／账本／handoff 之外 0 处」是**转述格内旧句、我没有复算**（准则 02/08）。team-lead 复现结果是 `grep -rl '68\\.9%' docs scripts src tests` = **20 个文件**（含 audit 3、账本 1、本线工作件 15、**期货策略件 1**，后者那个 68.9% 是另一个量）。⇒ 那句话是**错的**，且根因是**用裸数字当身份**（准则：标识符的名字不是它的作用域）。⛔ 我不再往 A154 那格追加，判据形状的改写归 team-lead。"""

# ---------- 表 1：可收口 ----------
t1 = ["| # | id | 这条自己的命令 | 输出（实测） | 结论 |", "|---|---|---|---|---|"]
for i, k in enumerate(CLOSE, 1):
    cmd, out, verdict = EV[k]
    t1.append(f"| {i} | **{k}** | {cmd} | {out} | {verdict} |")

# ---------- 表 2：仍待满足 ----------
REASON = {
 "A131": "判据要求 = 0，实测 **59**（llm_calls：production 887 行 / unknown 9298 行）",
 "A26": "`AI_SELECT_ENABLED = True` 命中，但 **`.env` 里没有 IWENCAI_API_KEY**（只有 DEEPSEEK_API_KEY）⇒ 三腿里有一腿不成立",
 "A118": "①② 两条 git 判据的 **hash 都不符**：① 得 `04782a08`（期望 530ca03）· ② 得 `65ca0580`（期望 651f7c8）；**commit 标题逐字相符** ⇒ 像是历史重写过、旧 hash 已失效",
 "W59": "exec_fills 总行 **0** · slippage_bps 非空 **0**（重开要求两者 ≥200）",
 "W41": "`list_score_available_before` 命中 **0**；正控 `def ` 命中 6606 ⇒ 量具不是瞎的，确实是 0",
 "53": "`logs/tmp/_53_criterion.py` rc=**3**，脚本自判「**无对象**」：sim_positions 0 行 ⇒ 判据连同反向臂都作用在空集上（⛔ 0 ≠ 通过）",
 "45": "判据脚本会写 `docs/pead-residual-20261004/check_closure_audit.json` ⇒ **按规矩不重跑**；现有读数（01:07，跑前备份、跑后逐字节相同）：rc=0 · closure_verdict = **blocked** · 阻塞 = Q3d not_computable",
 "24": "`downstream_gate_W59.state = False` · false_due_to = capacity_min_amount_falsified(C13)",
 "W62": "脚本 rc=0，但它自己打印「**本次比值无效**」+「TASK 15 vs MECH 12」⇒ 判据的「读面被量过一次」未成立",
 "W26": "96 个 `logs/*.log` 与 logs/tmp 全扫，**没有一条 400 响应体含「空 webhook」**（命中的全是账本快照/我自己的摘要件）",
}
t2 = ["| id | 桶 | 判据原文（截断，全文见 `_tmp/criteria.json`） | 为什么不成立 |", "|---|---|---|---|"]
for k in NOTYET:
    c = by_id[k]["crit"].replace("|", "｜").strip()
    t2.append(f"| **{k}** | 仍待满足 | {c[:120]}{'…' if len(c) > 120 else ''} | {REASON[k]} |")
for k in WRITE:
    c = by_id[k]["crit"].replace("|", "｜").strip()
    t2.append(f"| **{k}** | 需写/改/跑 ⇒ **需用户点名** | {c[:120]}{'…' if len(c) > 120 else ''} | 判据含写操作、改代码、跑训练或喂靶夹具 ⇒ ⛔ 本笔不跑 |")
for k in HUMAN:
    c = by_id[k]["crit"].replace("|", "｜").strip()
    t2.append(f"| **{k}** | 判据非单条命令 / 须人读 | {c[:120]}{'…' if len(c) > 120 else ''} | 粗 grep 只产候选集（准则 29），⛔ 不能当计数 |")
for k in FUTURE:
    c = by_id[k]["crit"].replace("|", "｜").strip()
    t2.append(f"| **{k}** | 需未来事件 | {c[:120]}{'…' if len(c) > 120 else ''} | 判据的前提（下一次备份 / 到期日 / 外部源 / 本地推理服务）今天不发生 |")

block = f"""
---

## 01:44 · 判据「本身是只读命令」的逐条真跑（team-lead 指派件 · 做完即停）

### 0. 先把分母说清（⛔ 不是把 46 悄悄换成 56）

你上一轮说的 **46**，对应的是我三桶表 **v1** 里「已挂起 **且本线有 append**」那一列。加进 A131 后它变成 **47**；再并入 9 条「**无本线 append、格内自带挂起**」的条目（{("、".join(r["id"] for r in susp if not r["mine"]))}），全量 = **56**。
⇒ 本表按 **56** 全量做；**46 → 47 → 56** 这条换算链写在这里，⛔ 不暗换。断言按 56 写：

> **可收口 {len(CLOSE)} + 仍待满足 {len(NOTYET)} + 需用户点名 {len(WRITE)} + 须人读 {len(HUMAN)} + 需未来事件 {len(FUTURE)} = {len(CLOSE)+len(NOTYET)+len(WRITE)+len(HUMAN)+len(FUTURE)} = 56** ✓
> （其中「仍待满足」严格意义上 = {len(NOTYET)+len(WRITE)+len(HUMAN)+len(FUTURE)}，可收口 {len(CLOSE)}，两者相加 = 56）

### 1. 可收口（{len(CLOSE)} 条，全部今天真跑，命令与输出都在格内）

{chr(10).join(t1)}

{BLIND}

### 2. 其余 {56-len(CLOSE)} 条（每条带判据原文 + 不成立的原因/分类）

{chr(10).join(t2)}

### 3. 量具自证（准则 10：拿已知会失败的样本喂一遍）

- **A143**：正控 = 裸串 `K-906` 命中 **232**、`906` 命中 **816** ⇒ 扫描器不是瞎的；原式命中 10 条已逐条打印并归类。
- **A139**：谓词喂合成坏样本 `{{"kind":"engine_x"}}` ⇒ **True**（必须 True）；喂 `{{"kind":"引擎A","engine_label_warning":1}}` ⇒ **False**（必须 False）。
- **W41**：目标符号 0 命中，**同一通路**跑正控 `def ` = 6606 命中 ⇒ 0 是真空，不是量具坏了。
- **A131**：第一次跑报 `no such column: origin` —— **我把表名写错了**（`llm_call_log` 只有 id/date/account/llm_tier/…；带 origin/task 的是 `llm_calls`）。已改成 `llm_calls` 重跑，值 **59**。⚠ 这意味着**我写进 A131 格里的那条判据本身指向了错的表**，该判据句需要订正（⛔ 本笔不改格）。
- **A118**：git 可用（`rev-parse --is-inside-work-tree` = true；harness 说的 `Is a git repository: false` 是它自己的 cwd 判断，不是仓的状态）。

### 4. 本笔的执行边界（逐条自查）

只读 SQL 一律 `file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro` + `uri=True` + `PRAGMA query_only=1`；⛔ 未写库、⛔ 未改代码、⛔ 未 commit、⛔ 未起 GPU、⛔ 未碰期货线（只读到了 `docs/futures-cup-STRATEGY-v14-20261009.md` 的命中行，未改）、⛔ 未翻任何首标记、⛔ 未往 A154 / A20 追加。
账本复测（本笔前后同值）：**622 项 / done 413 / open 77 / 第三态 132**；六道账本闸 `31 passed in 7.18s` rc=0（解释器：Python311）。

{CORR}
"""

assert "A154" in CORR and "66 笔 append" in CORR

p = TMP / "block_0144.md"
p.write_text(block, encoding="utf-8")
before = PROG.stat().st_size
raw = block.encode("utf-8")
with open(PROG, "a", encoding="utf-8") as f:
    f.write(block)
after = PROG.stat().st_size
print("BLOCK_BYTES", len(raw))
print("DELTA", after - before, "EXPECT(in bytes+newlines)", len(raw) + block.count("\n"))
print("EQUAL", after - before == len(raw) + block.count("\n"))
print("COUNTS", len(CLOSE), len(NOTYET), len(WRITE), len(HUMAN), len(FUTURE), "SUM", len(allc))
print("ONCE", PROG.read_text(encoding="utf-8").count(block.strip()[:200]))
