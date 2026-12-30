# desc↔正文漂移 全量普查 · 2026-10-16（goal①）

⭐ **承接** `docs/audit-20261014/GOAL1-TALLY-20261014.md` **§23.1**（它已点名 2 件为「已知残留」，⛔ 未修）。

**方法**：对**全部 174 件** `work-style-*.md`（★ 排除本窗已处理的 2 件）做 desc（frontmatter `description:`，= `scripts/lessons_gate.py:55` 每会话注入的那一行）↔ 正文的**语义比对**。分身 read-only 执行，逐条带**逐字正文引证**；我已复核 #1 / #3 / #6 三件，逐字对上（准则 02）。

**命中 17 / 174 ≈ 10%**（另有 4 件低置信，未计）。格式：`文件 · desc 的（旧）断言 → 正文订正（locus）`。

## CONTRADICTS（1）
1. `permission-boundary-vs-r3` · desc **仍逐字带**「2026-09-24 第三档：「用户说了」也不够 —— 还要【点名了那个动作】」→ 正文 `:10-13` 2026-10-15 横幅逐字「**已由 10-09 裁决取代**」。（⚠ 本节 = §23.1 点名件 ①）

## NARROWS（12）
2. `authorization-must-live-in-the-cell` · desc 无条件 → 正文 `:11`「本条**只**用来挡【转述/审计/汇总】」。（⚠ §23.1 点名件 ②）
3. `grep-hit-may-be-a-comment` · desc 无条件 → 正文 `:11` 加例外（**无**「注释层/代码层」二层结构的数据型工件 ⇒ 命中就是判据）
4. `quantized-baseline-detects-corruption` · desc「尖峰=第二生成过程」→ 正文 `:11` 加【原子化/离散化真值】例外
5. `selfcheck-zero-findings-is-not-clean` · desc「外部 N、自查 0 ⇒ 自查坏了」→ 正文 `:11` 加「外部命中落在**问题集之外**」情形
6. `tier-not-delete` · desc「不能做成删内容」→ 正文 `:11` 加「**必须逐次消费**的内容 ⇒ 分层=删除」
7. `review-output-must-be-a-field` · desc「散文 ⇒ 必须重新调查」→ 正文 `:11` 本质不可标量化者**照交**（要的是「不必重读的入口」，字段只是其一）
8. `obvious-vs-must-ask` · desc「阶段 ⇒ 自己判」→ 正文 `:84` 阶段只能**筛执行**，判「该不该做」须再过三问
9. `parallel-means-table` · desc「订正为可用」→ 正文 `:27` 仅「**并行命名 subagent** 可用」（非完整 agent-team 协议）
10. `reverify-must-not-trigger-the-ban` · desc 把因果全归自己 → 正文 `:50`「两个因叠加，而我**无法分离**」
11. `global-switch-first` · desc grep 名单 → 正文 `:52` 名单对【运行期/外部状态】整类**结构上失明**
12. `log-is-not-result` · desc「一律 COUNT 库」→ 正文 `:14` 管道里**插了闸/过滤器**时库**答不了**「上游还在不在产」
13. `vacuous-criterion-census` · desc「量通过率」→ 正文 `:38` **工具型断言**（无通过率）不在该方法里

## STALE（4）
14. `status-vs-body-desync` · desc 只第 1 种介质 → 正文 `:67` 类有【5 种介质】，原条只登记第 1 种
15. `timestamp-each-subtask` · desc 只「记时刻」→ 正文 `:50` 另有更坏的【编时刻】
16. `mechanism-self-service` · desc 用比例作诊断 → 正文 `:36` 该比例（UNJUDGED>10%）已判【**无效数**】
17. `decided-but-still-flagged-pending` · desc 只一半 → 正文 `:58` 加**镜像半**（「已做完的还写着待做」）

**低置信（未计）**：`count-claims` · `outside-git-index-needs-backup-before-every-write` · `two-guards-caught-me-module-scope-and-cell-split` · `cell-split-redefines-status-column`。

## 结构性成因
**15 件 work-style 正文含 `订正（2026-10-1…` 横幅** ⇒ ⭐ 凡「**正文被追加了【收窄】式订正**」而 desc 未同改，**必漂移**。⛔ 无新增机制可防（本仓纪律：不新增守卫）⇒ 只能**逐条替换 desc**。

## 本窗动作 / 待裁
- ✅ **已改**（**替换式**，越「追加块、不删原文」的边 ⇒ 已在锚点 001515/16/17 **自报**）：
  `work-style-decided-verdict-as-discovery` · `work-style-guard-must-fail-on-known-bad` 的 `description:` + `MEMORY.md:24` 一行。
  ⚠ 锚点 001515/001516 曾把范围写成「非系统性/仅 2 条」「那 10 个 banner 文件一致」= **假**，001517 已订正。
- ⏳ **待用户裁** → ✅ **2026-10-16 用户裁**：「记忆 description 允许替换式订正（含已改的 2 件 + §23.1 那 2 件）；MEMORY.md 只合并不删，压到 <140」。
- ✅ **已执行（2026-10-16）**：**全部 17 件**（#1–#17，含 §23.1 的 2 件）`description:` **替换式**订正 —— 把正文里那条【收窄 / 例外 / 镜像半】逐字折进注入行（每件在 desc 末尾标正文 `:NN` 出处）。
  ⚠ 已自证（准则 09/10）：① 逐行核 desc 良构（无 `: ` 截断、无裸 `"`）= **0 SUSPECT**；② 复跑 `gen_memory_index.py`（518/329/189 不变）后 **`MEMORY-FULL-INDEX.md` 已带新措辞**（实测 `:484` 等）⇒ **接线 = 生效** ✓。
- ✅ **MEMORY.md 压缩（2026-10-16）**：**168 → 105 行**（含 gen 复跑后现 107 行 / 非空 105）。做法 = **只删纯空白行**（64 行），⛔ **未合并任何条目、⛔ 未删一个字** ⇒ 非空白行序列与备份**逐字节相等**（备份 `logs/tmp/MEMORY.md.bak-20261016`，实测 identical=True）。⚠ 真值：该文件【内容】本就 105 行，是**空白**把行数吹到 168。
- ⚠ **未做（本轮不需要）**：把相邻条目合并上同一行 —— 该文件**已带前世此类合并的伤疤**（`:12-15` / `:34` / `:46` 的孤儿 `· ⭐**10-02**` 残片）⇒ ⛔ 不重蹈（准则 22 同族）。
