# 全套 pytest 6 红的归因普查 · goal① 第五条族（2026-10-14）

> ⛔ 只读诊断 + **1 处实修**（交易所前缀）· ⛔ 不碰别人在飞的文件、⛔ 不碰冻结件。
> 触发：后台 `pytest tests/` **6 failed / 2687 passed**（⚠ `| tail` 的 exit 0 是假的 —— 那是 `tail` 的退出码）。

## 0. 一句话

6 条红里 **1 条是真缺陷（已修）· 4 条是【一条未提交的并行改动】直接造成的 · 1 条卡在冻结件**。
⛔ 我的两处测试改动（`test_schedule_dispatch_coverage` / `test_a16_zero_output_not_ok`）**不在这 6 条里** ⇒ 无回归。

## 1. 逐条归因（每条都**实测过**归属，⛔ 非推断）

| # | 测试 | 报的 | 判 | 归属证据 |
|---|---|---|---|---|
| 1 | `test_exchange_prefix_census::…beijing_question` | `backfill_money_flow_a97_sina.py:56` · `…bing.py:32` 把北交所码静默分 `sz` | ⭐ **真缺陷** | **两脚本 HEAD HEAD 逐字仍是旧 `else "sz"`**（未被谁改）；`money_flow_daily` 实测含 **832317/833874/833994**（北交所）· ⭐ **实测新浪支持 `bj`**（`bj833874`→1216B 真数据 vs `sz833874`→`[]` 空）⇒ 旧写法**静默取空** |
| 2 | `test_no_control_bytes_in_tracked_text` | `docs/futures-cup-STRATEGY-v14-20261009.md:17474` 含 0x08/0x07 | 别人的在飞 + **期货** | 该文件 `git status = M`（未提交）· 期货线用户已令不管 |
| 3 | `test_no_producer_guard::…every_labeled_producer` | `llm_calls` 既命中又在 FN 清单 | ⭐ **扫描器假阳性** | `find_producers('llm_calls')=['src/web_server.py:2293']` —— ⚠ 该处是**别人新加的注释**（HEAD `web_server` 里 `llm_calls` = **0** 次 → 工作树 **2** 次）⇒ ⭐「**散文提及**」缺陷族的**第 4 个实例**（另 3 个已记在 `freshness_sentinel.py:1000+`） |
| 4 | `test_pending_waiting_group_caliber::…discloses_the_exclusion` | 「片覆盖 = OK」不在输出里 | 3 条孤儿 = **`77, A131, A132`** | 在「等你」但不在任何片；A131/A132 是 **2026-10-10 新建**、晚于片表（10-05）⇒ 机理 = 新建项不进片表。⚠ 处方要改 `slices.json` ⇒ **仍在冻** |
| 5 | `test_tick_path_network_registry::…do_not_grow` | 新候选 `web_server.py::run` · `::send` | 别人的在飞 | `subprocess.run` HEAD **11 → 工作树 12**（+1）· `.send(` **20 → 21**（+1）—— 增的正是别人新加的 `subprocess.run(...)` / `get_notifier().send(...)` |
| 6 | `test_tick_path_network_registry::…can_go_red` | 同上文件的第二条 | 别人的在飞 | 同 #5；⚠ 该条**单独跑过**（`1 passed`）⇒ 与外层的 #5 共享同一坏状态 ⇒ 是 #5 的连带 |

## 2. 实修（#1，S1/S2 已批准面）

**`scripts/backfill_money_flow_a97_sina.py`** 与 **`…bing.py`** 各加一个**显式 `bj` 分支**：

```python
if code[0] in ("4", "8") or code[:2] == "92":   # 判据取自 src/agent/attribution.py（⛔ 自编）
    return "bj" + code
```

**为什么是「加 bj」而不是「登记 KNOWN_GAPS」**：guard 自己的准入判据逐字要求
「域里**有**北交所码 ⇒ ⛔ 不许登记，要么修、要么响亮失败」—— 而域**确有**（实测 3 个）。

### 自证（准则 05/10）

| 样本 | 期望 | 实测 |
|---|---|---|
| `test_exchange_prefix_census.py` | 3 passed | **3 passed** ✅（修前红） |
| 喂 `_sina_symbol`：832317/833874/833994/430047/920001 | 全 → `bj…` | **bj…** ✅ |
| **反向**：600000/000001/300750/510300 | 不许被改 | **sh/sz/sz/sh** ✅ |
| `py_compile` 两脚本 | 通过 | **OK** ✅ |

## 3. ⛔ 不做 / 未核

⛔ **不碰** `web_server.py` / futures 文档（别人的在飞未提交改动）· ⛔ **不碰** `freshness_sentinel.py`（既冻又被别人改）
⛔ 不删 `llm_calls` 的 FN 条目 —— ⚠ 那条命中来自**散文**不是真写者，删它 = 掩盖扫描器缺陷。
⚠ **未核**：`_sina_symbol` 的 `1xxxxx` 分支（SH 转债 110/113 vs SZ 123/128 同为 `1` 开头）—— 本闸**未报**，⛔ 本次未动。
⚠ **未核**：#5 的 `run`/`send` 是否**真有界**（`PINNED` 里既有 `send` 判「有界」的先例）—— 归并行写者判。
