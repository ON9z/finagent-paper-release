# 分片报告：tr-B

> 队：session-36378bd5
> 描述：Triage batch A2
> 分身文件：`agent-atr-B-1ca4dc26a5d1225d.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

报告已按 3 条消息重发到你的 inbox（上次那条应是长度被截断）。全文分片如下：

**1/3** — ① 每节枚举数 + ② 未接线项（6 条）与数据/回补（7 条）主表
**2/3** — ② 审计·高（6 条）与根脚本·其余（7 条）主表
**3/3** — ③ 幽灵单列 · ④ 未核清单 · ⑤ 你的前提/方法错处

**枚举数（我自己跑 `backlog_status.py`）**：未接线项 6（28–33）· 数据/回补 7（41–47）· 审计·高 6（66–71）· 根脚本·其余 7（117–123）= **26**。⚠ 根脚本节表内另有 `Z124`，被 `_is_done` 子串判成完成故不在 26 内。

**你最需要的「能不能便宜地修」列，直接结论（⭐ 最便宜、且确定该修）**：
- `trading_daemon.py:3044` — `_record_trade_memory` 9 个调用点只有 2 个传 `portfolio_name`；而 **`:3045` 同一函数的下一行就用了 `portfolio_name`** ⇒ 加一个实参即可（#71）
- `backfill_task.bat` — 全文 3 行，无交易日守卫（#120）
- `check_fetch_status.py:107` — `BEGIN IMMEDIATE` 换只读探针（#122，⚠ HEAD 与工作区都还是写锁）
- `scripts/optimize_db.py:160` — 包 `try/except` → log + continue（#119）
- `migrate_cache.py:59-69` — 判据是**计数**、删的却是**全量** json ⇒ 只删成功导入的那些（#118）
- `launch_backfills.py:19/:27` — 硬编码 PID + 子串匹配（#121）
- `review_system.py:62-73` — SQL 按 symbol 分组（#70①）
- `negative_claim_gate.py:56` — 改一句陈旧 semantic 串（#41）

**⛔ 别碰**：#28 / #29 / #30 / #31 / #32 / #33 / #42 / #46（有裁决或已作废），以及 #117 的 (b)(c) 两半（`census:285` 已免责）。

**最该注意的两条方法性提醒**：①「(b) 有意暂缓」必须也翻**记忆库**——`#31`/`#46` 的裁决只在记忆里，只翻 docs/ 会误判成真待办；② 总账 `docs/backlog-master-20260917.md` **本身有未提交改动**（+26/−17），同一行工作区 `:391` vs HEAD `:382` ⇒ 引用行号必须标明是哪一份。
