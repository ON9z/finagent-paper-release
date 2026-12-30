# 决策页索引（**三条 glob 的并集**）—— ⚠ ⛔ 不是「决策页全集」

> ⭐ **生成物，⛔ 别手改** —— 由 `scripts/_gen_decision_index.py` 生成。
> ⚠ 存在理由（账本 `A79`）：决策页的命名空间**分裂成多个类**，而**任何一个 glob 都只覆盖其中一类**
> ⇒ 谁按单数 glob 找「待裁清单」，都会**静默漏掉**另外几类。
> ⚠⚠ **2026-10-02 订正**：本节原写「决策页有**三个**命名类」—— ⭐ **实测不成立**：
> 同域至少还有 `pending-one-word-*.md`（3 页）· `PENDING_TRADING.md` · 中文名 `待裁决*.txt`（3 份，
> ⚠ 且**被 .gitignore 忽略** ⇒ 盘上有、仓里无）⇒ ⛔ **本索引只覆盖下面 `CLASSES` 列的那三条 glob**，
> ⛔ **它不声称、也不构成「全集」**（⭐ 覆盖边界见第四节）。
> ⭐ 复跑：`python -X utf8 scripts/_gen_decision_index.py`（⚠ **数会腐烂 ⇒ 写命令别写数字**）。

## 一、并集清单（每页一行）

| 页 | 属类 | 头部可见的 id token（⚠ 最多 3 个，⛔ 不是「首个待裁 id」——那个要人读） |
|---|---|---|
| `decision-5a-reject-tagging.md` | ①单数 | （头部 800 字无 id token） |
| `decision-ai-agent-direction-20261004.md` | ①单数 | `A26` · `A38` · `A52` |
| `decision-all-pending-20260927.md` | ①单数 | `K2` · `A79` · `K2` |
| `decision-capacity-floor-20260922.md` | ①单数 | （头部 800 字无 id token） |
| `decision-cell-says-user-20260927.md` | ①单数 | `K2` · `K2` · `K1` |
| `decision-coverage-floor-20260919.md` | ①单数 | （头部 800 字无 id token） |
| `decision-llm-distillation-20260919.md` | ①单数 | （头部 800 字无 id token） |
| `decision-mc-1to4-20261008.md` | ①单数 | （头部 800 字无 id token） |
| `decision-my-nine-20260927.md` | ①单数 | `#169` · `#150` · `#169` |
| `decision-qfq-repair-order-20260919.md` | ①单数 | （头部 800 字无 id token） |
| `decision-row-of-survived.md` | ①单数 | （头部 800 字无 id token） |
| `decision-sheet-20260924.md` | ①单数 | `N1` · `N2` · `T1` |
| `decision-sheet-mine-20260927.md` | ①单数 | `S1` · `S2` · `S3` |
| `decisions-pending-20260919.md` | ②复数 | （头部 800 字无 id token） |
| `decisions-pending-20260922.md` | ②复数 | （头部 800 字无 id token） |
| `pending-decisions-20260925.md` | ③pending | （头部 800 字无 id token） |
| `pending-decisions-20260926.md` | ③pending | （头部 800 字无 id token） |
| `pending-decisions-20260929.md` | ③pending | `#201` |

## 二、⭐ 反向：全仓用 glob 找决策页的地方

⚠ **这一节才是本索引的重点** —— 上面的清单只解决「我给你一份全集」，
而**这一节解决「下一个用 glob 的人不会再漏」**。

| 文件 | 行 | 那一行 |
|---|---|---|
| `docs/backlog-master-20260917.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `scripts/_gen_decision_index.py` | 117 | `"- `tests/test_handoff_tables_are_rectangular.py:56` 逐字 `+ list(_ROOT.glob(\"docs/pending-decisions-*.md\"))`"` |
| `tests/test_handoff_tables_are_rectangular.py` | 65 | `+ list(_ROOT.glob("docs/decision-*.md"))` |
| `tests/test_handoff_tables_are_rectangular.py` | 66 | `+ list(_ROOT.glob("docs/decisions-*.md"))` |
| `tests/test_handoff_tables_are_rectangular.py` | 67 | `+ list(_ROOT.glob("docs/pending-decisions-*.md")))` |
| `logs/tmp/backlog-master-20261001-205904.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/ledger-backup-pre58-20261006-024320.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/ledger-before-a70-cite.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/shard-2-bundles.json` | 308 | `"text": "⏳ **待办（2026-09-24 自己查出）**  ⭐ **③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）**：① 单数 `docs/decision-*.md` = **7 页**` |
| `logs/tmp/shard-3-bundles.json` | 433 | `"status_cell": "⏳ 待办（2026-09-24 自己查出） ⭐ ③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）：① 单数 docs/decision-*.md = 7 页；② 复数 do` |
| `logs/tmp/shard-3-bundles.json` | 643 | `"text": "⏳ **待办（2026-09-24 自己查出）**  ⭐ **③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）**：① 单数 `docs/decision-*.md` = **7 页**` |
| `logs/tmp/shard-3-bundles.json` | 1653 | `"text": "⏳ **待办（2026-09-24 自己查出）**  ⭐ **③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）**：① 单数 `docs/decision-*.md` = **7 页**` |
| `logs/tmp/verify-worklist.json` | 188 | `"status": "⏳ 待办（2026-09-24 自己查出） ⭐ ③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）：① 单数 docs/decision-*.md = 7 页；② 复数 docs/de` |
| `logs/tmp/_a115_stage_blob.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_a79_probe.py` | 26 | `"② decision-*":          sorted(ROOT.glob("docs/decision-*.md")),` |
| `logs/tmp/_a79_probe.py` | 27 | `"③ decisions-*":         sorted(ROOT.glob("docs/decisions-*.md")),` |
| `logs/tmp/_a79_probe.py` | 28 | `"④ pending-decisions-*": sorted(ROOT.glob("docs/pending-decisions-*.md")),` |
| `logs/tmp/_all113.json` | 174 | `"evidence": "RUN the row's own command: glob(docs/decision-*.md)=12 · decisions-*.md=2 · pending-decisions-*.m` |
| `logs/tmp/_backlog_before_r207.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_bl_json.json` | 717 | `"status": "⏳ 待办（2026-09-24 自己查出） ⭐ ③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）：① 单数 docs/decision-*.md = 7 页；② 复数 docs/de` |
| `logs/tmp/_bs.json` | 699 | `"status": "⏳ 待办（2026-09-24 自己查出） ⭐ ③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）：① 单数 docs/decision-*.md = 7 页；② 复数 docs/de` |
| `logs/tmp/_bs_r263.json` | 717 | `"status": "⏳ 待办（2026-09-24 自己查出） ⭐ ③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）：① 单数 docs/decision-*.md = 7 页；② 复数 docs/de` |
| `logs/tmp/_bs_r264.json` | 717 | `"status": "⏳ 待办（2026-09-24 自己查出） ⭐ ③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）：① 单数 docs/decision-*.md = 7 页；② 复数 docs/de` |
| `logs/tmp/_head_ledger.md` | 257 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_074aee7ec4.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_3635e5e955.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_3afdc8ee53.md` | 257 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_3e5c942f09.md` | 256 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_4b6e5a940c.md` | 258 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_53cab14e11.md` | 258 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_59fa6b3de9.md` | 256 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_652d859a83.md` | 258 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_7b0e6667f9.md` | 256 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_ae97c49c6b.md` | 257 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_aff6ee7d21.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_c00baa32fd.md` | 257 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_c1d8269a98.md` | 257 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_cb64a18442.md` | 258 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_d67e82f058.md` | 257 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_e3fa004f3e.md` | 257 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_f90ed55cb2.md` | 257 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_ff38fb02c0.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_ff5f580762.md` | 257 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_hist_fff7066a40.md` | 257 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_idx_106.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_ledger.before-u17.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_ledger.before-w64.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_ledger_backup_before_W75_close.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_ledger_bak_20261006_116.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_ledger_bak_20261006_152.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_ledger_bak_20261006_214fix.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_ledger_bak_20261006_86.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_ledger_bak_20261006_86_v2.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_ledger_before_a61_closure.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_ledger_before_a61_revert.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_ledger_before_A66.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_ledger_P14_backup.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_ledger_pre_A112.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_led_before_121.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_led_before_batch1.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_led_before_batch2.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_noteA79.py` | 25 | `"`+ list(_ROOT.glob(\"docs/pending-decisions-*.md\"))` ⇒ ⚠ **它只 glob 第③类，"` |
| `logs/tmp/_pool44_open.json` | 690 | `"status": "⏳ 待办（2026-09-24 自己查出） ⭐ ③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）：① 单数 docs/decision-*.md = 7 页；② 复数 docs/de` |
| `logs/tmp/_r120_backlog.json` | 717 | `"status": "⏳ 待办（2026-09-24 自己查出） ⭐ ③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）：① 单数 docs/decision-*.md = 7 页；② 复数 docs/de` |
| `logs/tmp/_r171_ns.py` | 32 | `print("  ① 索引三条 glob 覆盖 = %d" % len({p.name for p in DOCS.glob("decision-*.md")}` |
| `logs/tmp/_r171_ns.py` | 33 | `/ {p.name for p in DOCS.glob("decisions-*.md")}` |
| `logs/tmp/_r171_ns.py` | 34 | `/ {p.name for p in DOCS.glob("pending-decisions-*.md")}))` |
| `logs/tmp/_r245_a86_old_ledger.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_r252_bs.json` | 717 | `"status": "⏳ 待办（2026-09-24 自己查出） ⭐ ③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）：① 单数 docs/decision-*.md = 7 页；② 复数 docs/de` |
| `logs/tmp/_r253_bs.json` | 717 | `"status": "⏳ 待办（2026-09-24 自己查出） ⭐ ③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）：① 单数 docs/decision-*.md = 7 页；② 复数 docs/de` |
| `logs/tmp/_r267_open134_full.json` | 207 | `"status": "⏳ 待办（2026-09-24 自己查出） ⭐ ③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）：① 单数 docs/decision-*.md = 7 页；② 复数 docs/de` |
| `logs/tmp/_r267_status.json` | 717 | `"status": "⏳ 待办（2026-09-24 自己查出） ⭐ ③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）：① 单数 docs/decision-*.md = 7 页；② 复数 docs/de` |
| `logs/tmp/_r45_state.py` | 11 | `a = sorted(glob.glob(str(D / "decision-*.md")))` |
| `logs/tmp/_r45_state.py` | 12 | `b = sorted(glob.glob(str(D / "decisions-*.md")))` |
| `logs/tmp/_r45_state.py` | 13 | `c = sorted(glob.glob(str(D / "pending-decisions-*.md")))` |
| `logs/tmp/_r95_pre.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_r96_pre.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_r97_pre.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_r97_pre2.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_r98_pre_ledger.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_r99_fix_d3_pre.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_r99_pre_ledger.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_t_4eeabdec.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_t_5b20992e.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_t_97d3c271.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_t_a92f8783.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_t_b96ffd1b.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_t_f8f8a5c1.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_t_fa3a2e06.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_t_ff38fb02.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp_handoff/_ledger_revert.md` | 257 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/batches/b2.json` | 56 | `"status": "⏳ 待办（2026-09-24 自己查出） ⭐ ③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）：① 单数 docs/decision-*.md = 7 页；② 复数 docs/de` |
| `logs/tmp/_345/ledger_head.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_close/a44_pre_corr.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_close/a44_pre_write.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_close/ledger_before_a20.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_close/ledger_before_a44.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_close/ledger_before_r127.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_due1008/idx_before.md` | 43 | `/ `docs/openitems-triage-20260926/textonly-fixes.json` / 203 / `"verify": "python -X utf8 -c \"import glob;pri` |
| `logs/tmp/_due1008/idx_before.md` | 57 | `/ `logs/tmp/_noteA79.py` / 25 / `"`+ list(_ROOT.glob(\"docs/pending-decisions-*.md\"))` ⇒ ⚠ **它只 glob 第③类，"` /` |
| `logs/tmp/_due1008/idx_before.md` | 60 | `/ `logs/tmp/_r171_ns.py` / 32 / `print("  ① 索引三条 glob 覆盖 = %d" % len({p.name for p in DOCS.glob("decision-*.md` |
| `logs/tmp/_due1008/idx_before.md` | 61 | `/ `logs/tmp/_r171_ns.py` / 33 / `/ {p.name for p in DOCS.glob("decisions-*.md")}` /` |
| `logs/tmp/_due1008/idx_before.md` | 62 | `/ `logs/tmp/_r171_ns.py` / 34 / `/ {p.name for p in DOCS.glob("pending-decisions-*.md")}))` /` |
| `logs/tmp/_due1008/idx_before.md` | 63 | `/ `logs/tmp/_r45_state.py` / 11 / `a = sorted(glob.glob(str(D / "decision-*.md")))` /` |
| `logs/tmp/_due1008/idx_before.md` | 64 | `/ `logs/tmp/_r45_state.py` / 12 / `b = sorted(glob.glob(str(D / "decisions-*.md")))` /` |
| `logs/tmp/_due1008/idx_before.md` | 65 | `/ `logs/tmp/_r45_state.py` / 13 / `c = sorted(glob.glob(str(D / "pending-decisions-*.md")))` /` |
| `logs/tmp/_due1008/idx_before.md` | 74 | `/ `scripts/_gen_decision_index.py` / 117 / `"- `tests/test_handoff_tables_are_rectangular.py:56` 逐字 `+ list(_R` |
| `logs/tmp/_due1008/idx_before.md` | 75 | `/ `tests/test_handoff_tables_are_rectangular.py` / 56 / `+ list(_ROOT.glob("docs/pending-decisions-*.md")))` /` |
| `logs/tmp/_due1008/idx_before.md` | 79 | `- `tests/test_handoff_tables_are_rectangular.py:56` 逐字 `+ list(_ROOT.glob("docs/pending-decisions-*.md"))`` |
| `logs/tmp/_due1008/ledger.before_a131.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_s1/ledger.bak.2026-10-06-214908.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_s1/ledger.bak.2026-10-06-215522.md` | 259 | `/ **A79** / ⚠⚠ **「全集」是假的 + 一个被 glob 漏掉的决策页（2026-09-24 22:3x，我自己查出）**<br>**① ⛔ 我把【一个筛选口径】叫成了「全集」**：裁决单 §2 原写「**` |
| `logs/tmp/_slice/S6.md` | 100 | `python -c "import glob;print(len(glob.glob('docs/decision-*.md')),len(glob.glob('docs/decisions-*.md')),len(gl` |
| `logs/tmp/_slice/S6.md` | 115 | `tests/test_handoff_tables_are_rectangular.py:56:  + list(_ROOT.glob("docs/pending-decisions-*.md")))` |
| `docs/openitems-triage-20260926/factopen-S6S23.md` | 36 | `/ **S3/A79** / `⏳` → 未收口 / **仍开**（且**比审计时更严重**） / 我现算（⛔ 非引用账本）：三类 glob = `docs/decision-*.md` **11** · `docs/d` |
| `docs/openitems-triage-20260926/textonly-fixes.json` | 203 | `"verify": "python -X utf8 -c \"import glob;print(len(glob.glob('docs/decision-*.md')),len(glob.glob('docs/deci` |
| `docs/triage-20260927/OPEN-197-authoritative.json` | 389 | `"status": "⏳ 待办（2026-09-24 自己查出） ⭐ ③ 2026-09-26 补第三类命名（⚠ 本行原先只记了两类）：① 单数 docs/decision-*.md = 7 页；② 复数 docs/de` |

## 三、⚠ 已知的通路缺口（⛔ 只登记，⛔ 未修）

- `tests/test_handoff_tables_are_rectangular.py:56` 逐字 `+ list(_ROOT.glob("docs/pending-decisions-*.md"))`
  ⇒ ⭐ 它**只 glob 第③类**，⛔ **不覆盖 `decision-*.md`（①）与 `decisions-*.md`（②）**。
  ⚠ 那是**矩形性检查**（表格行没被撑坏）的目标文件集 ⇒ **① ② 两类页面今天不受它保护**。
- ⚠ 本索引**只登记**这个缺口，⛔ **没有改那个测试**（改它 = 改守卫覆盖面 ⇒ 归用户/下一轮裁）。

## 四、⚠ 覆盖边界（⭐ 本索引【不是】「决策页全集」）

⛔ 第一节只覆盖 `CLASSES` 里那**三条 glob**。同一域里**不匹配它们**的页，本索引**不管**，例如：

- `docs/pending-one-word-*.md` —— 「只需回一个词就能推进的条目」（2026-09-30 起，3 页）
- `docs/PENDING_TRADING.md` —— 涉交易的待批改动队列
- 中文名 `docs/待裁决*-*.txt`（3 份）—— ⚠ 实测**被 `.gitignore` 忽略** ⇒ **盘上有、仓里无**

⚠ 本节是**人工列举**，会腐烂。⭐ 现算（⛔ 别信本页的数）：跑
`python -X utf8 -c "import glob;print(sorted(glob.glob('docs/*pending*.md')))"`
，把结果与第一节的并集**比差集** ⇒ 差集就是本索引没覆盖的 ✓

